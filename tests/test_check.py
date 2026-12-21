"""The check: the receipt reads back, and every mismatch names its
item."""

import json
import tempfile
import unittest
from pathlib import Path

import gitrepo

_ROOT = Path(__file__).resolve().parent.parent


def _prepare(tmp: Path):
    """(root, task_path, receipt_path): a run over the design-value
    worktree, with the exit code 1."""
    root, _commit = gitrepo.make_repo(tmp)
    gitrepo.break_worktree(root)
    task_path = gitrepo.write_task(tmp, {
        "schema": 1, "goal": "confirm the sample work",
        "allowed_paths": ["src/**"], "verify": []})
    receipt_path = tmp / "receipt.json"
    with gitrepo.at(root):
        gitrepo.call(["run", str(task_path), "-o", str(receipt_path)])
    return root, task_path, receipt_path


class TestCheck(unittest.TestCase):

    def test_a_fresh_receipt_reads_back_at_0(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, task_path, receipt_path = _prepare(Path(tmp))
            with gitrepo.at(root):
                self.assertEqual(gitrepo.call(
                    ["check", str(receipt_path)]), 0)
                self.assertEqual(gitrepo.call(
                    ["check", str(receipt_path),
                     "--task", str(task_path)]), 0)
                self.assertEqual(gitrepo.call(
                    ["check", str(receipt_path), "--files"]), 0)
                self.assertEqual(gitrepo.call(
                    ["check", str(receipt_path),
                     "--task", str(task_path), "--files"]), 0)

    def test_a_rewritten_goal_names_body_sha256(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _task_path, receipt_path = _prepare(Path(tmp))
            data = json.loads(
                receipt_path.read_text(encoding="utf-8"))
            data["goal"] = data["goal"] + "x"
            receipt_path.write_text(json.dumps(data),
                                    encoding="utf-8")
            with gitrepo.at(root):
                self.assertEqual(gitrepo.call(
                    ["check", str(receipt_path)]), 1)

    def test_a_dropped_body_hash_stops_at_2(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _task_path, receipt_path = _prepare(Path(tmp))
            data = json.loads(
                receipt_path.read_text(encoding="utf-8"))
            del data["body_sha256"]
            receipt_path.write_text(json.dumps(data),
                                    encoding="utf-8")
            with gitrepo.at(root):
                self.assertEqual(gitrepo.call(
                    ["check", str(receipt_path)]), 2)

    def test_another_task_names_task_sha256(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, task_path, receipt_path = _prepare(Path(tmp))
            other = gitrepo.write_task(
                Path(tmp), {"schema": 1, "goal": "another work",
                            "allowed_paths": ["src/**"]},
                name="other.json")
            with gitrepo.at(root):
                self.assertEqual(gitrepo.call(
                    ["check", str(receipt_path),
                     "--task", str(other)]), 1)
                self.assertEqual(gitrepo.call(
                    ["check", str(receipt_path),
                     "--task", str(task_path)]), 0)

    def test_a_changed_file_names_its_path(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _task_path, receipt_path = _prepare(Path(tmp))
            (root / "src" / "a.py").write_bytes(b"print(99)\n")
            with gitrepo.at(root):
                self.assertEqual(gitrepo.call(
                    ["check", str(receipt_path), "--files"]), 1)

    def test_a_missing_file_names_its_path(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _task_path, receipt_path = _prepare(Path(tmp))
            (root / "src" / "new.py").unlink()
            with gitrepo.at(root):
                self.assertEqual(gitrepo.call(
                    ["check", str(receipt_path), "--files"]), 1)

    def test_a_restored_deletion_names_its_path(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _task_path, receipt_path = _prepare(Path(tmp))
            data = json.loads(
                receipt_path.read_text(encoding="utf-8"))
            # the receipt records a deletion; the file came back
            data["changed"].append(
                {"path": "src/gone.py", "status": "D",
                 "sha256": None, "in_scope": True})
            from sieve_work.receipt import with_body_hash
            data = with_body_hash(data)
            receipt_path.write_text(json.dumps(data),
                                    encoding="utf-8")
            (root / "src" / "gone.py").write_bytes(b"back\n")
            with gitrepo.at(root):
                self.assertEqual(gitrepo.call(
                    ["check", str(receipt_path), "--files"]), 1)

    def test_a_broken_receipt_stops_at_2(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _task_path, _receipt_path = _prepare(Path(tmp))
            broken = Path(tmp) / "broken.json"
            broken.write_text("{ no", encoding="utf-8")
            with gitrepo.at(root):
                self.assertEqual(gitrepo.call(
                    ["check", str(broken)]), 2)
            missing = Path(tmp) / "missing.json"
            with gitrepo.at(root):
                self.assertEqual(gitrepo.call(
                    ["check", str(missing)]), 2)

    def test_the_files_check_needs_a_repository(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _task_path, receipt_path = _prepare(Path(tmp))
            with gitrepo.at(Path(tmp)):
                self.assertEqual(gitrepo.call(
                    ["check", str(receipt_path), "--files"]), 2)
            # without --files the check reads back anywhere
            with gitrepo.at(Path(tmp)):
                self.assertEqual(gitrepo.call(
                    ["check", str(receipt_path)]), 0)


class TestTheBundledSchema1Receipt(unittest.TestCase):
    """The bundled fixture pair carries the schema-1 shape: the
    check reads it back at 0 with the task's hash and the files'
    hashes, unchanged from the release that wrote it."""

    def test_the_bundled_schema1_receipt_reads_back(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            receipt_path = Path(tmp) / "receipt.json"
            task_path = Path(tmp) / "task.json"
            receipt_path.write_bytes(
                (_ROOT / "tests" / "receipt-schema1.json").read_bytes())
            task_path.write_bytes(
                (_ROOT / "tests" / "task-schema1.json").read_bytes())
            with gitrepo.at(root):
                self.assertEqual(gitrepo.call(
                    ["check", str(receipt_path)]), 0)
                self.assertEqual(gitrepo.call(
                    ["check", str(receipt_path),
                     "--task", str(task_path)]), 0)
                self.assertEqual(gitrepo.call(
                    ["check", str(receipt_path), "--files"]), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
