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
1. Create and activate a virtual environment. Check first that
   `python3 --version` prints 3.11 or later.

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

   On Windows, use `python -m venv .venv` and activate with `.venv\Scripts\activate`.

2. Install the dependencies. Every later step needs them.

   ```bash
   pip install -r requirements.txt
   ```

3. Download the TMDB 5000 dataset into `data/`:

   ```bash
   python -m app.download_data
   ```

   If Kaggle asks for a login, download the
   [TMDB 5000 Movie Dataset](https://www.kaggle.com/datasets/tmdb/tmdb-movie-metadata)
   by hand and put `tmdb_5000_movies.csv` and `tmdb_5000_credits.csv` in `data/`.

4. Load the data into SQLite:

   ```bash
   python -m app.ingest
   ```

   Expected output:

   ```
   Loaded 4803 films and credits for 4803 films
   Release years run from 1916 to 2017
   ```

5. Create your settings file:

   ```bash
   cp .env.example .env
   ```

6. Optional: start a local LLM. The first run downloads the model (about 2 GB):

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
rating and votes. The wording of LLM answers varies between runs.

### 1. A recommendation by genre and year

```bash
curl -X POST http://127.0.0.1:8000/chat -H "Content-Type: application/json" \
  -d '{"question": "Recommend action movies from 2015"}'
```

```json
{
  "answer": "Recommended action movies from 2015: \n- Avenger's Age of Ultron (2015) - Joss Whedon - Robert Downey Jr., Chris Hemsworth, Mark Ruffalo, Chris Evans, Scarlett Johansson - \"When Tony Stark tries to jumpstart a dormant peacekeeping program, things go awry and Earth's Mightiest Heroes are put to the ultimate test.\"\n- Furious 7 (2015) - James Wan - Vin Diesel, Paul Walker, Dwayne Johnson, Michelle Rodriguez, Tyrese Gibson - \"Deckard Shaw seeks revenge against Dominic Toretto and his family for his comatose brother.\"\n- Mad Max: Fury Road (2015) - George Miller - Tom Hardy, Charlize Theron, Nicholas Hoult, Hugh Keays-Byrne, Josh Helman - \"An apocalyptic story set in the furthest reaches of our planet, in a stark desert landscape where humanity is broken, and most everyone is crazed fighting for the necessities of life.\"\nYou can also ask: What is the plot of Mad Max: Fury Road and why is it rated so highly?",
  "intent": {"type": "recommend", "title": null, "genre": "Action", "year": 2015, "person": null, "limit": 5},
  "movies": ["Baahubali: The Beginning", "Avengers: Age of Ultron", "Furious 7", "Southpaw", "Mad Max: Fury Road"],
  "used_llm": true
}
```

The answer text is the model's own wording. In this run it misspelt the first
title ("Avenger's" for "Avengers:") and left out the ratings. The grounding
check passed because the other titles match; see "Grounding check" under
limitations. The `movies` field always holds the exact database rows.

### 2. A question the rules do not cover

The rule-based parser has no pattern for this phrasing, so the LLM classifies it.
Its output is validated before any query runs.

```bash
curl -X POST http://127.0.0.1:8000/chat -H "Content-Type: application/json" \
  -d '{"question": "What movies did Christopher Nolan direct?"}'
```

```json
{
  "answer": "Christopher Nolan directed \"Inception\" (2010), \"The Dark Knight\" (2008), \"Interstellar\" (2014), \"The Dark Knight Rises\" (2012), and \"Batman Begins\" (2005). You can also ask: What is the plot of \"Interstellar\"?",
  "intent": {"type": "by_person", "title": null, "genre": null, "year": null, "person": "Christopher Nolan", "limit": 5},
  "movies": ["Inception", "The Dark Knight", "Interstellar", "The Dark Knight Rises", "Batman Begins"],
  "used_llm": true
}
```

### 3. Nothing found

The dataset ends in 2017, so this question has no matches. The reply names the
years the data covers, which are read from the database. The LLM is not called,
so it cannot invent films.

```bash
curl -X POST http://127.0.0.1:8000/chat -H "Content-Type: application/json" \
  -d '{"question": "Recommend action movies from 2020"}'
```

```json
{
  "answer": "I could not find any films from 2020. My data covers films released from 1916 to 2017. Please ask again with a year in that range.",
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

Each question goes through three steps, followed by a check. The database
supplies the facts, and the LLM supplies the wording.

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
  evaluate.py       measures the full pipeline on the evaluation set
  config.py         settings from environment variables
tests/              unit tests, integration tests and a small evaluation set
```

## Design decisions

| Decision | Reason | Trade-off |
| --- | --- | --- |
| TMDB 5000 dataset | It has plot, cast and director; MovieLens small does not | One average rating per film, not individual user ratings |
| Rules first, LLM as fallback for intents | Rules are fast, free, repeatable and easy to test | Rules miss unusual phrasings |
| A fixed SQL query per intent | Exact, complete results, and no SQL injection risk | Each new kind of question needs a new query |
| LLM output validated with Pydantic | The model can return anything; only a known intent is accepted | A rejected classification is dropped, and the result of the rules stands |
| A clarifying reply for unclear film questions | A film question with nothing to search on gets a question back, not a refusal | The detection is simple: a film word in the question, or an LLM classification with no title or name |
| No LLM call when out of scope or nothing is found | There are no facts to ground on, so a fixed reply is safer and free | Those replies are less conversational |
| A "nothing found" reply that names the data range | The user learns why the result is empty and what to ask instead | It explains a year outside the data, not a misspelt title |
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

`tests/eval_questions.json` holds 12 labelled questions. Two things use it.

**A test for the rules.** The rule-based parser alone gets 11 of 12 right
(92%). The one miss is a phrasing the rules do not cover, which is what the LLM
fallback is for. The test fails if rule accuracy drops below 80%.

**A script for the full pipeline.** It runs the same questions through the
whole pipeline, with the real database and the real model:

```bash
python -m app.evaluate
```

It is a script and not a test, because it needs the model, takes seconds and
can vary between runs. Set `LLM_ENABLED=false` in the environment to measure
the rules alone. Results on a MacBook Pro with the default local model:

| Measure | Rules only | Rules + LLM |
| --- | --- | --- |
| Intent correct | 11 of 12 (92%) | 12 of 12 (100%) |
| Answers written by the LLM | 0 | 9, all passed the grounding check |
| Fallbacks to the template after an LLM failure | 0 | 0 |
| Time per question | under 0.1 s | 0.9 s average, 2.4 s slowest |

With the LLM on, the other 3 replies are fixed by design: two questions are out
of scope and one finds nothing.

The set is small, and the rules were written with these questions in view. So
the numbers are a regression check, not an estimate of real-world accuracy.

## Limitations and next steps

All parts of the brief are implemented. These are the deliberate limits of a
proof of concept.

- **Data range.** The dataset covers 1916 to 2017. A question about a later
  year, such as the brief's example for 2020, gets a reply that names the years
  the data covers.
- **A closed set of intents.** Film details, recommendations and films by a
  person, plus two fixed replies: out of scope, and "unclear", which asks for
  more detail. Next: top-rated by decade, comparisons, "films like this one".
- **Unknown filters are ignored.** The rules understand a genre, a single year
  and a name. A filter they do not know, such as "from the 90s", is dropped
  without a warning; the `intent` field in the reply shows which filters were
  used. Next: decades and ranges, and a reply that says which part was not
  understood.
- **Ranking.** Recommendations ignore films with fewer than 50 votes and sort
  by average rating. Next: a weighted rating that balances score and votes.
- **Grounding check.** It confirms the answer mentions a retrieved film. It
  does not verify every claim, and a small model can still misspell a title, as
  sample 1 shows. Next: check each film and each stated fact against the rows.
- **No conversation memory.** Every request stands alone, so each LLM answer
  ends with a suggestion that is a complete question. Follow-up questions and
  explicit confirmation need session state.
- **No semantic search.** Questions about meaning, such as "a film about
  dreams", need vector search over the plot overviews, combined with the SQL
  filters.
- **Evaluation.** The set is small, it checks the intent only, and the rules
  were written with it in view. Next: a larger held-out set, the expected films
  for each question, and answer-quality checks.
- **Latency.** A typical question takes about a second locally. In the worst
  case two model calls run, each with a 20-second time-out and one retry,
  before the template answer is used. Next: one time budget for the whole
  request, and streaming.
- **Not production-ready.** No authentication, rate limiting or container;
  film details are fetched with several small queries per film.