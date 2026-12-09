"""Tests for the reply when nothing is found: it names the years the data covers."""
from app.config import Settings
from app.intent import Intent, IntentType
from app.llm import template_answer
from app.pipeline import answer_question
from app.retrieval import year_range

SETTINGS = Settings(db_path=":memory:", data_dir="data", llm_enabled=False,
                    llm_base_url="http://test", llm_api_key="test", llm_model="test-model")


def test_year_range_returns_the_first_and_the_last_year(conn):
    assert year_range(conn) == (1989, 2020)


def test_year_range_is_none_when_no_film_has_a_year(conn):
    conn.execute("UPDATE movies SET year = NULL")
    assert year_range(conn) is None


def test_a_year_outside_the_data_is_explained():
    answer = template_answer(Intent(type=IntentType.RECOMMEND, genre="Action", year=2031), [], (1989, 2020))
    assert "could not find any films from 2031" in answer and "from 1989 to 2020" in answer


def test_a_year_inside_the_data_keeps_the_general_reply():
    answer = template_answer(Intent(type=IntentType.RECOMMEND, genre="Action", year=2020), [], (1989, 2020))
    assert "that match your question" in answer


def test_pipeline_explains_a_year_outside_the_data(conn):
    reply = answer_question("Recommend action movies from 2031", conn, SETTINGS)
    assert reply.movies == [] and reply.used_llm is False
    assert "My data covers films released from 1989 to 2020" in reply.answer