# SportSphere AI – Cloud & DevOps (Student 4)

Deliverables: **AWS-equivalent hosting on Microsoft Azure, cloud storage, application monitoring**, plus
containerisation, secrets management, least-privilege access and CI.

The blueprint names AWS. This team uses **Azure**, so every AWS piece is implemented with its Azure
counterpart. No file written by other students was changed: the backend runs unchanged and the Azure
features are plugged in from this folder.

## 1. AWS blueprint → what is built on Azure

| Blueprint (AWS) | Built on Azure | Where |
|---|---|---|
| EC2 hosting the Docker app | Ubuntu 24.04 **Virtual Machine** (Standard_B2s) running Docker Compose, public DNS name, HTTPS via Caddy | `deploy_azure.sh`, `docker-compose.yml`, `Dockerfile`, `Caddyfile` |
| Security Groups | **Network Security Group**: only 80, 443 (and 22 for SSH keys) open; MongoDB, backend and ML service are not exposed | `deploy_azure.sh`, `docker-compose.yml` |
| S3 bucket for CSVs and reports | **Blob Storage**, private container `sportsphere` with `raw/`, `processed/`, `reports/` | `azure_integration/storage.py` |
| Lambda triggered on S3 upload | **Azure Function** (Flex Consumption, Python 3.12) fired by **Event Grid** on `raw/*.csv`; validates the header and tags the blob `validation=passed/failed` | `upload_trigger.py`, `function_app/` |
| IAM least-privilege roles | **Managed identities**: the VM and the Function hold *Storage Blob Data Contributor* on the one container only; the VM can only *get/list* Key Vault secrets. No storage keys in the app | `deploy_azure.sh` |
| Secrets in environment variables | **Key Vault** holds JWT secret, invite code, LLM key; the VM reads them at start-up with its identity | `vm_start.sh` |
| CloudWatch logs, errors, CPU | **Application Insights** (+ Log Analytics): every request, failure, latency, calls to ML/LLM, function logs, **Live Metrics**; VM CPU in Azure Monitor; **availability test** on `/health` from 3 regions; optional e-mail alert | `azure_integration/telemetry.py`, `monitoring_queries.kql` |
| GitHub | **GitHub Actions CI**: backend tests, function tests against Azurite, frontend build, production Docker builds, script lint | `.github/workflows/ci.yml` |

## 2. Architecture

```mermaid
flowchart LR
  U[Browser] -->|HTTPS 443 / HTTP 80| W
  subgraph VM["Azure VM (Docker Compose)"]
    W["web: Caddy + React build<br/>/ → SPA, /api → backend"] --> B["backend: FastAPI (02_Backend)<br/>+ azure_integration"]
    B --> M[(MongoDB)]
    B --> A["ai: ML models (03_AI_ML)"]
  end
  B -->|managed identity| S[(Blob Storage<br/>raw/ processed/ reports/)]
  VM -->|managed identity| K[Key Vault]
  S -->|BlobCreated raw/*.csv| E[Event Grid] --> F["Azure Function<br/>validate_csv_upload"]
  F -->|metadata validation=passed/failed| S
  B -. telemetry .-> AI[Application Insights]
  F -. logs .-> AI
  T[Availability test] --> W
```

## 3. Files in this folder

| File | Purpose |
|---|---|
| `docker-compose.yml` | Production stack: `web`, `backend`, `ai`, `mongo` (only `web` is published) |
| `Dockerfile` | Web tier: builds `01_Frontend` and serves it with Caddy (reverse proxy + automatic HTTPS) |
| `Caddyfile` | Routes `/api`, `/docs`, `/health` to the backend, everything else to the React app |
| `backend.Dockerfile` | Backend image = `02_Backend` code + `azure_integration` (Blob + App Insights) |
| `azure_integration/` | `cloud_entry.py` (entry point), `storage.py` (S3 → Blob), `telemetry.py` (App Insights) |
| `upload_trigger.py`, `function_app/` | The Azure Function (Lambda equivalent) and its package files |
| `deploy_azure.sh` | One command that creates everything on Azure and starts the app |
| `vm_start.sh` | Runs on the VM: secrets from Key Vault → `.env` files → `docker compose up` |
| `azure_ops.sh` | `status`, `logs`, `redeploy`, `stop`, `start`, `teardown` |
| `smoke_test.py` | End-to-end check of a running deployment (local or live URL) |
| `monitoring_queries.kql` | Ready-made Application Insights queries for the demo |
| `tests/` | Tests for the Azure Function |

