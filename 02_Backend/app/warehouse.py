"""SQL warehouse for cleaned historical matches (SQLite dev / PostgreSQL prod)."""
import pandas as pd
from sqlalchemy import (Column, Float, ForeignKey, Index, Integer, MetaData, String, Table,
                        UniqueConstraint, create_engine, delete, insert, select, text)

from . import config

metadata = MetaData()
teams_dim = Table("teams_dim", metadata,
                  Column("team_id", Integer, primary_key=True, autoincrement=True),
                  Column("team_name", String(120), nullable=False), Column("sport", String(16), nullable=False),
                  UniqueConstraint("team_name", "sport"))
venues_dim = Table("venues_dim", metadata,
                   Column("venue_id", Integer, primary_key=True, autoincrement=True),
                   Column("venue_name", String(200), nullable=False, unique=True), Column("city", String(100)))
matches_history = Table("matches_history", metadata,
                        Column("match_id", String(40), primary_key=True), Column("sport", String(16), nullable=False),
                        Column("season", String(16)), Column("date", String(10)),
                        Column("team_a_id", Integer, ForeignKey("teams_dim.team_id"), nullable=False),
                        Column("team_b_id", Integer, ForeignKey("teams_dim.team_id"), nullable=False),
                        Column("venue_id", Integer, ForeignKey("venues_dim.venue_id")),
                        Column("winner_id", Integer, ForeignKey("teams_dim.team_id")),
                        Column("score_a", Integer), Column("score_b", Integer),
                        Index("ix_matches_date", "date"), Index("ix_matches_teams", "team_a_id", "team_b_id"))
team_season_agg = Table("team_season_agg", metadata,
                        Column("team_id", Integer, ForeignKey("teams_dim.team_id"), primary_key=True),
                        Column("season", String(16), primary_key=True),
                        Column("matches", Integer), Column("wins", Integer), Column("win_rate", Float),
                        Column("avg_scored", Float))
# Created for the clustering step (filled by the ML/data team from ball-by-ball data).
player_season_stats = Table("player_season_stats", metadata,
                            Column("player_id", String(40), primary_key=True), Column("season", String(16), primary_key=True),
                            Column("player_name", String(120)), Column("sport", String(16)),
                            Column("team_id", Integer, ForeignKey("teams_dim.team_id")), Column("matches", Integer),
                            Column("runs_or_goals", Float), Column("strike_rate_or_accuracy", Float),
                            Column("economy_or_tackles", Float), Column("impact_score", Float))

_engine = None


def get_engine():
    global _engine
    if _engine is None:
        if config.DATABASE_URL.startswith("sqlite:///"):
            import os
            os.makedirs(os.path.dirname(config.DATABASE_URL[len("sqlite:///"):]) or ".", exist_ok=True)
        _engine = create_engine(config.DATABASE_URL, future=True)
        metadata.create_all(_engine)
    return _engine


def reset_engine():
    global _engine
    _engine = None


def _ids(conn, table, col, names, extra=None):
    """Insert unseen names and return {name: id}."""
    idcol = list(table.primary_key.columns)[0]
    existing = {r[0]: r[1] for r in conn.execute(select(table.c[col], idcol).where(
        *([table.c.sport == extra["sport"]] if extra else [])))}
    new = [n for n in set(names) if n not in existing]
    if new:
        conn.execute(insert(table), [{col: n, **(extra or {})} for n in new])
        existing = {r[0]: r[1] for r in conn.execute(select(table.c[col], idcol).where(
            *([table.c.sport == extra["sport"]] if extra else [])))}
    return existing


