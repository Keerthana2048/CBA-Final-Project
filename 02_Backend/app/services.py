"""Domain logic: fixtures, result calculation, points table, LLM, S3."""
import logging
from typing import Optional

import httpx
from fastapi import HTTPException

from . import config
from .db import get_db

log = logging.getLogger("sportsphere")


# ---------- fixtures ----------
def round_robin(team_ids: list[str]) -> list[tuple[str, str]]:
    """Circle method. Returns (team_a, team_b) pairs, one round after another."""
    teams = list(team_ids)
    if len(teams) % 2:
        teams.append(None)  # bye
    n = len(teams)
    pairs = []
    for _ in range(n - 1):
        for i in range(n // 2):
            a, b = teams[i], teams[n - 1 - i]
            if a is not None and b is not None:
                pairs.append((a, b))
        teams = [teams[0]] + [teams[-1]] + teams[1:-1]
    return pairs


# ---------- results ----------
def overs_to_float(overs) -> float:
    """Cricket notation 19.3 means 19 overs and 3 balls = 19.5 overs."""
    whole = int(overs)
    balls = round((float(overs) - whole) * 10)
    if balls > 5:
        raise ValueError("Overs balls part must be 0-5 (e.g. 19.5).")
    return whole + balls / 6


def parse_scores(sport: str, sc: dict) -> dict:
    """Validate a scorecard and normalise it. Raises ValueError on bad input."""
    if sport == "cricket":
        out = {}
        for side in ("team_a", "team_b"):
            s = sc.get(side)
            if not isinstance(s, dict):
                raise ValueError(f"Cricket scorecard needs '{side}' with runs, wickets, overs.")
            runs, wk, ov = int(s["runs"]), int(s["wickets"]), float(s["overs"])
            if runs < 0 or not 0 <= wk <= 10 or ov <= 0 or ov > 50:
                raise ValueError("Invalid runs/wickets/overs.")
            out[side] = {"runs": runs, "wickets": wk, "overs": ov, "overs_dec": overs_to_float(ov)}
        return out
    ga, gb = int(sc["team_a_goals"]), int(sc["team_b_goals"])
    if ga < 0 or gb < 0:
        raise ValueError("Goals cannot be negative.")
    return {"team_a_goals": ga, "team_b_goals": gb}


def decide_winner(sport: str, parsed: dict) -> Optional[str]:
    """Returns 'team_a', 'team_b' or None (tie/draw)."""
    if sport == "cricket":
        a, b = parsed["team_a"]["runs"], parsed["team_b"]["runs"]
    else:
        a, b = parsed["team_a_goals"], parsed["team_b_goals"]
    return "team_a" if a > b else "team_b" if b > a else None


# ---------- points table ----------
def points_table(sport: str, teams: list[dict], matches: list[dict]) -> list[dict]:
    win_pts, tie_pts = (2, 1) if sport == "cricket" else (3, 1)
    rows = {
        t["_id"]: {"team_id": t["_id"], "team": t["name"], "played": 0, "won": 0, "lost": 0,
                   "tied": 0, "points": 0, "_f": 0.0, "_fo": 0.0, "_a": 0.0, "_ao": 0.0,
                   "gf": 0, "ga": 0}
        for t in teams
    }
    for m in matches:
        if m["status"] != "completed" or not m.get("scorecard"):
            continue
        a, b = rows.get(m["team_a_id"]), rows.get(m["team_b_id"])
        if a is None or b is None:
            continue
        sc = m["scorecard"]
        for r in (a, b):
            r["played"] += 1
        if sport == "cricket":
            a["_f"] += sc["team_a"]["runs"]; a["_fo"] += sc["team_a"]["overs_dec"]
            a["_a"] += sc["team_b"]["runs"]; a["_ao"] += sc["team_b"]["overs_dec"]
            b["_f"] += sc["team_b"]["runs"]; b["_fo"] += sc["team_b"]["overs_dec"]
            b["_a"] += sc["team_a"]["runs"]; b["_ao"] += sc["team_a"]["overs_dec"]
        else:
            a["gf"] += sc["team_a_goals"]; a["ga"] += sc["team_b_goals"]
            b["gf"] += sc["team_b_goals"]; b["ga"] += sc["team_a_goals"]
        w = m.get("winner_side")
        if w is None:
            for r in (a, b):
                r["tied"] += 1; r["points"] += tie_pts
        else:
            win, lose = (a, b) if w == "team_a" else (b, a)
            win["won"] += 1; win["points"] += win_pts; lose["lost"] += 1
    out = []
    for r in rows.values():
        if sport == "cricket":
            nrr = (r["_f"] / r["_fo"] if r["_fo"] else 0) - (r["_a"] / r["_ao"] if r["_ao"] else 0)
            r["nrr"] = round(nrr, 3)
        else:
            r["goal_difference"] = r["gf"] - r["ga"]
        for k in ("_f", "_fo", "_a", "_ao"):
            r.pop(k)
        if sport == "cricket":
            r.pop("gf"); r.pop("ga")
        out.append(r)
    key = (lambda r: (r["points"], r["nrr"])) if sport == "cricket" else (lambda r: (r["points"], r["goal_difference"], r["gf"]))
    out.sort(key=key, reverse=True)
    for i, r in enumerate(out, 1):
        r["rank"] = i
    return out


# ---------- LLM (any OpenAI-compatible endpoint) ----------
def llm_complete(system: str, user: str) -> Optional[str]:
    """Returns None when no key is configured, so callers can fall back."""
    if not config.LLM_API_KEY:
        return None
    try:
        r = httpx.post(
            f"{config.LLM_BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {config.LLM_API_KEY}"},
            json={"model": config.LLM_MODEL, "temperature": 0.2,
                  "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]},
            timeout=45,
        )
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"].strip()
    except (httpx.HTTPError, KeyError, ValueError) as e:
        log.error("LLM call failed: %s", e)
        raise HTTPException(502, "The language model service failed. Try again.")


# ---------- S3 ----------
def s3_upload(local_path: str, key: str) -> Optional[str]:
    if not config.S3_BUCKET:
        return None
    import boto3

    boto3.client("s3", region_name=config.AWS_REGION).upload_file(local_path, config.S3_BUCKET, key)
    return f"s3://{config.S3_BUCKET}/{key}"


# ---------- points table via MongoDB aggregation ($match -> $project/$unwind -> $group -> $sort) ----------
def _side_pipeline(tid: str, sport: str, me: str, other: str) -> list:
    """$match -> $group -> $sort for one side (team_a or team_b) of every completed match."""
    sc = "$scorecard."
    f, a = (sc + f"{me}.runs", sc + f"{other}.runs") if sport == "cricket" else (sc + f"{me}_goals", sc + f"{other}_goals")
    g = {"_id": f"${me}_id", "played": {"$sum": 1},
         "won": {"$sum": {"$cond": [{"$eq": ["$winner_side", me]}, 1, 0]}},
         "tied": {"$sum": {"$cond": [{"$eq": ["$winner_side", None]}, 1, 0]}},
         "f": {"$sum": f}, "a": {"$sum": a}}
    if sport == "cricket":
        g["fo"], g["ao"] = {"$sum": sc + f"{me}.overs_dec"}, {"$sum": sc + f"{other}.overs_dec"}
    return [{"$match": {"tournament_id": tid, "status": "completed"}}, {"$group": g}, {"$sort": {"won": -1}}]


def standings(tournament_id: str, sport: str) -> list[dict]:
    """Live points table computed inside MongoDB with aggregation pipelines."""
    db = get_db()
    teams = list(db.teams.find({"tournament_id": tournament_id, "approved": True}))
    agg: dict = {}
    for me, other in (("team_a", "team_b"), ("team_b", "team_a")):
        for r in db.matches.aggregate(_side_pipeline(tournament_id, sport, me, other)):
            tot = agg.setdefault(r["_id"], {})
            for k, v in r.items():
                if k != "_id":
                    tot[k] = tot.get(k, 0) + v
    win_pts, tie_pts = (2, 1) if sport == "cricket" else (3, 1)
    out = []
    for t in teams:
        r = agg.get(t["_id"], {})
        played, won, tied = r.get("played", 0), r.get("won", 0), r.get("tied", 0)
        row = {"team_id": t["_id"], "team": t["name"], "played": played, "won": won,
               "lost": played - won - tied, "tied": tied, "points": won * win_pts + tied * tie_pts}
        if sport == "cricket":
            fo, ao = r.get("fo", 0), r.get("ao", 0)
            row["nrr"] = round((r.get("f", 0) / fo if fo else 0) - (r.get("a", 0) / ao if ao else 0), 3)
        else:
            row["gf"], row["ga"] = r.get("f", 0), r.get("a", 0)
            row["goal_difference"] = row["gf"] - row["ga"]
        out.append(row)
    key = (lambda r: (r["points"], r["nrr"])) if sport == "cricket" else (lambda r: (r["points"], r["goal_difference"], r["gf"]))
    out.sort(key=key, reverse=True)
    for i, r in enumerate(out, 1):
        r["rank"] = i
    return out


def s3_put_text(key: str, text: str) -> Optional[str]:
    if not config.S3_BUCKET:
        return None
    import boto3

    boto3.client("s3", region_name=config.AWS_REGION).put_object(
        Bucket=config.S3_BUCKET, Key=key, Body=text.encode("utf-8"), ContentType="text/plain; charset=utf-8")
    return f"s3://{config.S3_BUCKET}/{key}"
