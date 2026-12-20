# Backend for Azure: Student 2's 02_Backend code, unchanged, plus the Azure add-ons
# (Blob Storage + Application Insights) from 04_Cloud_DevOps/azure_integration.
# Built by docker-compose.yml with context ../02_Backend and an extra context "cloud" = this folder.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

COPY requirements.txt ./requirements.txt
COPY --from=cloud requirements-azure.txt ./requirements-azure.txt
RUN pip install -r requirements.txt -r requirements-azure.txt

COPY app ./app
COPY etl ./etl
COPY --from=cloud azure_integration ./azure_integration

RUN useradd --create-home appuser && mkdir -p /app/data && chown -R appuser /app
USER appuser

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"
CMD ["uvicorn", "azure_integration.cloud_entry:app", "--host", "0.0.0.0", "--port", "8000", \
     "--proxy-headers", "--forwarded-allow-ips", "*"]
