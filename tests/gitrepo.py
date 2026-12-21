"""The fixture repository: a tiny Git repository with fixed
identities and fixed contents, so the tests depend on no
environment.  The Git config rides an isolated empty file (the
``/dev/null`` equivalent, spelled as a file for every OS) and the
identity rides ``-c`` options on every call."""

import contextlib
import os
import subprocess
from pathlib import Path

_IDENTITY = (
    "-c", "user.name=Sieve Work Tests",
    "-c", "user.email=work@example.invalid",
    "-c", "commit.gpgsign=false",
    "-c", "core.autocrlf=false",
    "-c", "init.defaultBranch=main",
)

_ISOLATED = ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM", "GIT_DIR",
             "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_AUTHOR_NAME",
             "GIT_COMMITTER_NAME", "GIT_AUTHOR_EMAIL",
             "GIT_COMMITTER_EMAIL")

_LOCALE = ("LC_ALL", "LC_MESSAGES", "LANG")


@contextlib.contextmanager
def isolated_git(tmp: Path):
    """Point the global and the system Git config at one empty file,
    drop the identity variables and pin the locale, so no user config
    and no user language reach the fixture or the command under test
    (the tests that need a language pass ``--lang``)."""
    empty = Path(tmp) / "git-config-empty"
    if not empty.exists():
        empty.write_bytes(b"")
    saved = {name: os.environ.get(name)
             for name in _ISOLATED + _LOCALE}
    for name in _ISOLATED + _LOCALE:
        os.environ.pop(name, None)
    os.environ["GIT_CONFIG_GLOBAL"] = str(empty)
    os.environ["GIT_CONFIG_SYSTEM"] = str(empty)
    os.environ["LC_ALL"] = "C"
    try:
        yield
    finally:
        for name, value in saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def git(root: Path, *args) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *_IDENTITY, *args], cwd=str(root),
                          capture_output=True)


def make_repo(tmp: Path) -> tuple:
    """(root, base_commit): the base commit carries src/a.py and
    docs/n.md."""
    root = Path(tmp) / "repo"
    (root / "src").mkdir(parents=True)
    (root / "docs").mkdir()
    (root / "src" / "a.py").write_bytes(b"print(1)\n")
    (root / "docs" / "n.md").write_bytes(b"# n\n")
    git(root, "init", "-q", ".")
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "base")
    commit = git(root, "rev-parse", "HEAD").stdout.decode().strip()
    return root, commit


def break_worktree(root: Path) -> None:
    """The working tree of the design values: src/a.py changed,
    src/new.py added untracked, docs/n.md changed."""
    (root / "src" / "a.py").write_bytes(b"print(2)\n")
    (root / "src" / "new.py").write_bytes(b"new\n")
    (root / "docs" / "n.md").write_bytes(b"# n2\n")


def break_worktree_with_lines(root: Path) -> None:
    """The working tree for the line counts: one line added to
    src/a.py, one line added to docs/n.md, and src/new.py added
    untracked with one line, so the counts ride added 3 / deleted 0."""
    with open(root / "src" / "a.py", "a", encoding="utf-8",
              newline="\n") as handle:
        handle.write("print(2)\n")
    with open(root / "docs" / "n.md", "a", encoding="utf-8",
              newline="\n") as handle:
        handle.write("# n2\n")
    (root / "src" / "new.py").write_bytes(b"new\n")


def write_task(root: Path, payload: dict, name: str = "task.json") -> Path:
    import json
    path = Path(root) / name
    path.write_text(json.dumps(payload, ensure_ascii=False,
                               indent=1) + "\n", encoding="utf-8")
    return path


def call(argv: list) -> int:
    """The command in this process (the exit code is the return
    value)."""
    from sieve_work.cli import main
    return main(argv)


@contextlib.contextmanager
def at(root: Path):
    """The process cwd inside the fixture (the run works on the
    repository the cwd sits in)."""
    saved = os.getcwd()
    os.chdir(str(root))
    try:
        yield
    finally:
        os.chdir(saved)
