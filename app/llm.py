"""Use an LLM to write the answer and to classify hard questions, with safe fallbacks."""
import json
import logging
import re

from openai import OpenAI
from pydantic import ValidationError

from app.config import Settings
from app.intent import Intent, IntentType

logger = logging.getLogger(__name__)

OUT_OF_SCOPE_ANSWER = (
    "I can only help with questions about films, such as details of a film "
    "or recommendations by genre, year, director or actor."
)
CLARIFY_ANSWER = (
    "I am not sure which film you mean. Can you give me a title, a genre, a year, "
    "or the name of a director or actor?"
)

ANSWER_PROMPT = (
    "You are a friendly, knowledgeable film assistant. Answer the user's question using ONLY the films "
    "in the data provided. Never use your own knowledge of films, and never mention a film "
    "that is not in the data. If the data does not answer the question, say that you could not find it. "
    "If several films match a title, ask the user which one they mean.\n"
    "Style: start by answering the question directly. For one film, give the year, the director, "
    "the main cast and a one-sentence summary of the plot in your own words. For a list, name each film "
    "with its year and one short reason to watch it, taken from its genres, rating or plot. "
    "Write ratings in the form 8.1/10. Keep the answer under 120 words. End with one line that starts "
    "with 'You can also ask:' and gives one complete example question about a genre, director or actor "
    "that appears in the data."
)

CLASSIFY_PROMPT = (
    "Classify the user's question about films. Reply with one JSON object and nothing else. "
    'Keys: "type" (one of "movie_info", "recommend", "by_person", "out_of_scope"), '
    '"title" (film title or null), "genre" (one of {genres}, or null), '
    '"year" (four-digit year or null), "person" (director or actor name, or null). '
    'If the question is not about films, use "out_of_scope".'
)


def make_client(settings: Settings) -> OpenAI:
    """Create a client for any OpenAI-compatible endpoint, such as Ollama or OpenAI."""
    return OpenAI(base_url=settings.llm_base_url, api_key=settings.llm_api_key, timeout=20.0, max_retries=1)


def describe_movie(movie: dict) -> str:
    """Write one film as a short line of plain text."""
    line = movie["title"]
    if movie.get("year"):
        line += f" ({movie['year']})"
    if movie.get("directors"):
        line += f", directed by {' and '.join(movie['directors'])}"
    if movie.get("rating"):
        line += f", rated {movie['rating']}/10"
    return line


def template_answer(intent: Intent, movies: list[dict], data_years: tuple[int, int] | None = None) -> str:
    """Write a plain answer without an LLM."""
    if intent.type == IntentType.OUT_OF_SCOPE:
        return OUT_OF_SCOPE_ANSWER
    if intent.type == IntentType.UNCLEAR:
        return CLARIFY_ANSWER
    if not movies:
        # If the year is outside the data, say which years the data covers.
        if intent.year and data_years and not data_years[0] <= intent.year <= data_years[1]:
            return (
                f"I could not find any films from {intent.year}. My data covers films released "
                f"from {data_years[0]} to {data_years[1]}. Please ask again with a year in that range."
            )
        return "I could not find any films in my data that match your question. Would you like to try another one?"
    if intent.type == IntentType.MOVIE_INFO and len(movies) == 1:
        movie = movies[0]
        answer = describe_movie(movie) + "."
        if movie.get("cast"):
            answer += f" It stars {', '.join(movie['cast'])}."
        if movie.get("overview"):
            answer += f" {movie['overview']}"
        return answer
    if intent.type == IntentType.MOVIE_INFO:
        heading = "I found several films with a similar title. Which one did you mean?"
    else:
        heading = "Here is what I found:"
    return heading + "\n" + "\n".join(f"- {describe_movie(movie)}" for movie in movies)


def compact(movie: dict) -> dict:
    """Keep only what the LLM needs, and shorten the plot, to save tokens."""
    overview = movie.get("overview") or ""
    return {
        "title": movie["title"],
        "year": movie.get("year"),
        "genres": movie.get("genres", []),
        "directors": movie.get("directors", []),
        "cast": movie.get("cast", []),
        "rating": movie.get("rating"),
        "overview": overview[:300],
    }

def is_grounded(answer: str, movies: list[dict]) -> bool:
    """A cheap check: the answer must mention at least one of the films it was given."""
    lowered = answer.lower()
    return any(movie["title"].lower() in lowered for movie in movies)

def generate_answer(
    question: str, intent: Intent, movies: list[dict], settings: Settings, client: OpenAI | None = None,
    data_years: tuple[int, int] | None = None,
) -> tuple[str, bool]:
    """Return the answer and whether the LLM wrote it."""
    # No LLM call when there is nothing to ground the answer on.
    if intent.type == IntentType.OUT_OF_SCOPE or not movies or not settings.llm_enabled:
        return template_answer(intent, movies, data_years), False
    try:
        client = client or make_client(settings)
        data = json.dumps([compact(movie) for movie in movies], ensure_ascii=False)
        response = client.chat.completions.create(
            model=settings.llm_model,
            messages=[
                {"role": "system", "content": ANSWER_PROMPT},
                {"role": "user", "content": f"Question: {question}\n\nData:\n{data}"},
            ],
            temperature=0.2,
            max_tokens=300,
        )
        answer = (response.choices[0].message.content or "").strip()
        if answer and is_grounded(answer, movies):
            return answer, True
        logger.warning("The LLM answer was empty or did not mention any retrieved film; using the template")
    except Exception:  # the LLM is optional: any failure must not break the reply
        logger.exception("The LLM call failed; using the template")
    return template_answer(intent, movies), False


def extract_json(text: str) -> str:
    """Return the part of the text from the first '{' to the last '}', without trailing commas."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return text
    # Small models often put a comma before the closing bracket, which is not valid JSON.
    return re.sub(r",\s*([}\]])", r"\1", text[start : end + 1])


def classify_intent(
    question: str, known_genres: list[str], settings: Settings, client: OpenAI | None = None
) -> Intent | None:
    """Ask the LLM to classify a question the rules could not. Return None if it fails."""
    if not settings.llm_enabled:
        return None
    try:
        client = client or make_client(settings)
        response = client.chat.completions.create(
            model=settings.llm_model,
            messages=[
                {"role": "system", "content": CLASSIFY_PROMPT.format(genres=", ".join(known_genres))},
                {"role": "user", "content": question},
            ],
            temperature=0,
            max_tokens=150,
        )
        intent = Intent.model_validate_json(extract_json(response.choices[0].message.content or ""))
    except ValidationError:
        logger.warning("The LLM returned an intent that does not fit the schema")
        return None
    except Exception:
        logger.exception("The LLM classification call failed")
        return None
    
    # The LLM may only choose values we know.
    if intent.genre and intent.genre not in known_genres:
        intent.genre = None
    # A person with no title means "films by this person", whatever type the LLM picked.
    if intent.person and not intent.title and intent.type != IntentType.OUT_OF_SCOPE:
        intent.type = IntentType.BY_PERSON
    # The LLM saw a film question but found no title or name to search for: ask the user.
    if intent.type == IntentType.MOVIE_INFO and not intent.title:
        return Intent(type=IntentType.UNCLEAR)
    if intent.type == IntentType.BY_PERSON and not intent.person:
        return Intent(type=IntentType.UNCLEAR)
    return intent