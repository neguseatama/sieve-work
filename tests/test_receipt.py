"""The receipt's written forms: the canonical JSON, the Markdown
twin, and the shapes both promise."""

import json
import tempfile
import unittest
from pathlib import Path

import gitrepo


def _receipt(tmp: Path) -> Path:
    root, _commit = gitrepo.make_repo(tmp)
    gitrepo.break_worktree(root)
    task_path = gitrepo.write_task(tmp, {
        "schema": 1, "goal": "要点の確認",
        "allowed_paths": ["src/**"],
        "verify": [{"name": "ok", "argv": ["true"]}]})
    receipt_path = tmp / "receipt.json"
    md_path = tmp / "receipt.md"
    with gitrepo.at(root):
        gitrepo.call(["run", str(task_path), "-o", str(receipt_path),
                      "--md", str(md_path)])
    return receipt_path, md_path


class TestReceiptJson(unittest.TestCase):

    def test_the_keys_ride_in_ascending_order(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            receipt_path, _md = _receipt(Path(tmp))
            text = receipt_path.read_text(encoding="utf-8")
            data = json.loads(text)
            keys = list(json.loads(
                json.dumps(data, sort_keys=True)).keys())
            self.assertEqual(list(data.keys()), keys)
            self.assertEqual(list(data.keys()),
                             sorted(data.keys()))

    def test_the_body_hash_reads_back(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            receipt_path, _md = _receipt(Path(tmp))
            from sieve_work.receipt import body_hash_of
            data = json.loads(
                receipt_path.read_text(encoding="utf-8"))
            claimed, actual = body_hash_of(data)
            self.assertEqual(claimed, actual)
            self.assertEqual(data["schema"], 2)

    def test_the_file_is_utf8_lf_with_one_trailing_newline(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            receipt_path, _md = _receipt(Path(tmp))
            raw = receipt_path.read_bytes()
            self.assertNotIn(b"\r", raw)
            self.assertTrue(raw.endswith(b"\n"))
            raw.decode("utf-8")
            # the goal's Japanese reads as it is, not as escapes
            self.assertIn("要点の確認".encode("utf-8"), raw)

    def test_the_canonical_form_is_the_compact_sorted_json(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            receipt_path, _md = _receipt(Path(tmp))
            from sieve_work.canonical import payload_sha256
            data = json.loads(
                receipt_path.read_text(encoding="utf-8"))
            body = dict(data)
            claimed = body.pop("body_sha256")
            self.assertEqual(claimed, payload_sha256(body))


class TestReceiptMarkdown(unittest.TestCase):

    def test_the_markdown_carries_the_same_content(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            receipt_path, md_path = _receipt(Path(tmp))
            data = json.loads(
                receipt_path.read_text(encoding="utf-8"))
            text = md_path.read_text(encoding="utf-8")
            self.assertIn(data["goal"], text)
            self.assertIn(data["task_sha256"], text)
            self.assertIn(data["body_sha256"], text)
            self.assertIn("src/a.py", text)
            self.assertIn("docs/n.md", text)
            self.assertIn("ok", text)
            self.assertIn("true", text)
            self.assertIn("out of scope", text)
            self.assertIn("in scope", text)
            self.assertIn("text_paths_not_set", text)

    def test_the_markdown_is_lf_only_and_stable(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            receipt_path, md_path = _receipt(Path(tmp))
            raw = md_path.read_bytes()
            self.assertNotIn(b"\r", raw)
            self.assertTrue(raw.endswith(b"\n"))

    def test_the_markdown_has_no_verdict_words(self):
        with tempfile.TemporaryDirectory() as tmp, \
                gitrepo.isolated_git(tmp):
            _receipt_path, md_path = _receipt(Path(tmp))
            text = md_path.read_text(encoding="utf-8")
            for word in ("OK", "NG", "合格", "不合格", "成功",
                         "失敗"):
                self.assertNotIn(word, text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
