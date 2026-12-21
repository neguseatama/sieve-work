"""The plan: the task view and the scope's reach, before anything
runs."""

import json
import tempfile
import unittest
from pathlib import Path

import gitrepo


class TestPlan(unittest.TestCase):

    def test_the_plan_shows_the_task_and_the_reach(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, base_commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            task_path = gitrepo.write_task(Path(tmp), {
                "schema": 1, "goal": "confirm the sample work",
                "allowed_paths": ["src/**"],
                "forbidden_paths": ["src/new.py"],
                "verify": [{"name": "unit",
                            "argv": ["python", "-m", "pytest",
                                     "-q"]}]})
            import contextlib
            import io
            stdout = io.StringIO()
            with gitrepo.at(root), contextlib.redirect_stdout(stdout):
                code = gitrepo.call(["plan", str(task_path)])
            self.assertEqual(code, 0)
            text = stdout.getvalue()
            self.assertIn("confirm the sample work", text)
            self.assertIn(base_commit, text)
            self.assertIn("src/**", text)
            self.assertIn("src/new.py", text)
            self.assertIn("unit", text)
            self.assertIn("python -m pytest -q", text)
            # the reach: 3 files, 2 in scope, 1 of them forbidden
            self.assertIn("docs/n.md", text)
            self.assertIn("src/a.py", text)

    def test_the_plan_counts_the_files(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            task_path = gitrepo.write_task(Path(tmp), {
                "schema": 1, "goal": "g",
                "allowed_paths": ["**"]})
            import contextlib
            import io
            stdout = io.StringIO()
            with gitrepo.at(root), contextlib.redirect_stdout(stdout):
                gitrepo.call(["plan", str(task_path)])
            self.assertIn("3", stdout.getvalue())

    def test_a_missing_base_is_shown_and_stays_at_0(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            task_path = gitrepo.write_task(Path(tmp), {
                "schema": 1, "goal": "g",
                "allowed_paths": ["src/**"],
                "base": "no-such-ref"})
            import contextlib
            import io
            stdout = io.StringIO()
            with gitrepo.at(root), contextlib.redirect_stdout(stdout):
                code = gitrepo.call(["plan", str(task_path)])
            self.assertEqual(code, 0)
            self.assertIn("no-such-ref", stdout.getvalue())

    def test_a_bad_task_stops_at_2(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            task_path = gitrepo.write_task(Path(tmp), {
                "schema": 2, "goal": "g",
                "allowed_paths": ["src/**"]})
            with gitrepo.at(root):
                self.assertEqual(
                    gitrepo.call(["plan", str(task_path)]), 2)

    def test_the_plan_needs_a_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, _commit = gitrepo.make_repo(Path(tmp))
            task_path = gitrepo.write_task(Path(tmp), {
                "schema": 1, "goal": "g",
                "allowed_paths": ["src/**"]})
            with gitrepo.isolated_git(tmp), gitrepo.at(Path(tmp)):
                self.assertEqual(
                    gitrepo.call(["plan", str(task_path)]), 2)

    def test_the_japanese_words_ride_through(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            task_path = gitrepo.write_task(Path(tmp), {
                "schema": 1, "goal": "サンプルの作業を確かめる",
                "allowed_paths": ["src/**"]})
            import contextlib
            import io
            stdout = io.StringIO()
            with gitrepo.at(root), contextlib.redirect_stdout(stdout):
                code = gitrepo.call(["plan", str(task_path),
                                     "--lang", "ja"])
            self.assertEqual(code, 0)
            text = stdout.getvalue()
            self.assertIn("目的: サンプルの作業を確かめる", text)
            self.assertIn("範囲内", text)
            self.assertIn("範囲外", text)
            self.assertIn("含めるパターン:", text)

    def test_the_plan_runs_nothing(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            task_path = gitrepo.write_task(Path(tmp), {
                "schema": 1, "goal": "g",
                "allowed_paths": ["src/**"],
                "verify": [{"name": "maker",
                            "argv": ["python", "-c",
                                     "open('made.txt', 'w')"
                                     ".write('x')"]}]})
            with gitrepo.at(root):
                gitrepo.call(["plan", str(task_path)])
            self.assertFalse((root / "made.txt").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
