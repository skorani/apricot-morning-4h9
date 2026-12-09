"""Answer one question: understand it, find the films, write the answer."""
import logging
import sqlite3

from openai import OpenAI

from app.config import Settings
from app.intent import IntentType, parse_intent
from app.llm import classify_intent, generate_answer
from app.retrieval import list_genres, retrieve, year_range
from app.schemas import ChatResponse, MovieOut

logger = logging.getLogger(__name__)


def answer_question(
    question: str, conn: sqlite3.Connection, settings: Settings, client: OpenAI | None = None
) -> ChatResponse:
    """Run the three steps in order and return the reply."""
    genres = list_genres(conn)

    # Step 1: understand the question. Rules first; the LLM only if the rules give up.
    intent = parse_intent(question, genres)
    if intent.type in (IntentType.OUT_OF_SCOPE, IntentType.UNCLEAR):
        llm_intent = classify_intent(question, genres, settings, client)
        # The LLM can find a real intent, but it cannot turn a film question into "out of scope".
        if llm_intent is not None and llm_intent.type != IntentType.OUT_OF_SCOPE:
            intent = llm_intent

    # Step 2: find the films with a fixed query.
    movies = retrieve(conn, intent)


    # Step 3: write the answer from those films.
    # When nothing was found, the reply can tell the user which years the data covers.
    data_years = year_range(conn) if not movies else None
    answer, used_llm = generate_answer(question, intent, movies, settings, client, data_years)

    # Log what happened, but not the user's text, which could contain personal details.
    logger.info("intent=%s movies=%s used_llm=%s", intent.type.value, len(movies), used_llm)
    return ChatResponse(answer=answer, intent=intent, movies=[MovieOut(**m) for m in movies], used_llm=used_llm)