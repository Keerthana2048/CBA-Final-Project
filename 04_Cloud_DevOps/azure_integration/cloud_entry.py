"""Production entry point for the backend on Azure.

    uvicorn azure_integration.cloud_entry:app --host 0.0.0.0 --port 8000

1. Turn on Azure Monitor first, so the FastAPI app is instrumented when it is created.
2. Import the unchanged Student 2 app.
3. Route its storage helpers to Azure Blob Storage.
"""
from . import storage, telemetry

telemetry.setup()

from app import config, services  # noqa: E402  (must come after telemetry.setup)
from app.main import app  # noqa: E402,F401

STORAGE_ACTIVE = storage.install(services, config)


@app.get("/health/cloud", tags=["meta"])
def cloud_health():
    """Which Azure integrations are switched on (no secrets returned)."""
    import os

    return {"blob_storage": STORAGE_ACTIVE,
            "container": config.S3_BUCKET if STORAGE_ACTIVE else None,
            "app_insights": bool(os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING")),
            "llm_configured": bool(config.LLM_API_KEY)}
