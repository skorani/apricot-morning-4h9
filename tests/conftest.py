"""Shared test fixtures: a small in-memory database with a few films."""
import pytest

from app.db import get_connection, init_db

MOVIES = [
    # id, title, year, overview, rating, votes, genres, directors, cast
    (1, "Inception", 2010, "A thief steals secrets through dreams.", 8.1, 13000,
     ["Action", "Science Fiction"], ["Christopher Nolan"], ["Leonardo DiCaprio", "Tom Hardy"]),
    (2, "Interstellar", 2014, "Explorers travel through a wormhole.", 8.1, 10000,
     ["Drama", "Science Fiction"], ["Christopher Nolan"], ["Matthew McConaughey"]),
    (3, "Mad Max: Fury Road", 2015, "A chase across the desert.", 7.2, 9000,
     ["Action"], ["George Miller"], ["Tom Hardy", "Charlize Theron"]),
    (4, "Batman", 1989, "The Dark Knight of Gotham.", 7.0, 2000,
     ["Action"], ["Tim Burton"], ["Michael Keaton"]),
    (5, "Batman Begins", 2005, "How Bruce Wayne became Batman.", 7.5, 7000,
     ["Action", "Drama"], ["Christopher Nolan"], ["Christian Bale"]),
    (6, "Tiny Film", 2015, "Almost nobody voted.", 10.0, 3,
     ["Action"], ["Nobody Known"], ["Somebody Else"]),
    (7, "100% Wolf", 2020, None, 6.0, 80,
     ["Animation"], ["Alexs Stadermann"], ["Jai Courtney"]),
]


@pytest.fixture
def conn():
    """An in-memory database that is filled before each test and thrown away after it."""
    connection = get_connection(":memory:")
    init_db(connection)
    genre_ids: dict[str, int] = {}
    person_ids: dict[str, int] = {}
    for movie_id, title, year, overview, rating, votes, genres, directors, cast in MOVIES:
        connection.execute("INSERT INTO movies VALUES (?, ?, ?, ?)", (movie_id, title, year, overview))
        connection.execute("INSERT INTO ratings VALUES (?, ?, ?)", (movie_id, rating, votes))
        for name in genres:
            if name not in genre_ids:
                genre_ids[name] = len(genre_ids) + 1
                connection.execute("INSERT INTO genres VALUES (?, ?)", (genre_ids[name], name))
            connection.execute("INSERT INTO movie_genres VALUES (?, ?)", (movie_id, genre_ids[name]))
        for name in directors:
            if name not in person_ids:
                person_ids[name] = len(person_ids) + 1
                connection.execute("INSERT INTO people VALUES (?, ?)", (person_ids[name], name))
            connection.execute("INSERT INTO movie_directors VALUES (?, ?)", (movie_id, person_ids[name]))
        for order, name in enumerate(cast):
            if name not in person_ids:
                person_ids[name] = len(person_ids) + 1
                connection.execute("INSERT INTO people VALUES (?, ?)", (person_ids[name], name))
            connection.execute("INSERT INTO movie_cast VALUES (?, ?, ?, ?)", (movie_id, person_ids[name], None, order))
    connection.commit()
    yield connection
    connection.close()