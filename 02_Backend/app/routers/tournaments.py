from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException

from .. import services
from ..db import clean, get_db, new_id
from ..schemas import FixtureIn, MatchUpdate, TeamIn, TeamUpdate, TournamentIn, TournamentUpdate
from ..security import current_user, require_organizer

router = APIRouter(prefix="/api", tags=["tournaments"])


def _tournament(tid: str) -> dict:
    t = get_db().tournaments.find_one({"_id": tid})
    if not t:
        raise HTTPException(404, "Tournament not found.")
    return t


def _own(tid: str, user: dict) -> dict:
    t = _tournament(tid)
    if t["organizer_id"] != user["id"]:
        raise HTTPException(403, "You do not own this tournament.")
    return t


# ---------------- tournaments ----------------
@router.get("/tournaments")
def list_tournaments(sport: str | None = None, user=Depends(current_user)):
    q = {"sport": sport} if sport else {}
    return [clean(t) for t in get_db().tournaments.find(q)]


@router.post("/tournaments", status_code=201)
def create_tournament(body: TournamentIn, user=Depends(require_organizer)):
    doc = {"_id": new_id(), **body.model_dump(), "organizer_id": user["id"]}
    get_db().tournaments.insert_one(doc)
    return clean(doc)


@router.get("/tournaments/{tid}")
def get_tournament(tid: str, user=Depends(current_user)):
    return clean(_tournament(tid))


@router.put("/tournaments/{tid}")
def update_tournament(tid: str, body: TournamentUpdate, user=Depends(require_organizer)):
    _own(tid, user)
    changes = body.model_dump(exclude_none=True)
    if changes:
        get_db().tournaments.update_one({"_id": tid}, {"$set": changes})
    return clean(_tournament(tid))


@router.delete("/tournaments/{tid}", status_code=204)
def delete_tournament(tid: str, user=Depends(require_organizer)):
    _own(tid, user)
    db = get_db()
    db.matches.delete_many({"tournament_id": tid})
    db.teams.delete_many({"tournament_id": tid})
    db.tournaments.delete_one({"_id": tid})


# ---------------- teams ----------------
@router.get("/teams")
def list_teams(tournament_id: str, user=Depends(current_user)):
    q = {"tournament_id": tournament_id}
    if user["role"] != "organizer":  # players see approved teams plus their own
        q = {**q, "$or": [{"approved": True}, {"registered_by": user["id"]}]}
    return [clean(t) for t in get_db().teams.find(q)]


@router.post("/teams", status_code=201)
def register_team(body: TeamIn, user=Depends(current_user)):
    t = _tournament(body.tournament_id)
    if get_db().teams.find_one({"tournament_id": t["_id"], "name": {"$regex": f"^{_esc(body.name)}$", "$options": "i"}}):
        raise HTTPException(409, "A team with this name already exists in the tournament.")
    is_org = user["role"] == "organizer" and t["organizer_id"] == user["id"]
    doc = {"_id": new_id(), **body.model_dump(), "registered_by": user["id"], "approved": is_org}
    get_db().teams.insert_one(doc)
    return clean(doc)


def _esc(s: str) -> str:
    import re
    return re.escape(s)


def _team(team_id: str) -> dict:
    t = get_db().teams.find_one({"_id": team_id})
    if not t:
        raise HTTPException(404, "Team not found.")
    return t


@router.put("/teams/{team_id}")
def update_team(team_id: str, body: TeamUpdate, user=Depends(current_user)):
    team = _team(team_id)
    t = _tournament(team["tournament_id"])
    owner = t["organizer_id"] == user["id"] and user["role"] == "organizer"
    if not owner and team["registered_by"] != user["id"]:
        raise HTTPException(403, "Not allowed to edit this team.")
    changes = body.model_dump(exclude_none=True)
    if changes:
        get_db().teams.update_one({"_id": team_id}, {"$set": changes})
    return clean(_team(team_id))


@router.post("/teams/{team_id}/approve")
def approve_team(team_id: str, user=Depends(require_organizer)):
    team = _team(team_id)
    _own(team["tournament_id"], user)
    get_db().teams.update_one({"_id": team_id}, {"$set": {"approved": True}})
    return clean(_team(team_id))


@router.delete("/teams/{team_id}", status_code=204)
def delete_team(team_id: str, user=Depends(current_user)):
    team = _team(team_id)
    t = _tournament(team["tournament_id"])
    owner = t["organizer_id"] == user["id"] and user["role"] == "organizer"
    if not owner and team["registered_by"] != user["id"]:
        raise HTTPException(403, "Not allowed to delete this team.")
    if get_db().matches.find_one({"$or": [{"team_a_id": team_id}, {"team_b_id": team_id}]}):
        raise HTTPException(409, "Team already has fixtures; delete the fixtures first.")
    get_db().teams.delete_one({"_id": team_id})


