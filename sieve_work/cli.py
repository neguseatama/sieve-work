"""The command line: the plan view, the run, the check, and the
self-check."""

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
        sub_parser.add_argument("--lang", choices=i18n.LANGS,
                                default=None, metavar="LANG",
                                help="the display language (default: "
                                     "the environment's locale)")
        return sub_parser

    sub = parser.add_subparsers(dest="command")
    sub.required = False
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
    parser = build_parser()
    args = parser.parse_args(argv)
    lang = i18n.normalize(args.lang)
    if args.self_check:
        from .selfcheck import run_self_check
        return run_self_check(lang=lang)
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
    parser.print_usage(sys.stderr)
    return 2


__all__ = ["main", "build_parser", "__version__"]
