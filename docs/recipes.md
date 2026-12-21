# The recipes

Three copy-paste examples for the daily use. The task rides one JSON
file; `docs/task-format.md` describes its keys and the receipt's
fields.

## One step in the CI

The step ends at 1 when the work leaves the scope, a verification
fails or a limit is exceeded; the receipt stays for the log.

```yaml
- name: check the work against the task
  run: sieve-work run task.json -o receipt.json
```

## Before the commit

The commit only happens when the run reads clean:

```sh
sieve-work run task.json -o receipt.json && git commit -m "the work"
```

## After the work

For a person's work or an automation's work alike: read the task, do
the work, run the check, read the receipt back.

```sh
sieve-work plan task.json            # what the scope reaches; nothing runs
# ... the work ...
sieve-work run task.json -o receipt.json
sieve-work check receipt.json --files
```

A redo rides the same shape: the second `run` writes its own receipt,
and `diff receipt-before.json receipt.json` shows what the retry
changed (the resolved paths, the verification's changes, the counts).
