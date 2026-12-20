# SportSphere AI - Backend (Student 2)

FastAPI service: JWT auth with roles, tournament/team/match CRUD, round-robin fixtures, live scoring,
points table, analytics, ML proxy, grounded GenAI, CSV upload. Swagger UI at `/docs`.

## Run
```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env      # then edit values
.\.venv\Scripts\python -m uvicorn app.main:app --port 8000 --reload
.\.venv\Scripts\python -m pytest
```
With `MONGO_URI` empty it uses an in-memory database (dev only). Start the AI/ML app on port 8002
(`03_AI_ML/README.md`) for `/api/ml/*`. Without `LLM_API_KEY`, `/api/ai/*` returns data-only fallbacks.

## Endpoints
Auth: `POST /api/auth/register|login`, `GET /api/auth/me`
Tournaments: `GET|POST /api/tournaments`, `GET|PUT|DELETE /api/tournaments/{id}`, `GET /api/tournaments/{id}/matches`
Teams: `GET /api/teams?tournament_id=`, `POST /api/teams`, `PUT|DELETE /api/teams/{id}`, `POST /api/teams/{id}/approve`
Matches: `POST /api/tournaments/{id}/fixtures`, `GET|PUT /api/matches/{id}`, `GET /api/tournaments/{id}/points-table`
Analytics: `GET /api/analytics/team-win-rates|trends?tournament_id=`
ML: `POST /api/ml/predict-match`, `GET /api/ml/player-tiers` (501 until K-Means exists)
AI: `POST /api/ai/chat|match-report|briefing`, `GET /api/reports`, `GET /api/reports/{id}`
Data: `POST /api/data/upload-csv?sport=cricket|football` (organizer)

Scorecards: cricket `{"team_a":{"runs":160,"wickets":5,"overs":19.3},"team_b":{...}}` (19.3 = 19 overs 3 balls);
football `{"team_a_goals":2,"team_b_goals":1}`.

## Warehouse, ETL, Docker (added)
SQL warehouse (`app/warehouse.py`, SQLite by default, PostgreSQL via `DATABASE_URL`) holds `teams_dim`, `venues_dim`,
`matches_history`, `team_season_agg`, `player_season_stats` (the last is created but not yet filled).
- `POST /api/data/upload-csv` now also loads the cleaned rows into the warehouse.
- `GET /api/data/warehouse/summary|win-rates|head-to-head`
- ETL CLI (run from `02_Backend`): `python -m etl.pandas_etl cricket path/to/match_info.csv` or
  `python -m etl.pandas_etl football path/to/games.parquet --max-rows 200000`
- PySpark (`pip install -r requirements-etl.txt`, Java required): `python -m etl.spark_aggregator cricket-balls|cricket-venues|football <path>`
- `docker compose up --build` starts the API (port 8000) and MongoDB; `cloud/lambda_validator.py` is the S3-trigger Lambda.
- Points table is computed in MongoDB with `$match -> $group -> $sort` pipelines (`services.standings`); a test checks it against a pure-Python reference.
- `GET /api/reports/{id}/download` returns a report as text; with `S3_BUCKET` set, reports are also written to S3 (`reports/<tournament>/<id>.txt`).
- API docs: `python -m scripts.gen_api_docs ../docs/api_documentation.md` regenerates `docs/api_documentation.md` from the code.
- PySpark verified on the Cricsheet IPL ball-by-ball file (295,732 rows) and `match_info.csv`; the football job also ran on the schochastics games.parquet (1,303,893 rows after dropping rows with missing values; 138 seasons, top-100 team strengths).
- Real MongoDB: `TEST_MONGO_URI=mongodb://127.0.0.1:27017 pytest` runs the whole suite on a real server (verified on MongoDB 9.0.9, 12 passed).
- Docker: `docker build` and `docker compose up` verified on Docker 29.10 (backend + mongo healthy, full register -> tournament -> fixtures -> result -> points-table flow, data persisted in Mongo).
- Not verified: a real LLM key (tested with a fake OpenAI-compatible server), Lambda/S3 on AWS.

## Run everything with one command (backend + MongoDB + ML models)

From the repo root:

```
git lfs pull                      # once: downloads the real model files (~420 MB)
copy 02_Backend\.env.example 02_Backend\.env   # then set JWT_SECRET and ORGANIZER_INVITE_CODE
docker compose up --build
```

- API: http://localhost:8000 (docs at `/docs`). MongoDB and the AI service are not published to the host.
- The ML models run in the `ai` container (from `03_AI_ML`); the backend reaches it at `http://ai:8002`.
- Call `POST /api/ml/predict-match` with a login token. Football works end to end. Cricket returns a winner only when the model picks one of the two teams, and the score model only knows IPL teams. `GET /api/ml/player-tiers` returns 501 (the K-Means model is not in the repo).
- If the build stops with "model .pkl files are Git LFS pointers", run `git lfs pull` and rebuild.
- Verified: all three containers healthy and `predict-match` answered through the backend (football prediction, unknown-team 422, cricket note).


# SportSphere AI — Frontend (`01_Frontend`)

The React web dashboard for **SportSphere AI**, providing tournament management, live match scoring, AI/ML predictions, analytics visualizations, CSV warehouse ingestion, and a grounded **AI Match Analyst** chat interface for **Cricket** and **Football**.

## Tech Stack

- **Framework:** React 18 + Vite 5
- **Routing:** React Router v6
- **Styling:** Tailwind CSS v4 (`@tailwindcss/vite`)
- **Charts:** Recharts
- **Icons:** Lucide React

## Pages & Features

| Route | Component | Description |
| :--- | :--- | :--- |
| `/` | `Home.jsx` | JWT Sign In / Register (supports optional Organizer Invite Code), create Cricket & Football tournaments, add/approve teams, and generate round-robin fixtures. |
| `/cricket` | `Cricket.jsx` | Cricket AI match predictor (winner + expected first-innings runs) and live scorecard updates (`runs`, `wickets`, `overs` — e.g. `19.3`). |
| `/football` | `Football.jsx` | Football AI match predictor (result + expected total goals) and match score updates (`team_a_goals`, `team_b_goals`). |
| `/analytics` | `Analytics.jsx` | Live Points Table, Team Win Rates (%) bar chart, organizer CSV dataset upload, and SQL Warehouse summary viewer. |
| `/chat` | `ChatBox.jsx` | Grounded AI Match Analyst chat tied to live tournament data, plus a Generated Reports panel with download links. |

## Project Structure

```text
01_Frontend/
├── index.html
├── package.json
├── vite.config.js          # Proxies /api requests to http://localhost:8000
└── src/
    ├── main.jsx
    ├── index.css           # Tailwind CSS + stadium gradient & glassmorphism styles
    ├── App.jsx             # Auth session handling & route definitions
    ├── api.js              # Centralized fetch wrapper (JWT Bearer token + FormData support)
    ├── Navbar.jsx          # Navigation bar with active tab indicators & logout
    ├── Home.jsx            # Auth & Tournament Dashboard
    ├── Cricket.jsx         # Cricket Hub & AI Predictor
    ├── Football.jsx        # Football Hub & AI Predictor
    ├── Analytics.jsx       # Standings, charts & CSV warehouse upload
    └── ChatBox.jsx         # Grounded AI Analyst chat & reports

Setup & Run Locally
cd 01_Frontend
npm install
npm run dev