## 4. Run the production stack locally

Needs Docker Desktop and Git LFS.

```powershell
git lfs pull
copy 02_Backend\.env.example 02_Backend\.env      # set JWT_SECRET, ORGANIZER_INVITE_CODE, LLM_API_KEY
docker compose -f 04_Cloud_DevOps/docker-compose.yml up -d --build
python 04_Cloud_DevOps/smoke_test.py http://localhost <ORGANIZER_INVITE_CODE>
```

Open http://localhost (website) and http://localhost/docs (API). Without Azure variables the backend
archives files locally only and sends no telemetry, so nothing in Azure is needed for local work.
The teammates' root `docker-compose.yml` (backend only, port 8000) still works as before.

## 5. Deploy to Azure (about 20 minutes, mostly waiting)

1. Sign in at https://portal.azure.com and open **Cloud Shell** (the `>_` icon), choose **Bash**.
2. Run:
   ```bash
   git clone -b student4/azure-cloud-devops https://github.com/Keerthana2048/CBA-Final-Project.git
   cd CBA-Final-Project
   bash 04_Cloud_DevOps/deploy_azure.sh
   ```
3. Type the **ORGANIZER_INVITE_CODE** and the **LLM_API_KEY** when asked (the key is hidden while typing
   and goes straight into Key Vault).
4. At the end the script prints the live link, e.g. `http://sportsphere-ab12cd.centralindia.cloudapp.azure.com`.
   HTTPS works on the same name a few minutes later.
5. Check it: `python3 04_Cloud_DevOps/smoke_test.py http://<your-link> <invite code>`

Options (set before running): `LOCATION=southindia` if your subscription does not allow Central India,
`VM_SIZE=Standard_B2ms` if B2s is not available, `ALERT_EMAIL=you@example.com` for a down-alert e-mail,
`LLM_BASE_URL` / `LLM_MODEL` for a non-OpenAI provider (any OpenAI-compatible endpoint that accepts
`Authorization: Bearer <key>`, e.g. Google Gemini `https://generativelanguage.googleapis.com/v1beta/openai`
with `LLM_MODEL=gemini-2.5-flash`).

**After teammates push changes:** `bash 04_Cloud_DevOps/azure_ops.sh redeploy` (pulls the branch on the VM
and rebuilds). To deploy `main` instead of this branch, run the deploy with `BRANCH=main` once this
branch is merged.

**Cost:** the VM is the only real cost (Standard_B2s + 64 GB Standard SSD + public IP, roughly USD 45 a month if left running; about USD 9 a month while stopped). Storage,
the Function, Key Vault and Application Insights stay within free tiers for a demo. Between demos run
`azure_ops.sh stop` (no compute charge; the link is down) and `azure_ops.sh start` before presenting.
`azure_ops.sh teardown` deletes everything.

## 6. Demo script – "Cloud & Monitoring" (checklist item 5)

1. **Running app on Azure:** open the live link; log in as organizer. In the portal show
   `rg-sportsphere` → `vm-sportsphere` (CPU chart under *Monitoring*). Optional: `azure_ops.sh status`
   shows the 4 running containers.
2. **Cloud storage:** upload a cricket/football CSV on the *Analytics* page. The response lists the blob
   URLs. Portal → storage account → *Containers* → `sportsphere` → `raw/` and `processed/`. Open the raw
   blob → *Metadata* shows `validation = passed`, written by the Azure Function seconds after the upload.
   Generate an AI match report → it appears under `reports/`.
3. **Serverless trigger:** Portal → Function App → `validate_csv_upload` → *Invocations*, or query 5 in
   `monitoring_queries.kql`.
