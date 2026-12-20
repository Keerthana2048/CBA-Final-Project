"""Azure Monitor / Application Insights (the Azure equivalent of CloudWatch).

With APPLICATIONINSIGHTS_CONNECTION_STRING set, every API request, its
status code and duration, failed requests with stack traces, outgoing calls
(the ML service, the LLM endpoint) and Python log lines are sent to
Application Insights. Live Metrics shows requests in real time for the demo.
Without the variable this is a no-op, so local runs need nothing extra.
"""
import logging
import os

log = logging.getLogger("sportsphere.azure.telemetry")


def setup() -> bool:
    conn = os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING", "")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    # The Azure SDK logs every HTTP request/response header at INFO; keep only warnings.
    for noisy in ("azure.core.pipeline.policies.http_logging_policy", "azure.identity", "azure.monitor"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    if not conn:
        log.info("APPLICATIONINSIGHTS_CONNECTION_STRING not set; Azure Monitor disabled.")
        return False
    os.environ.setdefault("OTEL_SERVICE_NAME", "sportsphere-backend")
    from azure.monitor.opentelemetry import configure_azure_monitor

    configure_azure_monitor(
        connection_string=conn,
        logger_name="sportsphere",          # app loggers: sportsphere, sportsphere.azure.*
        enable_live_metrics=True,
    )
    try:  # outgoing httpx calls (backend -> ML service, backend -> LLM) as dependencies
        from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor

        HTTPXClientInstrumentor().instrument()
    except Exception:  # noqa: BLE001 - optional
        log.warning("httpx instrumentation unavailable")
    log.info("Azure Monitor enabled (service=%s)", os.environ["OTEL_SERVICE_NAME"])
    return True
