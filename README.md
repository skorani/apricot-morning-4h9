# Movie question-answering API

A small REST API for a virtual agent that answers questions about films.
It finds the facts in a local SQLite database and uses an open-source LLM
to word the answer.

## Requirements

- Python 3.11 or later (built and tested on 3.12)
- Optional, for LLM-written answers: [llama.cpp](https://github.com/ggml-org/llama.cpp)
  (`llama-server`), or any other OpenAI-compatible endpoint

The API also runs with no LLM at all. In that case it answers with plain templates.

## Setup

1. Create a virtual environment and install the dependencies:

   ```bash
   python -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. Download the TMDB 5000 dataset into `data/`:

   ```bash
   python -m app.download_data
   ```

   If Kaggle asks for a login, download the
   [TMDB 5000 Movie Dataset](https://www.kaggle.com/datasets/tmdb/tmdb-movie-metadata)
   by hand and put `tmdb_5000_movies.csv` and `tmdb_5000_credits.csv` in `data/`.

3. Load the data into SQLite:

   ```bash
   python -m app.ingest
   ```

   Expected output:

   ```
   Loaded 4803 films and credits for 4803 films
   Release years run from 1916 to 2017
   ```

4. Create your settings file:

   ```bash
   cp .env.example .env
   ```

5. Optional: start a local LLM. The first run downloads the model (about 2 GB):

   ```bash
   llama-server -hf Qwen/Qwen2.5-3B-Instruct-GGUF:Q4_K_M --port 8080
   ```

   To skip this step, set `LLM_ENABLED=false` in `.env`.

## Run

```bash
uvicorn app.main:app --env-file .env
```

The API is now at `http://127.0.0.1:8000`.
Interactive documentation is at `http://127.0.0.1:8000/docs`.

## Usage

| Method | Path      | Purpose                                          |
| ------ | --------- | ------------------------------------------------ |
| POST   | `/chat`   | Ask one question about films                     |
| GET    | `/health` | Check that the API and the database are in place |

Ask a question:

```bash
curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"question": "Tell me about Inception"}'
```

The reply has four fields:

| Field      | Meaning                                              |
| ---------- | ---------------------------------------------------- |
| `answer`   | The text for the user                                |
| `intent`   | What the API understood the question to be           |
| `movies`   | The database rows the answer was built from          |
| `used_llm` | `true` if the LLM wrote the answer, `false` if a template did |

## Configuration

All settings are read from environment variables. Every one has a working default.

| Variable       | Default                                 | Meaning                             |
| -------------- | --------------------------------------- | ----------------------------------- |
| `DB_PATH`      | `data/movies.db`                        | Location of the SQLite file         |
| `DATA_DIR`     | `data`                                  | Folder holding the CSV files        |
| `LLM_ENABLED`  | `true`                                  | Set to `false` to use templates only |
| `LLM_BASE_URL` | `http://localhost:8080/v1`              | Any OpenAI-compatible endpoint      |
| `LLM_API_KEY`  | `local`                                 | Key for the endpoint, if it needs one |
| `LLM_MODEL`    | `Qwen/Qwen2.5-3B-Instruct-GGUF:Q4_K_M`  | Model name at that endpoint         |

The `openai` package is used only as a client library. By default it talks to
the local model, and no request is sent to OpenAI.

## Tests

```bash
pytest
```

The tests use a small in-memory database and a fake LLM client, so they need
no model and no network.

## Sample requests and responses

In these samples the `movies` list is shortened to titles. In a real reply each
entry is a full record: id, title, year, overview, genres, directors, cast,
rating and votes. The wording of LLM answers varies slightly between runs.

### 1. A recommendation by genre and year

```bash
curl -X POST http://127.0.0.1:8000/chat -H "Content-Type: application/json" \
  -d '{"question": "Recommend action movies from 2015"}'
```

```json
{
  "answer": "Recommended action movies from 2015: \n- Furious 7 (2015) directed by James Wan, starring Vin Diesel, Paul Walker, Dwayne Johnson, Michelle Rodriguez, Tyrese Gibson, 7.3/10. A family of criminals is pursued by a lethal assassin.\n- Mad Max: Fury Road (2015) directed by George Miller, starring Tom Hardy, Charlize Theron, Nicholas Hoult, Hugh Keays-Byrne, Josh Helman, 7.2/10. A post-apocalyptic tale of survival and rebellion.\n- Avengers: Age of Ultron (2015) directed by Joss Whedon, starring Robert Downey Jr., Chris Hemsworth, Mark Ruffalo, Chris Evans, Scarlett Johansson, 7.3/10. Heroes fight against a new villainous threat.\nWould you like to know more about any of these movies?",
  "intent": {"type": "recommend", "title": null, "genre": "Action", "year": 2015, "person": null, "limit": 5},
  "movies": ["Baahubali: The Beginning", "Avengers: Age of Ultron", "Furious 7", "Southpaw", "Mad Max: Fury Road"],
  "used_llm": true
}
```

### 2. A question the rules do not cover

The rule-based parser has no pattern for this phrasing, so the LLM classifies it.
Its output is validated before any query runs.

```bash
curl -X POST http://127.0.0.1:8000/chat -H "Content-Type: application/json" \
  -d '{"question": "What movies did Christopher Nolan direct?"}'
```

```json
{
  "answer": "Christopher Nolan directed Inception, The Dark Knight, Interstellar, The Dark Knight Rises, and Batman Begins.",
  "intent": {"type": "by_person", "title": null, "genre": null, "year": null, "person": "Christopher Nolan", "limit": 5},
  "movies": ["Inception", "The Dark Knight", "Interstellar", "The Dark Knight Rises", "Batman Begins"],
  "used_llm": true
}
```

### 3. Nothing found

The dataset ends in 2017, so this question has no matches. The LLM is not called,
so it cannot invent films.

```bash
curl -X POST http://127.0.0.1:8000/chat -H "Content-Type: application/json" \
  -d '{"question": "Recommend action movies from 2020"}'
```

```json
{
  "answer": "I could not find any films in my data that match your question. Would you like to try another one?",
  "intent": {"type": "recommend", "title": null, "genre": "Action", "year": 2020, "person": null, "limit": 5},
  "movies": [],
  "used_llm": false
}
```

### 4. Out of scope

```bash
curl -X POST http://127.0.0.1:8000/chat -H "Content-Type: application/json" \
  -d '{"question": "What is the weather today?"}'
```

```json
{
  "answer": "I can only help with questions about films, such as details of a film or recommendations by genre, year, director or actor.",
  "intent": {"type": "out_of_scope", "title": null, "genre": null, "year": null, "person": null, "limit": 5},
  "movies": [],
  "used_llm": false
}
```
## Approach

Each question goes through three steps. The database supplies the facts, and
the LLM supplies the wording.

```
question
  -> intent      rules first; the LLM classifies only if the rules cannot
  -> retrieval   one fixed, parameterised SQL query per intent
  -> answer      the LLM words the answer from the rows found
  -> check       the answer must mention a retrieved film, or a template is used
```

The LLM never writes SQL and never sees the database. It receives only the
rows that were retrieved, and it is told to answer from those rows alone.

This design follows a pattern I used in production in a previous role, for a
chatbot over enterprise data: classify the intent first, including out-of-scope
questions, retrieve with fixed queries, and ground the answer in the rows that
were retrieved.

## Project structure

```
app/
  main.py           web layer: endpoints, validation, error codes
  pipeline.py       runs the three steps in order
  intent.py         rule-based intent parser and the Intent model
  retrieval.py      SQL queries, one per intent
  llm.py            answer generation, LLM intent fallback, templates
  schemas.py        request and response models
  db.py             database connection
  schema.sql        table definitions
  ingest.py         loads the CSV files into SQLite
  download_data.py  downloads the dataset
  config.py         settings from environment variables
tests/              unit tests, integration tests and a small evaluation set
```

## Design decisions

| Decision | Reason | Trade-off |
| --- | --- | --- |
| TMDB 5000 dataset | It has plot, cast and director; MovieLens small does not | One average rating per film, not individual user ratings |
| Rules first, LLM as fallback for intents | Rules are fast, free, repeatable and easy to test | Rules miss unusual phrasings |
| A fixed SQL query per intent | Exact, complete results, and no SQL injection risk | Each new kind of question needs a new query |
| LLM output validated with Pydantic | The model can return anything; only a known intent is accepted | A rejected classification is treated as out of scope |
| A clarifying reply for unclear film questions | A film question with nothing to search on gets a question back, not a refusal | The detection is simple: a film word in the question, or an LLM classification with no title or name |
| No LLM call when out of scope or nothing is found | There are no facts to ground on, so a fixed reply is safer and free | Those replies are less conversational |
| Grounding check with a template fallback | An answer that names none of the retrieved films is discarded | The check is simple; see limitations |
| Read-only database connection in the API | The API cannot change data, even with a bug | None for this use |
| OpenAI-compatible client, local model by default | Free to run, and the model can be swapped by settings | A small local model writes simpler answers |
| Plain `sqlite3`, no ORM or agent framework | Every query and every step is visible and easy to follow | More code written by hand |

## What testing with a real model showed

With the local model switched on, one question exposed a problem:
"What movies did Christopher Nolan direct?" The model classified it as a
recommendation and still named a person, so the wrong query ran. It then
answered from its own memory instead of the data.

Three changes fixed it: a person with no title is always treated as a
"films by person" request, the prompt forbids using outside knowledge, and a
grounding check rejects any answer that mentions none of the retrieved films.
Both failures are now covered by regression tests.

A second round with vaguer questions, such as "nolan stuff" and "a film about
dreams", showed two more problems. The model sometimes ended its JSON with a
trailing comma, so a correct classification was thrown away; trailing commas
are now removed before validation. And a film question with no title or name
was answered as out of scope; it now gets a clarifying question instead.

## Evaluation

`tests/eval_questions.json` holds 12 labelled questions. The rule-based parser
alone gets 11 of 12 right (92%). The one miss is a phrasing the rules do not
cover, which is what the LLM fallback is for: with the local model switched on,
the full pipeline gets all 12 right. The test fails if rule accuracy drops
below 80%.

## Limitations and next steps

All parts of the brief are implemented. These are the deliberate limits of a
proof of concept.

- **Data range.** The dataset covers 1916 to 2017. A question about a later
  year, such as the brief's example for 2020, returns a clear "nothing found".
- **Four intents.** Film details, recommendations, films by a person, and out
  of scope, plus an "unclear" reply that asks for more detail. Next: top-rated by decade, comparisons, "films like this one".
- **Ranking.** Recommendations ignore films with fewer than 50 votes and sort
  by average rating. Next: a weighted rating that balances score and votes.
- **Grounding check.** It confirms the answer mentions a retrieved film. It
  does not verify every claim. Next: check each stated fact against the rows.
- **No conversation memory.** Every request stands alone. Follow-up questions
  and explicit confirmation need session state.
- **No semantic search.** Questions about meaning, such as "a film about
  dreams", need vector search over the plot overviews, combined with the SQL
  filters.
- **Evaluation.** The set measures the rule parser only. Next: run it through
  the full pipeline with the model on, and add answer-quality checks.
- **Not production-ready.** No authentication, rate limiting or container;
  film details are fetched with several small queries per film.