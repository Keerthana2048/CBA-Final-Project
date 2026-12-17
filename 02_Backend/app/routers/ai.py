"""Grounded GenAI: the model only sees verified tournament data from the database."""
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse

from .. import services
from ..db import clean, get_db, new_id
from ..schemas import BriefingIn, ChatIn, PredictIn, ReportIn
from ..security import current_user, require_organizer
from . import ml
from .tournaments import _match, _tournament

router = APIRouter(prefix="/api", tags=["ai"])

SYSTEM = ("You are a sports analytics assistant for SportSphere AI. Answer using ONLY the data provided. "
          "If the answer is not in the data, say it is not available. Never invent scores, stats or players. "
          "Give a short answer followed by the numbers used.")
NOTICE = "AI-generated from tournament data; ML outputs are probabilistic. Organizer review recommended."


def _context(tid: str) -> tuple[dict, dict]:
    t = _tournament(tid)
    db = get_db()
    done = list(db.matches.find({"tournament_id": tid, "status": "completed"}))
    table = services.standings(tid, t["sport"])
    upcoming = [{"date": m["date"], "match": f'{m["team_a"]} vs {m["team_b"]}', "venue": m["venue"]}
                for m in db.matches.find({"tournament_id": tid, "status": {"$ne": "completed"}}).sort("date", 1).limit(10)]
    recent = [{"match": f'{m["team_a"]} vs {m["team_b"]}', "winner": m["winner"] or "tie/draw"} for m in done[-10:]]
    return t, {"league": t["name"], "sport": t["sport"], "points_table": table,
               "upcoming_fixtures": upcoming, "recent_results": recent}


@router.post("/ai/chat")
def chat(body: ChatIn, user=Depends(current_user)):
    t, ctx = _context(body.tournament_id)
    prompt = f"League data (verified JSON):\n{json.dumps(ctx)}\n\nQuestion: {body.question}"
    answer = services.llm_complete(SYSTEM, prompt)
    if answer is None:  # no LLM key: still grounded, just not conversational
        answer = "LLM not configured. Current standings: " + "; ".join(
            f'{r["rank"]}. {r["team"]} ({r["points"]} pts)' for r in ctx["points_table"]) if ctx["points_table"] else "No data available."
    return {"answer": answer, "llm_used": bool(services.config.LLM_API_KEY), "grounded_on": ctx, "notice": NOTICE}


@router.post("/ai/match-report")
def match_report(body: ReportIn, user=Depends(require_organizer)):
    m = _match(body.match_id)
    t = _tournament(m["tournament_id"])
    if t["organizer_id"] != user["id"]:
        raise HTTPException(403, "You do not own this tournament.")
    if body.kind == "post_match" and m["status"] != "completed":
        raise HTTPException(409, "Match is not completed yet.")
    facts = {"match": f'{m["team_a"]} vs {m["team_b"]}', "venue": m["venue"], "date": m["date"],
             "status": m["status"], "scorecard": m.get("scorecard"), "winner": m["winner"]}
    try:
        facts["ml_prediction"] = ml.predict(PredictIn(sport=m["sport"], team_a=m["team_a"], team_b=m["team_b"]))
    except HTTPException:
        facts["ml_prediction"] = "not available"
    system = SYSTEM + " Write a structured " + ("pre-match preview" if body.kind == "preview" else "post-match report") + \
        " with sections: Key takeaways, Top performers (only if in data), Turning points (only if in data), Tactical outlook."
    text = services.llm_complete(system, f"Match data:\n{json.dumps(facts, default=str)}")
    if text is None:
        text = f'{facts["match"]} on {m["date"]} at {m["venue"]}. Status: {m["status"]}. Winner: {m["winner"] or "n/a"}. (LLM not configured.)'
    rid = new_id()
    s3_uri = services.s3_put_text(f"reports/{t['_id']}/{rid}.txt", text)
    rep = {"_id": rid, "tournament_id": t["_id"], "match_id": m["_id"], "name": f'{body.kind}: {facts["match"]}',
           "type": body.kind, "text": text, "s3_key": s3_uri, "created_at": datetime.now(timezone.utc).isoformat()}
    get_db().reports.insert_one(rep)
    return {**clean(rep), "notice": NOTICE}


@router.post("/ai/briefing")
def briefing(body: BriefingIn, user=Depends(require_organizer)):
    """Agentic chain: fetch fixtures -> predict each -> draft briefing."""
    t, ctx = _context(body.tournament_id)
    preds = []
    for m in get_db().matches.find({"tournament_id": body.tournament_id, "status": "scheduled"}).sort("date", 1).limit(5):
        try:
            p = ml.predict(PredictIn(sport=t["sport"], team_a=m["team_a"], team_b=m["team_b"]))
        except HTTPException as e:
            p = f"not available ({e.detail})"
        preds.append({"match": f'{m["team_a"]} vs {m["team_b"]}', "date": m["date"], "prediction": p})
    steps = {"standings": ctx["points_table"], "upcoming_with_predictions": preds}
    text = services.llm_complete(SYSTEM + " Draft a tournament briefing and a short promotional announcement.",
                                 f"Data:\n{json.dumps(steps, default=str)}")
    return {"briefing": text or "LLM not configured; raw steps returned.", "steps": steps, "notice": NOTICE}


@router.get("/reports")
def list_reports(user=Depends(current_user)):
    return [clean(r) for r in get_db().reports.find().sort("created_at", -1)]


@router.get("/reports/{rid}/download", response_class=PlainTextResponse)
def download_report(rid: str, user=Depends(current_user)):
    r = get_db().reports.find_one({"_id": rid})
    if not r:
        raise HTTPException(404, "Report not found.")
    return PlainTextResponse(r["text"], headers={"Content-Disposition": f'attachment; filename="report_{rid}.txt"'})


@router.get("/reports/{rid}")
def get_report(rid: str, user=Depends(current_user)):
    r = get_db().reports.find_one({"_id": rid})
    if not r:
        raise HTTPException(404, "Report not found.")
    return clean(r)
