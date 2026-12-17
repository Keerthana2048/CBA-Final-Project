# SportSphere AI - Backend API

Generated from the live OpenAPI schema. Interactive version: `/docs` (Swagger UI).

All endpoints except `/health`, `/api/auth/register` and `/api/auth/login` need `Authorization: Bearer <token>`.
Organizer-only endpoints return 403 for players.

## auth

| Method | Path | Summary | Auth |
|---|---|---|---|
| POST | `/api/auth/register` | Register | public |
| POST | `/api/auth/login` | Login | public |
| GET | `/api/auth/me` | Me | token |

## tournaments

| Method | Path | Summary | Auth |
|---|---|---|---|
| GET | `/api/tournaments` | List Tournaments | token |
| POST | `/api/tournaments` | Create Tournament | organizer |
| GET | `/api/tournaments/{tid}` | Get Tournament | token |
| PUT | `/api/tournaments/{tid}` | Update Tournament | organizer |
| DELETE | `/api/tournaments/{tid}` | Delete Tournament | organizer |
| GET | `/api/teams` | List Teams | token |
| POST | `/api/teams` | Register Team | token |
| PUT | `/api/teams/{team_id}` | Update Team | token |
| DELETE | `/api/teams/{team_id}` | Delete Team | token |
| POST | `/api/teams/{team_id}/approve` | Approve Team | organizer |
| POST | `/api/tournaments/{tid}/fixtures` | Generate Fixtures | organizer |
| GET | `/api/tournaments/{tid}/matches` | List Matches | token |
| GET | `/api/matches/{mid}` | Get Match | token |
| PUT | `/api/matches/{mid}` | Update Match | organizer |
| GET | `/api/tournaments/{tid}/points-table` | Points Table | token |
| GET | `/api/analytics/team-win-rates` | Team Win Rates | token |
| GET | `/api/analytics/trends` | Trends | token |

## ml

| Method | Path | Summary | Auth |
|---|---|---|---|
| POST | `/api/ml/predict-match` | Predict Match | token |
| GET | `/api/ml/player-tiers` | Player Tiers | token |

## ai

| Method | Path | Summary | Auth |
|---|---|---|---|
| POST | `/api/ai/chat` | Chat | token |
| POST | `/api/ai/match-report` | Match Report | organizer |
| POST | `/api/ai/briefing` | Briefing | organizer |
| GET | `/api/reports` | List Reports | token |
| GET | `/api/reports/{rid}/download` | Download Report | token |
| GET | `/api/reports/{rid}` | Get Report | token |

## data

| Method | Path | Summary | Auth |
|---|---|---|---|
| POST | `/api/data/upload-csv` | Upload Csv | organizer |
| GET | `/api/data/warehouse/summary` | Warehouse Summary | token |
| GET | `/api/data/warehouse/win-rates` | Historical Win Rates | token |
| GET | `/api/data/warehouse/head-to-head` | Head To Head | token |

## meta

| Method | Path | Summary | Auth |
|---|---|---|---|
| GET | `/health` | Health | public |

## Schemas

### Body_upload_csv_api_data_upload_csv_post

| Field | Type | Required |
|---|---|---|
| file | string | yes |

### BriefingIn

| Field | Type | Required |
|---|---|---|
| tournament_id | string | yes |

### ChatIn

| Field | Type | Required |
|---|---|---|
| tournament_id | string | yes |
| question | string | yes |

### FixtureIn

| Field | Type | Required |
|---|---|---|
| venues | array | no |
| match_gap_days | integer | no |

### LoginIn

| Field | Type | Required |
|---|---|---|
| email | string | yes |
| password | string | yes |

### MatchUpdate

| Field | Type | Required |
|---|---|---|
| status | string or null | no |
| venue | string or null | no |
| date | string or null | no |
| scorecard | object or null | no |

### PredictIn

| Field | Type | Required |
|---|---|---|
| sport | string | yes |
| team_a | string | yes |
| team_b | string | yes |
| toss_winner | string or null | no |
| toss_decision | string or null | no |
| match_type | string | no |
| season | integer or null | no |

### RegisterIn

| Field | Type | Required |
|---|---|---|
| name | string | yes |
| email | string | yes |
| password | string | yes |
| role | string | no |
| invite_code | string or null | no |

### ReportIn

| Field | Type | Required |
|---|---|---|
| match_id | string | yes |
| kind | string | no |

### TeamIn

| Field | Type | Required |
|---|---|---|
| tournament_id | string | yes |
| name | string | yes |
| captain | string | no |
| players | array | no |

### TeamUpdate

| Field | Type | Required |
|---|---|---|
| name | string or null | no |
| captain | string or null | no |
| players | array or null | no |

### TournamentIn

| Field | Type | Required |
|---|---|---|
| name | string | yes |
| sport | string | yes |
| format | string | no |
| start_date | string | yes |
| end_date | string or null | no |
| status | string | no |

### TournamentUpdate

| Field | Type | Required |
|---|---|---|
| name | string or null | no |
| format | string or null | no |
| start_date | string or null | no |
| end_date | string or null | no |
| status | string or null | no |
