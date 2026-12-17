"""Pandas ETL: standardise Cricket/Football match data into one schema.

Standard columns: match_id, sport, season, date, team_a, team_b, venue,
winner (team name or None for tie/draw/no result), score_a, score_b.

CLI (run from 02_Backend):
    python -m etl.pandas_etl cricket path/to/match_info.csv
    python -m etl.pandas_etl football path/to/games.parquet --max-rows 200000
"""
import argparse
import hashlib
import os

import pandas as pd

STD_COLS = ["match_id", "sport", "season", "date", "team_a", "team_b", "venue", "winner", "score_a", "score_b"]
REQUIRED = {"cricket": ["match_id", "team1", "team2", "winner"], "football": ["home", "away", "gh", "ga"]}


def read_any(path_or_buf, filename: str = "") -> pd.DataFrame:
    name = (filename or str(path_or_buf)).lower()
    if name.endswith(".parquet"):
        return pd.read_parquet(path_or_buf)
    return pd.read_csv(path_or_buf, low_memory=False)


def _strip(s: pd.Series) -> pd.Series:
    return s.astype("string").str.strip().replace("", pd.NA)


def validate(df: pd.DataFrame, sport: str) -> list[str]:
    return [c for c in REQUIRED[sport] if c not in df.columns]


def clean_cricket(df: pd.DataFrame) -> pd.DataFrame:
    df = df.drop_duplicates(subset="match_id").copy()
    for c in ("team1", "team2", "venue", "winner", "toss_winner"):
        if c in df.columns:
            df[c] = _strip(df[c])
    df = df.dropna(subset=["team1", "team2"])
    df["venue"] = df["venue"].fillna("Unknown") if "venue" in df.columns else "Unknown"
    # winner stays null for ties / no result / abandoned matches
    df.loc[~df["winner"].isin(df["team1"].tolist() + df["team2"].tolist()), "winner"] = pd.NA
    date_col = "start_date" if "start_date" in df.columns else None
    out = pd.DataFrame({
        "match_id": df["match_id"].astype(str),
        "sport": "cricket",
        "season": df["season"].astype(str) if "season" in df.columns else pd.NA,
        "date": pd.to_datetime(df[date_col], errors="coerce").dt.date.astype("string") if date_col else pd.NA,
        "team_a": df["team1"], "team_b": df["team2"], "venue": df["venue"], "winner": df["winner"],
        "score_a": pd.NA, "score_b": pd.NA,
    })
    return out[STD_COLS].reset_index(drop=True)


def clean_football(df: pd.DataFrame, max_rows: int | None = None) -> pd.DataFrame:
    df = df.copy()
    df["gh"] = pd.to_numeric(df["gh"], errors="coerce")
    df["ga"] = pd.to_numeric(df["ga"], errors="coerce")
    for c in ("home", "away"):
        df[c] = _strip(df[c])
    df = df.dropna(subset=["home", "away", "gh", "ga"])
    date = pd.to_datetime(df["date"], errors="coerce") if "date" in df.columns else pd.Series(pd.NaT, index=df.index)
    comp = df["competition"].astype("string").fillna("") if "competition" in df.columns else ""
    key = date.astype("string").fillna("") + "|" + df["home"] + "|" + df["away"] + "|" + comp
    df = df.assign(_date=date, _key=key).drop_duplicates(subset="_key")
    if max_rows and len(df) > max_rows:
        df = df.sample(n=max_rows, random_state=42)
    winner = df["home"].where(df["gh"] > df["ga"], df["away"].where(df["gh"] < df["ga"], pd.NA))
    out = pd.DataFrame({
        "match_id": df["_key"].map(lambda k: hashlib.md5(k.encode()).hexdigest()[:16]),
        "sport": "football",
        "season": df["_date"].dt.year.astype("string"),
        "date": df["_date"].dt.date.astype("string"),
        "team_a": df["home"], "team_b": df["away"],
        "venue": (df["competition"].astype("string") if "competition" in df.columns else "Unknown"),
        "winner": winner, "score_a": df["gh"].astype(int), "score_b": df["ga"].astype(int),
    })
    return out[STD_COLS].reset_index(drop=True)


def clean(df: pd.DataFrame, sport: str, max_rows: int | None = None) -> pd.DataFrame:
    missing = validate(df, sport)
    if missing:
        raise ValueError(f"Missing required columns for {sport}: {missing}")
    return clean_cricket(df) if sport == "cricket" else clean_football(df, max_rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sport", choices=["cricket", "football"])
    ap.add_argument("path")
    ap.add_argument("--max-rows", type=int, default=None)
    ap.add_argument("--out-dir", default="data/processed")
    ap.add_argument("--no-warehouse", action="store_true", help="only write the cleaned CSV")
    a = ap.parse_args()

    raw = read_any(a.path)
    print(f"raw rows: {len(raw):,}  nulls: {int(raw.isna().sum().sum()):,}")
    out = clean(raw, a.sport, a.max_rows)
    print(f"clean rows: {len(out):,}  nulls: {int(out.isna().sum().sum()):,}")
    os.makedirs(a.out_dir, exist_ok=True)
    path = os.path.join(a.out_dir, f"{a.sport}_clean.csv")
    out.to_csv(path, index=False)
    print("wrote", path)
    if not a.no_warehouse:
        from app import warehouse

        print("warehouse:", warehouse.load_matches(out))


if __name__ == "__main__":
    main()
