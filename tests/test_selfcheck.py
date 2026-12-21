"""The self-check: the green path, the broken words, the Japanese
word test, and the display language."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from sieve_work import i18n, selfcheck

_ROOT = Path(__file__).resolve().parent.parent


class TestSelfCheck(unittest.TestCase):

    def setUp(self):
        self._root = i18n.data_root()

    def tearDown(self):
        i18n.set_data_root(self._root)

    def test_the_bundled_words_pass_at_zero(self):
        self.assertEqual(selfcheck.run_self_check(), 0)

    def test_a_missing_word_file_stops_at_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            i18n.set_data_root(Path(tmp) / "empty")
            self.assertEqual(selfcheck.run_self_check(), 2)

    def test_a_missing_word_key_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "texts"
            root.mkdir()
            for lang in ("ja", "en"):
                words = json.loads((self._root
                                    / ("ui.%s.json" % lang))
                                   .read_text(encoding="utf-8"))
                if lang == "en":
                    del words["check.ok"]
                (root / ("ui.%s.json" % lang)).write_text(
                    json.dumps(words, ensure_ascii=False,
                               indent=1) + "\n", encoding="utf-8")
            i18n.set_data_root(root)
            self.assertEqual(selfcheck.run_self_check(), 1)

    def test_a_simplified_character_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "texts"
            root.mkdir()
            for lang in ("ja", "en"):
                shutil.copy(self._root / ("ui.%s.json" % lang),
                            root / ("ui.%s.json" % lang))
            words = json.loads(
                (root / "ui.ja.json").read_text(encoding="utf-8"))
            words["plan.goal"] = "目的: %s（収据）"
            (root / "ui.ja.json").write_text(
                json.dumps(words, ensure_ascii=False, indent=1)
                + "\n", encoding="utf-8")
            i18n.set_data_root(root)
            self.assertEqual(selfcheck.run_self_check(), 1)

    def test_a_character_outside_cp932_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "texts"
            root.mkdir()
            for lang in ("ja", "en"):
                shutil.copy(self._root / ("ui.%s.json" % lang),
                            root / ("ui.%s.json" % lang))
            words = json.loads(
                (root / "ui.ja.json").read_text(encoding="utf-8"))
            words["plan.goal"] = "目的: %s（检）"
            (root / "ui.ja.json").write_text(
                json.dumps(words, ensure_ascii=False, indent=1)
                + "\n", encoding="utf-8")
            i18n.set_data_root(root)
            self.assertEqual(selfcheck.run_self_check(), 1)


class TestDisplayLanguage(unittest.TestCase):

    def test_the_environment_decides_the_default(self):
        import os
        saved = {}
        for name in ("LC_ALL", "LC_MESSAGES", "LANG"):
            saved[name] = os.environ.get(name)
        try:
            for name in ("LC_ALL", "LC_MESSAGES", "LANG"):
                os.environ.pop(name, None)
            self.assertEqual(i18n.default_lang(), "en")
            os.environ["LC_ALL"] = "ja_JP.UTF-8"
            self.assertEqual(i18n.default_lang(), "ja")
            os.environ["LC_ALL"] = "C"
            self.assertEqual(i18n.default_lang(), "en")
            os.environ.pop("LC_ALL")
            os.environ["LC_MESSAGES"] = "ja_JP"
            self.assertEqual(i18n.default_lang(), "ja")
            os.environ.pop("LC_MESSAGES")
            os.environ["LANG"] = "ja_JP"
            self.assertEqual(i18n.default_lang(), "ja")
        finally:
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value

    def test_the_given_language_wins(self):
        self.assertEqual(i18n.normalize("ja"), "ja")
        self.assertEqual(i18n.normalize("en"), "en")
        self.assertEqual(i18n.normalize(None), i18n.default_lang())
        self.assertEqual(i18n.normalize("fr"), i18n.default_lang())

    def test_both_word_files_carry_the_same_keys(self):
        ja = i18n.ui("ja")
        en = i18n.ui("en")
        self.assertEqual(set(ja), set(en))

    def test_the_word_files_are_utf8_lf(self):
        root = _ROOT / "sieve_work" / "data" / "texts"
        for lang in ("ja", "en"):
            raw = (root / ("ui.%s.json" % lang)).read_bytes()
            self.assertNotIn(b"\r", raw)
            raw.decode("utf-8")


if __name__ == "__main__":
    unittest.main(verbosity=2)
