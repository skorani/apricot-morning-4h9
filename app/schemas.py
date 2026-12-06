"""Request and response models for the API."""
from pydantic import BaseModel, ConfigDict, Field

from app.intent import Intent


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    question: str = Field(min_length=1, max_length=500, examples=["Recommend action movies from 2015"])


class MovieOut(BaseModel):
    id: int
    title: str
    year: int | None = None
    overview: str | None = None
    genres: list[str] = []
    directors: list[str] = []
    cast: list[str] = []
    rating: float | None = None
    votes: int | None = None


class ChatResponse(BaseModel):
    answer: str
    intent: Intent
    movies: list[MovieOut]
    used_llm: bool