def load_matches(df: pd.DataFrame) -> dict:
    """Upsert standardised matches (see etl.pandas_etl.STD_COLS) and refresh aggregates."""
    if df.empty:
        return {"loaded": 0}
    sport = df["sport"].iloc[0]
    eng = get_engine()
    with eng.begin() as conn:
        teams = _ids(conn, teams_dim, "team_name", pd.concat([df.team_a, df.team_b]).dropna().astype(str), {"sport": sport})
        venues = _ids(conn, venues_dim, "venue_name", df.venue.dropna().astype(str))
        none = lambda v: None if pd.isna(v) else v
        rows = [{
            "match_id": str(r.match_id), "sport": sport, "season": none(r.season), "date": none(r.date),
            "team_a_id": teams[r.team_a], "team_b_id": teams[r.team_b],
            "venue_id": venues.get(r.venue) if not pd.isna(r.venue) else None,
            "winner_id": teams.get(r.winner) if not pd.isna(r.winner) else None,
            "score_a": None if pd.isna(r.score_a) else int(r.score_a),
            "score_b": None if pd.isna(r.score_b) else int(r.score_b),
        } for r in df.itertuples(index=False)]
        ids = [r["match_id"] for r in rows]
        for i in range(0, len(ids), 500):  # replace existing ids (idempotent loads)
            conn.execute(delete(matches_history).where(matches_history.c.match_id.in_(ids[i:i + 500])))
        for i in range(0, len(rows), 5000):
            conn.execute(insert(matches_history), rows[i:i + 5000])
        _refresh_agg(conn, sport)
    return {"loaded": len(rows), "teams": len(teams), "venues": len(venues)}


def _refresh_agg(conn, sport: str):
    conn.execute(text("DELETE FROM team_season_agg WHERE team_id IN (SELECT team_id FROM teams_dim WHERE sport = :s)"), {"s": sport})
    conn.execute(text("""
        INSERT INTO team_season_agg (team_id, season, matches, wins, win_rate, avg_scored)
        SELECT t.team_id, m.season, COUNT(*),
               SUM(CASE WHEN m.winner_id = t.team_id THEN 1 ELSE 0 END),
               1.0 * SUM(CASE WHEN m.winner_id = t.team_id THEN 1 ELSE 0 END) / COUNT(*),
               AVG(CASE WHEN m.team_a_id = t.team_id THEN m.score_a ELSE m.score_b END)
        FROM matches_history m JOIN teams_dim t ON t.team_id IN (m.team_a_id, m.team_b_id)
        WHERE m.sport = :s AND m.season IS NOT NULL
        GROUP BY t.team_id, m.season"""), {"s": sport})


def win_pct(sport: str, season: str | None = None, min_matches: int = 1, limit: int = 50) -> list[dict]:
    """Winning percentage per team (JOIN + GROUP BY + ORDER BY), optionally for one season."""
    q = text("""
        SELECT t.team_name AS team, m.season AS season, COUNT(*) AS matches,
               SUM(CASE WHEN m.winner_id = t.team_id THEN 1 ELSE 0 END) AS wins,
               ROUND(100.0 * SUM(CASE WHEN m.winner_id = t.team_id THEN 1 ELSE 0 END) / COUNT(*), 1) AS win_pct
        FROM matches_history m JOIN teams_dim t ON t.team_id IN (m.team_a_id, m.team_b_id)
        WHERE m.sport = :sport AND (:season IS NULL OR m.season = :season)
        GROUP BY t.team_name, m.season HAVING COUNT(*) >= :minm
        ORDER BY win_pct DESC, matches DESC LIMIT :lim""")
    with get_engine().connect() as c:
        return [dict(r._mapping) for r in c.execute(q, {"sport": sport, "season": season, "minm": min_matches, "lim": limit})]


def head_to_head(sport: str, team_a: str, team_b: str) -> dict:
    q = text("""
        SELECT SUM(CASE WHEN w.team_name = :a THEN 1 ELSE 0 END) AS a_wins,
               SUM(CASE WHEN w.team_name = :b THEN 1 ELSE 0 END) AS b_wins, COUNT(*) AS played
        FROM matches_history m JOIN teams_dim ta ON ta.team_id = m.team_a_id JOIN teams_dim tb ON tb.team_id = m.team_b_id
        LEFT JOIN teams_dim w ON w.team_id = m.winner_id
        WHERE m.sport = :sport AND ((ta.team_name = :a AND tb.team_name = :b) OR (ta.team_name = :b AND tb.team_name = :a))""")
    with get_engine().connect() as c:
        r = c.execute(q, {"sport": sport, "a": team_a, "b": team_b}).one()
    return {"team_a": team_a, "team_b": team_b, "played": r.played or 0, "team_a_wins": r.a_wins or 0, "team_b_wins": r.b_wins or 0}


def summary() -> dict:
    with get_engine().connect() as c:
        return {t: c.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar() for t in
                ("teams_dim", "venues_dim", "matches_history", "team_season_agg")}
