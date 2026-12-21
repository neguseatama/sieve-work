"""The run: the collection, the scope, the verification in order,
the text checks and the receipt.  The work tree is observed only;
the files the command writes are the receipt files it was given."""

import os
import signal
import subprocess
import sys
from pathlib import Path

from . import collect, errors, i18n, match, receipt, task
from .canonical import payload_sha256, sha256_hex
from .task import TaskError

_TAIL_BYTES = 2048


def run_task(task_path, out_path, md_path, wordlist_path, lang) -> int:
    words = i18n.ui(lang)
    try:
        loaded = task.load(task_path)
    except TaskError as exc:
        print(errors.render(words, exc), file=sys.stderr)
        return 2
    out = Path(out_path)
    md = Path(md_path) if md_path else None
    for target in (out, md):
        if target is not None and target.exists():
            print(words["run.exists"] % target, file=sys.stderr)
            return 2
    word_words = None
    wordlist_sha = None
    if wordlist_path is not None:
        try:
            raw = Path(wordlist_path).read_bytes()
        except OSError:
            print(words["run.wordlist"] % wordlist_path,
                  file=sys.stderr)
            return 2
        try:
            word_words = load_wordlist(raw.decode("utf-8"))
        except UnicodeDecodeError:
            print(words["run.wordlist"] % wordlist_path,
                  file=sys.stderr)
            return 2
        wordlist_sha = sha256_hex(raw)
    root = collect.find_toplevel(Path.cwd())
    if root is None:
        print(words["cli.not_repo"], file=sys.stderr)
        return 2
    plan = task.with_defaults(loaded)
    base_commit = collect.resolve_base(root, plan["base"])
    if base_commit is None:
        print(words["run.no_base"] % plan["base"], file=sys.stderr)
        return 2

    rows = collect.collect(root, base_commit)
    entries = [
        {
            "path": path,
            "status": status,
            "sha256": sha,
            "in_scope": _in_scope(plan, path),
        }
        for path, status, sha in rows
    ]
    out_of_scope = [entry["path"] for entry in entries
                    if not entry["in_scope"]]
    counted_added, counted_deleted, binary_paths = \
        collect.count_lines(root, base_commit)
    line_counts = {"added": counted_added,
                   "deleted": counted_deleted}
    limits = dict(plan["limits"]) if "limits" in plan else {}
    exceeded = _limits_exceeded(limits, len(entries), line_counts)

    results = []
    failed = False
    for entry in plan["verify"]:
        if failed:
            results.append(_not_run_entry(entry))
            continue
        result = _run_command(entry, root)
        results.append(result)
        if not result["ok"] and plan["stop_on_fail"]:
            failed = True

    pre_map = {path: sha for path, _status, sha in rows}
    post_rows = collect.collect(root, base_commit)
    post_map = {path: sha for path, _status, sha in post_rows}
    touched = sorted(
        path for path in set(pre_map) | set(post_map)
        if pre_map.get(path) != post_map.get(path))

    unverified = []
    for result in results:
        if result["status"] == "not_run":
            unverified.append("verify_not_run:%s" % result["name"])
        elif result["status"] == "timed_out":
            unverified.append("verify_timed_out:%s" % result["name"])
    checks = _text_checks(entries, plan, root, word_words,
                          wordlist_sha, unverified)
    unverified.extend("binary_lines_unknown:%s" % path
                      for path in sorted(set(binary_paths)))
    unverified.sort()

    ok_count = sum(1 for result in results
                   if result["status"] == "ran" and result["ok"])
    fail_count = sum(1 for result in results
                     if (result["status"] == "ran"
                         and not result["ok"])
                     or result["status"] == "timed_out")
    not_run_count = sum(1 for result in results
                        if result["status"] == "not_run")
    text_findings = (len(checks["utf8_errors"])
                     + len(checks["crlf_files"])
                     + len(checks["wordlist_findings"]))
    summary = {
        "changed": len(entries),
        "out_of_scope": len(out_of_scope),
        "verify_ok": ok_count,
        "verify_fail": fail_count,
        "verify_not_run": not_run_count,
        "text_findings": text_findings,
    }
    payload = {
        "schema": receipt.RECEIPT_SCHEMA,
        "task_sha256": payload_sha256(loaded),
        "goal": plan["goal"],
        "base": plan["base"],
        "base_commit": base_commit,
        "changed": entries,
        "out_of_scope": out_of_scope,
        "lines": line_counts,
        "limits": limits,
        "limits_exceeded": exceeded,
        "verify": results,
        "touched_by_verify": touched,
        "text_checks": checks,
        "unverified": unverified,
        "summary": summary,
    }
    payload = receipt.with_body_hash(payload)
    receipt.write_json(payload, out)
    if md is not None:
        receipt.write_markdown(payload, md, words)

    lines = []
    for entry in entries:
        if not entry["in_scope"]:
            lines.append(words["run.out_of_scope"] % entry["path"])
    for result in results:
        if result["status"] == "not_run":
            lines.append(words["run.not_run"] % result["name"])
        elif result["status"] == "timed_out":
            lines.append(words["run.timed_out"] % result["name"])
        elif not result["ok"]:
            lines.append(words["run.failed"] % result["name"])
    for path in sorted(set(checks["utf8_errors"])
                       | set(checks["crlf_files"])):
        lines.append(words["run.text_finding"] % path)
    for finding in checks["wordlist_findings"]:
        lines.append(words["run.word_finding"]
                     % (finding["path"], finding["matches"]))
    if exceeded:
        lines.append(words["run.limits_exceeded"] % ", ".join(exceeded))
    for item in unverified:
        lines.append(words["run.unverified"] % item)
    lines.append(words["run.summary"]
                 % (summary["changed"], summary["out_of_scope"],
                    summary["verify_ok"], summary["verify_fail"],
                    summary["verify_not_run"],
                    summary["text_findings"]))
    print("\n".join(lines))
    good = (not out_of_scope and fail_count == 0
            and not_run_count == 0 and text_findings == 0
            and not exceeded)
    return 0 if good else 1


