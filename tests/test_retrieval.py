"""Tests for the database queries."""
from app.intent import Intent, IntentType
from app.retrieval import (
    find_movies_by_title,
    get_movie_details,
    list_genres,
    movies_by_person,
    recommend_movies,
    retrieve,
)


def titles(conn, movie_ids):
    return [movie["title"] for movie in get_movie_details(conn, movie_ids)]


def test_list_genres(conn):
    assert list_genres(conn) == ["Action", "Animation", "Drama", "Science Fiction"]


def test_title_exact_match_ignores_case(conn):
    assert titles(conn, find_movies_by_title(conn, "inception")) == ["Inception"]


def test_exact_title_wins_over_partial(conn):
    assert titles(conn, find_movies_by_title(conn, "Batman")) == ["Batman"]


def test_partial_title_returns_candidates_most_voted_first(conn):
    assert titles(conn, find_movies_by_title(conn, "Bat")) == ["Batman Begins", "Batman"]


def test_title_not_found(conn):
    assert find_movies_by_title(conn, "No Such Film") == []


def test_percent_sign_is_not_a_wildcard(conn):
    assert titles(conn, find_movies_by_title(conn, "100%")) == ["100% Wolf"]
    assert find_movies_by_title(conn, "%") == [7]


def test_recommend_by_genre_and_year(conn):
    assert titles(conn, recommend_movies(conn, "Action", 2015)) == ["Mad Max: Fury Road"]


def test_recommend_ignores_films_with_few_votes(conn):
    assert "Tiny Film" not in titles(conn, recommend_movies(conn, "Action", None))


def test_recommend_orders_by_rating_then_votes(conn):
    assert titles(conn, recommend_movies(conn, "Science Fiction", None)) == ["Inception", "Interstellar"]


def test_recommend_nothing_for_a_year_without_films(conn):
    assert recommend_movies(conn, "Action", 2020) == []


def test_recommend_respects_limit(conn):
    assert len(recommend_movies(conn, None, None, limit=2)) == 2


def test_person_as_director(conn):
    assert titles(conn, movies_by_person(conn, "Christopher Nolan")) == ["Inception", "Interstellar", "Batman Begins"]


def test_person_as_actor_and_partial_name(conn):
    assert titles(conn, movies_by_person(conn, "hardy")) == ["Inception", "Mad Max: Fury Road"]


def test_person_with_year(conn):
    assert titles(conn, movies_by_person(conn, "Christopher Nolan", year=2014)) == ["Interstellar"]


def test_details_are_complete(conn):
    movie = get_movie_details(conn, [1])[0]
    assert movie == {
        "id": 1,
        "title": "Inception",
        "year": 2010,
        "overview": "A thief steals secrets through dreams.",
        "genres": ["Action", "Science Fiction"],
        "directors": ["Christopher Nolan"],
        "cast": ["Leonardo DiCaprio", "Tom Hardy"],
        "rating": 8.1,
        "votes": 13000,
    }


def test_retrieve_follows_the_intent(conn):
    info = retrieve(conn, Intent(type=IntentType.MOVIE_INFO, title="Inception"))
    assert [m["title"] for m in info] == ["Inception"]
    assert retrieve(conn, Intent(type=IntentType.OUT_OF_SCOPE)) == []