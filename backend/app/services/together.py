"""Asks the database several things at once.

Every question is a trip over the network, so questions that do not need each other should not
wait for each other.
"""
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

MOST_AT_ONCE = 4


def together(*questions: Callable[[], Any]) -> list:
    """Run all questions side by side and return their answers in the same order."""
    if len(questions) < 2:
        return [question() for question in questions]
    with ThreadPoolExecutor(max_workers=min(len(questions), MOST_AT_ONCE)) as beside:
        return list(beside.map(lambda question: question(), questions))
