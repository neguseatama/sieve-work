"""The release text: the CHANGELOG section extraction, the
public-text watch over the release body, and the version's single
source across the package, the README titles and the CHANGELOG."""

import sys
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
sys_path = str(_ROOT / "tools")
if sys_path not in __import__("sys").path:
    __import__("sys").path.append(sys_path)

try:
    import extract_changelog  # noqa: E402
except ImportError:  # the sdist does not ship tools/
    extract_changelog = None

_TOOLS_PRESENT = extract_changelog is not None


@unittest.skipUnless(_TOOLS_PRESENT, "tools/ is not in the sdist")
class TestExtractChangelog(unittest.TestCase):

    def test_one_section_between_headings(self):
        text = "\n".join([
            "# CHANGELOG",
            "## [0.2.0] - 2026-12-31",
            "- second",
            "## [0.1.0] - 2026-01-02",
            "- first",
        ]) + "\n"
        self.assertEqual(extract_changelog.extract(text, "0.1.0"),
                         "- first\n")
        self.assertEqual(extract_changelog.extract(text, "0.2.0"),
                         "- second\n")

    def test_a_missing_section_is_empty(self):
        self.assertEqual(extract_changelog.extract("# CHANGELOG\n",
                                                   "9.9.9"), "")

    def test_the_bundled_head_section_reads_back(self):
        # the release body is the newest CHANGELOG section; the tag is
        # cut only after the section exists, so the version the
        # package carries has its section
        from sieve_work import __version__
        changelog = (_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        body = extract_changelog.extract(changelog, __version__)
        self.assertTrue(body, "no CHANGELOG section for %s" % __version__)

    def test_the_release_body_passes_the_public_text_watch(self):
        import check_public_text as cpt
        from sieve_work import __version__
        changelog = (_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        body = extract_changelog.extract(changelog, __version__)
        self.assertEqual(cpt.scan_text(body, test_numbers=True,
                                       dates=True), [])


class TestTheVersionSource(unittest.TestCase):

    def test_the_readme_titles_carry_the_version(self):
        from sieve_work import __version__
        # the ja README is a repository file; the sdist carries the en
        # README alone, so the ja check skips there
        names = ["README.md"]
        if (_ROOT / "README.ja.md").exists():
            names.append("README.ja.md")
        else:
            self.skipTest("the ja README is not part of the sdist")
        for name in names:
            with self.subTest(readme=name):
                head = (_ROOT / name).read_text(
                    encoding="utf-8").splitlines()
                titles = [line for line in head
                          if line.startswith("# Sieve-Work")]
                self.assertEqual(len(titles), 1, name)
                self.assertIn("v%s" % __version__, titles[0], name)
                self.assertIn("(sieve-work)", titles[0], name)

    def test_the_wheel_metadata_carries_the_version(self):
        try:
            import tomllib
        except ModuleNotFoundError:
            try:
                import tomli as tomllib  # type: ignore[no-redef]
            except ModuleNotFoundError:
                self.skipTest("tomllib/tomli unavailable on Python < 3.11")
        from sieve_work import __version__
        data = tomllib.loads((_ROOT / "pyproject.toml").read_text(
            encoding="utf-8"))
        self.assertEqual(
            data["tool"]["setuptools"]["dynamic"]["version"]["attr"],
            "sieve_work.__version__")
        self.assertEqual(data["project"]["name"], "sieve-work")


if __name__ == "__main__":
    unittest.main(verbosity=2)
