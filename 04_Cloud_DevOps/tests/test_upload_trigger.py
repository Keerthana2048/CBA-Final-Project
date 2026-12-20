"""Tests for the CSV-validation Azure Function.

    cd 04_Cloud_DevOps && python -m pytest -q tests
Pure tests always run. The storage test runs only when Azurite (or a real
account) is reachable through AzureWebJobsStorage.
"""
import os
import sys
import uuid

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import azure.functions as func  # noqa: E402

import upload_trigger as ut  # noqa: E402


def test_headers_cricket_football_and_bad():
    assert ut.validate_headers(["match_id", "season", "team1", "team2", "winner"]) == {"valid": True, "sport": "cricket"}
    assert ut.validate_headers(["\ufeffhome", " away", "gh", "ga"])["sport"] == "football"  # BOM + spaces
    bad = ut.validate_headers(["name", "score"])
    assert bad["valid"] is False and "football" in bad["reason"]


def test_parse_subject():
    assert ut.parse_subject("/blobServices/default/containers/sportsphere/blobs/raw/a b.csv") == ("sportsphere", "raw/a b.csv")


def _storage():
    conn = os.getenv("AzureWebJobsStorage")
    if not conn:
        pytest.skip("AzureWebJobsStorage not set (start Azurite to run this test)")
    from azure.storage.blob import BlobServiceClient
    svc = BlobServiceClient.from_connection_string(conn)
    try:
        svc.create_container("sportsphere")
    except Exception:  # already exists
        pass
    return svc


def _event(blob_path):
    return func.EventGridEvent(
        id=str(uuid.uuid4()), data={"url": "x"}, topic="t", event_type="Microsoft.Storage.BlobCreated",
        subject=f"/blobServices/default/containers/sportsphere/blobs/{blob_path}",
        event_time=None, data_version="1")


def test_function_tags_blobs_end_to_end():
    svc = _storage()
    good, bad = f"raw/test_{uuid.uuid4().hex[:6]}.csv", f"raw/test_{uuid.uuid4().hex[:6]}_bad.csv"
    c = svc.get_container_client("sportsphere")
    c.upload_blob(good, b"home,away,gh,ga\nA,B,1,0\n")
    c.upload_blob(bad, b"name,score\nx,1\n")
    ut.validate_csv_upload(_event(good))
    ut.validate_csv_upload(_event(bad))
    assert c.get_blob_client(good).get_blob_properties().metadata["validation"] == "passed"
    meta = c.get_blob_client(bad).get_blob_properties().metadata
    assert meta["validation"] == "failed" and meta["sport"] == "unknown"
    c.delete_blob(good)
    c.delete_blob(bad)
