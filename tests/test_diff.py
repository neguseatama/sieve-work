"""The diff: two receipts compared, the design value, the same
receipts' empty output, the schema versions' mix, and the input
errors."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import gitrepo

_ROOT = Path(__file__).resolve().parent.parent

_BAD = {"name": "bad", "argv": [sys.executable, "-c",
                                "raise SystemExit(3)"]}
_OK = {"name": "ok", "argv": [sys.executable, "-c",
                              "raise SystemExit(0)"]}

_FIRST = {"schema": 1, "goal": "the first try",
          "allowed_paths": ["src/**"], "verify": [dict(_BAD)]}
_SECOND = {"schema": 1, "goal": "the second try",
           "allowed_paths": ["src/**", "docs/**"], "verify": []}


def _capture(argv: list) -> tuple:
    """(exit code, stdout): the diff prints its sections on the
    standard output."""
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        code = gitrepo.call(argv)
    return code, buffer.getvalue()


def _run(tmp: Path, root: Path, payload: dict, name: str) -> Path:
    task_path = gitrepo.write_task(tmp, payload, name=name)
    receipt_path = tmp / ("receipt-%s" % name)
    with gitrepo.at(root):
        gitrepo.call(["run", str(task_path), "-o", str(receipt_path)])
    return receipt_path


class TestDiffDesignValue(unittest.TestCase):
    """The design value: the first try stops at the scope and the
    rc-3 verification, the second try widens the scope and drops the
    broken command; the diff names the resolved path and the vanished
    command and ends at 1."""

    def test_the_design_value_diff(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            first = _run(Path(tmp), root, _FIRST, "first.json")
            second = _run(Path(tmp), root, _SECOND, "second.json")
            code, text = _capture(["diff", str(first), str(second)])
            self.assertEqual(code, 1)
            self.assertEqual(text.splitlines()[0], "the tasks differ")
            self.assertIn("resolved: docs/n.md", text)
            self.assertIn("removed: bad", text)
            self.assertNotIn("ok true -> false", text)
            self.assertNotIn("ok false -> true", text)
            self.assertIn("out_of_scope: 1 -> 0", text)
            self.assertIn("verify_fail: 1 -> 0", text)

    def test_the_same_receipts_read_empty_at_0(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            first = _run(Path(tmp), root, _FIRST, "first.json")
            second = _run(Path(tmp), root, _FIRST, "second.json")
            self.assertEqual(first.read_bytes(), second.read_bytes())
            code, text = _capture(["diff", str(first), str(second)])
            self.assertEqual(code, 0)
            self.assertEqual(text, "")


class TestDiffSections(unittest.TestCase):

    def test_the_changed_paths_name_the_kinds(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            first = _run(Path(tmp), root, _SECOND, "first.json")
            (root / "src" / "a.py").write_bytes(
                b"print(1)\nprint(2)\nprint(3)\n")
            (root / "src" / "more.py").write_bytes(b"more\n")
            second = _run(Path(tmp), root, _SECOND, "second.json")
            code, text = _capture(["diff", str(first), str(second)])
            self.assertEqual(code, 1)
            self.assertIn("added: src/more.py", text)
            self.assertIn("content: src/a.py", text)
            self.assertNotIn("removed:", text)

    def test_the_unverified_words_name_added_and_removed(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            first_payload = dict(_FIRST, verify=[dict(_BAD), dict(_OK)])
            first = _run(Path(tmp), root, first_payload, "first.json")
            second = _run(Path(tmp), root, _FIRST, "second.json")
            code, text = _capture(["diff", str(first), str(second)])
            self.assertEqual(code, 1)
            self.assertIn("removed: verify_not_run:ok", text)

    def test_a_task_difference_alone_ends_at_1(self):
        # the tasks differ, the sections do not: the caveat line is
        # the whole output
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            first = _run(Path(tmp), root, dict(_SECOND, goal="one"),
                         "first.json")
            second = _run(Path(tmp), root, dict(_SECOND, goal="two"),
                          "second.json")
            code, text = _capture(["diff", str(first), str(second)])
            self.assertEqual(code, 1)
            self.assertEqual(text, "the tasks differ\n")

    def test_the_schema_versions_mix(self):
        # the bundled schema-1 receipt and a fresh schema-2 receipt of
        # the same task over the same tree compare empty
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            task_path = gitrepo.write_task(
                root.parent,
                json.loads((_ROOT / "tests" / "task-schema1.json")
                           .read_text(encoding="utf-8")))
            receipt_path = Path(tmp) / "receipt.json"
            with gitrepo.at(root):
                gitrepo.call(["run", str(task_path),
                              "-o", str(receipt_path)])
            data = json.loads(
                receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(data["schema"], 2)
            code, text = _capture(
                ["diff", str(_ROOT / "tests" / "receipt-schema1.json"),
                 str(receipt_path)])
            self.assertEqual(code, 0)
            self.assertEqual(text, "")


class TestDiffInputErrors(unittest.TestCase):

    def _pair(self, tmp: Path):
        root, _commit = gitrepo.make_repo(tmp)
        gitrepo.break_worktree(root)
        first = _run(Path(tmp), root, _SECOND, "first.json")
        second = _run(Path(tmp), root, _SECOND, "second.json")
        return root, first, second

    def test_an_unreadable_file_stops_at_2(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            _root, first, _second = self._pair(Path(tmp))
            code, _text = _capture(
                ["diff", str(Path(tmp) / "missing.json"), str(first)])
            self.assertEqual(code, 2)

    def test_a_broken_file_stops_at_2(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            _root, first, _second = self._pair(Path(tmp))
            broken = Path(tmp) / "broken.json"
            broken.write_text("{ no", encoding="utf-8")
            code, _text = _capture(["diff", str(broken), str(first)])
            self.assertEqual(code, 2)

    def test_a_body_without_the_own_hash_stops_at_2(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            _root, first, _second = self._pair(Path(tmp))
            body = Path(tmp) / "body.json"
            body.write_text(json.dumps({"goal": "g"}), encoding="utf-8")
            code, _text = _capture(["diff", str(body), str(first)])
            self.assertEqual(code, 2)

    def test_a_receipt_missing_a_field_stops_at_2(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            _root, first, _second = self._pair(Path(tmp))
            data = json.loads(first.read_text(encoding="utf-8"))
            del data["summary"]
            body = Path(tmp) / "cut.json"
            body.write_text(json.dumps(data), encoding="utf-8")
            code, _text = _capture(["diff", str(body), str(first)])
            self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
