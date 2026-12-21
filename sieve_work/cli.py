"""The command line: the task writer, the plan view, the run, the
check, the receipt diff, and the self-check."""

import argparse
import sys

from . import __version__, i18n


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sieve-work",
        description="Sieve-Work: check a written task's scope and "
                    "its verification, and leave the receipt.")
    parser.add_argument("--version", action="version",
                        version="sieve-work %s" % __version__)
    parser.add_argument("--self-check", action="store_true",
                        help="check the bundled words, the pattern "
                             "table and the task rules "
                             "(exit 0 / 1 / 2)")
    parser.add_argument("--lang", choices=i18n.LANGS, default=None,
                        metavar="LANG",
                        help="the display language (default: the "
                             "environment's locale)")

    def _with_lang(sub_parser):
        # the subcommand's --lang carries no default (SUPPRESS):
        # argparse parses the subcommand's words into their own
        # namespace and copies the values back, so a None default here
        # would erase the --lang read before the subcommand.  SUPPRESS
        # keeps that value when the subcommand's own flag is absent;
        # a value written after the subcommand overwrites it.
        sub_parser.add_argument("--lang", choices=i18n.LANGS,
                                default=argparse.SUPPRESS, metavar="LANG",
                                help="the display language (default: "
                                     "the environment's locale)")
        return sub_parser

    sub = parser.add_subparsers(dest="command")
    sub.required = False
    init_parser = _with_lang(sub.add_parser(
        "init", help="write the first task from the command line's "
                     "words"))
    init_parser.add_argument("-o", dest="out", required=True,
                             metavar="TASK",
                             help="the task file (a new file)")
    init_parser.add_argument("--goal", default=None, metavar="TEXT",
                             help="the goal (default: a short fixed "
                                  "sentence)")
    init_parser.add_argument("--allowed", action="append", default=None,
                             metavar="GLOB",
                             help="the paths the work may touch "
                                  "(repeatable; default: **)")
    init_parser.add_argument("--verify-cmd", action="append",
                             nargs="+", default=None,
                             metavar=("NAME", "ARG"),
                             help="a verification command "
                                  "(repeatable)")
    plan_parser = _with_lang(sub.add_parser(
        "plan", help="show the task and the files its scope reaches, "
                     "without running anything"))
    plan_parser.add_argument("task", metavar="TASK",
                             help="the task file (JSON)")
    run_parser = _with_lang(sub.add_parser(
        "run", help="check the work and write the receipt"))
    run_parser.add_argument("task", metavar="TASK")
    run_parser.add_argument("-o", dest="out", required=True,
                            metavar="RECEIPT",
                            help="the receipt file (a new file)")
    run_parser.add_argument("--md", default=None, metavar="FILE",
                            help="the same receipt as Markdown "
                                 "(a new file)")
    run_parser.add_argument("--wordlist", default=None,
                            metavar="FILE",
                            help="the word list for the text checks "
                                 "(one word per line)")
    check_parser = _with_lang(sub.add_parser(
        "check", help="read the receipt back and confirm the "
                      "hashes"))
    check_parser.add_argument("receipt", metavar="RECEIPT")
    check_parser.add_argument("--task", default=None, metavar="TASK")
    check_parser.add_argument("--files", action="store_true")
    diff_parser = _with_lang(sub.add_parser(
        "diff", help="compare two receipts and print the "
                     "differences"))
    diff_parser.add_argument("first", metavar="A")
    diff_parser.add_argument("second", metavar="B")
    return parser


def _force_utf8_stdio() -> None:
    """The output bytes are the same on every OS: the command writes
    UTF-8 whatever code page the Windows console or pipe hands the
    process.  The self-check does the same; an embedded non-console
    stream has no reconfigure and stays as it is."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8")
        except (ValueError, OSError):
            continue


def main(argv=None) -> int:
    _force_utf8_stdio()
    if argv is None:
        argv = sys.argv[1:]
    argv, verify_cmds, lifted = _lift_verify_cmds(list(argv))
    parser = build_parser()
    args = parser.parse_args(argv)
    lang = i18n.normalize(args.lang)
    if args.self_check:
        from .selfcheck import run_self_check
        return run_self_check(lang=lang)
    if args.command == "init":
        from . import init
        return init.init_task(args.out, args.goal, args.allowed,
                              verify_cmds, lang)
    if verify_cmds is not None:
        # the flag rides the init command only: the lifted words go
        # back, so the parser rejects them as it rejects any unknown
        # word
        parser.error("unrecognized arguments: %s" % " ".join(lifted))
    if args.command == "plan":
        from . import planner
        return planner.plan_task(args.task, lang)
    if args.command == "run":
        from . import runner
        return runner.run_task(args.task, args.out, args.md,
                               args.wordlist, lang)
    if args.command == "check":
        from . import checker
        return checker.check_receipt(args.receipt, args.task,
                                     args.files, lang)
    if args.command == "diff":
        from . import diff
        return diff.compare_receipts(args.first, args.second, lang)
    parser.print_usage(sys.stderr)
    return 2


__all__ = ["main", "build_parser", "__version__"]

_VERIFY_FLAG = "--verify-cmd"

# the flags of the command itself: one of them ends a verification
# command's words (a word that starts with '-' but names no flag,
# like the verification's own -m, stays in the argv)
_VERIFY_BOUNDARY = ("-o", "--goal", "--allowed", "--verify-cmd",
                    "--lang", "--self-check", "--version",
                    "-h", "--help")


def _lift_verify_cmds(argv: list) -> tuple:
    """(remaining argv, occurrences, lifted words): the --verify-cmd
    occurrences carry NAME and the words that follow it, up to the
    next --verify-cmd or a flag of the command.  The parser never
    sees the lifted words: its nargs form would stop at the first
    option-like word (the -m of python -m pytest) and reject the
    rest."""
    marks = []
    occurrences = None
    index = 0
    while index < len(argv):
        token = argv[index]
        if token == _VERIFY_FLAG:
            index += 1
            marks.append(False)
            if occurrences is None:
                occurrences = []
            occurrence = []
            occurrences.append(occurrence)
            while index < len(argv) \
                    and argv[index] not in _VERIFY_BOUNDARY:
                occurrence.append(argv[index])
                marks.append(False)
                index += 1
        else:
            marks.append(True)
            index += 1
    remaining = [token for token, kept in zip(argv, marks) if kept]
    lifted = [token for token, kept in zip(argv, marks) if not kept]
    return remaining, occurrences, lifted
