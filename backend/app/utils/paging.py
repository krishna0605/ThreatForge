"""Reads the page a list was asked for."""
from flask import request

MOST_PER_PAGE = 50


def page_arguments(per_page: int = 10) -> tuple[int, int]:
    """The page number and page size, kept within sensible limits."""
    page = request.args.get('page', 1, type=int)
    size = request.args.get('per_page', per_page, type=int)
    return max(page, 1), min(max(size, 1), MOST_PER_PAGE)
