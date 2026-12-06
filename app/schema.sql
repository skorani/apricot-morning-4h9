-- Tables for the film database. init_db() in app/db.py runs this file.

-- One row per film.
CREATE TABLE IF NOT EXISTS movies (
    id       INTEGER PRIMARY KEY,  -- the TMDB film id
    title    TEXT NOT NULL,
    year     INTEGER,
    overview TEXT
);

-- One row per film: its average score and how many people voted.
CREATE TABLE IF NOT EXISTS ratings (
    movie_id     INTEGER PRIMARY KEY REFERENCES movies (id),
    vote_average REAL NOT NULL,
    vote_count   INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS genres (
    id   INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS movie_genres (
    movie_id INTEGER NOT NULL REFERENCES movies (id),
    genre_id INTEGER NOT NULL REFERENCES genres (id),
    PRIMARY KEY (movie_id, genre_id)
);

-- Directors and actors share one table.
CREATE TABLE IF NOT EXISTS people (
    id   INTEGER PRIMARY KEY,  -- the TMDB person id
    name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS movie_directors (
    movie_id  INTEGER NOT NULL REFERENCES movies (id),
    person_id INTEGER NOT NULL REFERENCES people (id),
    PRIMARY KEY (movie_id, person_id)
);

CREATE TABLE IF NOT EXISTS movie_cast (
    movie_id       INTEGER NOT NULL REFERENCES movies (id),
    person_id      INTEGER NOT NULL REFERENCES people (id),
    character_name TEXT,
    cast_order     INTEGER NOT NULL,  -- 0 is the lead role
    PRIMARY KEY (movie_id, person_id)
);

-- Indexes for the lookups in app/retrieval.py.
CREATE INDEX IF NOT EXISTS idx_movies_title ON movies (title COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_movies_year ON movies (year);
CREATE INDEX IF NOT EXISTS idx_movie_genres_genre ON movie_genres (genre_id);
CREATE INDEX IF NOT EXISTS idx_movie_directors_person ON movie_directors (person_id);
CREATE INDEX IF NOT EXISTS idx_movie_cast_person ON movie_cast (person_id);
