"""The distribution test: the wheel installs into a fresh venv outside
the repository, the self-check passes, the commands run in a fixture
repository and the two receipts read byte-identical, and the wheel
metadata carries no runtime dependency (the standard library only)."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
import venv
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(_ROOT))

import gitrepo  # noqa: E402


def _normalized_requires(lines) -> list:
    """The declared dependencies as (name, sorted specifiers) - the
    metadata layer may reorder the version specifiers."""
    import re
    rows = []
    for line in lines:
        name = re.split(r"[<>=!~]", line, 1)[0]
        parts = re.findall(r"[<>=!~]+[^,;]+", line)
        rows.append((name.strip(), sorted(part.strip() for part in parts)))
    return sorted(rows)


# the command runs on the standard library alone: no runtime
# dependency is declared (the pytest line rides the test extra only)
_REQUIRES_DIST = []


class TestInstalledWheel(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        base = Path(cls._tmp.name)
        dist = base / "dist"
        subprocess.run(
            [sys.executable, "-m", "pip", "wheel", ".", "--no-deps",
             "-w", str(dist)],
            cwd=_ROOT, check=True, capture_output=True, timeout=600)
        wheels = list(dist.glob("sieve_work-*.whl"))
        cls.wheel = wheels[0]
        cls.venv_dir = base / "venv"
        venv.create(cls.venv_dir, with_pip=True)
        subprocess.run(
            [cls.venv_python(), "-m", "pip", "install", str(cls.wheel)],
            check=True, capture_output=True, timeout=1200)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    @classmethod
    def venv_python(cls):
        # the venv's executable: Scripts\python.exe on Windows, bin/python
        # elsewhere (os.name == "nt" / sys.platform == "win32")
        if os.name == "nt" or sys.platform == "win32":
            return str(cls.venv_dir / "Scripts" / "python.exe")
        return str(cls.venv_dir / "bin" / "python")

    @classmethod
    def venv_script(cls):
        # the console script: Scripts\sieve-work.exe on Windows,
        # bin/sieve-work elsewhere
        if os.name == "nt" or sys.platform == "win32":
            return str(cls.venv_dir / "Scripts" / "sieve-work.exe")
        return str(cls.venv_dir / "bin" / "sieve-work")

    def test_the_declared_dependencies(self):
        proc = subprocess.run(
            [self.venv_python(), "-c",
             "import importlib.metadata as m; "
             "print('\\n'.join(m.metadata('sieve-work')"
             ".get_all('Requires-Dist') or []))"],
            capture_output=True, encoding="utf-8", check=True, timeout=120)
        runtime = [line for line in proc.stdout.splitlines()
                   if line.strip() and 'extra == "test"' not in line]
        self.assertEqual(_normalized_requires(runtime), _REQUIRES_DIST)

    def test_self_check_passes_from_the_venv(self):
        proc = subprocess.run(
            [self.venv_python(), "-m", "sieve_work", "--self-check"],
            capture_output=True, encoding="utf-8", timeout=300)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_the_console_script_prints_the_version(self):
        proc = subprocess.run(
            [self.venv_script(), "--version"],
            capture_output=True, encoding="utf-8", timeout=120)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("sieve-work", proc.stdout)

    def test_the_commands_run_in_a_fixture_repository(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(Path(tmp)):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            task_path = gitrepo.write_task(
                Path(tmp), {"schema": 1,
                            "goal": "confirm the sample work",
                            "allowed_paths": ["src/**"],
                            "verify": [
                                {"name": "ok",
                                 "argv": [sys.executable, "-c",
                                          "raise SystemExit(0)"]}]}
            )
            first = Path(tmp) / "one.json"
            second = Path(tmp) / "two.json"
            for receipt in (first, second):
                proc = subprocess.run(
                    [self.venv_python(), "-m", "sieve_work",
                     "run", str(task_path), "-o", str(receipt)],
                    cwd=str(root), capture_output=True,
                    encoding="utf-8", timeout=300,
                    env=dict(os.environ))
                self.assertEqual(proc.returncode, 1,
                                 proc.stdout[-2000:] + proc.stderr)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            proc = subprocess.run(
                [self.venv_python(), "-m", "sieve_work",
                 "check", str(first), "--files"],
                cwd=str(root), capture_output=True,
                encoding="utf-8", timeout=300, env=dict(os.environ))
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(first.read_text(encoding="utf-8"))
            self.assertEqual(data["summary"]["changed"], 3)
            self.assertEqual(data["out_of_scope"], ["docs/n.md"])

    def _run_in_venv(self, argv: list, root: Path) -> subprocess.CompletedProcess:
        return subprocess.run(
            [self.venv_python(), "-m", "sieve_work", *argv],
            cwd=str(root), capture_output=True, encoding="utf-8",
            timeout=300, env=dict(os.environ))

    def test_the_language_flag_works_in_both_positions_for_plan(self):
        # the flag rides before or after the subcommand and picks the
        # same words
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(Path(tmp)):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            task_path = gitrepo.write_task(
                Path(tmp), {"schema": 1,
                            "goal": "confirm the sample work",
                            "allowed_paths": ["src/**"]})
            for lang in ("ja", "en"):
                with self.subTest(lang=lang):
                    front = self._run_in_venv(
                        ["--lang", lang, "plan", str(task_path)], root)
                    back = self._run_in_venv(
                        ["plan", str(task_path), "--lang", lang], root)
                    self.assertEqual(front.returncode, 0, front.stderr)
                    self.assertEqual(back.returncode, 0, back.stderr)
                    self.assertEqual(front.stdout, back.stdout)
                    if lang == "ja":
                        self.assertIn("目的: confirm the sample work",
                                      front.stdout)
                    else:
                        self.assertIn("goal: confirm the sample work",
                                      front.stdout)

    def test_the_position_after_the_subcommand_wins(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(Path(tmp)):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            task_path = gitrepo.write_task(
                Path(tmp), {"schema": 1,
                            "goal": "confirm the sample work",
                            "allowed_paths": ["src/**"]})
            back_ja = self._run_in_venv(
                ["plan", str(task_path), "--lang", "ja"], root)
            self.assertEqual(back_ja.returncode, 0, back_ja.stderr)
            mixed = self._run_in_venv(
                ["--lang", "en", "plan", str(task_path), "--lang", "ja"],
                root)
            self.assertEqual(mixed.returncode, 0, mixed.stderr)
            self.assertEqual(mixed.stdout, back_ja.stdout)
            back_en = self._run_in_venv(
                ["plan", str(task_path), "--lang", "en"], root)
            self.assertEqual(back_en.returncode, 0, back_en.stderr)
            mixed = self._run_in_venv(
                ["--lang", "ja", "plan", str(task_path), "--lang", "en"],
                root)
            self.assertEqual(mixed.returncode, 0, mixed.stderr)
            self.assertEqual(mixed.stdout, back_en.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