4. **Monitoring:** Application Insights → **Live metrics** while clicking around the site (requests appear
   in real time) → *Failures* → *Performance* → *Availability* (uptime from 3 regions) → *Logs* with the
   queries in `monitoring_queries.kql`.
5. **Security:** Key Vault holds the secrets; *Access control (IAM)* on the container shows the two
   managed identities; NSG shows only 80/443/22 open. `http://<link>/health/cloud` shows which Azure
   integrations are on (no secrets).

## 7. Live deployment and verification

**Live link:** https://sportsphere-62a086.centralindia.cloudapp.azure.com (API docs at `/docs`)
Azure for Students subscription, region Central India, resource group `rg-sportsphere`:

| Resource | Name |
|---|---|
| Virtual machine (Standard_B2s, Ubuntu 24.04) | `vm-sportsphere` |
| Storage account / container | `stsportsphere62a086` / `sportsphere` |
| Key Vault | `kv-sportsphere-62a086` |
| Function App (Flex Consumption) + Event Grid subscription | `func-sportsphere-62a086` / `csv-uploads` |
| Application Insights + Log Analytics | `appi-sportsphere` / `law-sportsphere` |
| Availability test | `sportsphere-health` |

Verified on 2026-12-20 against the live deployment:
- `smoke_test.py` on the live link: all 9 steps pass (register organizer, tournament, teams, fixtures,
  result, points table, ML prediction, AI chat, CSV upload).
- HTTPS certificate issued automatically by Caddy and valid.
- `/health/cloud`: Blob Storage and Application Insights active.
- The uploaded CSV landed in `raw/` and `processed/` in Blob Storage through the VM's managed identity,
  and the Azure Function tagged it `validation=passed`, `sport=football` within seconds (Event Grid trigger).
- All 4 containers healthy; ML service reports `models_loaded: true` (real models, not fallback).
- GitHub Actions CI green: backend tests, Function tests on Azurite, frontend build, Docker builds of `web` and `backend`.

Still to do: add the LLM key (until then AI chat and reports return a data-only summary). Put a
Google AI Studio (Gemini) key into Key Vault → Secrets → `llm-api-key` (the base URL and model are already
set for Gemini), then run `bash 04_Cloud_DevOps/azure_ops.sh redeploy`.

## 8. Troubleshooting

| Symptom | Fix |
|---|---|
| `RequestDisallowedByPolicy` / region not allowed | Student subscriptions allow only some regions: `LOCATION=southindia bash 04_Cloud_DevOps/deploy_azure.sh` (or another allowed region) |
| VM size not available | `VM_SIZE=Standard_B2ms` (or `Standard_D2s_v5`) |
| Site not up after 20 min | `bash 04_Cloud_DevOps/azure_ops.sh status` then `logs`. First boot log: `/var/log/sportsphere-deploy.log` on the VM |
| ML build fails: "model .pkl files are Git LFS pointers" | The repo's Git LFS bandwidth quota may be used up; check GitHub → Settings → Billing → Git LFS. Then `azure_ops.sh redeploy` |
| HTTPS not working | Use http:// for the demo; Caddy keeps retrying the certificate. Ports 80 and 443 must stay open |
| Upload response says `azure-blob upload failed` | Role assignments can take a few minutes to apply after the first deploy; retry |
| Function step warning during deploy | The site still works; re-run `deploy_azure.sh` a few minutes later (it reuses everything) |

## 9. Notes for the team

- `01_Frontend/node_modules` (about 8,800 files) is committed to Git. The web image ignores it and
  installs dependencies itself, but it should be removed from the repo and added to `.gitignore`
  (Student 1's call).
- The ML service (`03_AI_ML/ai_api.py`) answers with labelled `"mode": "fallback"` guesses when its
  models fail to load. Its Dockerfile refuses to build without the real models, and `vm_start.sh` logs
  `models_loaded` after every deploy, so the cloud deployment always uses the real models.
- Cricket winner predictions can name a team that is not in the match; the backend hides this (see
  `docs/HANDOVER.md`, section 7). It is a model issue, not a deployment issue.
