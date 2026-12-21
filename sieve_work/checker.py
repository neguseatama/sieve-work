"""The check: the receipt reads back.

The receipt's own hash (body_sha256) is recomputed over the body
without it; ``--task`` compares the task's canonical hash;
``--files`` compares the current file hashes with the receipt's list
(a deleted file must still be gone).  Every mismatch prints its item
name, one per line.
"""

import json
import sys
from pathlib import Path

from . import collect, errors, i18n, receipt
from .canonical import payload_sha256
from .errors import CommandError


def _read_json(path: Path):
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise CommandError("check.unreadable", str(path)) from None
    try:
        return json.loads(text)
    except ValueError:
        raise CommandError("check.json", str(path)) from None


def check_receipt(receipt_path, task_path, files_flag, lang) -> int:
    words = i18n.ui(lang)
    try:
        data = _read_json(Path(receipt_path))
    except CommandError as exc:
        print(errors.render(words, exc), file=sys.stderr)
        return 2
    if not isinstance(data, dict):
        print(words["check.not_receipt"] % receipt_path,
              file=sys.stderr)
        return 2
    mismatches = []
    if "body_sha256" not in data:
        print(words["check.missing"] % "body_sha256", file=sys.stderr)
        return 2
    claimed, actual = receipt.body_hash_of(data)
    if claimed != actual:
        mismatches.append("body_sha256")
    if task_path is not None:
        try:
            raw_task = _read_json(Path(task_path))
        except CommandError as exc:
            print(errors.render(words, exc), file=sys.stderr)
            return 2
        recorded = data.get("task_sha256")
        if not isinstance(recorded, str):
            print(words["check.missing"] % "task_sha256",
                  file=sys.stderr)
            return 2
        if payload_sha256(raw_task) != recorded:
            mismatches.append("task_sha256")
    if files_flag:
        changed = data.get("changed")
        if not isinstance(changed, list):
            print(words["check.missing"] % "changed", file=sys.stderr)
            return 2
        root = collect.find_toplevel(Path.cwd())
        if root is None:
            print(words["cli.not_repo"], file=sys.stderr)
            return 2
        for entry in changed:
            if not isinstance(entry, dict) \
                    or not isinstance(entry.get("path"), str):
                print(words["check.missing"] % "changed",
                      file=sys.stderr)
                return 2
            path = entry["path"]
            sha = entry.get("sha256")
            current = collect.hash_file(root / path)
            if sha is None:
                if current is not None:
                    mismatches.append(path)
            elif current != sha:
                mismatches.append(path)
    if mismatches:
        for name in mismatches:
            print(words["check.mismatch"] % name)
        return 1
    print(words["check.ok"])
    return 0
