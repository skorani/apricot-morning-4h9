"""Tests for the small helpers of the evaluation script. The script itself needs the real LLM."""
from app.evaluate import answer_source, films_named, intent_is_correct
from app.intent import Intent, IntentType
from app.schemas import ChatResponse, MovieOut

INCEPTION = MovieOut(id=1, title="Inception")
INTERSTELLAR = MovieOut(id=2, title="Interstellar")


def reply(answer: str, intent_type: IntentType, movies: list[MovieOut], used_llm: bool) -> ChatResponse:
    return ChatResponse(answer=answer, intent=Intent(type=intent_type), movies=movies, used_llm=used_llm)


def test_intent_is_correct_ignores_upper_and_lower_case():
    case = {"question": "films by nolan", "type": "by_person", "person": "Christopher Nolan"}
    assert intent_is_correct(Intent(type=IntentType.BY_PERSON, person="christopher nolan"), case)
    assert not intent_is_correct(Intent(type=IntentType.RECOMMEND, person="Christopher Nolan"), case)
    assert not intent_is_correct(Intent(type=IntentType.BY_PERSON, person="Christopher Nolan", year=2010), case)


def test_answer_source_tells_llm_fixed_and_fallback_apart():
    assert answer_source(reply("Inception is great.", IntentType.MOVIE_INFO, [INCEPTION], True), True) == "llm"
    assert answer_source(reply("I can only help with films.", IntentType.OUT_OF_SCOPE, [], False), True) == "fixed"
    assert answer_source(reply("I could not find any films.", IntentType.RECOMMEND, [], False), True) == "fixed"
    assert answer_source(reply("Inception (2010)", IntentType.MOVIE_INFO, [INCEPTION], False), False) == "fixed"
    assert answer_source(reply("Inception (2010)", IntentType.MOVIE_INFO, [INCEPTION], False), True) == "fallback"


def test_films_named_counts_the_retrieved_films_in_the_answer():
    both = reply("Try INCEPTION first.", IntentType.RECOMMEND, [INCEPTION, INTERSTELLAR], True)
    assert films_named(both) == 1