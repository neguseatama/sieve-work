"""The receipt's written forms: the canonical JSON and the Markdown
twin.  Both are deterministic: no time, no duration, no absolute
path, no host name, no user name."""

import json
from pathlib import Path

from .canonical import payload_sha256

RECEIPT_SCHEMA = 2


def with_body_hash(payload: dict) -> dict:
    """The receipt with body_sha256, the hash of the same payload
    without body_sha256."""
    body = dict(payload)
    body.pop("body_sha256", None)
    out = dict(payload)
    out["body_sha256"] = payload_sha256(body)
    return out


def body_hash_of(receipt_payload: dict):
    """(the claimed body_sha256, the hash the body reads now)."""
    body = dict(receipt_payload)
    claimed = body.pop("body_sha256", None)
    return claimed, payload_sha256(body)


def write_json(payload: dict, path) -> None:
    """UTF-8, LF, the keys ascending, one trailing newline."""
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                      indent=1) + "\n"
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def _cell(value) -> str:
    """One Markdown table cell: the value as it reads, with the pipe
    and the newline calmed."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value).replace("\\", "\\\\").replace("|", "\\|") \
        .replace("\n", " ")


def write_markdown(payload: dict, path, words: dict) -> None:
    """The same content as the JSON, as tables and lists.  The words
    carry no verdict: the fields read as they are."""
    lines = ["# %s" % words["md.title"], ""]
    lines.append("- %s: %s" % (words["md.goal"], payload["goal"]))
    lines.append("- %s: %s" % (words["md.base"], payload["base"]))
    lines.append("- %s: %s" % (words["md.base_commit"],
                               payload["base_commit"]))
    lines.append("- task_sha256: %s" % payload["task_sha256"])
    lines.append("- body_sha256: %s" % payload["body_sha256"])
    lines.append("")
    lines.append("## %s" % words["md.changed"])
    lines.append("")
    lines.append("| %s | %s | %s | %s |" % (words["md.h_path"],
                                            words["md.h_status"],
                                            words["md.h_sha"],
                                            words["md.h_scope"]))
    lines.append("| --- | --- | --- | --- |")
    for entry in payload["changed"]:
        lines.append("| %s | %s | %s | %s |" % (
            _cell(entry["path"]), entry["status"],
            _cell(entry["sha256"]),
            words["scope.in"] if entry["in_scope"]
            else words["scope.out"]))
    lines.append("")
    lines.append("## %s" % words["md.out_of_scope"])
    lines.append("")
    _list_lines(lines, payload["out_of_scope"], words)
    lines.append("")
    lines.append("## %s" % words["md.verify"])
    lines.append("")
    lines.append("| %s | %s | %s | %s | %s | %s | %s |" % (
        words["md.h_name"], words["md.h_status"],
        words["md.h_returncode"], words["md.h_ok"],
        words["md.h_expect"], words["md.h_bytes"],
        words["md.h_tail"]))
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for result in payload["verify"]:
        lines.append("| %s | %s | %s | %s | %s | %s | %s |" % (
            _cell(result["name"]), result["status"],
            _cell(result["returncode"]), _cell(result["ok"]),
            _cell(result["expect_rc"]), _cell(result["output_bytes"]),
            _cell(result["output_tail_sha256"])))
    lines.append("")
    lines.append("## %s" % words["md.touched"])
    lines.append("")
    _list_lines(lines, payload["touched_by_verify"], words)
    lines.append("")
    lines.append("## %s" % words["md.text_checks"])
    lines.append("")
    checks = payload["text_checks"]
    lines.append("- utf8_errors: %s" % _joined(
        checks["utf8_errors"], words))
    lines.append("- crlf_files: %s" % _joined(
        checks["crlf_files"], words))
    lines.append("- wordlist_sha256: %s" % (
        checks["wordlist_sha256"] if checks["wordlist_sha256"]
        else words["md.none"]))
    lines.append("- wordlist_findings:")
    if checks["wordlist_findings"]:
        for finding in checks["wordlist_findings"]:
            lines.append("  - %s: %d" % (finding["path"],
                                         finding["matches"]))
    else:
        lines.append("  - %s" % words["md.none"])
    lines.append("")
    lines.append("## %s" % words["md.limits"])
    lines.append("")
    limits = payload["limits"]
    if limits:
        for key in sorted(limits):
            lines.append("- %s: %d" % (key, limits[key]))
    else:
        lines.append("- %s" % words["md.none"])
    lines.append("- %s: %s" % (
        words["md.limits_exceeded"],
        _joined(payload["limits_exceeded"], words)))
    lines.append("- %s: %d %s, %d %s" % (
        words["md.lines"], payload["lines"]["added"],
        words["md.added"], payload["lines"]["deleted"],
        words["md.deleted"]))
    lines.append("")
    lines.append("## %s" % words["md.unverified"])
    lines.append("")
    _list_lines(lines, payload["unverified"], words)
    lines.append("")
    lines.append("## %s" % words["md.summary"])
    lines.append("")
    for key in ("changed", "out_of_scope", "verify_ok", "verify_fail",
                "verify_not_run", "text_findings"):
        lines.append("- %s: %d" % (key, payload["summary"][key]))
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(lines) + "\n")


def _list_lines(lines: list, items, words: dict) -> None:
    if items:
        for item in items:
            lines.append("- %s" % item)
    else:
        lines.append("- %s" % words["md.none"])


def _joined(items, words: dict) -> str:
    if items:
        return ", ".join(items)
    return words["md.none"]