# ---------------- fixtures & matches ----------------
@router.post("/tournaments/{tid}/fixtures", status_code=201)
def generate_fixtures(tid: str, body: FixtureIn | None = None, user=Depends(require_organizer)):
    body = body or FixtureIn()
    t = _own(tid, user)
    db = get_db()
    if db.matches.find_one({"tournament_id": tid}):
        raise HTTPException(409, "Fixtures already exist for this tournament.")
    teams = list(db.teams.find({"tournament_id": tid, "approved": True}))
    if len(teams) < 2:
        raise HTTPException(400, "Need at least 2 approved teams.")
    names = {x["_id"]: x["name"] for x in teams}
    start = date.fromisoformat(t["start_date"])
    docs = []
    for i, (a, b) in enumerate(services.round_robin([x["_id"] for x in teams])):
        docs.append({
            "_id": new_id(), "tournament_id": tid, "sport": t["sport"],
            "team_a_id": a, "team_b_id": b, "team_a": names[a], "team_b": names[b],
            "venue": body.venues[i % len(body.venues)] if body.venues else "TBD",
            "date": (start + timedelta(days=i * body.match_gap_days)).isoformat(),
            "status": "scheduled", "scorecard": None, "winner": None, "winner_side": None,
        })
    db.matches.insert_many(docs)
    return [clean(d) for d in docs]


@router.get("/tournaments/{tid}/matches")
def list_matches(tid: str, status: str | None = None, user=Depends(current_user)):
    _tournament(tid)
    q = {"tournament_id": tid, **({"status": status} if status else {})}
    return [clean(m) for m in get_db().matches.find(q).sort("date", 1)]


def _match(mid: str) -> dict:
    m = get_db().matches.find_one({"_id": mid})
    if not m:
        raise HTTPException(404, "Match not found.")
    return m


@router.get("/matches/{mid}")
def get_match(mid: str, user=Depends(current_user)):
    return clean(_match(mid))


@router.put("/matches/{mid}")
def update_match(mid: str, body: MatchUpdate, user=Depends(require_organizer)):
    m = _match(mid)
    _own(m["tournament_id"], user)
    changes = body.model_dump(exclude_none=True)
    new_status = changes.get("status", m["status"])
    if "scorecard" in changes:
        try:
            changes["scorecard"] = services.parse_scores(m["sport"], changes["scorecard"])
        except (KeyError, TypeError, ValueError) as e:
            raise HTTPException(422, f"Invalid scorecard: {e}")
    if new_status == "completed":
        sc = changes.get("scorecard") or m.get("scorecard")
        if not sc:
            raise HTTPException(422, "A completed match needs a scorecard.")
        side = services.decide_winner(m["sport"], sc)
        changes["winner_side"] = side
        changes["winner"] = m[f"{side}"] if side else None
    elif "status" in changes:
        changes.update(winner=None, winner_side=None)
    get_db().matches.update_one({"_id": mid}, {"$set": changes})
    return clean(_match(mid))


@router.get("/tournaments/{tid}/points-table")
def points_table(tid: str, user=Depends(current_user)):
    t = _tournament(tid)
    db = get_db()
    teams = list(db.teams.find({"tournament_id": tid, "approved": True}))
    matches = list(db.matches.find({"tournament_id": tid, "status": "completed"}))
    return {"tournament": t["name"], "sport": t["sport"],
            "rules": "2 pts/win, 1 tie; ranked by points then NRR" if t["sport"] == "cricket"
            else "3 pts/win, 1 draw; ranked by points then goal difference",
            "table": services.points_table(t["sport"], teams, matches)}


# ---------------- analytics ----------------
@router.get("/analytics/team-win-rates", tags=["analytics"])
def team_win_rates(tournament_id: str, user=Depends(current_user)):
    t = _tournament(tournament_id)
    rows = services.points_table(t["sport"], list(get_db().teams.find({"tournament_id": tournament_id, "approved": True})),
                                 list(get_db().matches.find({"tournament_id": tournament_id, "status": "completed"})))
    return [{"team": r["team"], "played": r["played"], "won": r["won"],
             "win_rate": round(r["won"] / r["played"], 3) if r["played"] else 0.0} for r in rows]


@router.get("/analytics/trends", tags=["analytics"])
def trends(tournament_id: str, user=Depends(current_user)):
    """Total runs (cricket) or goals (football) per completed match, in date order."""
    t = _tournament(tournament_id)
    out = []
    for m in get_db().matches.find({"tournament_id": tournament_id, "status": "completed"}).sort("date", 1):
        sc = m["scorecard"]
        total = sc["team_a"]["runs"] + sc["team_b"]["runs"] if t["sport"] == "cricket" else sc["team_a_goals"] + sc["team_b_goals"]
        out.append({"date": m["date"], "match": f'{m["team_a"]} vs {m["team_b"]}', "total": total})
    return {"metric": "runs" if t["sport"] == "cricket" else "goals", "points": out}
