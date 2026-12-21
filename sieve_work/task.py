"""The task file: the closed key set, the types and the defaults.

Every error is one line that names one key, and the exit code is 2.
"""

import json
from pathlib import Path

from .errors import CommandError
from .match import is_valid_pattern

TaskError = CommandError

TASK_KEYS = ("schema", "goal", "allowed_paths", "forbidden_paths",
             "verify", "base", "stop_on_fail", "text_paths", "limits")
VERIFY_KEYS = ("name", "argv", "expect_rc", "timeout_seconds")
LIMIT_KEYS = ("max_changed_files", "max_added_lines",
              "max_deleted_lines")

DEFAULT_BASE = "HEAD"
DEFAULT_STOP_ON_FAIL = True
DEFAULT_EXPECT_RC = 0
DEFAULT_TIMEOUT_SECONDS = 600


def _is_int(value) -> bool:
    return type(value) is int


def load(path) -> dict:
    """The task as written (no defaults injected); TaskError on any
    miss."""
    path = str(path)
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        raise TaskError("task.unreadable", path) from None
    except UnicodeDecodeError:
        raise TaskError("task.json", path) from None
    try:
        payload = json.loads(text)
    except ValueError:
        raise TaskError("task.json", path) from None
    validate(payload)
    return payload


def validate(task) -> None:
    """The closed key set and the types; TaskError names one key."""
    if not isinstance(task, dict):
        raise TaskError("task.object", None)
    unknown = sorted(key for key in task if key not in TASK_KEYS)
    if unknown:
        raise TaskError("task.unknown_key", unknown[0])
    for key in ("schema", "goal", "allowed_paths"):
        if key not in task:
            raise TaskError("task.required", key)
    if not _is_int(task["schema"]) or task["schema"] != 1:
        raise TaskError("task.schema", None)
    if not isinstance(task["goal"], str):
        raise TaskError("task.type", "goal")
    _patterns(task, "allowed_paths", at_least_one=True)
    _patterns(task, "forbidden_paths", at_least_one=False)
    if "text_paths" in task:
        _patterns(task, "text_paths", at_least_one=False)
    if not isinstance(task.get("base", DEFAULT_BASE), str):
        raise TaskError("task.type", "base")
    if not isinstance(task.get("stop_on_fail", DEFAULT_STOP_ON_FAIL),
                      bool):
        raise TaskError("task.type", "stop_on_fail")
    _limits(task)
    _verify(task.get("verify", []))


def _limits(task) -> None:
    """The optional limits: a closed key set over non-negative
    integers (the caps over the changed files and the line counts)."""
    if "limits" not in task:
        return
    limits = task["limits"]
    if not isinstance(limits, dict):
        raise TaskError("task.type", "limits")
    unknown = sorted(key for key in limits if key not in LIMIT_KEYS)
    if unknown:
        raise TaskError("task.unknown_key", unknown[0])
    for key in sorted(limits):
        if not _is_int(limits[key]) or limits[key] < 0:
            raise TaskError("task.limits", key)


def _patterns(task, key, at_least_one) -> None:
    value = task.get(key, [])
    if not isinstance(value, list):
        raise TaskError("task.type", key)
    if at_least_one and not value:
        raise TaskError("task.empty", key)
    for pattern in value:
        if not isinstance(pattern, str) or not is_valid_pattern(pattern):
            raise TaskError("task.pattern", key)


def _verify(entries) -> None:
    if not isinstance(entries, list):
        raise TaskError("task.type", "verify")
    names = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise TaskError("task.type", "verify")
        unknown = sorted(key for key in entry if key not in VERIFY_KEYS)
        if unknown:
            raise TaskError("task.unknown_key", unknown[0])
        for key in ("name", "argv"):
            if key not in entry:
                raise TaskError("task.required", key)
        name = entry["name"]
        if not isinstance(name, str) or not name:
            raise TaskError("task.type", "name")
        names.append(name)
        argv = entry["argv"]
        if not isinstance(argv, list) or not argv:
            raise TaskError("task.argv", None)
        if any(not isinstance(part, str) or not part for part in argv):
            raise TaskError("task.argv", None)
        if "expect_rc" in entry and not _is_int(entry["expect_rc"]):
            raise TaskError("task.type", "expect_rc")
        if "timeout_seconds" in entry:
            limit = entry["timeout_seconds"]
            if not _is_int(limit) or limit < 1:
                raise TaskError("task.timeout", None)
    duplicates = sorted({name for name in names
                         if names.count(name) > 1})
    if duplicates:
        raise TaskError("task.name_dup", duplicates[0])


def with_defaults(task) -> dict:
    """The same task with every optional key filled in (the shape the
    run walks)."""
    out = {
        "schema": 1,
        "goal": task["goal"],
        "allowed_paths": list(task["allowed_paths"]),
        "forbidden_paths": list(task.get("forbidden_paths", [])),
        "verify": [
            {
                "name": entry["name"],
                "argv": list(entry["argv"]),
                "expect_rc": entry.get("expect_rc",
                                       DEFAULT_EXPECT_RC),
                "timeout_seconds": entry.get("timeout_seconds",
                                             DEFAULT_TIMEOUT_SECONDS),
            }
            for entry in task.get("verify", [])
        ],
        "base": task.get("base", DEFAULT_BASE),
        "stop_on_fail": task.get("stop_on_fail", DEFAULT_STOP_ON_FAIL),
    }
    if "text_paths" in task:
        out["text_paths"] = list(task["text_paths"])
    if "limits" in task:
        out["limits"] = dict(task["limits"])
    return out
