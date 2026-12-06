"""Load the TMDB 5000 CSV files into the SQLite database."""
import csv
import json
import logging
import sqlite3
from pathlib import Path

from app.config import get_settings
from app.db import get_connection, init_db

logger = logging.getLogger(__name__)

MAX_CAST = 5
csv.field_size_limit(10_000_000)  # some crew lists are longer than the default limit


def parse_year(release_date: str) -> int | None:
    """Return the year from a date such as '2010-07-16', or None if it is missing."""
    if release_date and release_date[:4].isdigit():
        return int(release_date[:4])
    return None


def load_movies(conn: sqlite3.Connection, csv_path: Path) -> int:
    """Load films, ratings and genres. Return the number of films loaded."""
    count = 0
    with open(csv_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            movie_id = int(row["id"])
            conn.execute(
                "INSERT OR IGNORE INTO movies (id, title, year, overview) VALUES (?, ?, ?, ?)",
                (movie_id, row["title"], parse_year(row["release_date"]), row["overview"] or None),
            )
            conn.execute(
                "INSERT OR IGNORE INTO ratings (movie_id, vote_average, vote_count) VALUES (?, ?, ?)",
                (movie_id, float(row["vote_average"] or 0), int(row["vote_count"] or 0)),
            )
            for genre in json.loads(row["genres"] or "[]"):
                conn.execute(
                    "INSERT OR IGNORE INTO genres (id, name) VALUES (?, ?)",
                    (genre["id"], genre["name"]),
                )
                conn.execute(
                    "INSERT OR IGNORE INTO movie_genres (movie_id, genre_id) VALUES (?, ?)",
                    (movie_id, genre["id"]),
                )
            count += 1
    return count


def load_credits(conn: sqlite3.Connection, csv_path: Path) -> int:
    """Load the first cast members and the directors. Return the number of films processed."""
    known_movies = {row[0] for row in conn.execute("SELECT id FROM movies")}
    count = 0
    with open(csv_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            movie_id = int(row["movie_id"])
            if movie_id not in known_movies:
                logger.warning("Skipping credits for unknown film id %s", movie_id)
                continue
            cast = sorted(json.loads(row["cast"] or "[]"), key=lambda member: member["order"])
            for member in cast[:MAX_CAST]:
                conn.execute(
                    "INSERT OR IGNORE INTO people (id, name) VALUES (?, ?)",
                    (member["id"], member["name"]),
                )
                conn.execute(
                    "INSERT OR IGNORE INTO movie_cast (movie_id, person_id, character_name, cast_order) "
                    "VALUES (?, ?, ?, ?)",
                    (movie_id, member["id"], member.get("character"), member["order"]),
                )
            for member in json.loads(row["crew"] or "[]"):
                if member.get("job") == "Director":
                    conn.execute(
                        "INSERT OR IGNORE INTO people (id, name) VALUES (?, ?)",
                        (member["id"], member["name"]),
                    )
                    conn.execute(
                        "INSERT OR IGNORE INTO movie_directors (movie_id, person_id) VALUES (?, ?)",
                        (movie_id, member["id"]),
                    )
            count += 1
    return count


def main() -> None:
    """Rebuild the database from the two CSV files."""
    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    data_dir = Path(settings.data_dir)
    db_path = Path(settings.db_path)

    if db_path.exists():
        db_path.unlink()  # start clean so a second run gives the same result

    conn = get_connection(str(db_path))
    try:
        init_db(conn)
        with conn:  # one transaction: everything is saved, or nothing is
            movies = load_movies(conn, data_dir / "tmdb_5000_movies.csv")
            credits = load_credits(conn, data_dir / "tmdb_5000_credits.csv")
        first, last = conn.execute("SELECT MIN(year), MAX(year) FROM movies").fetchone()
        logger.info("Loaded %s films and credits for %s films", movies, credits)
        logger.info("Release years run from %s to %s", first, last)
    finally:
        conn.close()


if __name__ == "__main__":
    main()