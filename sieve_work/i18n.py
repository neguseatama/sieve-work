"""The display language: the default from the environment's locale,
the words from the bundled text files."""

import json
import os
from pathlib import Path

LANGS = ("ja", "en")

_FALLBACK = "en"

_root = Path(__file__).resolve().parent / "data" / "texts"


def data_root() -> Path:
    return _root


def set_data_root(path) -> None:
    """The tests point the words at a copied tree."""
    global _root
    _root = Path(path)


def default_lang() -> str:
    """The environment's locale, reduced to ``ja`` or ``en`` (the
    LC_ALL, LC_MESSAGES and LANG variables, in that order; anything
    that does not start with ``ja`` reads as ``en``)."""
    for name in ("LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(name)
        if value:
            if value.lower().startswith("ja"):
                return "ja"
            return "en"
    return _FALLBACK


def normalize(lang) -> str:
    """``ja`` or ``en`` (the only languages the command speaks)."""
    if lang in LANGS:
        return lang
    return default_lang()


def ui(lang: str) -> dict:
    """The command's own words."""
    return json.loads(
        (_root / ("ui.%s.json" % lang)).read_text(encoding="utf-8"))