def _limits_exceeded(limits: dict, changed: int,
                     lines: dict) -> list:
    """The caps the work ran past, the closed key words in ascending
    order."""
    exceeded = []
    if "max_changed_files" in limits \
            and changed > limits["max_changed_files"]:
        exceeded.append("max_changed_files")
    if "max_added_lines" in limits \
            and lines["added"] > limits["max_added_lines"]:
        exceeded.append("max_added_lines")
    if "max_deleted_lines" in limits \
            and lines["deleted"] > limits["max_deleted_lines"]:
        exceeded.append("max_deleted_lines")
    return sorted(exceeded)


def _in_scope(plan: dict, path: str) -> bool:
    if match.any_match(plan["forbidden_paths"], path):
        return False
    return match.any_match(plan["allowed_paths"], path)


def load_wordlist(text: str) -> list:
    """One word per line; a line that starts with ``#`` is a
    comment."""
    words = []
    for line in text.splitlines():
        word = line.strip()
        if word and not word.startswith("#"):
            words.append(word)
    return words


def _run_command(entry: dict, root: Path) -> dict:
    argv = entry["argv"]
    limit = entry["timeout_seconds"]
    result = {
        "name": entry["name"],
        "argv": list(argv),
        "expect_rc": entry["expect_rc"],
        "returncode": None,
        "ok": False,
        "status": "ran",
        "output_bytes": 0,
        "output_tail_sha256": sha256_hex(b""),
    }
    try:
        proc = subprocess.Popen(
            argv, cwd=str(root), stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            start_new_session=(os.name != "nt"))
    except OSError:
        return result
    timed_out = False
    try:
        out, err = proc.communicate(timeout=limit)
    except subprocess.TimeoutExpired:
        timed_out = True
        _kill(proc)
        out, err = proc.communicate()
    data = (out or b"") + (err or b"")
    result["output_bytes"] = len(data)
    result["output_tail_sha256"] = sha256_hex(data[-_TAIL_BYTES:])
    if timed_out:
        result["status"] = "timed_out"
        return result
    result["returncode"] = proc.returncode
    result["ok"] = proc.returncode == entry["expect_rc"]
    return result


def _kill(proc) -> None:
    """Stop the command: the whole process group on POSIX (the child
    runs in its own session), the direct child on Windows."""
    if os.name != "nt":
        try:
            os.killpg(proc.pid, signal.SIGKILL)
            return
        except OSError:
            pass
    proc.kill()


def _not_run_entry(entry: dict) -> dict:
    return {
        "name": entry["name"],
        "argv": list(entry["argv"]),
        "expect_rc": entry["expect_rc"],
        "returncode": None,
        "ok": False,
        "status": "not_run",
        "output_bytes": None,
        "output_tail_sha256": None,
    }


def _text_checks(entries, plan, root, word_words, wordlist_sha,
                 unverified) -> dict:
    """The text rules over the changed files that text_paths reaches:
    the UTF-8 readability, the LF-only line endings and the word
    list's line counts.  A word and a line never leave this module
    (only the path and the count ride out)."""
    checks = {
        "utf8_errors": [],
        "crlf_files": [],
        "wordlist_sha256": wordlist_sha,
        "wordlist_findings": [],
    }
    text_paths = plan.get("text_paths")
    if text_paths is None:
        unverified.append("text_paths_not_set")
        return checks
    if word_words is None:
        unverified.append("wordlist_not_given")
    for entry in entries:
        path = entry["path"]
        if entry["status"] == "D":
            continue
        if not match.any_match(text_paths, path):
            continue
        try:
            data = (Path(root) / path).read_bytes()
        except OSError:
            continue
        if b"\x00" in data:
            unverified.append("binary_skipped:%s" % path)
            continue
        if b"\r" in data:
            checks["crlf_files"].append(path)
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            checks["utf8_errors"].append(path)
            continue
        if word_words is None:
            continue
        count = 0
        for line in text.splitlines():
            if any(word in line for word in word_words):
                count += 1
        if count:
            checks["wordlist_findings"].append(
                {"path": path, "matches": count})
    return checks
