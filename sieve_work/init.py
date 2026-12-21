"""The init: the first task written from the command line's words.

The written task carries the required keys and the base, validates
against the closed key set before anything is written, and the same
words give the same bytes.  No time, no path of the machine, no user
name rides the task."""

import sys
from pathlib import Path

from . import errors, i18n, task
from .errors import CommandError
from .receipt import write_json

DEFAULT_GOAL = "confirm the work"


def init_task(out_path, goal, allowed, verify_cmds, lang) -> int:
    words = i18n.ui(lang)
    occurrences = list(verify_cmds or [])
    if any(not parts for parts in occurrences):
        # a --verify-cmd without its name (nothing between the flag
        # and the next flag of the command)
        print(words["task.required"] % "name", file=sys.stderr)
        return 2
    payload = {
        "schema": 1,
        "goal": goal if goal is not None else DEFAULT_GOAL,
        "allowed_paths": list(allowed) if allowed else ["**"],
        "base": task.DEFAULT_BASE,
        "verify": [
            {"name": parts[0], "argv": list(parts[1:])}
            for parts in occurrences
        ],
    }
    try:
        task.validate(payload)
    except CommandError as exc:
        print(errors.render(words, exc), file=sys.stderr)
        return 2
    out = Path(out_path)
    if out.exists():
        print(words["run.exists"] % out, file=sys.stderr)
        return 2
    write_json(payload, out)
    print(words["init.written"] % out)
    return 0
