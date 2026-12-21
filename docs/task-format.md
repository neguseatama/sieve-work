# The task file's shape

A task rides as one JSON file handed to `sieve-work plan` or
`sieve-work run`.  The keys are a closed set: an unknown key, a
wrong type or a wrong value ends the command with exit code 2 and a
one-line message that names one key.

## The keys

| key | type | required | default | what it names |
| --- | --- | --- | --- | --- |
| `schema` | int (`1` only) | yes | - | the format's version |
| `goal` | string | yes | - | one free sentence, copied into the receipt as it is |
| `allowed_paths` | array of patterns | yes (1+) | - | the paths the work may touch |
| `forbidden_paths` | array of patterns | no | `[]` | the paths the work never touches, even under an allowed pattern |
| `verify` | array of commands | no | `[]` | the verification commands, in order |
| `base` | string | no | `"HEAD"` | the commit, branch or tag the changes are collected against |
| `stop_on_fail` | bool | no | `true` | after the first failed command, the rest do not run |
| `text_paths` | array of patterns | no | (unset) | the paths the text checks reach; unset means no text check |

## The verify elements

| key | type | required | default | what it names |
| --- | --- | --- | --- | --- |
| `name` | string | yes | - | a name unique over the array |
| `argv` | array of non-empty strings (1+) | yes | - | the command, run without a shell, from the repository's root, with the environment inherited |
| `expect_rc` | int | no | `0` | the exit code that reads as success |
| `timeout_seconds` | int (1+) | no | `600` | the limit; past it the command is stopped, its `returncode` is `null` and its status reads `timed_out` |

## The patterns

A pattern is a relative POSIX path.  A `**` that rides as a whole
segment matches zero or more segments (so `**/*.md` covers
`README.md` and `docs/n.md`, and `src/**` covers `src/a.py` and
`src/a/b/c.py`); a `*` stays inside one segment (so `src/*` does not
cover `src/a/b.py`); a `?` is one character inside a segment.  The
match is case-sensitive and deterministic on every OS.  A pattern
never carries a `..` segment, never starts with `/` and never names
a drive (`C:`); the task is rejected otherwise.

## The run's procedure

1. the task is validated (exit code 2 on any miss);
2. the changed files are collected against the base: the tracked
   changes (`M` / `A` / `D`) and the untracked files (`A`), each with
   the SHA-256 of the file's current bytes (a deleted file carries
   `null`);
3. a file is in scope when an allowed pattern covers it and no
   forbidden pattern does;
4. the verification commands run in order, without a shell, from the
   repository's root; the output (stdout and stderr joined) is
   recorded as its byte count and the SHA-256 of its last 2048 bytes
   only - the body is never stored;
5. the files the verification touched are observed (the collection
   runs again after it);
6. the text checks read the changed files that `text_paths` reaches:
   UTF-8 readability, LF-only line endings, and the count of the
   lines a word list word matches (one word per line, `#` lines are
   comments); a file with a NUL byte rides `binary_skipped`;
7. the receipt is written.

The exit code of `run` is 0 when every changed file is in scope,
every command matched its `expect_rc` and the text checks flag
nothing; otherwise 1.  The receipt is written for both.  The words
the closed `unverified` vocabulary carries: `verify_not_run:<name>`,
`verify_timed_out:<name>`, `wordlist_not_given`,
`text_paths_not_set`, `binary_skipped:<path>`.

## The receipt

The receipt is one JSON object whose keys ride in ascending order,
written as UTF-8 with LF and one trailing newline:

| field | what it carries |
| --- | --- |
| `schema` | `1` |
| `task_sha256` | the SHA-256 of the canonical JSON of the task, exactly as the file carries it |
| `goal` | the task's goal, as it is |
| `base` | the task's `base` string |
| `base_commit` | the commit id the base resolved to |
| `changed` | `{path, status, sha256, in_scope}`, sorted by path |
| `out_of_scope` | the out-of-scope paths, sorted |
| `verify` | `{name, argv, expect_rc, returncode, ok, status, output_bytes, output_tail_sha256}`; `status` is `ran` / `not_run` / `timed_out`; a `not_run` entry carries `null` for the last three |
| `touched_by_verify` | the paths that appeared, vanished or changed during the verification, sorted |
| `text_checks` | `{utf8_errors, crlf_files, wordlist_sha256, wordlist_findings}`; `wordlist_findings` carries `{path, matches}` |
| `unverified` | the closed vocabulary's items, sorted |
| `summary` | the counts: `changed`, `out_of_scope`, `verify_ok`, `verify_fail` (a timed-out command rides here), `verify_not_run`, `text_findings` |
| `body_sha256` | the SHA-256 of the canonical JSON of the receipt without this field |

## The canonical form

The canonical form of one payload is its JSON with the keys sorted,
no spaces around the separators and the non-ASCII characters kept as
they are, encoded as UTF-8:

```python
json.dumps(payload, ensure_ascii=False, sort_keys=True,
           separators=(",", ":")).encode("utf-8")
```

Both hashes (`task_sha256`, `body_sha256`) ride on it, and `check`
recomputes them from the file.  The receipt carries no time, no
duration, no absolute path, no host name and no user name; the same
task over the same tree gives the same bytes.
