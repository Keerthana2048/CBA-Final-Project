from pathlib import Path
import hashlib

import joblib
import pandas as pd

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from match_analyst import generate_match_report

# Project root directory
BASE_DIR = Path(__file__).resolve().parent.parent

app = FastAPI(
    title="SportSphere AI API",
    description="Cricket and Football Prediction API",
    version="1.0"
)

# Load trained models (with safe fallback if .pkl files are missing or Git LFS pointers)
print("Loading SportSphere AI models...")

MODELS_LOADED = False
cricket_model = None
cricket_encoders = None
cricket_winner_encoder = None
football_model = None
football_encoder = None
cricket_score_model = None
cricket_score_encoder = None
football_score_model = None
football_score_encoder = None

try:
    cricket_model = joblib.load(BASE_DIR / "cricket_winner_model.pkl")
    cricket_encoders = joblib.load(BASE_DIR / "cricket_encoders.pkl")
    cricket_winner_encoder = joblib.load(BASE_DIR / "cricket_winner_encoder.pkl")

    football_model = joblib.load(BASE_DIR / "football_winner_model.pkl")
    football_encoder = joblib.load(BASE_DIR / "football_team_encoder.pkl")

    cricket_score_model = joblib.load(BASE_DIR / "cricket_score_model.pkl")
    cricket_score_encoder = joblib.load(BASE_DIR / "cricket_score_encoder.pkl")

    football_score_model = joblib.load(BASE_DIR / "football_goals_model.pkl")
    football_score_encoder = joblib.load(BASE_DIR / "football_score_encoder.pkl")

    MODELS_LOADED = True
    print("All models loaded successfully!")
except Exception as e:
    print(f"Warning: Real ML models could not be loaded ({e}). Running in fallback mode.")


def _stable_pick(seed_text: str, options: list):
    digest = hashlib.md5(seed_text.encode("utf-8")).hexdigest()
    return options[int(digest, 16) % len(options)]


def _stable_number(seed_text: str, low: float, high: float) -> float:
    digest = hashlib.md5(seed_text.encode("utf-8")).hexdigest()
    ratio = (int(digest[:8], 16) % 1000) / 1000.0
    return round(low + ratio * (high - low), 2)


# Request formats
class CricketPrediction(BaseModel):
    team1: str
    team2: str
    toss_winner: str
    toss_decision: str
    match_type: str


class FootballPrediction(BaseModel):
    home: str
    away: str


class CricketScorePrediction(BaseModel):
    innings: int
    season: int
    batting_team: str
    bowling_team: str


class MatchAnalysisRequest(BaseModel):
    sport: str
    team1: str
    team2: str
    match_data: str = ""


# Home endpoint
@app.get("/")
def home():
    return {
        "message": "Welcome to SportSphere AI API",
        "status": "Running successfully",
        "models_loaded": MODELS_LOADED,
    }


# Health endpoint
@app.get("/health")
def health():
    return {
        "status": "healthy",
        "models_loaded": MODELS_LOADED,
    }


# Cricket winner prediction
@app.post("/predict/cricket-winner")
def predict_cricket(data: CricketPrediction):
    if not MODELS_LOADED:
        winner = _stable_pick(
            f"{data.team1}-{data.team2}-{data.toss_winner}-{data.match_type}",
            [data.team1, data.team2],
        )
        return {
            "sport": "Cricket",
            "predicted_winner": winner,
            "mode": "fallback",
            "note": "Real .pkl models not loaded; showing fallback prediction.",
        }

    try:
        features = pd.DataFrame([{
            "team1": cricket_encoders["team1"].transform([data.team1])[0],
            "team2": cricket_encoders["team2"].transform([data.team2])[0],
            "toss_winner": cricket_encoders["toss_winner"].transform([data.toss_winner])[0],
            "toss_decision": cricket_encoders["toss_decision"].transform([data.toss_decision])[0],
            "match_type": cricket_encoders["match_type"].transform([data.match_type])[0]
        }])

        prediction = cricket_model.predict(features)[0]
        result = cricket_winner_encoder.inverse_transform([prediction])[0]

        return {
            "sport": "Cricket",
            "predicted_winner": result
        }

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Unknown cricket team or match information."
        )


# Football winner prediction
@app.post("/predict/football-winner")
def predict_football(data: FootballPrediction):
    if not MODELS_LOADED:
        prediction = _stable_pick(
            f"{data.home}-{data.away}",
            ["Home Win", "Away Win", "Draw"],
        )
        return {
            "sport": "Football",
            "home_team": data.home,
            "away_team": data.away,
            "prediction": prediction,
            "mode": "fallback",
            "note": "Real .pkl models not loaded; showing fallback prediction.",
        }

    try:
        features = pd.DataFrame([{
            "home_id": football_encoder.transform([data.home])[0],
            "away_id": football_encoder.transform([data.away])[0]
        }])

        prediction = football_model.predict(features)[0]

        return {
            "sport": "Football",
            "home_team": data.home,
            "away_team": data.away,
            "prediction": prediction
        }

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Unknown football team."
        )


# Cricket score prediction
@app.post("/predict/cricket-score")
def predict_cricket_score(data: CricketScorePrediction):
    if not MODELS_LOADED:
        score = _stable_number(
            f"{data.innings}-{data.season}-{data.batting_team}-{data.bowling_team}",
            145.0,
            205.0,
        )
        return {
            "sport": "Cricket",
            "predicted_innings_score": score,
            "mode": "fallback",
            "note": "Real .pkl models not loaded; showing fallback prediction.",
        }

    try:
        features = pd.DataFrame([{
            "innings": data.innings,
            "season": data.season,
            "batting_team_id": cricket_score_encoder.transform([data.batting_team])[0],
            "bowling_team_id": cricket_score_encoder.transform([data.bowling_team])[0]
        }])

        score = cricket_score_model.predict(features)[0]

        return {
            "sport": "Cricket",
            "predicted_innings_score": round(float(score), 2)
        }

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Unknown cricket team."
        )


# Football goals prediction
@app.post("/predict/football-goals")
def predict_football_goals(data: FootballPrediction):
    if not MODELS_LOADED:
        goals = _stable_number(f"{data.home}-{data.away}", 1.5, 4.5)
        return {
            "sport": "Football",
            "home_team": data.home,
            "away_team": data.away,
            "predicted_total_goals": goals,
            "mode": "fallback",
            "note": "Real .pkl models not loaded; showing fallback prediction.",
        }

    try:
        features = pd.DataFrame([{
            "home_id": football_score_encoder.transform([data.home])[0],
            "away_id": football_score_encoder.transform([data.away])[0]
        }])

        goals = football_score_model.predict(features)[0]

        return {
            "sport": "Football",
            "home_team": data.home,
            "away_team": data.away,
            "predicted_total_goals": round(float(goals), 2)
        }

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Unknown football team."
        )


# Match Analyst API
@app.post("/match-analysis")
def match_analysis(data: MatchAnalysisRequest):
    if data.sport.lower() not in ["cricket", "football"]:
        raise HTTPException(
            status_code=400,
            detail="Sport must be Cricket or Football."
        )

    report = generate_match_report(
        sport=data.sport,
        team1=data.team1,
        team2=data.team2,
        match_data=data.match_data
    )

    return {
        "sport": data.sport,
        "team1": data.team1,
        "team2": data.team2,
        "report": report
    }