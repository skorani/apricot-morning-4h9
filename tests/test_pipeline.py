"""Tests for the whole flow: question in, reply out. No web server and no real LLM."""
from types import SimpleNamespace

from app.config import Settings
from app.intent import IntentType
from app.llm import CLARIFY_ANSWER, OUT_OF_SCOPE_ANSWER
from app.pipeline import answer_question


def settings(llm_enabled: bool = False) -> Settings:
    return Settings(db_path=":memory:", data_dir="data", llm_enabled=llm_enabled,
                    llm_base_url="http://test", llm_api_key="test", llm_model="test-model")


class FakeClient:
    """Returns the next reply from a list each time it is called."""

    def __init__(self, replies: list[str]):
        self.replies, self.calls = list(replies), 0
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls += 1
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=self.replies.pop(0)))])


def test_recommend_without_llm(conn):
    reply = answer_question("Recommend action movies from 2015", conn, settings())
    assert reply.intent.type == IntentType.RECOMMEND
    assert [m.title for m in reply.movies] == ["Mad Max: Fury Road"]
    assert reply.used_llm is False and "Mad Max: Fury Road" in reply.answer


def test_movie_info_with_llm(conn):
    client = FakeClient(["Inception is a 2010 film by Christopher Nolan."])
    reply = answer_question("Tell me about Inception", conn, settings(True), client)
    assert reply.used_llm is True and reply.answer.startswith("Inception is a 2010 film")
    assert reply.movies[0].directors == ["Christopher Nolan"]
    assert client.calls == 1


def test_out_of_scope_gets_a_fixed_answer(conn):
    reply = answer_question("What is the weather today?", conn, settings())
    assert reply.intent.type == IntentType.OUT_OF_SCOPE
    assert reply.movies == [] and reply.used_llm is False and reply.answer == OUT_OF_SCOPE_ANSWER


def test_nothing_found_for_2020_action(conn):
    reply = answer_question("Recommend action movies from 2020", conn, settings())
    assert reply.intent.year == 2020 and reply.movies == [] and "could not find" in reply.answer


def test_ambiguous_title_returns_candidates(conn):
    reply = answer_question("Tell me about Bat", conn, settings())
    assert [m.title for m in reply.movies] == ["Batman Begins", "Batman"]
    assert "Which one did you mean?" in reply.answer


def test_llm_rescues_a_question_the_rules_miss(conn):
    client = FakeClient(['{"type": "by_person", "person": "Christopher Nolan"}', "He directed Inception, Interstellar and Batman Begins."])
    reply = answer_question("What movies did Christopher Nolan direct?", conn, settings(True), client)
    assert reply.intent.type == IntentType.BY_PERSON
    assert [m.title for m in reply.movies] == ["Inception", "Interstellar", "Batman Begins"]
    assert reply.used_llm is True and client.calls == 2


def test_bad_llm_classification_stays_out_of_scope(conn):
    client = FakeClient(['{"type": "weather"}'])
    reply = answer_question("hello there", conn, settings(True), client)
    assert reply.intent.type == IntentType.OUT_OF_SCOPE and reply.answer == OUT_OF_SCOPE_ANSWER


def test_llm_picks_the_wrong_type_but_names_a_person(conn):
    """Found with the real model: it answered type 'recommend' with a person. We treat it as by_person."""
    client = FakeClient(['{"type": "recommend", "person": "Christopher Nolan"}', "He directed Inception and Interstellar."])
    reply = answer_question("What movies did Christopher Nolan direct?", conn, settings(True), client)
    assert reply.intent.type == IntentType.BY_PERSON
    assert [m.title for m in reply.movies] == ["Inception", "Interstellar", "Batman Begins"]


def test_ungrounded_llm_answer_is_not_returned(conn):
    client = FakeClient(["Christopher Nolan directed Memento."])
    reply = answer_question("Films directed by Christopher Nolan", conn, settings(True), client)
    assert reply.used_llm is False and "Memento" not in reply.answer and "Inception" in reply.answer


def test_unclear_film_question_gets_a_clarifying_reply(conn):
    reply = answer_question("a film about dreams", conn, settings())
    assert reply.intent.type == IntentType.UNCLEAR
    assert reply.movies == [] and reply.used_llm is False and reply.answer == CLARIFY_ANSWER


def test_llm_cannot_turn_a_film_question_into_out_of_scope(conn):
    client = FakeClient(['{"type": "out_of_scope"}'])
    reply = answer_question("a film about dreams", conn, settings(True), client)
    assert reply.intent.type == IntentType.UNCLEAR and reply.answer == CLARIFY_ANSWER


def test_llm_without_a_title_gets_a_clarifying_reply(conn):
    client = FakeClient(['{"type": "movie_info", "title": null, "genre": "Adventure"}'])
    reply = answer_question("that one with the ship that sinks", conn, settings(True), client)
    assert reply.intent.type == IntentType.UNCLEAR and reply.answer == CLARIFY_ANSWER and client.calls == 1


def test_llm_reply_with_a_trailing_comma_is_still_used(conn):
    client = FakeClient(['{ "type": "recommend", "person": "Leonardo DiCaprio", }', "He stars in Inception."])
    reply = answer_question("anything with Leonardo DiCaprio", conn, settings(True), client)
    assert reply.intent.type == IntentType.BY_PERSON
    assert [m.title for m in reply.movies] == ["Inception"] and reply.used_llm is True
