from pathlib import Path

from .extract import Document, Item, Party, check, extract
from .ids import is_tckn, is_vkn
from .reader import read

__version__ = "0.1.0"


def parse(path: str | Path, engine: str = "auto") -> Document:
    return extract(read(path, engine=engine))


__all__ = ["Document", "Item", "Party", "check", "extract", "is_tckn", "is_vkn", "parse", "read"]
