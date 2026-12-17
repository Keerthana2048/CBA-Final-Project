import io
import os

os.environ["ORGANIZER_INVITE_CODE"] = "test-code"
os.environ["JWT_SECRET"] = "test-secret-test-secret-test-secret"
os.environ["MONGO_URI"] = ""

import pytest
from fastapi.testclient import TestClient

from app import config, db, warehouse
from app.main import app
from app.services import overs_to_float, round_robin

config.ORGANIZER_INVITE_CODE = "test-code"


@pytest.fixture()
def c(tmp_path):
    db.reset_db()
    config.DATA_DIR = str(tmp_path)
    config.DATABASE_URL = f"sqlite:///{(tmp_path / 'wh.db').as_posix()}"
    warehouse.reset_engine()
    return TestClient(app)


def reg(c, name, role="player", code=None):
    r = c.post("/api/auth/register", json={"name": name, "email": f"{name}@x.com", "password": "password123",
                                           "role": role, "invite_code": code})
    assert r.status_code == 201, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def test_round_robin_counts():
    assert len(round_robin(list("ABCD"))) == 6
    assert len(round_robin(list("ABCDE"))) == 10
    assert len({frozenset(p) for p in round_robin(list("ABCDE"))}) == 10


def test_overs_notation():
    assert overs_to_float(19.3) == pytest.approx(19.5)
    with pytest.raises(ValueError):
        overs_to_float(19.7)


def test_auth_and_roles(c):
    assert c.post("/api/auth/register", json={"name": "o", "email": "o@x.com", "password": "password123",
                                              "role": "organizer", "invite_code": "bad"}).status_code == 403
    org = reg(c, "org", "organizer", "test-code")
    ply = reg(c, "ply")
    assert c.post("/api/auth/login", json={"email": "org@x.com", "password": "wrongpass1"}).status_code == 401
    assert c.get("/api/tournaments").status_code == 401
    body = {"name": "APL", "sport": "cricket", "start_date": "2026-01-01"}
    assert c.post("/api/tournaments", json=body, headers=ply).status_code == 403
    assert c.post("/api/tournaments", json=body, headers=org).status_code == 201


def _setup(c, sport):
    org, ply = reg(c, "org", "organizer", "test-code"), reg(c, "ply")
    t = c.post("/api/tournaments", json={"name": "L", "sport": sport, "start_date": "2026-01-01"}, headers=org).json()
    ids = {}
    for n in ("A", "B", "C"):
        tm = c.post("/api/teams", json={"tournament_id": t["id"], "name": n}, headers=org).json()
        ids[n] = tm["id"]
    # player-registered team starts unapproved and is excluded until approved
    pt = c.post("/api/teams", json={"tournament_id": t["id"], "name": "D"}, headers=ply).json()
    assert pt["approved"] is False
    assert c.post(f"/api/teams/{pt['id']}/approve", headers=ply).status_code == 403
    assert c.post(f"/api/teams/{pt['id']}/approve", headers=org).status_code == 200
    return org, ply, t["id"]


def test_football_flow(c):
    org, ply, tid = _setup(c, "football")
    fx = c.post(f"/api/tournaments/{tid}/fixtures", headers=org)
    assert fx.status_code == 201 and len(fx.json()) == 6
    assert c.post(f"/api/tournaments/{tid}/fixtures", headers=org).status_code == 409
    m = fx.json()[0]
    assert c.put(f"/api/matches/{m['id']}", json={"status": "completed"}, headers=org).status_code == 422
    assert c.put(f"/api/matches/{m['id']}", headers=ply, json={"status": "live"}).status_code == 403
    r = c.put(f"/api/matches/{m['id']}", headers=org,
              json={"status": "completed", "scorecard": {"team_a_goals": 3, "team_b_goals": 1}})
    assert r.status_code == 200 and r.json()["winner"] == m["team_a"]
    table = c.get(f"/api/tournaments/{tid}/points-table", headers=ply).json()["table"]
    assert table[0]["team"] == m["team_a"] and table[0]["points"] == 3 and table[0]["goal_difference"] == 2
    assert c.get(f"/api/analytics/team-win-rates?tournament_id={tid}", headers=ply).status_code == 200


