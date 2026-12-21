"""The text checks: the word list, the line endings, the UTF-8
readability, the binary skip - and the guarantee that the word and
the line never leave the command."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

import gitrepo

_WORD = "forbidden_word"


def _task(root: Path, **extra) -> Path:
    payload = {
        "schema": 1,
        "goal": "confirm the text rules",
        "allowed_paths": ["src/**"],
        "text_paths": ["src/**"],
        "verify": [],
    }
    payload.update(extra)
    return gitrepo.write_task(Path(root).parent, payload)


class TestTextChecks(unittest.TestCase):

    def test_the_word_count_covers_the_lines_only(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            (root / "src" / "a.py").write_text(
                "one %s here\ntwo %s there\nthree plain\n"
                % (_WORD, _WORD), encoding="utf-8")
            (root / "src" / "new.py").write_text(
                "clean\n", encoding="utf-8")
            (root / "docs" / "n.md").write_text(
                "the %s rides here too\n" % _WORD, encoding="utf-8")
            words = Path(tmp) / "words.txt"
            words.write_text("# the list\n\n%s\n" % _WORD,
                             encoding="utf-8")
            task_path = _task(root)
            receipt_path = Path(tmp) / "receipt.json"
            md_path = Path(tmp) / "receipt.md"
            import contextlib
            import io
            stdout = io.StringIO()
            stderr = io.StringIO()
            with gitrepo.at(root), contextlib.redirect_stdout(stdout), \
                    contextlib.redirect_stderr(stderr):
                code = gitrepo.call(["run", str(task_path),
                                     "-o", str(receipt_path),
                                     "--md", str(md_path),
                                     "--wordlist", str(words)])
            self.assertEqual(code, 1)
            data = json.loads(
                receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(data["text_checks"]["wordlist_findings"],
                             [{"path": "src/a.py", "matches": 2}])
            # docs/n.md stays outside text_paths, so no finding there
            self.assertEqual(data["unverified"], [])
            self.assertNotEqual(data["text_checks"]["wordlist_sha256"],
                                None)
            # the word and the line never reach the receipt, the md,
            # the stdout or the stderr
            surfaces = [
                receipt_path.read_bytes(), md_path.read_bytes(),
                stdout.getvalue().encode("utf-8"),
                stderr.getvalue().encode("utf-8")]
            for surface in surfaces:
                self.assertNotIn(_WORD.encode("utf-8"), surface)
                self.assertNotIn(b"one ", surface)
                self.assertNotIn(b"two ", surface)

    def test_a_crlf_file_is_listed(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            (root / "src" / "a.py").write_bytes(b"a = 1\r\nb = 2\r\n")
            task_path = _task(root)
            receipt_path = Path(tmp) / "receipt.json"
            with gitrepo.at(root):
                code = gitrepo.call(["run", str(task_path),
                                     "-o", str(receipt_path)])
            self.assertEqual(code, 1)
            data = json.loads(
                receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(data["text_checks"]["crlf_files"],
                             ["src/a.py"])

    def test_a_file_that_is_not_utf8_is_listed(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            (root / "src" / "a.py").write_bytes(b"a = 1\n\xff\xfe\n")
            task_path = _task(root)
            receipt_path = Path(tmp) / "receipt.json"
            with gitrepo.at(root):
                code = gitrepo.call(["run", str(task_path),
                                     "-o", str(receipt_path)])
            self.assertEqual(code, 1)
            data = json.loads(
                receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(data["text_checks"]["utf8_errors"],
                             ["src/a.py"])

    def test_a_binary_file_is_skipped_as_unverified(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            (root / "src" / "a.py").write_bytes(b"PNG\x00\x01\x02")
            words = Path(tmp) / "words.txt"
            words.write_text("%s\n" % _WORD, encoding="utf-8")
            task_path = _task(root)
            receipt_path = Path(tmp) / "receipt.json"
            with gitrepo.at(root):
                code = gitrepo.call(["run", str(task_path),
                                     "-o", str(receipt_path),
                                     "--wordlist", str(words)])
            # the binary skip is unverified, not a finding; the line
            # counts ride their own unknown word for the same file
            self.assertEqual(code, 0)
            data = json.loads(
                receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(
                data["unverified"],
                ["binary_lines_unknown:src/a.py",
                 "binary_skipped:src/a.py"])
            self.assertEqual(data["text_checks"]["crlf_files"], [])
            self.assertEqual(data["text_checks"]["utf8_errors"], [])

    def test_a_missing_word_list_rides_unverified(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            (root / "src" / "a.py").write_bytes(b"a = 1\n")
            task_path = _task(root)
            receipt_path = Path(tmp) / "receipt.json"
            with gitrepo.at(root):
                code = gitrepo.call(["run", str(task_path),
                                     "-o", str(receipt_path)])
            self.assertEqual(code, 0)
            data = json.loads(
                receipt_path.read_text(encoding="utf-8"))
            self.assertIn("wordlist_not_given", data["unverified"])
            self.assertIsNone(
                data["text_checks"]["wordlist_sha256"])
            self.assertEqual(data["text_checks"]["wordlist_findings"],
                             [])

    def test_text_paths_not_set_rides_unverified(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            gitrepo.break_worktree(root)
            task_path = _task(root)
            payload = {
                "schema": 1, "goal": "g",
                "allowed_paths": ["src/**"], "verify": []}
            task_path.write_text(json.dumps(payload),
                                 encoding="utf-8")
            receipt_path = Path(tmp) / "receipt.json"
            with gitrepo.at(root):
                code = gitrepo.call(["run", str(task_path),
                                     "-o", str(receipt_path)])
            data = json.loads(
                receipt_path.read_text(encoding="utf-8"))
            self.assertIn("text_paths_not_set", data["unverified"])
            self.assertEqual(code, 1)  # docs/n.md stays out of scope

    def test_a_deleted_file_needs_no_text_check(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            (root / "src" / "gone.py").write_bytes(b"x\n")
            gitrepo.git(root, "add", ".")
            gitrepo.git(root, "commit", "-q", "-m", "more")
            (root / "src" / "gone.py").unlink()
            words = Path(tmp) / "words.txt"
            words.write_text("x\n", encoding="utf-8")
            task_path = _task(root)
            receipt_path = Path(tmp) / "receipt.json"
            with gitrepo.at(root):
                code = gitrepo.call(["run", str(task_path),
                                     "-o", str(receipt_path),
                                     "--wordlist", str(words)])
            self.assertEqual(code, 0)
            data = json.loads(
                receipt_path.read_text(encoding="utf-8"))
            rows = {entry["path"]: entry["status"]
                    for entry in data["changed"]}
            self.assertEqual(rows.get("src/gone.py"), "D")
            self.assertEqual(data["unverified"], [])

    def test_the_word_list_needs_utf8(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            root, _commit = gitrepo.make_repo(Path(tmp))
            words = Path(tmp) / "words.txt"
            words.write_bytes(b"word\xff\n")
            task_path = _task(root)
            receipt_path = Path(tmp) / "receipt.json"
            with gitrepo.at(root):
                code = gitrepo.call(["run", str(task_path),
                                     "-o", str(receipt_path),
                                     "--wordlist", str(words)])
            self.assertEqual(code, 2)
            self.assertFalse(receipt_path.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
