"""The path pattern matcher for the scope rules.

A pattern is a relative POSIX path.  A ``**`` that rides as a whole
segment matches zero or more segments; a ``*`` stays inside one
segment; a ``?`` is one character inside a segment (a ``**`` written
inside a segment acts like ``*``).  The match is a hand-rolled walk,
so the same pattern and the same path answer the same on every OS
(the standard fnmatch would differ across platforms).
"""

import re
from functools import lru_cache


def is_valid_pattern(pattern) -> bool:
    """A pattern is a non-empty relative path and carries no ``..``
    segment (the scope never climbs out of the repository)."""
    if not isinstance(pattern, str) or not pattern:
        return False
    if pattern.startswith("/") or pattern.startswith("\\"):
        return False
    if re.match(r"^[A-Za-z]:", pattern):
        return False
    return ".." not in pattern.split("/")


@lru_cache(maxsize=None)
def _segment_pattern(segment: str):
    tokens = re.findall(r"\*\*|\*|\?|[^*?]+", segment)
    parts = []
    for token in tokens:
        if token in ("*", "**"):
            parts.append("[^/]*")
        elif token == "?":
            parts.append("[^/]")
        else:
            parts.append(re.escape(token))
    return re.compile("".join(parts))


@lru_cache(maxsize=None)
def _match(pats: tuple, paths: tuple) -> bool:
    if not pats:
        return not paths
    head, rest = pats[0], pats[1:]
    if head == "**":
        return _match(rest, paths) or (
            bool(paths) and _match(pats, paths[1:]))
    if not paths:
        return False
    return bool(_segment_pattern(head).fullmatch(paths[0])) \
        and _match(rest, paths[1:])


def matches(pattern: str, path: str) -> bool:
    """Does one pattern cover one repository-relative path?"""
    if not is_valid_pattern(pattern):
        return False
    return _match(tuple(pattern.split("/")), tuple(path.split("/")))


def any_match(patterns, path: str) -> bool:
    return any(matches(pattern, path) for pattern in patterns)
