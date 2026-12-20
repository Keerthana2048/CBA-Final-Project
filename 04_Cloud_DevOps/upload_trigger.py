"""Azure Function: validate every CSV uploaded to Blob Storage (the AWS Lambda equivalent).

Trigger: Event Grid "Microsoft.Storage.BlobCreated" on the storage account,
filtered to   containers/sportsphere/blobs/raw/*.csv
(the backend writes every uploaded CSV to raw/ before cleaning it).

What it does, per blob:
  1. reads only the first 64 KB (enough for the header row),
  2. checks the header against the same required columns as the backend ETL,
  3. writes the verdict back as blob metadata  validation=passed|failed, sport=...,
  4. logs one JSON line, which lands in Application Insights (the CloudWatch equivalent).

Runs on the Flex Consumption plan (Python 3.12). Access to storage uses the
Function App's managed identity, which holds "Storage Blob Data Contributor"
on the one container (least privilege). Deployed by deploy_azure.sh as
function_app.py + this file.
"""
import csv
import io
import json
import logging
import os
from datetime import datetime, timezone

import azure.functions as func

app = func.FunctionApp()
log = logging.getLogger("sportsphere.upload_trigger")

# Must match 02_Backend/etl/pandas_etl.py REQUIRED
REQUIRED = {
    "cricket": {"match_id", "team1", "team2", "winner"},
    "football": {"home", "away", "gh", "ga"},
}


def validate_headers(headers: list) -> dict:
    cols = {h.strip().lstrip("\ufeff") for h in headers}
    for sport, need in REQUIRED.items():
        if need <= cols:
            return {"valid": True, "sport": sport}
    return {"valid": False, "sport": None,
            "reason": f"header does not match cricket {sorted(REQUIRED['cricket'])} "
                      f"or football {sorted(REQUIRED['football'])}"}


def parse_subject(subject: str) -> tuple:
    """'/blobServices/default/containers/<c>/blobs/<path>' -> (container, blob path)."""
    marker = "/containers/"
    rest = subject[subject.index(marker) + len(marker):]
    container, _, blob = rest.partition("/blobs/")
    return container, blob


def _service_client():
    from azure.storage.blob import BlobServiceClient

    url = os.getenv("SPORTSPHERE_STORAGE_ACCOUNT_URL", "")
    if url:  # production: the Function App's managed identity
        from azure.identity import DefaultAzureCredential

        return BlobServiceClient(url, credential=DefaultAzureCredential())
    return BlobServiceClient.from_connection_string(os.environ["AzureWebJobsStorage"])  # local / Azurite


def check_blob(container: str, blob_name: str, service=None) -> dict:
    service = service or _service_client()
    blob = service.get_blob_client(container, blob_name)
    head = blob.download_blob(offset=0, length=65536).readall().decode("utf-8", "replace")
    headers = next(csv.reader(io.StringIO(head)), [])
    res = {"container": container, "blob": blob_name, **validate_headers(headers)}
    blob.set_blob_metadata({
        "validation": "passed" if res["valid"] else "failed",
        "sport": res["sport"] or "unknown",
        "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    })
    return res


@app.function_name(name="validate_csv_upload")
@app.event_grid_trigger(arg_name="event")
def validate_csv_upload(event: func.EventGridEvent):
    if event.event_type != "Microsoft.Storage.BlobCreated":
        log.info("ignored event type %s", event.event_type)
        return
    container, blob_name = parse_subject(event.subject)
    if not blob_name.lower().endswith(".csv"):
        log.info("ignored non-CSV blob %s", blob_name)
        return
    res = check_blob(container, blob_name)
    msg = "CSV_VALIDATION " + json.dumps(res)
    (log.info if res["valid"] else log.warning)(msg)
