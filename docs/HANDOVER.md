# SportSphere AI – Backend Handover (Student 2)

This is the single document the next person needs to run, extend and finish the backend.
Last updated: 2026-12-19. Branch: `backend/fastapi-backend` (PR #1).

## 1. What exists

| Area | Folder | Status |
|---|---|---|
| FastAPI backend (auth, tournaments, teams, fixtures, results, standings, analytics, AI chat/reports, CSV upload, warehouse queries) | `02_Backend/app` | Built, 12 tests pass |
| ML models (teammate, Student 3) | `03_AI_ML` + `*.pkl` at repo root | Works for football; cricket is weak (see section 7) |
| ETL (pandas) and batch aggregation (PySpark) | `02_Backend/etl` | Verified on real data |
| S3-trigger CSV validator (Lambda) | `02_Backend/cloud/lambda_validator.py` | Written, **not deployed or run on AWS** |
| One-command run | `docker-compose.yml` (repo root) | Verified |
| API reference | `docs/api_documentation.md` (33 endpoints, generated) | Regenerate with `python -m scripts.gen_api_docs ../docs/api_documentation.md` from `02_Backend` |

Not in this repo: the React frontend, cloud/DevOps deployment (Student 4/5 areas). Nobody has owned `04_Cloud_DevOps` or `05_Data_Engineering` yet.

## 2. Architecture

```
Frontend (not built) --> Backend :8000 (FastAPI) --+--> MongoDB        (tournaments, teams, matches, users, reports)
                                                   +--> SQL warehouse  (SQLite by default, PostgreSQL via DATABASE_URL)
                                                   +--> AI service :8002 (03_AI_ML, scikit-learn models)
                                                   +--> LLM endpoint   (optional, OpenAI-compatible)
                                                   +--> S3             (optional: CSV archive, report export)
```

- Roles: `organizer` (needs the invite code to register) and `player`. JWT bearer tokens.
- Points table is computed inside MongoDB with `$match -> $group -> $sort` (`services.standings`). Cricket: 2 points per win, 1 per tie, ranked by points then net run rate (overs in cricket notation, 19.3 = 19.5 overs). Football: 3/1, ranked by points then goal difference then goals for.
- The backend does not load the models. It forwards to the AI service (`app/routers/ml.py`) and cleans up unreliable output.

## 3. Run it

Needs Docker Desktop and Git LFS.

```
git lfs pull                                      # once, about 420 MB of model files
copy 02_Backend\.env.example 02_Backend\.env      # then edit it
docker compose up --build
```

In `02_Backend/.env` set at least:
- `JWT_SECRET` - a long random string (if empty, a random one is used per process and logins break on restart)
- `ORGANIZER_INVITE_CODE` - if empty, organizer registration is disabled

Then open http://localhost:8000/docs. Only port 8000 is published; MongoDB and the AI service stay inside the compose network. If the AI build stops with "model .pkl files are Git LFS pointers", run `git lfs pull` and rebuild.

Without Docker (backend only, in-memory database, data lost on restart):

```
cd 02_Backend
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## 4. Configuration (all environment variables)

| Variable | Purpose | Default |
|---|---|---|
| `JWT_SECRET`, `JWT_EXPIRE_MINUTES` | Token signing and lifetime | random per process |
| `ORGANIZER_INVITE_CODE` | Required to register as organizer | unset = disabled |
| `MONGO_URI`, `MONGO_DB` | MongoDB. Empty `MONGO_URI` uses in-memory mongomock (dev only) | empty, `sportsphere` |
| `FRONTEND_ORIGIN` | The only CORS origin allowed | `http://localhost:5173` |
| `AI_SERVICE_URL` | ML service | `http://ai:8002` in compose |
| `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` | Chat, match reports, briefings. Without a key the endpoints return a data-only fallback | unset |
| `S3_BUCKET`, `AWS_REGION` | Archive uploaded CSVs and save reports to S3 | unset = skipped |
| `DATABASE_URL` | SQL warehouse (PostgreSQL URL for production) | SQLite file in `data/` |

Never commit `.env`; it is git-ignored. Put real keys only there or in the host's secret store.

## 5. Tests

```
cd 02_Backend
.venv\Scripts\python -m pytest -q                              # in-memory MongoDB
set TEST_MONGO_URI=mongodb://127.0.0.1:27017 && python -m pytest -q   # real MongoDB (drops only sportsphere_pytest)
```

12 tests: auth/roles, fixtures, results and standings, the MongoDB pipeline versus a Python reference, ML proxy fallbacks, ETL, warehouse, and LLM request plumbing against a fake server.

## 6. Verification status (be honest about this in the report)

Verified by running it:
- Test suite on both mongomock and a real MongoDB 9.0.9 server.
- Docker build and `docker compose up`: backend, MongoDB and AI service healthy; register -> tournament -> fixtures -> result -> points table works; football prediction through the backend works.
- Pandas ETL on the real Cricsheet `match_info.csv` (11,331 rows) loaded into the warehouse.
- PySpark on real data: cricket venue bias (161 venues), IPL ball-by-ball (295,732 rows), football `games.parquet` (1,303,893 rows used).

NOT verified:
- A real LLM key. Chat, match report and briefing were only tested in no-key fallback mode and against a fake OpenAI-compatible server.
- Anything on AWS: the Lambda validator, S3 archiving and S3 report export.
- Any frontend integration. The API shapes are in `docs/api_documentation.md`.

## 7. Known problems and gaps

1. **Cricket winner model (Student 3):** it predicts across all teams from team IDs only, so it can return a team not in the match (e.g. "Cayman Islands" for Mumbai Indians vs Chennai Super Kings). The proxy hides this by returning no winner plus a note. A real fix is to give the model team-strength features and restrict the output to the two teams.
2. **Cricket score model:** trained on IPL teams only; other teams return no runs plus a note.
3. **Player tiers (K-Means):** the model is not in the repo. `GET /api/ml/player-tiers` returns 501. The `player_season_stats` warehouse table is created but never filled.
4. **Spark football team ranking** is dominated by tiny clubs from lopsided leagues. Restrict to major leagues or raise the minimum match count before showing it.
5. **Spark `season_year`** merges seasons like "2009" and "2009/10".
6. Fixtures are generated once per tournament (round robin); there is no knockout format or re-scheduling.
7. Reports are text only; the S3 key is stored only when `S3_BUCKET` is set.

## 8. Suggested next steps (priority order)

1. Build the frontend against `docs/api_documentation.md`; set `FRONTEND_ORIGIN` to its address.
2. Get a real LLM key into `.env` and run one chat, report and briefing request to confirm the output quality.
3. Deploy: a host (for example EC2) running `docker compose up`, a managed MongoDB or the compose one with a backup, `DATABASE_URL` on PostgreSQL. Set `S3_BUCKET` and deploy `cloud/lambda_validator.py` with an S3 trigger.
4. Ask Student 3 to retrain the cricket models and supply the K-Means player-tier model, then replace the 501 stub in `app/routers/ml.py`.
5. Add CI (run `pytest` on every push) - none is configured today.

## 9. Where things are

- Routes: `02_Backend/app/routers/` (`auth`, `tournaments`, `ml`, `ai`, `data`)
- Business logic (round robin, NRR, standings, LLM, S3): `02_Backend/app/services.py`
- Warehouse (SQLAlchemy): `02_Backend/app/warehouse.py`
- ETL: `02_Backend/etl/pandas_etl.py`; Spark: `python -m etl.spark_aggregator <cricket-balls|cricket-venues|football> <file> --out-dir <dir>` (needs `requirements-etl.txt` and Java)
- Datasets (not in the repo): Cricsheet cricket data, and `games.parquet` from github.com/schochastics/football-data (Open Data Commons Attribution)
