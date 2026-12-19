from typing import Literal, Optional

from pydantic import BaseModel, Field

Sport = Literal["cricket", "football"]


class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=72)
    role: Literal["organizer", "player"] = "player"
    invite_code: Optional[str] = None


class LoginIn(BaseModel):
    email: str
    password: str


class TournamentIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    sport: Sport
    format: str = "round_robin"
    start_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    end_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    status: Literal["upcoming", "ongoing", "completed"] = "upcoming"


class TournamentUpdate(BaseModel):
    name: Optional[str] = None
    format: Optional[str] = None
    start_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    end_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    status: Optional[Literal["upcoming", "ongoing", "completed"]] = None


class TeamIn(BaseModel):
    tournament_id: str
    name: str = Field(min_length=1, max_length=80)
    captain: str = ""
    players: list[str] = []


class TeamUpdate(BaseModel):
    name: Optional[str] = None
    captain: Optional[str] = None
    players: Optional[list[str]] = None


class FixtureIn(BaseModel):
    venues: list[str] = []
    match_gap_days: int = Field(default=1, ge=1, le=30)


class MatchUpdate(BaseModel):
    status: Optional[Literal["scheduled", "live", "completed"]] = None
    venue: Optional[str] = None
    date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    # Cricket: {"team_a": {"runs": 160, "wickets": 5, "overs": 20.0}, "team_b": {...}}
    # Football: {"team_a_goals": 2, "team_b_goals": 1}
    scorecard: Optional[dict] = None


class PredictIn(BaseModel):
    sport: Sport
    team_a: str
    team_b: str
    # cricket-only extras (optional)
    toss_winner: Optional[str] = None
    toss_decision: Optional[Literal["bat", "field"]] = None
    match_type: str = "T20"
    season: Optional[int] = None


class ChatIn(BaseModel):
    tournament_id: str
    question: str = Field(min_length=1, max_length=500)


class ReportIn(BaseModel):
    match_id: str
    kind: Literal["preview", "post_match"] = "post_match"


class BriefingIn(BaseModel):
    tournament_id: str
