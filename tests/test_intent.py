"""Tests for the rule-based intent parser."""
import pytest

from app.intent import IntentType, parse_intent

GENRES = ["Action", "Comedy", "Drama", "Horror", "Romance", "Science Fiction", "Thriller", "Animation",
          "Documentary", "War", "History", "Family"]


@pytest.mark.parametrize(
    "question, expected_title",
    [
        ("Tell me about Inception", "Inception"),
        ("tell me about inception?", "inception"),
        ('Tell me about "The Dark Knight"', "The Dark Knight"),
        ("What is The Matrix about?", "The Matrix"),
        ("Who directed Titanic?", "Titanic"),
        ("Plot of Avatar", "Avatar"),
        ("Tell me about the movie Gladiator", "Gladiator"),
        ("When was Jaws released?", "Jaws"),
        ("Tell me about Star Wars", "Star Wars"),
    ],
)
def test_movie_info(question, expected_title):
    intent = parse_intent(question, GENRES)
    assert intent.type == IntentType.MOVIE_INFO
    assert intent.title == expected_title


@pytest.mark.parametrize(
    "question, genre, year",
    [
        ("Recommend action movies from 2020", "Action", 2020),
        ("recommend some comedies", "Comedy", None),
        ("Best sci-fi films of 2014", "Science Fiction", 2014),
        ("Suggest a good thriller", "Thriller", None),
        ("Any horror movies from 1999?", "Horror", 1999),
        ("What are the best movies?", None, None),
        ("Best movies in history", None, None),
        ("movies from 2015", None, 2015),
        ("Tell me about action movies from 2015", "Action", 2015),
    ],
)
def test_recommend(question, genre, year):
    intent = parse_intent(question, GENRES)
    assert intent.type == IntentType.RECOMMEND
    assert intent.genre == genre
    assert intent.year == year


@pytest.mark.parametrize(
    "question, person",
    [
        ("Films directed by Christopher Nolan", "Christopher Nolan"),
        ("movies directed by christopher nolan?", "christopher nolan"),
        ("Movies starring Tom Hanks", "Tom Hanks"),
        ("Movies with Leonardo DiCaprio", "Leonardo DiCaprio"),
        ("Films by Quentin Tarantino from 1994", "Quentin Tarantino"),
    ],
)
def test_by_person(question, person):
    intent = parse_intent(question, GENRES)
    assert intent.type == IntentType.BY_PERSON
    assert intent.person == person


@pytest.mark.parametrize(
    "question",
    ["What is the weather today?", "", "   ", "Write me a poem", "How do I cook rice?", "hello"],
)
def test_out_of_scope(question):
    assert parse_intent(question, GENRES).type == IntentType.OUT_OF_SCOPE


@pytest.mark.parametrize("question", ["a film about dreams", "movies with high ratings", "What movies did he make?"])
def test_film_question_with_nothing_to_search_is_unclear(question):
    assert parse_intent(question, GENRES).type == IntentType.UNCLEAR


def test_limit_is_read_and_capped():
    assert parse_intent("Top 3 action movies", GENRES).limit == 3
    assert parse_intent("Top 99 action movies", GENRES).limit == 20
    assert parse_intent("Best action movies", GENRES).limit == 5


def test_movies_with_a_description_is_not_a_person():
    intent = parse_intent("movies with high ratings", GENRES)
    assert intent.type != IntentType.BY_PERSON


def test_year_is_kept_for_a_person():
    assert parse_intent("Films by Quentin Tarantino from 1994", GENRES).year == 1994