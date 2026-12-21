"""The plan: the task's shape and the files its scope reaches,
without running anything.  A base that does not resolve is shown and
the exit code stays 0 (the run is the command that stops on it)."""

import sys
from pathlib import Path

from . import collect, errors, i18n, match, task
from .task import TaskError


def plan_task(task_path, lang) -> int:
    words = i18n.ui(lang)
    try:
        loaded = task.load(task_path)
    except TaskError as exc:
        print(errors.render(words, exc), file=sys.stderr)
        return 2
    root = collect.find_toplevel(Path.cwd())
    if root is None:
        print(words["cli.not_repo"], file=sys.stderr)
        return 2
    plan = task.with_defaults(loaded)
    print(words["plan.goal"] % plan["goal"])
    base_commit = collect.resolve_base(root, plan["base"])
    if base_commit is None:
        print(words["plan.base_missing"] % plan["base"])
    else:
        print(words["plan.base"] % (plan["base"], base_commit))
        rows = collect.collect(root, base_commit)
        for path, status, _sha in rows:
            in_scope = _in_scope(plan, path)
            print(words["plan.file"]
                  % (status, path,
                     words["scope.in"] if in_scope
                     else words["scope.out"]))
        print(words["plan.count"] % len(rows))
    print(words["plan.allowed"])
    for pattern in plan["allowed_paths"]:
        print("  - %s" % pattern)
    print(words["plan.forbidden"])
    if plan["forbidden_paths"]:
        for pattern in plan["forbidden_paths"]:
            print("  - %s" % pattern)
    else:
        print("  - %s" % words["plan.none"])
    print(words["plan.text_paths"])
    if plan.get("text_paths"):
        for pattern in plan["text_paths"]:
            print("  - %s" % pattern)
    else:
        print("  - %s" % words["plan.none"])
    print(words["plan.limits"])
    limits = plan.get("limits") or {}
    if limits:
        for key in sorted(limits):
            print("  - %s: %d" % (key, limits[key]))
    else:
        print("  - %s" % words["plan.none"])
    print(words["plan.verify"])
    for index, entry in enumerate(plan["verify"], start=1):
        print(words["plan.verify_line"]
              % (index, entry["name"], entry["expect_rc"],
                 entry["timeout_seconds"]))
        print("    %s" % " ".join(entry["argv"]))
    if plan["stop_on_fail"]:
        print(words["plan.stop"])
    else:
        print(words["plan.no_stop"])
    return 0


def _in_scope(plan: dict, path: str) -> bool:
    if match.any_match(plan["forbidden_paths"], path):
        return False
    return match.any_match(plan["allowed_paths"], path)
