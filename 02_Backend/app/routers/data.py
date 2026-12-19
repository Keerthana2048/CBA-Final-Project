"""CSV upload -> validate -> clean (Pandas ETL) -> SQL warehouse -> archive to S3."""
import io
import os
import re
from datetime import datetime, timezone

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile

from .. import config, services, warehouse
from ..schemas import Sport
from ..security import current_user, require_organizer
from etl import pandas_etl

router = APIRouter(prefix="/api/data", tags=["data"])


@router.post("/upload-csv", status_code=201)
async def upload_csv(sport: Sport, file: UploadFile = File(...), user=Depends(require_organizer)):
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(415, "Only .csv files are accepted.")
    limit = config.MAX_UPLOAD_MB * 1024 * 1024
    raw = await file.read(limit + 1)
    if len(raw) > limit:
        raise HTTPException(413, f"File exceeds {config.MAX_UPLOAD_MB} MB.")
    try:
        df = pd.read_csv(io.BytesIO(raw), low_memory=False)
    except Exception:
        raise HTTPException(422, "Could not parse the file as CSV.")
    missing = pandas_etl.validate(df, sport)
    if missing:
        raise HTTPException(422, f"Missing required columns for {sport}: {missing}")

    before, nulls_before = len(df), int(df.isna().sum().sum())
    clean = pandas_etl.clean(df, sport)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    base = re.sub(r"[^A-Za-z0-9_-]", "_", os.path.splitext(os.path.basename(file.filename))[0])[:60]
    raw_dir, proc_dir = (os.path.join(config.DATA_DIR, d) for d in ("raw", "processed"))
    os.makedirs(raw_dir, exist_ok=True)
    os.makedirs(proc_dir, exist_ok=True)
    raw_path = os.path.join(raw_dir, f"{base}_{stamp}.csv")
    proc_path = os.path.join(proc_dir, f"{sport}_{base}_{stamp}_clean.csv")
    with open(raw_path, "wb") as f:
        f.write(raw)
    clean.to_csv(proc_path, index=False)

    loaded = warehouse.load_matches(clean)
    s3 = {"raw": services.s3_upload(raw_path, f"raw/{os.path.basename(raw_path)}"),
          "processed": services.s3_upload(proc_path, f"processed/{os.path.basename(proc_path)}")} if config.S3_BUCKET \
        else "S3_BUCKET not configured; archived locally only"
    return {"sport": sport, "rows_before": before, "rows_after": len(clean), "removed": before - len(clean),
            "nulls_before": nulls_before, "nulls_after": int(clean.isna().sum().sum()),
            "processed_file": os.path.basename(proc_path), "warehouse": loaded, "s3": s3}


@router.get("/warehouse/summary")
def warehouse_summary(user=Depends(current_user)):
    return warehouse.summary()


@router.get("/warehouse/win-rates")
def historical_win_rates(sport: Sport, season: str | None = None, min_matches: int = Query(10, ge=1),
                         limit: int = Query(50, ge=1, le=500), user=Depends(current_user)):
    return warehouse.win_pct(sport, season, min_matches, limit)


@router.get("/warehouse/head-to-head")
def head_to_head(sport: Sport, team_a: str, team_b: str, user=Depends(current_user)):
    return warehouse.head_to_head(sport, team_a, team_b)