def test_cricket_nrr_and_tie(c):
    org, ply, tid = _setup(c, "cricket")
    ms = c.post(f"/api/tournaments/{tid}/fixtures", headers=org).json()
    sc = lambda ar, ao, br, bo: {"team_a": {"runs": ar, "wickets": 4, "overs": ao}, "team_b": {"runs": br, "wickets": 9, "overs": bo}}
    c.put(f"/api/matches/{ms[0]['id']}", headers=org, json={"status": "completed", "scorecard": sc(180, 20.0, 150, 20.0)})
    c.put(f"/api/matches/{ms[1]['id']}", headers=org, json={"status": "completed", "scorecard": sc(150, 20.0, 150, 20.0)})
    table = {r["team"]: r for r in c.get(f"/api/tournaments/{tid}/points-table", headers=ply).json()["table"]}
    a, b = ms[0]["team_a"], ms[0]["team_b"]
    assert table[a]["nrr"] > 0 > table[b]["nrr"]
    tied = ms[1]
    assert table[tied["team_a"]]["tied"] >= 1


def test_ai_fallbacks(c):
    config.AI_SERVICE_URL = "http://127.0.0.1:9"  # nothing listens here
    org, ply, tid = _setup(c, "football")
    r = c.post("/api/ai/chat", json={"tournament_id": tid, "question": "who leads?"}, headers=ply)
    assert r.status_code == 200 and r.json()["llm_used"] is False
    assert c.post("/api/ml/predict-match", headers=ply,
                  json={"sport": "football", "team_a": "x", "team_b": "y"}).status_code == 503
    assert c.get("/api/ml/player-tiers", headers=ply).status_code == 501


def test_csv_upload(c):
    org, ply, _ = _setup(c, "football")
    csv = b"home,away,gh,ga\nA,B,1,0\nA,B,1,0\nC,D,x,2\n"
    files = {"file": ("g.csv", io.BytesIO(csv), "text/csv")}
    assert c.post("/api/data/upload-csv?sport=football", files=files, headers=ply).status_code == 403
    r = c.post("/api/data/upload-csv?sport=football", files={"file": ("g.csv", io.BytesIO(csv), "text/csv")}, headers=org)
    assert r.status_code == 201 and r.json()["rows_after"] == 1 and r.json()["warehouse"]["loaded"] == 1
    bad = c.post("/api/data/upload-csv?sport=cricket", files={"file": ("g.csv", io.BytesIO(csv), "text/csv")}, headers=org)
    assert bad.status_code == 422


def test_warehouse_cricket_etl_and_queries(c):
    import pandas as pd
    from etl import pandas_etl
    raw = pd.DataFrame({
        "match_id": [1, 1, 2, 3, 4], "team1": ["A", "A", "B", "A", "B"], "team2": ["B", "B", "A", "B", "A"],
        "winner": ["A", "A", "B", None, "A"], "season": ["2020", "2020", "2020", "2021", "2021"],
        "venue": ["V1", "V1", None, "V1", "V2"], "start_date": ["2020-01-01"] * 5})
    org = reg(c, "org", "organizer", "test-code")
    clean = pandas_etl.clean(raw, "cricket")
    assert len(clean) == 4 and clean.venue.isna().sum() == 0 and clean.winner.isna().sum() == 1
    assert warehouse.load_matches(clean)["loaded"] == 4
    assert warehouse.load_matches(clean)["loaded"] == 4  # idempotent
    assert warehouse.summary()["matches_history"] == 4
    r = c.get("/api/data/warehouse/win-rates?sport=cricket&min_matches=1", headers=org).json()
    a = next(x for x in r if x["team"] == "A" and x["season"] == "2020")
    assert a["matches"] == 2 and a["wins"] == 1 and a["win_pct"] == 50.0
    h = c.get("/api/data/warehouse/head-to-head?sport=cricket&team_a=A&team_b=B", headers=org).json()
    assert h["played"] == 4 and h["team_a_wins"] == 2 and h["team_b_wins"] == 1


def test_warehouse_football_etl():
    import pandas as pd
    from etl import pandas_etl
    raw = pd.DataFrame({"home": ["X", "X", "Y"], "away": ["Y", "Y", "X"], "gh": [2, 2, 1], "ga": [1, 1, 1],
                        "date": ["2020-05-01", "2020-05-01", "2021-05-01"], "competition": ["L"] * 3})
    out = pandas_etl.clean(raw, "football")
    assert len(out) == 2 and out.winner.tolist()[0] == "X" and pd.isna(out.winner.tolist()[1])


def test_ml_proxy_guards(c, monkeypatch):
    from app.routers import ml
    ply = reg(c, "ply")
    def fake(path, payload):
        if path.endswith("cricket-winner"):
            return {"predicted_winner": "Cayman Islands"}
        raise ml.HTTPException(422, "Unknown cricket team.")
    monkeypatch.setattr(ml, "call_ai", fake)
    r = c.post("/api/ml/predict-match", headers=ply, json={"sport": "cricket", "team_a": "India", "team_b": "Australia"})
    j = r.json()
    assert r.status_code == 200 and j["predicted_winner"] is None and j["expected_first_innings_runs"] is None
    assert "Cayman Islands" in j["note"]
