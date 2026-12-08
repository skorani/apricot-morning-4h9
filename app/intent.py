"""Turn a user's question into a structured intent, using rules only."""
import re
from enum import Enum

from pydantic import BaseModel, Field


class IntentType(str, Enum):
    MOVIE_INFO = "movie_info"
    RECOMMEND = "recommend"
    BY_PERSON = "by_person"
    UNCLEAR = "unclear"
    OUT_OF_SCOPE = "out_of_scope"


class Intent(BaseModel):
    type: IntentType
    title: str | None = None
    genre: str | None = None
    year: int | None = Field(default=None, ge=1880, le=2100)
    person: str | None = None
    limit: int = Field(default=5, ge=1, le=20)


GENRE_ALIASES = {
    "sci-fi": "Science Fiction",
    "sci fi": "Science Fiction",
    "scifi": "Science Fiction",
    "comedies": "Comedy",
    "romantic": "Romance",
    "animated": "Animation",
    "scary": "Horror",
    "documentaries": "Documentary",
}

MOVIE_INFO_PATTERNS = [
    r"tell me (?:more )?about (?P<title>.+)",
    r"(?:information|info|details) (?:about|on) (?P<title>.+)",
    r"what(?:'s| is) (?P<title>.+?) about",
    r"who (?:directed|stars in|starred in|is in|acted in) (?P<title>.+)",
    r"(?:plot|story|summary|overview|synopsis) of (?P<title>.+)",
    r"describe (?P<title>.+)",
    r"when was (?P<title>.+?) released",
]

# Clear person phrases: any capitalisation is accepted.
PERSON_PATTERNS = [
    r"directed by (?P<person>.+)",
    r"(?:starring|featuring) (?P<person>.+)",
]
# "movies with ..." is ambiguous, so here the name must start with capital letters.
NAME = r"[A-Z][\w.'-]+(?: [A-Z][\w.'-]+)*"
WEAK_PERSON_PATTERN = rf"(?i:movies|films) (?i:by|with) (?P<person>{NAME})"

RECOMMEND_WORDS = r"\b(recommend|suggest|best|top|good|great|popular|highest rated)\b"
MOVIE_WORDS = r"\b(movie|movies|film|films)\b"
YEAR_PATTERN = r"\b(18[89]\d|19\d{2}|20\d{2})\b"


def find_year(text: str) -> int | None:
    """Return the first four-digit year in the text, or None."""
    match = re.search(YEAR_PATTERN, text)
    return int(match.group(1)) if match else None


def find_genre(text: str, known_genres: list[str]) -> str | None:
    """Return the genre mentioned in the text, using the genres stored in the database."""
    # "the best movies in history" means "of all time", not the History genre.
    lowered = re.sub(r"\bin history\b", " ", text.lower())
    for alias, genre in GENRE_ALIASES.items():
        if genre in known_genres and re.search(rf"\b{re.escape(alias)}\b", lowered):
            return genre
    for genre in sorted(known_genres, key=len, reverse=True):
        if re.search(rf"\b{re.escape(genre.lower())}s?\b", lowered):
            return genre
    return None


def find_limit(text: str) -> int:
    """Return the number asked for in 'top 3' or 'best 10', or the default of 5."""
    match = re.search(r"\b(?:top|best)\s+(\d{1,2})\b", text.lower())
    if match:
        return max(1, min(int(match.group(1)), 20))
    return 5


def clean_text(text: str) -> str:
    """Remove quotes, final punctuation and filler words around a title or a name."""
    text = text.strip().strip("?.!,\"'“”‘’ ")
    text = re.sub(r"^(?:the\s+)?(?:movie|film)\s+", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+(?:movie|film)$", "", text, flags=re.IGNORECASE)
    return text.strip()


def clean_person(text: str) -> str:
    """Keep only the name: cut anything after words such as 'from' or 'in'."""
    text = re.split(r"\s+(?:from|in|released|since|before|after)\b", text, flags=re.IGNORECASE)[0]
    return clean_text(text)


def parse_intent(question: str, known_genres: list[str]) -> Intent:
    """Classify the question and pull out the title, genre, year or person."""
    text = question.strip()
    if not text:
        return Intent(type=IntentType.OUT_OF_SCOPE)

    year = find_year(text)
    genre = find_genre(text, known_genres)

    # 1. Films by a person.
    for pattern in PERSON_PATTERNS:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            person = clean_person(match.group("person"))
            if person:
                return Intent(type=IntentType.BY_PERSON, person=person, year=year, limit=find_limit(text))
    match = re.search(WEAK_PERSON_PATTERN, text)
    if match:
        return Intent(type=IntentType.BY_PERSON, person=clean_person(match.group("person")), year=year,
                      limit=find_limit(text))

    # 2. Details of one film.
    for pattern in MOVIE_INFO_PATTERNS:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if match:
            title = clean_text(match.group("title"))
            # "tell me about action movies" is a request for a list, not a title
            if title and not re.search(MOVIE_WORDS, title, flags=re.IGNORECASE):
                return Intent(type=IntentType.MOVIE_INFO, title=title)

    # 3. Recommendations.
    has_movie_word = re.search(MOVIE_WORDS, text, flags=re.IGNORECASE) is not None
    asks_to_recommend = re.search(RECOMMEND_WORDS, text, flags=re.IGNORECASE) is not None
    if genre or (has_movie_word and (asks_to_recommend or year)):
        return Intent(type=IntentType.RECOMMEND, genre=genre, year=year, limit=find_limit(text))

    # 4. About films, but with nothing to search on: the reply asks the user for more detail.
    if has_movie_word:
        return Intent(type=IntentType.UNCLEAR)

    # 5. Everything else.
    return Intent(type=IntentType.OUT_OF_SCOPE)