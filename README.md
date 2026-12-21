**English** | [日本語](README.ja.md)

# Sieve-Work v0.2.0 (sieve-work)

**The check that confirms a written task's scope and its verification, and leaves the receipt**

Sieve-Work is a small command-line tool for a written task: the task
names its goal, the paths the work may touch, the commands that
verify it and the base commit, and the tool confirms what actually
happened against that task. For a person's work or an automation's
work alike, it observes the working tree, stops at the first
difference and reports; it runs only the commands the task names,
needs the standard library alone, and reads Git without writing to
it. The receipt it leaves is deterministic JSON: the same task over
the same tree gives the same bytes.

```
pip install sieve-work
```

Requires Python >= 3.10. There are no runtime dependencies.

## The five lines

```
sieve-work init -o task.json --goal "confirm the sample work" --allowed "src/**"
sieve-work run task.json -o receipt-before.json
sieve-work run task.json -o receipt.json
sieve-work diff receipt-before.json receipt.json
sieve-work check receipt.json --files
```

`init` writes the first task from the command line's words, `run`
leaves one receipt per try, and `diff` shows what changed between two
tries. The copy-paste recipes for the daily use live in
`docs/recipes.md`.

## The three lines

```
sieve-work plan task.json
sieve-work run task.json -o receipt.json --md receipt.md
sieve-work check receipt.json --files
```

`plan` shows the task and the files its scope reaches, without
running anything; `run` collects the changed files, runs the
verification commands in order and writes the receipt (an existing
output file ends the command with exit code 2 and nothing written);
`check` reads the receipt back and confirms the receipt's own hash,
the task's hash and the files' hashes. The exit code of `run` and
`check` is 0 (everything matched) / 1 (a difference) / 2 (an input
error). The self-check verifies the bundled words of both languages,
the pattern table and the task rules in one pass:

```
sieve-work --self-check
```

## The task file

```json
{
  "schema": 1,
  "goal": "confirm the sample work",
  "allowed_paths": ["src/**", "tests/**"],
  "forbidden_paths": ["src/secrets/**"],
  "verify": [
    {"name": "unit", "argv": ["python", "-m", "pytest", "-q"],
     "expect_rc": 0, "timeout_seconds": 600}
  ],
  "base": "HEAD",
  "stop_on_fail": true,
  "text_paths": ["README.md", "docs/**", "src/**"]
}
```

Only `schema` (always 1), `goal` and `allowed_paths` are required.
The patterns are relative paths where `*` stays inside one segment,
`**` spans segments and `?` is one character. The text checks read
the changed files that `text_paths` reaches (UTF-8, LF-only line
endings, and the lines a word list matches, one word per line, given
with `--wordlist`) and record only the paths and the counts, never
the word or the line.

## The task format

`docs/task-format.md` describes the task's keys, the patterns, and
the canonical form every hash in the receipt rides on.

## Development

- Test suite: `python -m pytest -v` (`pip install ".[test]"`).
- Public-text watch: `python tools/check_public_text.py`.
- The docs: `docs/task-format.md` (the task's keys and the hashes),
  `docs/recipes.md` (the copy-paste recipes).

---

## 📄 License

MIT License. See [LICENSE](LICENSE) for details.

---

## 👤 Author

* **Kai IWASAKI**

Copyright (c) 2026 Kai IWASAKI
