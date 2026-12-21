"""The limits: the line counts, the closed keys, the exceeded words
in ascending order, and the exit code."""

import json
import tempfile
import unittest
from pathlib import Path

import gitrepo

_TASK = {"schema": 1, "goal": "confirm the line counts",
         "allowed_paths": ["src/**", "docs/**"], "verify": []}


def _run(tmp: Path, root: Path, limits, name="receipt.json",
         **extra) -> tuple:
    payload = dict(_TASK)
    if limits is not None:
        payload["limits"] = limits
    payload.update(extra)
    task_path = gitrepo.write_task(tmp, payload)
    receipt_path = Path(tmp) / name
    with gitrepo.at(root):
        code = gitrepo.call(["run", str(task_path),
                             "-o", str(receipt_path)])
    data = json.loads(receipt_path.read_text(encoding="utf-8"))
    return code, data


class TestLineCounts(unittest.TestCase):

    def test_the_design_value_lines(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree_with_lines(root)
            code, data = _run(Path(tmp), root, None)
            self.assertEqual(code, 0)
            self.assertEqual(data["schema"], 2)
            self.assertEqual(data["lines"], {"added": 3, "deleted": 0})
            self.assertEqual(data["limits"], {})
            self.assertEqual(data["limits_exceeded"], [])
            self.assertNotIn("binary_lines_unknown", data["unverified"])

    def test_a_task_without_limits_runs_as_before(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            code, data = _run(Path(tmp), root, None)
            self.assertEqual(data["limits"], {})
            self.assertEqual(data["limits_exceeded"], [])
            self.assertEqual(data["summary"]["changed"], 3)

    def test_a_tracked_deletion_rides_the_deleted_count(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            (root / "docs" / "n.md").unlink()
            code, data = _run(Path(tmp), root,
                              {"max_deleted_lines": 0})
            self.assertEqual(code, 1)
            self.assertEqual(data["lines"], {"added": 0, "deleted": 1})
            self.assertEqual(data["limits_exceeded"],
                             ["max_deleted_lines"])

    def test_an_untracked_binary_counts_no_lines(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree_with_lines(root)
            (root / "src" / "blob.bin").write_bytes(b"\x00\x01\x02")
            code, data = _run(Path(tmp), root, None)
            self.assertEqual(code, 0)
            self.assertEqual(data["lines"], {"added": 3, "deleted": 0})
            self.assertIn("binary_lines_unknown:src/blob.bin",
                          data["unverified"])

    def test_a_tracked_binary_counts_no_lines(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            (root / "img.bin").write_bytes(b"\x00\x01\x02old")
            gitrepo.git(root, "add", "img.bin")
            gitrepo.git(root, "commit", "-q", "-m", "binary base")
            (root / "img.bin").write_bytes(b"\x00\x01\x02new")
            gitrepo.break_worktree_with_lines(root)
            code, data = _run(Path(tmp), root, None,
                              allowed_paths=["**"])
            self.assertEqual(code, 0)
            self.assertEqual(data["lines"], {"added": 3, "deleted": 0})
            self.assertIn("binary_lines_unknown:img.bin",
                          data["unverified"])


class TestLimitsExceeded(unittest.TestCase):
    """The design values over the line-count worktree: 3 changed
    files, 3 added lines, 0 deleted lines."""

    def test_the_added_lines_limit_at_two_exceeds(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree_with_lines(root)
            code, data = _run(Path(tmp), root, {"max_added_lines": 2})
            self.assertEqual(code, 1)
            self.assertEqual(data["limits_exceeded"],
                             ["max_added_lines"])

    def test_the_changed_files_limit_at_three_passes(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree_with_lines(root)
            code, data = _run(Path(tmp), root, {"max_changed_files": 3})
            self.assertEqual(code, 0)
            self.assertEqual(data["limits_exceeded"], [])

    def test_the_changed_files_limit_at_two_exceeds(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree_with_lines(root)
            code, data = _run(Path(tmp), root, {"max_changed_files": 2})
            self.assertEqual(code, 1)
            self.assertEqual(data["limits_exceeded"],
                             ["max_changed_files"])

    def test_the_exact_value_does_not_exceed(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree_with_lines(root)
            code, data = _run(Path(tmp), root, {"max_added_lines": 3})
            self.assertEqual(code, 0)
            self.assertEqual(data["limits_exceeded"], [])

    def test_the_exceeded_words_ride_in_ascending_order(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree_with_lines(root)
            (root / "docs" / "n.md").unlink()
            code, data = _run(Path(tmp), root, {
                "max_changed_files": 0, "max_added_lines": 0,
                "max_deleted_lines": 0})
            self.assertEqual(code, 1)
            self.assertEqual(data["limits_exceeded"],
                             ["max_added_lines", "max_changed_files",
                              "max_deleted_lines"])

    def test_the_limits_copy_rides_the_receipt(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree_with_lines(root)
            limits = {"max_added_lines": 2, "max_changed_files": 5}
            _code, data = _run(Path(tmp), root, limits)
            self.assertEqual(data["limits"], limits)

    def test_an_empty_limits_dict_passes(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree_with_lines(root)
            code, data = _run(Path(tmp), root, {})
            self.assertEqual(code, 0)
            self.assertEqual(data["limits"], {})

    def test_the_markdown_twin_carries_the_limits(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree_with_lines(root)
            task_path = gitrepo.write_task(
                Path(tmp), dict(_TASK, limits={"max_added_lines": 2}))
            receipt_path = Path(tmp) / "receipt.json"
            md_path = Path(tmp) / "receipt.md"
            with gitrepo.at(root):
                gitrepo.call(["run", str(task_path), "-o", str(receipt_path),
                              "--md", str(md_path)])
            text = md_path.read_text(encoding="utf-8")
            self.assertIn("max_added_lines", text)
            self.assertIn("3 added, 0 deleted", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
