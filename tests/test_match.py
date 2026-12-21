"""The pattern matcher: the table of the task format plus the
validity rules."""

import unittest

from sieve_work import match


class TestPatternTable(unittest.TestCase):
    """The same table the self-check walks."""

    CASES = (
        ("src/**", "src/a/b/c.py", True),
        ("src/**", "docs/x.py", False),
        ("src/*", "src/a.py", True),
        ("src/*", "src/a/b.py", False),
        ("**/*.md", "README.md", True),
        ("**/*.md", "docs/n.md", True),
        ("docs/?.md", "docs/a.md", True),
        ("docs/?.md", "docs/ab.md", False),
    )

    def test_the_table_answers_as_promised(self):
        for pattern, path, expected in self.CASES:
            with self.subTest(pattern=pattern, path=path):
                self.assertIs(match.matches(pattern, path), expected)

    def test_a_bare_double_star_covers_everything(self):
        self.assertTrue(match.matches("**", "src/a/b/c.py"))
        self.assertTrue(match.matches("**", "README.md"))

    def test_a_star_stays_inside_one_segment(self):
        self.assertTrue(match.matches("src/*.py", "src/a.py"))
        self.assertFalse(match.matches("src/*.py", "src/sub/a.py"))
        self.assertFalse(match.matches("*.py", "src/a.py"))

    def test_a_question_mark_is_one_character(self):
        self.assertTrue(match.matches("a?c", "abc"))
        self.assertFalse(match.matches("a?c", "ac"))
        self.assertFalse(match.matches("a?c", "a/c"))

    def test_literals_match_exactly(self):
        self.assertTrue(match.matches("src/a.py", "src/a.py"))
        self.assertFalse(match.matches("src/a.py", "src/a.pyx"))
        # the dot is a literal, not a regex wildcard
        self.assertFalse(match.matches("src/a.py", "src/aXpy"))

    def test_patterns_are_case_sensitive(self):
        self.assertFalse(match.matches("SRC/**", "src/a.py"))


class TestPatternValidity(unittest.TestCase):

    def test_a_climbing_pattern_is_invalid(self):
        self.assertFalse(match.is_valid_pattern("src/../x"))
        self.assertFalse(match.is_valid_pattern(".."))
        self.assertFalse(match.is_valid_pattern("a/b/../c"))

    def test_an_absolute_pattern_is_invalid(self):
        self.assertFalse(match.is_valid_pattern("/etc"))
        self.assertFalse(match.is_valid_pattern("\\etc"))
        self.assertFalse(match.is_valid_pattern("C:\\x"))
        self.assertFalse(match.is_valid_pattern("C:/x"))

    def test_an_empty_pattern_is_invalid(self):
        self.assertFalse(match.is_valid_pattern(""))
        self.assertFalse(match.is_valid_pattern(None))
        self.assertFalse(match.is_valid_pattern(3))

    def test_plain_patterns_stay_valid(self):
        self.assertTrue(match.is_valid_pattern("src/**"))
        self.assertTrue(match.is_valid_pattern("a/b/c.py"))
        self.assertTrue(match.is_valid_pattern("**/*.md"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
