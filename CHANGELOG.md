# CHANGELOG

## [0.2.0] - 2026-12-21

- Added: `init` writes the first task from the command line's words (`--goal`, repeatable `--allowed`, repeatable `--verify-cmd`); an existing output file ends the command at 2 and nothing is written.
- Added: `diff` compares two receipts and prints the differences section by section (the changed paths, the out-of-scope paths, the verification's status and ok, the unverified words, the counts); the receipts may ride different schema versions, and the exit code is 0 when nothing differs but `body_sha256`.
- Added: the optional task key `limits` caps the changed files and the added and deleted lines (`max_changed_files`, `max_added_lines`, `max_deleted_lines`); the receipt carries `lines`, `limits` and `limits_exceeded` and rides `schema: 2`.
- Changed: the receipt's schema moves to 2; `check` and `diff` read the schema-1 receipts the 0.1.0 release wrote unchanged.
- Fixed: `--lang` picks the display language in both positions, before or after the subcommand (the flag after the subcommand wins when both carry it).

## [0.1.0] - 2026-12-21

- Added: the three commands read a written task and leave the receipt - `plan` shows the task and the files its scope reaches without running anything, `run` collects the changed files, runs the verification commands in order and writes the receipt as canonical JSON whose own hash rides in the receipt, and `check` reads the receipt back with the task's hash and the files' hashes.
- Added: the task format with the closed key set, the relative path patterns (`*` inside a segment, `**` over segments, `?` for one character) and the one-line errors that name one key.
- Added: the deterministic receipt: no time, no duration, no absolute path, no host name, no user name - the same task over the same tree gives the same bytes, and the Markdown twin (`--md`) carries the same content as tables and lists.
- Added: the text checks over `text_paths` (UTF-8 readability, LF-only line endings, the word list's line counts) record only the paths and the counts, never the word or the line.
- Added: the self-check (`--self-check`) keeps both languages' words, the Japanese word test, the pattern table, the task rules and the receipt hash in one pass, and `--lang ja|en` picks the display language.
