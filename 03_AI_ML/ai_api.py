
from pathlib import Path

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

# Load trained models
print("Loading SportSphere AI models...")

cricket_model = joblib.load(BASE_DIR / "cricket_winner_model.pkl")
cricket_encoders = joblib.load(BASE_DIR / "cricket_encoders.pkl")
cricket_winner_encoder = joblib.load(BASE_DIR / "cricket_winner_encoder.pkl")

football_model = joblib.load(BASE_DIR / "football_winner_model.pkl")
football_encoder = joblib.load(BASE_DIR / "football_team_encoder.pkl")

cricket_score_model = joblib.load(BASE_DIR / "cricket_score_model.pkl")
cricket_score_encoder = joblib.load(BASE_DIR / "cricket_score_encoder.pkl")

football_score_model = joblib.load(BASE_DIR / "football_goals_model.pkl")
football_score_encoder = joblib.load(BASE_DIR / "football_score_encoder.pkl")

print("All models loaded successfully!")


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
        "status": "Running successfully"
    }


# Health endpoint
@app.get("/health")
def health():
    return {"status": "healthy"}


# Cricket winner prediction
@app.post("/predict/cricket-winner")
def predict_cricket(data: CricketPrediction):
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
