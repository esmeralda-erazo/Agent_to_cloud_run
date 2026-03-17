"""
main.py
-------
FastAPI application entry-point.

Endpoints
---------
GET  /        – Frontend UI (served from static/index.html).
POST /ask     – Ask a natural-language question about fraud data.
GET  /health  – Liveness probe used by Cloud Run / load balancers.
"""

import logging
import sys
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.config import get_settings
from app.agent import FraudAnalysisAgent

# ── Logging setup ──────────────────────────────────────────────────
settings = get_settings()

logging.basicConfig(
    stream=sys.stdout,
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s – %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
logger = logging.getLogger(__name__)

# ── FastAPI app ────────────────────────────────────────────────────
app = FastAPI(
    title="Fraud Analysis Agent",
    description=(
        "Natural-language interface for querying financial fraud data "
        "stored in BigQuery. Built for the Cloud Run + AI Agents workshop."
    ),
    version="1.0.0",
)

# Serve static files (CSS, JS, images) from app/static/
_static_dir = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=_static_dir), name="static")

# Singleton agent – created once when the module loads
_agent = FraudAnalysisAgent()


# ── Request / Response models ──────────────────────────────────────

class AskRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=3,
        max_length=1000,
        example="How many fraudulent transactions exist?",
    )


class AskResponse(BaseModel):
    question: str
    generated_sql: str
    query_result: Any       # list of dicts – shape varies per query
    answer: str


class HealthResponse(BaseModel):
    status: str
    model: str
    dataset: str


# ── Endpoints ──────────────────────────────────────────────────────

@app.get(
    "/",
    response_class=FileResponse,
    include_in_schema=False,
)
async def frontend() -> FileResponse:
    """Serve the single-page frontend."""
    return FileResponse(_static_dir / "index.html")


@app.post(
    "/ask",
    response_model=AskResponse,
    summary="Ask a question about fraud data",
    tags=["Agent"],
)
async def ask(body: AskRequest) -> AskResponse:
    """
    Accept a natural-language question, run it through the fraud
    analysis agent, and return the SQL, raw results, and a human-
    readable answer.
    """
    logger.info("POST /ask  question=%r", body.question)

    try:
        response = _agent.ask(body.question)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        logger.error("Agent pipeline error: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return AskResponse(
        question=response.question,
        generated_sql=response.generated_sql,
        query_result=response.query_result,
        answer=response.answer,
    )


@app.get(
    "/health",
    response_model=HealthResponse,
    summary="Health check",
    tags=["Ops"],
)
async def health() -> HealthResponse:
    """
    Liveness probe. Always returns 200 if the server is running.
    Cloud Run uses this to route traffic to healthy instances.
    """
    return HealthResponse(
        status="ok",
        model=settings.llm_model,
        dataset=settings.bq_dataset,
    )


# ── Global exception handler ───────────────────────────────────────

@app.exception_handler(Exception)
async def global_exception_handler(
    request, exc: Exception
) -> JSONResponse:
    logger.exception("Unhandled exception: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected server error occurred."},
    )
