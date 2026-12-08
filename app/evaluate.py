"""Measure the whole pipeline on the evaluation questions, with the real database and the real LLM."""

import json
import logging
import os
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if not __package__:
    # Started as "python app/evaluate.py" and not "python -m app.evaluate":
    # make the "app" package importable and work from the project folder.
    sys.path.insert(0, str(ROOT))
    os.chdir(ROOT)

from app.config import Settings, get_settings  # noqa: E402
from app.db import get_connection  # noqa: E402
from app.intent import Intent, IntentType  # noqa: E402
from app.pipeline import answer_question  # noqa: E402
from app.schemas import ChatResponse  # noqa: E402

EVAL_PATH = ROOT / "tests" / "eval_questions.json"
DETAILS = ("title", "genre", "year", "person")


def same(found, expected) -> bool:
    """Compare two values. Text is compared without looking at upper or lower case."""
    if isinstance(found, str) and isinstance(expected, str):
        return found.lower() == expected.lower()
    return found == expected


def intent_is_correct(intent: Intent, case: dict) -> bool:
    """True if the intent has the expected type and the expected details."""
    return intent.type.value == case["type"] and all(same(getattr(intent, name), case.get(name)) for name in DETAILS)


def answer_source(reply: ChatResponse, llm_enabled: bool) -> str:
    """Say where the answer text came from: the LLM, a fixed text by design, or the fallback."""
    if reply.used_llm:
        return "llm"  # the model wrote it and it passed the grounding check
    if reply.intent.type == IntentType.OUT_OF_SCOPE or not reply.movies or not llm_enabled:
        return "fixed"  # no model call by design
    return "fallback"  # the model was called, but it failed or its answer was not grounded


def films_named(reply: ChatResponse) -> int:
    """Count how many of the retrieved films the answer names."""
    text = reply.answer.lower()
    return sum(1 for movie in reply.movies if movie.title.lower() in text)


def print_report(rows: list[dict], settings: Settings) -> None:
    """Print one line for each question, then the totals."""
    mode = f"on ({settings.llm_model})" if settings.llm_enabled else "off (rules and templates only)"
    print(f"\nLLM: {mode}\n")
    print(f"{'Question':<44} {'Intent':<13} {'OK':<4} {'Films':>5} {'Named':>5}  {'Answer':<9} {'Time':>6}")
    for row in rows:
        ok = "yes" if row["correct"] else "NO"
        print(f"{row['question'][:43]:<44} {row['intent']:<13} {ok:<4} {row['films']:>5} {row['named']:>5}  "
              f"{row['source']:<9} {row['seconds']:>5.1f}s")

    total = len(rows)
    correct = sum(row["correct"] for row in rows)
    sources = Counter(row["source"] for row in rows)
    times = [row["seconds"] for row in rows]
    print(f"\nIntent accuracy: {correct}/{total} ({correct / total:.0%})")
    print(f"Answers: {sources['llm']} from the LLM, {sources['fixed']} fixed by design, "
          f"{sources['fallback']} fell back to the template")
    print(f"Time per question: average {sum(times) / total:.1f}s, slowest {max(times):.1f}s")
    if settings.llm_enabled and sources["llm"] == 0:
        print("Warning: the LLM is on but it wrote no answer. Is the model server running?")


def main() -> int:
    """Run every evaluation question through the pipeline and print the report."""
    logging.basicConfig(level=logging.WARNING)  # keep the report clean; warnings still show
    settings = get_settings()
    if not Path(settings.db_path).exists():
        print(f"No database at {settings.db_path}. Run 'python -m app.ingest' first.")
        return 1

    cases = json.loads(EVAL_PATH.read_text(encoding="utf-8"))
    conn = get_connection(settings.db_path, read_only=True)
    rows = []
    try:
        for case in cases:
            start = time.perf_counter()
            reply = answer_question(case["question"], conn, settings)
            seconds = time.perf_counter() - start
            rows.append({
                "question": case["question"],
                "intent": reply.intent.type.value,
                "correct": intent_is_correct(reply.intent, case),
                "films": len(reply.movies),
                "named": films_named(reply),
                "source": answer_source(reply, settings.llm_enabled),
                "seconds": seconds,
            })
    finally:
        conn.close()

    print_report(rows, settings)
    return 0


if __name__ == "__main__":
    sys.exit(main())
