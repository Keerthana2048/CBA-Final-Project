"""Azure Blob Storage adapter (the Azure equivalent of the backend's S3 helpers).

The backend calls ``services.s3_upload(local_path, key)`` and
``services.s3_put_text(key, text)`` and only archives when
``config.S3_BUCKET`` is set. ``install()`` swaps both helpers for Blob
versions, so uploads land in one private container using the same key layout:

    raw/<file>.csv            original CSV uploads   (Event Grid -> Function validates these)
    processed/<file>.csv      cleaned output of the Pandas ETL
    reports/<tournament>/<id>.txt   AI match reports

Authentication, in order:
  * AZURE_STORAGE_CONNECTION_STRING  - local development (Azurite) or a quick test
  * AZURE_STORAGE_ACCOUNT_URL        - production: the VM's managed identity,
    which holds only "Storage Blob Data Contributor" on this one container.
"""
import logging
import os
from typing import Optional

log = logging.getLogger("sportsphere.azure.storage")

_container = None


def _container_client():
    global _container
    if _container is not None:
        return _container
    from azure.storage.blob import BlobServiceClient

    name = os.getenv("AZURE_STORAGE_CONTAINER", "sportsphere")
    conn = os.getenv("AZURE_STORAGE_CONNECTION_STRING", "")
    if conn:
        service = BlobServiceClient.from_connection_string(conn)
    else:
        from azure.identity import ManagedIdentityCredential

        client_id = os.getenv("AZURE_CLIENT_ID") or None  # only for user-assigned identities
        service = BlobServiceClient(os.environ["AZURE_STORAGE_ACCOUNT_URL"],
                                    credential=ManagedIdentityCredential(client_id=client_id))
    _container = service.get_container_client(name)
    return _container


def is_configured() -> bool:
    return bool(os.getenv("AZURE_STORAGE_CONNECTION_STRING") or os.getenv("AZURE_STORAGE_ACCOUNT_URL"))


def _content_type(key: str) -> str:
    if key.endswith(".csv"):
        return "text/csv"
    return "text/plain; charset=utf-8"


def blob_upload(local_path: str, key: str) -> Optional[str]:
    """Drop-in for services.s3_upload. Returns the blob URL, or an error note (never raises)."""
    from azure.storage.blob import ContentSettings

    try:
        blob = _container_client().get_blob_client(key)
        with open(local_path, "rb") as f:
            blob.upload_blob(f, overwrite=True, content_settings=ContentSettings(content_type=_content_type(key)))
        log.info("blob upload ok key=%s", key)
        return blob.url
    except Exception as e:  # noqa: BLE001 - storage must not break the API call
        log.exception("blob upload failed key=%s", key)
        return f"azure-blob upload failed ({type(e).__name__})"


def blob_put_text(key: str, text: str) -> Optional[str]:
    """Drop-in for services.s3_put_text."""
    from azure.storage.blob import ContentSettings

    try:
        blob = _container_client().get_blob_client(key)
        blob.upload_blob(text.encode("utf-8"), overwrite=True,
                         content_settings=ContentSettings(content_type="text/plain; charset=utf-8"))
        log.info("blob put ok key=%s", key)
        return blob.url
    except Exception as e:  # noqa: BLE001
        log.exception("blob put failed key=%s", key)
        return f"azure-blob upload failed ({type(e).__name__})"


def install(services_module, config_module) -> bool:
    """Route the backend's S3 helpers to Azure Blob Storage. Returns True when active."""
    if not is_configured():
        log.info("Azure Blob Storage not configured; backend keeps its default (local-only) archiving.")
        return False
    services_module.s3_upload = blob_upload
    services_module.s3_put_text = blob_put_text
    # data.py only archives when this flag is truthy; point it at the container name.
    config_module.S3_BUCKET = os.getenv("AZURE_STORAGE_CONTAINER", "sportsphere")
    log.info("Azure Blob Storage active (container=%s)", config_module.S3_BUCKET)
    return True
