"""The web API: receives requests and returns replies."""
import logging
import sqlite3
from collections.abc import Iterator
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException

from app.config import Settings, get_settings
from app.db import get_connection
from app.pipeline import answer_question
from app.schemas import ChatRequest, ChatResponse

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Movie question-answering API",
    description="Answers questions about films using a SQLite database and an LLM.",
    version="0.1.0",
)


def get_db(settings: Settings = Depends(get_settings)) -> Iterator[sqlite3.Connection]:
    """Open one read-only database connection per request and always close it."""
    if not Path(settings.db_path).exists():
        raise HTTPException(status_code=503, detail="The database is missing. Run `python -m app.ingest` first.")
    conn = get_connection(settings.db_path, read_only=True)
    try:
        yield conn
    finally:
        conn.close()


@app.get("/health")
def health(settings: Settings = Depends(get_settings)) -> dict:
    """Report whether the API is up and the database is in place."""
    return {"status": "ok", "database": Path(settings.db_path).exists(), "llm_enabled": settings.llm_enabled}


@app.post("/chat", response_model=ChatResponse)
def chat(
    request: ChatRequest,
    conn: sqlite3.Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ChatResponse:
    """Answer one question about films."""
    try:
        return answer_question(request.question, conn, settings)
    except sqlite3.Error:
        logger.exception("Database error while answering a question")
        raise HTTPException(status_code=500, detail="Something went wrong while searching the film database.")