"""A small evaluation set for the rule-based intent parser.

Each question has the intent we expect. The test measures how many the rules get right,
prints the misses, and fails if accuracy drops below the threshold. The misses that remain
are the cases the LLM fallback is there for.
"""
import json
from pathlib import Path

from app.intent import parse_intent

GENRES = ["Action", "Comedy", "Drama", "History", "Horror", "Romance", "Science Fiction", "Thriller"]
EVAL_PATH = Path(__file__).with_name("eval_questions.json")
MIN_ACCURACY = 0.8


def is_correct(case: dict) -> bool:
    """True if the parsed intent matches the expected type and details."""
    intent = parse_intent(case["question"], GENRES)
    return (
        intent.type.value == case["type"]
        and intent.title == case.get("title")
        and intent.genre == case.get("genre")
        and intent.year == case.get("year")
        and intent.person == case.get("person")
    )


def test_rule_accuracy_on_the_evaluation_set():
    cases = json.loads(EVAL_PATH.read_text(encoding="utf-8"))
    misses = [case["question"] for case in cases if not is_correct(case)]
    accuracy = 1 - len(misses) / len(cases)
    print(f"\nRule accuracy: {accuracy:.0%} ({len(cases) - len(misses)}/{len(cases)}). Misses: {misses}")
    assert accuracy >= MIN_ACCURACY