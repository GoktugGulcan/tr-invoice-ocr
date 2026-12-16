from __future__ import annotations

import random
import re

_CANDIDATE = re.compile(r"(?<!\d)(\d{10}|\d{11})(?!\d)")


def is_vkn(value: str) -> bool:
    if len(value) != 10 or not value.isdigit():
        return False
    d = [int(c) for c in value]
    total = 0
    for i in range(9):
        t = (d[i] + 9 - i) % 10
        x = (t * 2 ** (9 - i)) % 9
        if t != 0 and x == 0:
            x = 9
        total += x
    return (10 - total % 10) % 10 == d[9]


def is_tckn(value: str) -> bool:
    if len(value) != 11 or not value.isdigit() or value[0] == "0":
        return False
    d = [int(c) for c in value]
    tenth = ((d[0] + d[2] + d[4] + d[6] + d[8]) * 7 - (d[1] + d[3] + d[5] + d[7])) % 10
    return d[9] == tenth and d[10] == sum(d[:10]) % 10


def find_tax_ids(text: str) -> list[tuple[str, str]]:
    found = []
    for m in _CANDIDATE.finditer(text):
        value = m.group(1)
        if is_vkn(value):
            found.append((value, "VKN"))
        elif is_tckn(value):
            found.append((value, "TCKN"))
    return found


def random_vkn(rng: random.Random | None = None) -> str:
    rng = rng or random.Random()
    while True:
        head = "".join(rng.choice("0123456789") for _ in range(9))
        for last in "0123456789":
            if is_vkn(head + last):
                return head + last
