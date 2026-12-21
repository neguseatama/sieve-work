"""The diff: two receipts compared, one section per kind of
difference.  The comparison reads the changed paths, the out-of-scope
paths, the verification's status and ok per name, the unverified
words and the summary's counts; a section without a difference is not
printed.  The receipts may ride the schema versions 1 and 2: a field
one side does not carry reads as none.  The exit code is 0 when
nothing differs but the receipt's own hash, 1 when a difference
remains, 2 when an input cannot be read or does not carry the
receipt's shape."""

import json
import sys
from pathlib import Path

from . import errors, i18n
from .errors import CommandError

_SUMMARY_KEYS = ("changed", "out_of_scope", "verify_ok", "verify_fail",
                 "verify_not_run", "text_findings")


def compare_receipts(first_path, second_path, lang) -> int:
    words = i18n.ui(lang)
    try:
        first = _read(Path(first_path))
        second = _read(Path(second_path))
    except CommandError as exc:
        print(errors.render(words, exc), file=sys.stderr)
        return 2
    lines = []
    tasks_differ = first["task_sha256"] != second["task_sha256"]
    if tasks_differ:
        lines.append(words["diff.tasks_differ"])
    differs = _changed(first, second, lines, words)
    differs = _out_of_scope(first, second, lines, words) or differs
    differs = _verify(first, second, lines, words) or differs
    differs = _unverified(first, second, lines, words) or differs
    differs = _counts(first, second, lines, words) or differs
    if lines:
        print("\n".join(lines))
    return 1 if (differs or tasks_differ) else 0


def _read(path: Path) -> dict:
    """One receipt with the shape the comparison reads; a miss names
    the field and stops the command at 2."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise CommandError("check.unreadable", str(path)) from None
    try:
        data = json.loads(text)
    except ValueError:
        raise CommandError("check.json", str(path)) from None
    if not isinstance(data, dict) \
            or not isinstance(data.get("body_sha256"), str):
        raise CommandError("check.not_receipt", str(path)) from None
    for key in ("task_sha256", "changed", "out_of_scope", "verify",
                "unverified", "summary"):
        if key not in data:
            raise CommandError("check.missing", key) from None
    if (not isinstance(data["task_sha256"], str)
            or not _paths_ok(data["changed"])
            or not _strings_ok(data["out_of_scope"])
            or not _verify_ok(data["verify"])
            or not _strings_ok(data["unverified"])
            or not _summary_ok(data["summary"])):
        raise CommandError("check.not_receipt", str(path)) from None
    return data


def _paths_ok(entries) -> bool:
    if not isinstance(entries, list):
        return False
    for entry in entries:
        if not isinstance(entry, dict) \
                or not isinstance(entry.get("path"), str):
            return False
        if not isinstance(entry.get("sha256"), str) \
                and entry.get("sha256") is not None:
            return False
    return True


def _strings_ok(items) -> bool:
    return isinstance(items, list) and all(
        isinstance(item, str) for item in items)


def _verify_ok(entries) -> bool:
    if not isinstance(entries, list):
        return False
    for entry in entries:
        if not isinstance(entry, dict) \
                or not isinstance(entry.get("name"), str) \
                or not isinstance(entry.get("status"), str) \
                or not isinstance(entry.get("ok"), bool):
            return False
    return True


def _summary_ok(summary) -> bool:
    return isinstance(summary, dict) and all(
        isinstance(summary.get(key), int) for key in _SUMMARY_KEYS)


def _changed(first: dict, second: dict, lines: list, words: dict) \
        -> bool:
    before = {entry["path"]: entry["sha256"]
              for entry in first["changed"]}
    after = {entry["path"]: entry["sha256"]
             for entry in second["changed"]}
    added = sorted(path for path in after if path not in before)
    removed = sorted(path for path in before if path not in after)
    content = sorted(path for path in before
                     if path in after and before[path] != after[path])
    if not (added or removed or content):
        return False
    lines.append(words["diff.changed"])
    for path in added:
        lines.append(words["diff.added"] % path)
    for path in removed:
        lines.append(words["diff.removed"] % path)
    for path in content:
        lines.append(words["diff.content"] % path)
    return True


def _out_of_scope(first: dict, second: dict, lines: list, words: dict) \
        -> bool:
    before = set(first["out_of_scope"])
    after = set(second["out_of_scope"])
    newly = sorted(after - before)
    resolved = sorted(before - after)
    if not (newly or resolved):
        return False
    lines.append(words["diff.out_of_scope"])
    for path in newly:
        lines.append(words["diff.out_new"] % path)
    for path in resolved:
        lines.append(words["diff.out_resolved"] % path)
    return True


def _verify(first: dict, second: dict, lines: list, words: dict) -> bool:
    before = {entry["name"]: entry for entry in first["verify"]}
    after = {entry["name"]: entry for entry in second["verify"]}
    section = []
    for name in sorted(set(before) | set(after)):
        if name not in after:
            section.append(words["diff.removed"] % name)
        elif name not in before:
            section.append(words["diff.added"] % name)
        else:
            parts = []
            if before[name]["status"] != after[name]["status"]:
                parts.append("status %s -> %s"
                             % (before[name]["status"],
                                after[name]["status"]))
            if before[name]["ok"] != after[name]["ok"]:
                parts.append("ok %s -> %s"
                             % (_word(before[name]["ok"]),
                                _word(after[name]["ok"])))
            if parts:
                section.append("%s: %s" % (name, ", ".join(parts)))
    if not section:
        return False
    lines.append(words["diff.verify"])
    lines.extend(section)
    return True


def _unverified(first: dict, second: dict, lines: list, words: dict) \
        -> bool:
    before = set(first["unverified"])
    after = set(second["unverified"])
    added = sorted(after - before)
    removed = sorted(before - after)
    if not (added or removed):
        return False
    lines.append(words["diff.unverified"])
    for item in added:
        lines.append(words["diff.added"] % item)
    for item in removed:
        lines.append(words["diff.removed"] % item)
    return True


def _counts(first: dict, second: dict, lines: list, words: dict) -> bool:
    section = []
    for key in _SUMMARY_KEYS:
        before = first["summary"][key]
        after = second["summary"][key]
        if before != after:
            section.append("%s: %d -> %d" % (key, before, after))
    if not section:
        return False
    lines.append(words["diff.counts"])
    lines.extend(section)
    return True


def _word(value: bool) -> str:
    return "true" if value else "false"
