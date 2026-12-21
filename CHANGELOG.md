# CHANGELOG

## [0.1.0] - 2026-12-21

- Added: the three commands read a written task and leave the receipt - `plan` shows the task and the files its scope reaches without running anything, `run` collects the changed files, runs the verification commands in order and writes the receipt as canonical JSON whose own hash rides in the receipt, and `check` reads the receipt back with the task's hash and the files' hashes.
- Added: the task format with the closed key set, the relative path patterns (`*` inside a segment, `**` over segments, `?` for one character) and the one-line errors that name one key.
- Added: the deterministic receipt: no time, no duration, no absolute path, no host name, no user name - the same task over the same tree gives the same bytes, and the Markdown twin (`--md`) carries the same content as tables and lists.
- Added: the text checks over `text_paths` (UTF-8 readability, LF-only line endings, the word list's line counts) record only the paths and the counts, never the word or the line.
- Added: the self-check (`--self-check`) keeps both languages' words, the Japanese word test, the pattern table, the task rules and the receipt hash in one pass, and `--lang ja|en` picks the display language.
