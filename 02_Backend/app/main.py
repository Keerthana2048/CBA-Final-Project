from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import config
from .routers import ai, auth, data, ml, tournaments

app = FastAPI(title="SportSphere AI Backend", version="1.0",
              description="Auth, tournaments, scoring, ML proxy, grounded GenAI, data upload.")

app.add_middleware(CORSMiddleware, allow_origins=[config.FRONTEND_ORIGIN], allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])

for r in (auth.router, tournaments.router, ml.router, ai.router, data.router):
    app.include_router(r)


@app.get("/health", tags=["meta"])
def health():
    return {"status": "healthy"}
