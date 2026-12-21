"""The ``--self-check`` auxiliary command: the bundled words carry
both languages with the same keys, the Japanese words carry no
simplified-Chinese character, the pattern table answers as the task
format promises, the task rules reject every wrong shape and the
receipt's hash reads back.  The exit contract is 0 (all matched) /
1 (a difference) / 2 (the check could not run)."""

import json
import sys

from . import i18n, match, task
from .canonical import payload_sha256

# simplified-Chinese-only characters that cp932 still encodes, with
# the Japanese form they stand in for
_FORBIDDEN_CHARS = {"收": "収", "无": "無", "并": "並",
                    "后": "後", "个": "個"}

# Chinese-style words (their characters are Japanese): the word and
# what the command's Japanese says instead
_FORBIDDEN_WORDS = {"収据": "処理記録"}

# the pattern table the task format promises
_TABLE = (
    ("src/**", "src/a/b/c.py", True),
    ("src/**", "docs/x.py", False),
    ("src/*", "src/a.py", True),
    ("src/*", "src/a/b.py", False),
    ("**/*.md", "README.md", True),
    ("**/*.md", "docs/n.md", True),
    ("docs/?.md", "docs/a.md", True),
    ("docs/?.md", "docs/ab.md", False),
)


def run_self_check(lang=None) -> int:
    del lang  # the check reports in both languages' terms, not a UI
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except AttributeError:
        pass  # an embedded non-console stream has no reconfigure
    print("sieve-work self-check")
    try:
        ja = i18n.ui("ja")
        en = i18n.ui("en")
    except (OSError, ValueError, UnicodeDecodeError):
        print("  the bundled words are unreadable")
        return 2
    findings = []
    if set(ja) != set(en):
        only_ja = sorted(set(ja) - set(en))
        only_en = sorted(set(en) - set(ja))
        if only_ja:
            findings.append("the ja words carry keys the en words "
                            "lack: %s" % ", ".join(only_ja[:5]))
        if only_en:
            findings.append("the en words carry keys the ja words "
                            "lack: %s" % ", ".join(only_en[:5]))
    findings.extend(_japanese_findings(ja))
    findings.extend(_table_findings())
    findings.extend(_task_findings())
    findings.extend(_receipt_findings())
    if findings:
        for finding in findings:
            print("  %s" % finding)
        return 1
    print("  %d word keys in both languages, the pattern table, the "
          "task rules and the receipt hash resolve" % len(ja))
    return 0


def _japanese_findings(words: dict) -> list:
    findings = []
    for key, text in sorted(words.items()):
        if not isinstance(text, str):
            continue
        for ch in text:
            if ch in _FORBIDDEN_CHARS:
                findings.append("%s: %s (the Japanese form is %s)"
                                % (key, ch, _FORBIDDEN_CHARS[ch]))
                continue
            try:
                ch.encode("cp932")
            except UnicodeEncodeError:
                findings.append("%s: %s (U+%04X, not a character "
                                "Japanese text uses)"
                                % (key, ch, ord(ch)))
        for word, instead in _FORBIDDEN_WORDS.items():
            if word in text:
                findings.append("%s: %s (say %s instead)"
                                % (key, word, instead))
    return findings


def _table_findings() -> list:
    findings = []
    for pattern, path, expected in _TABLE:
        if match.matches(pattern, path) is not expected:
            findings.append("the pattern table disagrees: %s over %s"
                            % (pattern, path))
    return findings


def _task_findings() -> list:
    good = {
        "schema": 1,
        "goal": "confirm the sample work",
        "allowed_paths": ["src/**"],
    }

    def _accepted(payload) -> bool:
        try:
            task.validate(payload)
            return True
        except task.TaskError:
            return False

    cases = [
        ("the minimal task fits", good, True),
        ("an unknown key is rejected", dict(good, extra=1), False),
        ("a schema other than 1 is rejected",
         dict(good, schema=2), False),
        ("a wrong type is rejected", dict(good, goal=3), False),
        ("a name used twice is rejected",
         dict(good, verify=[{"name": "a", "argv": ["x"]},
                            {"name": "a", "argv": ["y"]}]), False),
        ("a climbing pattern is rejected",
         dict(good, allowed_paths=["src/../x"]), False),
        ("an absolute pattern is rejected",
         dict(good, allowed_paths=["/etc"]), False),
        ("an empty argv is rejected",
         dict(good, verify=[{"name": "a", "argv": []}]), False),
        ("the limits ride along",
         dict(good, limits={"max_changed_files": 2,
                            "max_added_lines": 10}), True),
        ("an unknown limit key is rejected",
         dict(good, limits={"max_files": 2}), False),
        ("a negative limit is rejected",
         dict(good, limits={"max_added_lines": -1}), False),
        ("a wrong limits shape is rejected",
         dict(good, limits=[1]), False),
    ]
    findings = []
    for label, payload, expected in cases:
        if _accepted(payload) is not expected:
            findings.append("the task rules disagree: %s" % label)
    return findings


def _receipt_findings() -> list:
    sample = {"z": 1, "a": {"b": ["x", "y"]}, "goal": "要点の確認"}
    body = dict(sample)
    body["body_sha256"] = payload_sha256(body)
    again = payload_sha256({key: value for key, value
                            in body.items() if key != "body_sha256"})
    if again != body["body_sha256"]:
        return ["the receipt hash does not read back"]
    text = json.dumps(body, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"))
    keys = list(json.loads(text))
    if keys != sorted(keys):
        return ["the canonical form does not sort the keys"]
    return []
