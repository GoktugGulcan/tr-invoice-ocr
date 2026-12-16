from pathlib import Path

import pytest

from trdoc.reader import Chunk, Page, group_lines

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


@pytest.fixture
def examples():
    return EXAMPLES


def make_page(rows: list[list[tuple[float, str]]], height: float = 10, gap: float = 16) -> Page:
    chunks = []
    for r, row in enumerate(rows):
        y = 40 + r * gap
        for x, text in row:
            chunks.append(Chunk(text, x, y, x + 6 * len(text), y + height))
    return Page(group_lines(chunks), 600, 800, "test")


@pytest.fixture
def page():
    return make_page
