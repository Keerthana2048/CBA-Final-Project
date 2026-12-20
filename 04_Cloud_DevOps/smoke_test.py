"""End-to-end smoke test for a running SportSphere AI deployment.

Works against localhost or the live Azure URL. Standard library only.

    python 04_Cloud_DevOps/smoke_test.py http://localhost:8000 <ORGANIZER_INVITE_CODE>
    python 04_Cloud_DevOps/smoke_test.py https://sportsphere-xxxx.centralindia.cloudapp.azure.com <code>

Flow: health -> register organizer -> create football tournament -> add + approve
4 teams -> fixtures -> record a result -> points table -> ML prediction ->
AI chat -> CSV upload (exercises ETL, warehouse and cloud storage).
Exit code 0 = every step passed.
"""
import io
import json
import sys
import time
import urllib.error
import urllib.request
import uuid

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
INVITE = sys.argv[2] if len(sys.argv) > 2 else ""
TOKEN = None
FAILED = []


def call(method, path, body=None, raw=None, ctype=None, expect=(200, 201)):
    headers = {"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}
    data = None
    if body is not None:
        data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
    elif raw is not None:
        data, headers["Content-Type"] = raw, ctype
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            status, text = r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        status, text = e.code, e.read().decode()
    if status not in expect:
        raise RuntimeError(f"{method} {path} -> {status}: {text[:300]}")
    return json.loads(text) if text else None


def step(name, fn):
    t = time.time()
    try:
        out = fn()
        print(f"PASS  {name:<28} {time.time() - t:5.1f}s  {out if out is not None else ''}")
    except Exception as e:  # noqa: BLE001 - report and continue
        FAILED.append(name)
        print(f"FAIL  {name:<28} {e}")


ctx = {}


def register():
    global TOKEN
    email = f"smoke-{uuid.uuid4().hex[:8]}@example.com"
    r = call("POST", "/api/auth/register", {"name": "Smoke Test", "email": email, "password": "SmokeTest#2026",
                                            "role": "organizer", "invite_code": INVITE})
    TOKEN = r["access_token"]
    return f"role={r['user']['role']}"


def tournament():
    t = call("POST", "/api/tournaments", {"name": f"Smoke Cup {uuid.uuid4().hex[:4]}", "sport": "football",
                                          "start_date": "2026-12-21"})
    ctx["tid"] = t.get("id") or t.get("_id")
    return ctx["tid"]


def teams():
    ids = []
    for name in ("Arsenal", "Chelsea", "Liverpool", "Everton"):
        team = call("POST", "/api/teams", {"tournament_id": ctx["tid"], "name": name})
        tid = team.get("id") or team.get("_id")
        call("POST", f"/api/teams/{tid}/approve")
        ids.append(tid)
    return f"{len(ids)} approved"


def fixtures():
    r = call("POST", f"/api/tournaments/{ctx['tid']}/fixtures", {"venues": ["Main Ground"]})
    matches = call("GET", f"/api/tournaments/{ctx['tid']}/matches")
    ctx["mid"] = matches[0].get("id") or matches[0].get("_id")
    return f"{len(matches)} matches"


def result():
    call("PUT", f"/api/matches/{ctx['mid']}", {"status": "completed",
                                                 "scorecard": {"team_a_goals": 2, "team_b_goals": 1}})
    table = call("GET", f"/api/tournaments/{ctx['tid']}/points-table")
    top = table["table"][0] if isinstance(table, dict) and table.get("table") else table
    return f"leader={top.get('team', top) if isinstance(top, dict) else top}"


def predict():
    r = call("POST", "/api/ml/predict-match", {"sport": "football", "team_a": "Arsenal", "team_b": "Chelsea"})
    return json.dumps(r)[:120]


def chat():
    r = call("POST", "/api/ai/chat", {"tournament_id": ctx["tid"], "question": "Who leads the points table?"})
    return json.dumps(r)[:120]


def upload():
    csv = b"home,away,gh,ga,date,competition\nArsenal,Chelsea,2,1,2024-01-01,Premier League\n" \
          b"Liverpool,Everton,3,0,2024-01-02,Premier League\nArsenal,Chelsea,2,1,2024-01-01,Premier League\n"
    boundary = uuid.uuid4().hex
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"smoke_football.csv\"\r\n"
            f"Content-Type: text/csv\r\n\r\n").encode() + csv + f"\r\n--{boundary}--\r\n".encode()
    r = call("POST", "/api/data/upload-csv?sport=football", raw=body,
             ctype=f"multipart/form-data; boundary={boundary}")
    return f"rows {r['rows_before']}->{r['rows_after']}, storage={json.dumps(r['s3'])[:160]}"


print(f"Smoke test against {BASE}\n")
step("health", lambda: call("GET", "/health"))
step("register organizer", register)
if TOKEN:
    step("create tournament", tournament)
    step("teams + approve", teams)
    step("generate fixtures", fixtures)
    step("result + points table", result)
    step("ML predict (football)", predict)
    step("AI chat", chat)
    step("CSV upload + ETL + storage", upload)
print(f"\n{'ALL PASSED' if not FAILED else 'FAILED: ' + ', '.join(FAILED)}")
sys.exit(1 if FAILED else 0)
