"""The run: the design values, the deterministic receipt, the stop
rules and the input errors."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

import gitrepo

_OK = {"name": "ok", "argv": [sys.executable, "-c", "raise SystemExit(0)"]}
_BAD = {"name": "bad", "argv": [sys.executable, "-c", "raise SystemExit(3)"]}
_LAST = {"name": "last", "argv": [sys.executable, "-c",
                                  "raise SystemExit(0)"]}


def _design_task(root: Path, **extra) -> Path:
    payload = {
        "schema": 1,
        "goal": "confirm the sample work",
        "allowed_paths": ["src/**"],
        "verify": [dict(_OK), dict(_BAD), dict(_LAST)],
    }
    payload.update(extra)
    return gitrepo.write_task(root.parent, payload)


class TestRunDesignValues(unittest.TestCase):
    """The design values: 3 changed files, docs/n.md out of scope,
    the verification ok / bad / last, the exit code 1."""

    def test_the_design_value_run(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, base_commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            task_path = _design_task(root)
            receipt_path = Path(tmp) / "receipt.json"
            with gitrepo.at(root):
                code = gitrepo.call(["run", str(task_path),
                                     "-o", str(receipt_path)])
            self.assertEqual(code, 1)
            data = json.loads(
                receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(
                [entry["path"] for entry in data["changed"]],
                ["docs/n.md", "src/a.py", "src/new.py"])
            self.assertEqual(
                [entry["status"] for entry in data["changed"]],
                ["M", "M", "A"])
            self.assertEqual(data["out_of_scope"], ["docs/n.md"])
            self.assertEqual([entry["name"] for entry
                              in data["verify"]],
                             ["ok", "bad", "last"])
            self.assertEqual(data["verify"][0]["status"], "ran")
            self.assertEqual(data["verify"][0]["returncode"], 0)
            self.assertTrue(data["verify"][0]["ok"])
            self.assertEqual(data["verify"][1]["returncode"], 3)
            self.assertFalse(data["verify"][1]["ok"])
            self.assertEqual(data["verify"][2]["status"], "not_run")
            self.assertIsNone(data["verify"][2]["returncode"])
            self.assertIsNone(data["verify"][2]["output_bytes"])
            self.assertIsNone(data["verify"][2]["output_tail_sha256"])
            self.assertEqual(data["unverified"],
                             ["text_paths_not_set",
                              "verify_not_run:last"])
            self.assertEqual(data["summary"], {
                "changed": 3, "out_of_scope": 1, "verify_ok": 1,
                "verify_fail": 1, "verify_not_run": 1,
                "text_findings": 0})
            self.assertEqual(data["base"], "HEAD")
            self.assertEqual(data["base_commit"], base_commit)
            self.assertEqual(data["goal"], "confirm the sample work")
            # the receipt rides schema 2 since the limits ride in it
            self.assertEqual(data["schema"], 2)
            self.assertEqual(data["touched_by_verify"], [])

    def test_the_scope_flags_read_true_and_false(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            task_path = _design_task(root)
            receipt_path = Path(tmp) / "receipt.json"
            with gitrepo.at(root):
                gitrepo.call(["run", str(task_path),
                              "-o", str(receipt_path)])
            data = json.loads(
                receipt_path.read_text(encoding="utf-8"))
            flags = {entry["path"]: entry["in_scope"]
                     for entry in data["changed"]}
            self.assertEqual(flags, {
                "docs/n.md": False, "src/a.py": True,
                "src/new.py": True})

    def test_the_file_hashes_read_the_worktree(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            task_path = _design_task(root)
            receipt_path = Path(tmp) / "receipt.json"
            with gitrepo.at(root):
                gitrepo.call(["run", str(task_path),
                              "-o", str(receipt_path)])
            data = json.loads(
                receipt_path.read_text(encoding="utf-8"))
            import hashlib
            for entry in data["changed"]:
                sha = hashlib.sha256(
                    (root / entry["path"]).read_bytes()).hexdigest()
                self.assertEqual(entry["sha256"], sha)
            # a deleted file rides with a null hash
            (root / "src" / "new.py").unlink()
            (root / "docs" / "n.md").unlink()
            second = Path(tmp) / "second.json"
            with gitrepo.at(root):
                gitrepo.call(["run", str(task_path),
                              "-o", str(second)])
            data = json.loads(second.read_text(encoding="utf-8"))
            rows = {entry["path"]: entry
                    for entry in data["changed"]}
            # a tracked deletion rides with a null hash; an untracked
            # file that vanishes leaves no trace at all
            self.assertIsNone(rows["docs/n.md"]["sha256"])
            self.assertEqual(rows["docs/n.md"]["status"], "D")
            self.assertNotIn("src/new.py", rows)


class TestRunDeterminism(unittest.TestCase):

    def _run_twice(self, tmp: Path, root: Path, task_path: Path):
        first = Path(tmp) / "one.json"
        second = Path(tmp) / "two.json"
        first_md = Path(tmp) / "one.md"
        second_md = Path(tmp) / "two.md"
        with gitrepo.at(root):
            gitrepo.call(["run", str(task_path), "-o", str(first),
                          "--md", str(first_md)])
            gitrepo.call(["run", str(task_path), "-o", str(second),
                          "--md", str(second_md)])
        return first, second, first_md, second_md

    def test_the_same_input_gives_the_same_bytes(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            task_path = _design_task(root)
            first, second, first_md, second_md = self._run_twice(
                Path(tmp), root, task_path)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            self.assertEqual(first_md.read_bytes(),
                             second_md.read_bytes())

    def test_the_receipt_body_hash_reads_back(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            task_path = _design_task(root)
            receipt_path = Path(tmp) / "receipt.json"
            with gitrepo.at(root):
                gitrepo.call(["run", str(task_path),
                              "-o", str(receipt_path)])
            from sieve_work.receipt import body_hash_of
            data = json.loads(
                receipt_path.read_text(encoding="utf-8"))
            claimed, actual = body_hash_of(data)
            self.assertEqual(claimed, actual)
            # the file is UTF-8 with LF only and one trailing newline
            raw = receipt_path.read_bytes()
            self.assertNotIn(b"\r", raw)
            self.assertTrue(raw.endswith(b"\n"))


class TestRunScopeAndStop(unittest.TestCase):

    def test_the_wide_scope_gives_exit_0(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            task_path = _design_task(
                root, allowed_paths=["src/**", "docs/**"],
                verify=[dict(_OK)])
            receipt_path = Path(tmp) / "receipt.json"
            with gitrepo.at(root):
                code = gitrepo.call(["run", str(task_path),
                                     "-o", str(receipt_path)])
            self.assertEqual(code, 0)
            data = json.loads(
                receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(data["out_of_scope"], [])
            self.assertEqual(data["summary"]["out_of_scope"], 0)

    def test_the_forbidden_paths_stay_out_of_scope(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            task_path = _design_task(
                root, forbidden_paths=["src/new.py"])
            receipt_path = Path(tmp) / "receipt.json"
            with gitrepo.at(root):
                code = gitrepo.call(["run", str(task_path),
                                     "-o", str(receipt_path)])
            self.assertEqual(code, 1)
            data = json.loads(
                receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(data["out_of_scope"],
                             ["docs/n.md", "src/new.py"])

    def test_stop_on_false_runs_everything(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            task_path = _design_task(root, stop_on_fail=False)
            receipt_path = Path(tmp) / "receipt.json"
            with gitrepo.at(root):
                code = gitrepo.call(["run", str(task_path),
                                     "-o", str(receipt_path)])
            self.assertEqual(code, 1)
            data = json.loads(
                receipt_path.read_text(encoding="utf-8"))
            self.assertEqual([entry["status"] for entry
                              in data["verify"]],
                             ["ran", "ran", "ran"])
            self.assertEqual(data["summary"]["verify_ok"], 2)
            self.assertEqual(data["summary"]["verify_fail"], 1)
            self.assertEqual(data["unverified"],
                             ["text_paths_not_set"])

    def test_a_clean_repository_has_no_changes(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            task_path = _design_task(root, verify=[dict(_OK)])
            receipt_path = Path(tmp) / "receipt.json"
            with gitrepo.at(root):
                code = gitrepo.call(["run", str(task_path),
                                     "-o", str(receipt_path)])
            self.assertEqual(code, 0)
            data = json.loads(
                receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(data["changed"], [])
            self.assertEqual(data["out_of_scope"], [])

    def test_the_touched_files_are_observed(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            task_path = _design_task(root, verify=[
                {"name": "maker", "argv": [sys.executable, "-c",
                 "open('src/made-by-verify.txt', 'w')"
                 ".write('x')"]}])
            receipt_path = Path(tmp) / "receipt.json"
            with gitrepo.at(root):
                gitrepo.call(["run", str(task_path),
                              "-o", str(receipt_path)])
            data = json.loads(
                receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(data["touched_by_verify"],
                             ["src/made-by-verify.txt"])
            # the verifier's file is not the work's change: it rides
            # touched_by_verify only, not the changed list
            rows = {entry["path"] for entry in data["changed"]}
            self.assertNotIn("src/made-by-verify.txt", rows)


class TestRunTimeout(unittest.TestCase):
    """The one timing-bound test: the limit of 1 second against a
    command that sleeps far longer.  The outcome is decisive."""

    def test_the_timeout_stops_the_command(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            task_path = _design_task(root, verify=[
                {"name": "slow",
                 "argv": [sys.executable, "-c",
                          "import time; time.sleep(3)"],
                 "timeout_seconds": 1}])
            receipt_path = Path(tmp) / "receipt.json"
            with gitrepo.at(root):
                code = gitrepo.call(["run", str(task_path),
                                     "-o", str(receipt_path)])
            self.assertEqual(code, 1)
            data = json.loads(
                receipt_path.read_text(encoding="utf-8"))
            entry = data["verify"][0]
            self.assertEqual(entry["status"], "timed_out")
            self.assertIsNone(entry["returncode"])
            self.assertFalse(entry["ok"])
            self.assertEqual(entry["output_bytes"], 0)
            self.assertIn("verify_timed_out:slow", data["unverified"])
            self.assertEqual(data["summary"]["verify_fail"], 1)


class TestRunInputErrors(unittest.TestCase):

    def test_an_existing_output_stops_at_2(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            task_path = _design_task(root)
            receipt_path = Path(tmp) / "receipt.json"
            receipt_path.write_bytes(b"keep me")
            with gitrepo.at(root):
                code = gitrepo.call(["run", str(task_path),
                                     "-o", str(receipt_path)])
            self.assertEqual(code, 2)
            self.assertEqual(receipt_path.read_bytes(), b"keep me")

    def test_an_existing_markdown_stops_at_2(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            task_path = _design_task(root)
            md_path = Path(tmp) / "receipt.md"
            md_path.write_bytes(b"keep me")
            receipt_path = Path(tmp) / "receipt.json"
            with gitrepo.at(root):
                code = gitrepo.call(["run", str(task_path),
                                     "-o", str(receipt_path),
                                     "--md", str(md_path)])
            self.assertEqual(code, 2)
            self.assertFalse(receipt_path.exists())
            self.assertEqual(md_path.read_bytes(), b"keep me")

    def test_a_wrong_base_stops_at_2(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            task_path = _design_task(root, base="no-such-ref")
            receipt_path = Path(tmp) / "receipt.json"
            with gitrepo.at(root):
                code = gitrepo.call(["run", str(task_path),
                                     "-o", str(receipt_path)])
            self.assertEqual(code, 2)
            self.assertFalse(receipt_path.exists())

    def test_a_bad_task_stops_at_2(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            task_path = gitrepo.write_task(
                Path(tmp), {"schema": 1, "goal": "g",
                            "allowed_paths": ["src/**"],
                            "surprise": 1})
            receipt_path = Path(tmp) / "receipt.json"
            with gitrepo.at(root):
                code = gitrepo.call(["run", str(task_path),
                                     "-o", str(receipt_path)])
            self.assertEqual(code, 2)
            self.assertFalse(receipt_path.exists())

    def test_the_run_needs_a_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, _commit = gitrepo.make_repo(Path(tmp))
            task_path = _design_task(root)
            receipt_path = Path(tmp) / "receipt.json"
            with gitrepo.isolated_git(tmp), \
                    gitrepo.at(Path(tmp)):
                code = gitrepo.call(["run", str(task_path),
                                     "-o", str(receipt_path)])
            self.assertEqual(code, 2)
            self.assertFalse(receipt_path.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
