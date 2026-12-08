"""Tests for the LLM step. A fake client is used, so no network or model is needed."""
from types import SimpleNamespace

from app.config import Settings
from app.intent import Intent, IntentType
from app.llm import CLARIFY_ANSWER, OUT_OF_SCOPE_ANSWER, classify_intent, generate_answer, template_answer

GENRES = ["Action", "Comedy", "Science Fiction"]
MOVIE = {
    "id": 1, "title": "Inception", "year": 2010, "overview": "A thief steals secrets through dreams.",
    "genres": ["Action", "Science Fiction"], "directors": ["Christopher Nolan"],
    "cast": ["Leonardo DiCaprio", "Tom Hardy"], "rating": 8.1, "votes": 13000,
}


def settings(llm_enabled: bool = True) -> Settings:
    return Settings(db_path=":memory:", data_dir="data", llm_enabled=llm_enabled,
                    llm_base_url="http://test", llm_api_key="test", llm_model="test-model")


class FakeClient:
    """Stands in for the OpenAI client: returns a fixed reply, or raises an error."""

    def __init__(self, reply: str | None = None, error: Exception | None = None):
        self.reply, self.error, self.calls = reply, error, []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=self.reply))])


def test_template_for_one_film():
    answer = template_answer(Intent(type=IntentType.MOVIE_INFO, title="Inception"), [MOVIE])
    assert answer.startswith("Inception (2010), directed by Christopher Nolan, rated 8.1/10.")
    assert "Leonardo DiCaprio" in answer and "dreams" in answer


def test_template_for_a_list():
    answer = template_answer(Intent(type=IntentType.RECOMMEND, genre="Action"), [MOVIE, MOVIE])
    assert answer.startswith("Here is what I found:") and answer.count("- Inception") == 2


def test_template_asks_which_film_when_several_match():
    answer = template_answer(Intent(type=IntentType.MOVIE_INFO, title="Bat"), [MOVIE, MOVIE])
    assert "Which one did you mean?" in answer


def test_template_when_nothing_is_found():
    assert "could not find" in template_answer(Intent(type=IntentType.RECOMMEND, genre="Action", year=2020), [])


def test_llm_writes_the_answer():
    client = FakeClient(reply="  Inception is a great pick.  ")
    answer, used_llm = generate_answer("Tell me about Inception", Intent(type=IntentType.MOVIE_INFO, title="Inception"),
                                       [MOVIE], settings(), client)
    assert (answer, used_llm) == ("Inception is a great pick.", True)
    sent = client.calls[0]["messages"][1]["content"]
    assert "Tell me about Inception" in sent and "Christopher Nolan" in sent and '"votes"' not in sent


def test_falls_back_when_the_llm_fails():
    client = FakeClient(error=RuntimeError("connection refused"))
    answer, used_llm = generate_answer("q", Intent(type=IntentType.MOVIE_INFO, title="Inception"), [MOVIE], settings(), client)
    assert used_llm is False and answer.startswith("Inception (2010)")


def test_falls_back_when_the_llm_returns_nothing():
    answer, used_llm = generate_answer("q", Intent(type=IntentType.MOVIE_INFO, title="Inception"), [MOVIE], settings(),
                                       FakeClient(reply="   "))
    assert used_llm is False and answer.startswith("Inception (2010)")


def test_no_llm_call_when_disabled_out_of_scope_or_empty():
    client = FakeClient(reply="should not be used")
    assert generate_answer("q", Intent(type=IntentType.MOVIE_INFO, title="x"), [MOVIE], settings(False), client)[1] is False
    assert generate_answer("weather?", Intent(type=IntentType.OUT_OF_SCOPE), [], settings(), client) == (OUT_OF_SCOPE_ANSWER, False)
    assert generate_answer("q", Intent(type=IntentType.RECOMMEND, year=2020), [], settings(), client)[1] is False
    assert client.calls == []


def test_classify_accepts_valid_json_even_with_text_around_it():
    reply = 'Sure! ```json\n{"type": "by_person", "title": null, "genre": null, "year": null, "person": "Christopher Nolan"}\n```'
    intent = classify_intent("What movies did Christopher Nolan direct?", GENRES, settings(), FakeClient(reply=reply))
    assert intent.type == IntentType.BY_PERSON and intent.person == "Christopher Nolan"


def test_classify_rejects_bad_output():
    for reply in ['{"type": "weather"}', "I cannot help", '{"type": "recommend", "year": "soon"}', ""]:
        assert classify_intent("q", GENRES, settings(), FakeClient(reply=reply)) is None


def test_classify_accepts_a_trailing_comma():
    """Found with the real model: it wrote '"person": "Nolan", }', which is not valid JSON."""
    intent = classify_intent("nolan stuff", GENRES, settings(), FakeClient(reply='{ "type": "recommend", "person": "Nolan", }'))
    assert intent.type == IntentType.BY_PERSON and intent.person == "Nolan"


def test_classify_without_a_title_or_a_name_is_unclear():
    for reply in ['{"type": "movie_info", "title": null}', '{"type": "by_person"}']:
        assert classify_intent("q", GENRES, settings(), FakeClient(reply=reply)).type == IntentType.UNCLEAR


def test_template_asks_for_more_detail_when_unclear():
    assert template_answer(Intent(type=IntentType.UNCLEAR), []) == CLARIFY_ANSWER


def test_classify_drops_an_unknown_genre():
    intent = classify_intent("q", GENRES, settings(), FakeClient(reply='{"type": "recommend", "genre": "Cooking"}'))
    assert intent.type == IntentType.RECOMMEND and intent.genre is None


def test_classify_returns_none_on_error_or_when_disabled():
    assert classify_intent("q", GENRES, settings(), FakeClient(error=TimeoutError())) is None
    client = FakeClient(reply='{"type": "recommend"}')
    assert classify_intent("q", GENRES, settings(False), client) is None and client.calls == []


def test_classify_treats_a_person_without_a_title_as_by_person():
    reply = '{"type": "recommend", "title": null, "genre": null, "year": null, "person": "Christopher Nolan"}'
    intent = classify_intent("What movies did Christopher Nolan direct?", GENRES, settings(), FakeClient(reply=reply))
    assert intent.type == IntentType.BY_PERSON and intent.person == "Christopher Nolan"


def test_answer_that_mentions_no_retrieved_film_is_replaced_by_the_template():
    client = FakeClient(reply='Christopher Nolan directed "Memento" and "The Prestige".')
    answer, used_llm = generate_answer("What did Nolan direct?", Intent(type=IntentType.BY_PERSON, person="Nolan"),
                                       [MOVIE], settings(), client)
    assert used_llm is False and "Inception" in answer and "Memento" not in answer