"""Find films in the database with fixed, parameterised queries."""
import sqlite3

from app.intent import Intent, IntentType

MIN_VOTES = 50  # when ranking by rating, ignore films with very few votes


def escape_like(text: str) -> str:
    """Make % and _ in user text behave as normal characters inside LIKE."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_genres(conn: sqlite3.Connection) -> list[str]:
    """Return every genre name in the database."""
    return [row["name"] for row in conn.execute("SELECT name FROM genres ORDER BY name")]

def year_range(conn: sqlite3.Connection) -> tuple[int, int] | None:
    """Return the first and the last release year in the database, or None if it has no years."""
    first, last = conn.execute("SELECT MIN(year), MAX(year) FROM movies").fetchone()
    return (first, last) if first is not None else None

def find_movies_by_title(conn: sqlite3.Connection, title: str, limit: int = 5) -> list[int]:
    """Return ids of films with this exact title, or else titles that contain it."""
    exact = conn.execute(
        "SELECT id FROM movies WHERE title = ? COLLATE NOCASE ORDER BY year DESC LIMIT ?",
        (title, limit),
    ).fetchall()
    if exact:
        return [row["id"] for row in exact]
    partial = conn.execute(
        "SELECT m.id FROM movies m LEFT JOIN ratings r ON r.movie_id = m.id "
        "WHERE m.title LIKE ? ESCAPE '\\' ORDER BY r.vote_count DESC LIMIT ?",
        (f"%{escape_like(title)}%", limit),
    ).fetchall()
    return [row["id"] for row in partial]


def recommend_movies(conn: sqlite3.Connection, genre: str | None, year: int | None, limit: int = 5) -> list[int]:
    """Return ids of the best-rated films, optionally filtered by genre and year."""
    sql = "SELECT m.id FROM movies m JOIN ratings r ON r.movie_id = m.id"
    conditions = ["r.vote_count >= ?"]
    params: list = [MIN_VOTES]
    if genre:
        sql += " JOIN movie_genres mg ON mg.movie_id = m.id JOIN genres g ON g.id = mg.genre_id"
        conditions.append("g.name = ? COLLATE NOCASE")
        params.append(genre)
    if year:
        conditions.append("m.year = ?")
        params.append(year)
    sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY r.vote_average DESC, r.vote_count DESC LIMIT ?"
    params.append(limit)
    return [row["id"] for row in conn.execute(sql, params)]


def movies_by_person(conn: sqlite3.Connection, name: str, year: int | None = None, limit: int = 5) -> list[int]:
    """Return ids of films where this person is a director or in the cast, best known first."""
    pattern = f"%{escape_like(name)}%"
    sql = (
        "SELECT m.id FROM movies m LEFT JOIN ratings r ON r.movie_id = m.id "
        "WHERE m.id IN ("
        "  SELECT d.movie_id FROM movie_directors d JOIN people p ON p.id = d.person_id "
        "  WHERE p.name LIKE ? ESCAPE '\\'"
        "  UNION"
        "  SELECT c.movie_id FROM movie_cast c JOIN people p ON p.id = c.person_id "
        "  WHERE p.name LIKE ? ESCAPE '\\'"
        ")"
    )
    params: list = [pattern, pattern]
    if year:
        sql += " AND m.year = ?"
        params.append(year)
    sql += " ORDER BY r.vote_count DESC LIMIT ?"
    params.append(limit)
    return [row["id"] for row in conn.execute(sql, params)]


def get_movie_details(conn: sqlite3.Connection, movie_ids: list[int]) -> list[dict]:
    """Build the full record for each film: basics, genres, directors, cast and rating."""
    movies = []
    for movie_id in movie_ids:
        row = conn.execute(
            "SELECT m.id, m.title, m.year, m.overview, r.vote_average, r.vote_count "
            "FROM movies m LEFT JOIN ratings r ON r.movie_id = m.id WHERE m.id = ?",
            (movie_id,),
        ).fetchone()
        if row is None:
            continue
        genres = conn.execute(
            "SELECT g.name FROM genres g JOIN movie_genres mg ON mg.genre_id = g.id "
            "WHERE mg.movie_id = ? ORDER BY g.name",
            (movie_id,),
        ).fetchall()
        directors = conn.execute(
            "SELECT p.name FROM people p JOIN movie_directors d ON d.person_id = p.id "
            "WHERE d.movie_id = ? ORDER BY p.name",
            (movie_id,),
        ).fetchall()
        cast = conn.execute(
            "SELECT p.name FROM people p JOIN movie_cast c ON c.person_id = p.id "
            "WHERE c.movie_id = ? ORDER BY c.cast_order",
            (movie_id,),
        ).fetchall()
        movies.append(
            {
                "id": row["id"],
                "title": row["title"],
                "year": row["year"],
                "overview": row["overview"],
                "genres": [g["name"] for g in genres],
                "directors": [d["name"] for d in directors],
                "cast": [c["name"] for c in cast],
                "rating": row["vote_average"],
                "votes": row["vote_count"],
            }
        )
    return movies


def retrieve(conn: sqlite3.Connection, intent: Intent) -> list[dict]:
    """Run the query that matches the intent and return the films found."""
    if intent.type == IntentType.MOVIE_INFO and intent.title:
        movie_ids = find_movies_by_title(conn, intent.title, intent.limit)
    elif intent.type == IntentType.RECOMMEND:
        movie_ids = recommend_movies(conn, intent.genre, intent.year, intent.limit)
    elif intent.type == IntentType.BY_PERSON and intent.person:
        movie_ids = movies_by_person(conn, intent.person, intent.year, intent.limit)
    else:
        movie_ids = []
    return get_movie_details(conn, movie_ids)