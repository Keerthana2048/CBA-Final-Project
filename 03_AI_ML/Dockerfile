# Build from the REPO ROOT (the models live there):  docker build -f 03_AI_ML/Dockerfile .
FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
# Versions match the ones the .pkl files were verified to load with.
RUN pip install fastapi uvicorn joblib pyarrow openai scikit-learn==1.10.0 numpy==2.5.5 pandas==3.1.2
COPY *.pkl /app/
COPY 03_AI_ML/ /app/03_AI_ML/
# Fail early if the models are Git LFS pointer files (forgot `git lfs pull`).
RUN test "$(stat -c %s /app/cricket_winner_model.pkl)" -gt 1000000 || \
    (echo "ERROR: model .pkl files are Git LFS pointers. Run 'git lfs pull' and rebuild." && exit 1)
RUN useradd -m app && chown -R app /app
USER app
EXPOSE 8002
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8002/docs')"
CMD ["python", "-m", "uvicorn", "ai_api:app", "--app-dir", "03_AI_ML", "--host", "0.0.0.0", "--port", "8002"]
