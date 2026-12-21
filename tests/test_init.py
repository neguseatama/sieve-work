"""The init: the first task written from the command line's words,
the existing output's stop, and the same words' same bytes."""

import json
import tempfile
import unittest
from pathlib import Path

import gitrepo


class TestInit(unittest.TestCase):

    def test_the_written_task_passes_the_plan(self):
        # the design value: init -o t.json --allowed "src/**" hands a
        # task the plan reads at exit code 0
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            task_path = Path(tmp) / "t.json"
            with gitrepo.at(root):
                self.assertEqual(gitrepo.call(
                    ["init", "-o", str(task_path),
                     "--allowed", "src/**"]), 0)
                self.assertEqual(gitrepo.call(
                    ["plan", str(task_path)]), 0)
            payload = json.loads(
                task_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["schema"], 1)
            self.assertEqual(payload["allowed_paths"], ["src/**"])
            self.assertEqual(payload["base"], "HEAD")
            self.assertEqual(payload["verify"], [])
            self.assertIsInstance(payload["goal"], str)

    def test_the_defaults_carry_the_five_keys(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            task_path = Path(tmp) / "t.json"
            self.assertEqual(
                gitrepo.call(["init", "-o", str(task_path)]), 0)
            payload = json.loads(
                task_path.read_text(encoding="utf-8"))
            self.assertEqual(sorted(payload),
                             ["allowed_paths", "base", "goal",
                              "schema", "verify"])
            self.assertEqual(payload["allowed_paths"], ["**"])
            self.assertEqual(payload["goal"], "confirm the work")
            self.assertEqual(payload["verify"], [])

    def test_the_options_ride_in_the_given_order(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            task_path = Path(tmp) / "t.json"
            self.assertEqual(gitrepo.call(
                ["init", "-o", str(task_path),
                 "--goal", "confirm the wider work",
                 "--allowed", "src/**", "--allowed", "docs/**",
                 "--verify-cmd", "unit", "python", "-m", "pytest", "-q",
                 "--verify-cmd", "lint", "ruff", "check", "."]), 0)
            payload = json.loads(
                task_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["goal"], "confirm the wider work")
            self.assertEqual(payload["allowed_paths"],
                             ["src/**", "docs/**"])
            self.assertEqual(payload["verify"], [
                {"name": "unit",
                 "argv": ["python", "-m", "pytest", "-q"]},
                {"name": "lint", "argv": ["ruff", "check", "."]},
            ])

    def test_an_existing_output_stops_at_2(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            task_path = Path(tmp) / "t.json"
            task_path.write_bytes(b"keep me")
            self.assertEqual(
                gitrepo.call(["init", "-o", str(task_path)]), 2)
            self.assertEqual(task_path.read_bytes(), b"keep me")

    def test_a_bad_pattern_stops_at_2_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            task_path = Path(tmp) / "t.json"
            self.assertEqual(gitrepo.call(
                ["init", "-o", str(task_path),
                 "--allowed", "/etc"]), 2)
            self.assertFalse(task_path.exists())

    def test_a_duplicated_command_name_stops_at_2(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            task_path = Path(tmp) / "t.json"
            self.assertEqual(gitrepo.call(
                ["init", "-o", str(task_path),
                 "--verify-cmd", "a", "x",
                 "--verify-cmd", "a", "y"]), 2)
            self.assertFalse(task_path.exists())

    def test_the_same_words_give_the_same_bytes(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            first = Path(tmp) / "one.json"
            second = Path(tmp) / "two.json"

            def _init(out: Path) -> int:
                return gitrepo.call(
                    ["init", "-o", str(out),
                     "--goal", "confirm the sample work",
                     "--allowed", "src/**",
                     "--verify-cmd", "unit", "python", "-m", "pytest",
                     "-q"])

            self.assertEqual(_init(first), 0)
            self.assertEqual(_init(second), 0)
            self.assertEqual(first.read_bytes(), second.read_bytes())

    def test_the_init_needs_no_repository(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp), gitrepo.at(Path(tmp)):
            task_path = Path(tmp) / "t.json"
            self.assertEqual(
                gitrepo.call(["init", "-o", str(task_path)]), 0)
            self.assertTrue(task_path.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
