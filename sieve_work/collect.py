"""Reading the working tree through Git: read-only commands only.

The commands are ``rev-parse``, ``diff --name-status``, ``diff
--numstat`` and ``ls-files --others``; nothing here writes to the
repository or to the working tree.
"""

import hashlib
import os
import subprocess
from pathlib import Path

_CHUNK = 65536


def _git(root: Path, args: list) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=str(root),
                          stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE)


def find_toplevel(cwd):
    """The repository's root, or None outside a repository."""
    proc = _git(Path(cwd), ["rev-parse", "--show-toplevel"])
    if proc.returncode != 0:
        return None
    return Path(os.fsdecode(proc.stdout.strip()))


def resolve_base(root, base: str):
    """The commit id the base names, or None when it does not
    resolve."""
    proc = _git(Path(root), ["rev-parse", "--verify", "--quiet",
                             base + "^{commit}"])
    if proc.returncode != 0:
        return None
    return os.fsdecode(proc.stdout.strip())


def hash_file(path) -> str:
    """The SHA-256 of the file's bytes, or None when it cannot be
    read."""
    digest = hashlib.sha256()
    try:
        with open(path, "rb") as handle:
            while True:
                block = handle.read(_CHUNK)
                if not block:
                    break
                digest.update(block)
    except OSError:
        return None
    return digest.hexdigest()


def collect(root, base_commit: str) -> list:
    """[(path, status, sha256)] of every changed file against the
    base: the tracked changes and the untracked files, sorted by
    path.  The status is one of M / A / D (any other letter Git may
    hand over reads as M) and a deleted file's sha256 is None."""
    root = Path(root)
    statuses = {}
    proc = _git(root, ["diff", "--name-status", "-z", "--no-renames",
                       base_commit])
    tokens = proc.stdout.split(b"\0")
    index = 0
    while index + 1 < len(tokens):
        letter = tokens[index][:1]
        raw_path = tokens[index + 1]
        index += 2
        if not raw_path:
            continue
        if letter == b"A":
            status = "A"
        elif letter == b"D":
            status = "D"
        else:
            status = "M"
        statuses[os.fsdecode(raw_path)] = status
    proc = _git(root, ["ls-files", "--others", "--exclude-standard",
                       "-z"])
    for raw_path in proc.stdout.split(b"\0"):
        if not raw_path:
            continue
        statuses[os.fsdecode(raw_path)] = "A"
    rows = []
    for path in sorted(statuses):
        status = statuses[path]
        if status == "D":
            sha = None
        else:
            sha = hash_file(root / path)
        rows.append((path, status, sha))
    return rows


def count_lines(root, base_commit: str) -> tuple:
    """(added, deleted, binary_paths): the work's line counts.  The
    tracked changes ride the numstat form, the untracked text files
    ride as whole additions; a file with a NUL byte counts no lines
    and rides the binary list."""
    root = Path(root)
    added = deleted = 0
    binary = []
    proc = _git(root, ["diff", "--numstat", "-z", "--no-renames",
                       base_commit])
    for token in proc.stdout.split(b"\0"):
        if not token:
            continue
        parts = token.split(b"\t")
        if len(parts) < 3:
            continue
        count_added, count_deleted = parts[0], parts[1]
        path = os.fsdecode(b"\t".join(parts[2:]))
        if count_added == b"-" or count_deleted == b"-":
            binary.append(path)
            continue
        added += int(count_added)
        deleted += int(count_deleted)
    proc = _git(root, ["ls-files", "--others", "--exclude-standard",
                       "-z"])
    for raw_path in proc.stdout.split(b"\0"):
        if not raw_path:
            continue
        path = os.fsdecode(raw_path)
        try:
            data = (root / path).read_bytes()
        except OSError:
            binary.append(path)
            continue
        if b"\x00" in data:
            binary.append(path)
            continue
        added += _line_count(data)
    return added, deleted, binary


def _line_count(data: bytes) -> int:
    """The lines the bytes carry: one per newline, plus the last one
    when it does not end in a newline (the same count the numstat
    form rides)."""
    if not data:
        return 0
    count = data.count(b"\n")
    if not data.endswith(b"\n"):
        count += 1
    return count
