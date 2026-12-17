"""ML inference. Proxies to Student 3's AI/ML FastAPI service (AI_SERVICE_URL)."""
import httpx
from fastapi import APIRouter, Depends, HTTPException

from .. import config
from ..schemas import PredictIn
from ..security import current_user

router = APIRouter(prefix="/api/ml", tags=["ml"])

DISCLAIMER = "Predictions are probabilistic decision support from historical data, not guarantees."


def call_ai(path: str, payload: dict) -> dict:
    try:
        r = httpx.post(f"{config.AI_SERVICE_URL}{path}", json=payload, timeout=20)
    except httpx.HTTPError:
        raise HTTPException(503, "ML service is unreachable. Start the AI/ML app (see 03_AI_ML/README).")
    if r.status_code == 400:
        raise HTTPException(422, r.json().get("detail", "Unknown team for the ML model."))
    if r.status_code >= 400:
        raise HTTPException(502, "ML service returned an error.")
    return r.json()


def predict(body: PredictIn) -> dict:
    if body.sport == "cricket":
        win = call_ai("/predict/cricket-winner", {
            "team1": body.team_a, "team2": body.team_b,
            "toss_winner": body.toss_winner or body.team_a,
            "toss_decision": body.toss_decision or "bat", "match_type": body.match_type})
        note = "Team A is assumed to bat first."
        runs = None
        try:  # the score model was trained on IPL data only; degrade instead of failing
            runs = call_ai("/predict/cricket-score", {
                "innings": 1, "season": body.season or 2024,
                "batting_team": body.team_a, "bowling_team": body.team_b})["predicted_innings_score"]
        except HTTPException as e:
            if e.status_code != 422:
                raise
            note += " Expected score unavailable: the score model only knows IPL teams."
        winner = win["predicted_winner"]
        if winner not in (body.team_a, body.team_b):
            # The model is a multi-class classifier over every team in the dataset, so it can
            # name a team that is not playing. Never show that as a prediction.
            note += f" The ML model returned '{winner}', who is not in this match, so no winner is shown."
            winner = None
        return {"sport": "cricket", "team_a": body.team_a, "team_b": body.team_b,
                "predicted_winner": winner,
                "expected_first_innings_runs": runs, "note": note, "disclaimer": DISCLAIMER}
    win = call_ai("/predict/football-winner", {"home": body.team_a, "away": body.team_b})
    goals = call_ai("/predict/football-goals", {"home": body.team_a, "away": body.team_b})
    return {"sport": "football", "home_team": body.team_a, "away_team": body.team_b,
            "predicted_result": win["prediction"],
            "expected_total_goals": goals["predicted_total_goals"], "disclaimer": DISCLAIMER}


@router.post("/predict-match")
def predict_match(body: PredictIn, user=Depends(current_user)):
    return predict(body)


@router.get("/player-tiers")
def player_tiers(user=Depends(current_user)):
    raise HTTPException(501, "Player-tier clustering (K-Means) is not implemented yet in the AI/ML module.")
