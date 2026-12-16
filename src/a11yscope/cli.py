"""Command-line interface for a11yscope."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .api import check_source
from .report import FAIL_ON, build_result, render
from .rules import rule_list
from .samples import sample_text

EXIT_OK = 0
EXIT_GATE = 1
EXIT_BAD_INPUT = 2

HTML_SUFFIXES = (".html", ".htm", ".xhtml")


class InputError(Exception):
    """Bad input: missing file, unreadable file, unknown rule id."""


def _add_check_options(p: argparse.ArgumentParser) -> None:
    fmt = p.add_mutually_exclusive_group()
    fmt.add_argument(
        "--json", action="store_const", const="json", dest="format", help="JSON report"
    )
    fmt.add_argument(
        "--markdown",
        action="store_const",
        const="markdown",
        dest="format",
        help="Markdown report",
    )
    fmt.add_argument(
        "--sarif",
        action="store_const",
        const="sarif",
        dest="format",
        help="SARIF 2.1.0 (for GitHub code scanning)",
    )
    fmt.add_argument(
        "--html",
        action="store_const",
        const="html",
        dest="format",
        help="standalone HTML report",
    )
    fmt.add_argument(
        "--format", choices=("text", "json", "markdown", "sarif", "html"), dest="format"
    )
    p.set_defaults(format="text")
    p.add_argument(
        "--fail-on",
        choices=FAIL_ON,
        default="error",
        help="exit 1 when a finding of this severity or worse is left (default: error)",
    )
    p.add_argument(
        "--disable",
        metavar="RULES",
        action="append",
        default=[],
        help="comma-separated rule ids to suppress",
    )
    p.add_argument(
        "-o",
        "--output",
        metavar="FILE",
        help="write the report to FILE instead of stdout",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="a11yscope",
        description="Check HTML pages for accessibility issues and report each one with its WCAG criterion.",
    )
    parser.add_argument("--version", action="version", version=f"a11yscope {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    c = sub.add_parser("check", help="check HTML files, directories of HTML files, or stdin (-)")
    c.add_argument(
        "paths",
        nargs="*",
        metavar="PATH",
        help="HTML files or directories; - for stdin",
    )
    _add_check_options(c)
    r = sub.add_parser("rules", help="list the rule catalog")
    r.add_argument("--json", action="store_true", help="JSON output")
    d = sub.add_parser("demo", help="check the bundled sample page with planted issues")
    d.add_argument("--clean", action="store_true", help="check the bundled clean page instead")
    _add_check_options(d)
    return parser


def _disabled(values: list[str]) -> set[str]:
    ids = {t.strip() for v in values for t in v.split(",") if t.strip()}
    known = {r["id"] for r in rule_list()}
    unknown = sorted(ids - known)
    if unknown:
        raise InputError(f"unknown rule id: {', '.join(unknown)}")
    return ids


def _read(path: Path) -> str:
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise InputError(f"cannot read {path}: {exc.strerror or exc}") from exc
    return _decode(data, str(path))


def _decode(data: bytes, label: str) -> str:
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise InputError(f"{label} is not valid UTF-8") from exc


def collect_files(paths: list[str]) -> list[tuple[str, str]]:
    """Return (label, text) pairs for the given paths; no paths or '-' reads stdin."""
    out: list[tuple[str, str]] = []
    if not paths:
        paths = ["-"]
    for p in paths:
        if p == "-":
            data = (
                sys.stdin.buffer.read()
                if hasattr(sys.stdin, "buffer")
                else sys.stdin.read().encode()
            )
            out.append(("<stdin>", _decode(data, "stdin")))
            continue
        path = Path(p)
        if not path.exists():
            raise InputError(f"no such file or directory: {p}")
        if path.is_dir():
            found = sorted(
                f for f in path.rglob("*") if f.is_file() and f.suffix.lower() in HTML_SUFFIXES
            )
            if not found:
                raise InputError(f"no HTML files found in {p}")
            for f in found:
                out.append((f.as_posix(), _read(f)))
        else:
            out.append((p, _read(path)))
    return out


def run_check(sources: list[tuple[str, str]], disabled: set[str], fail_on: str) -> dict:
    files = [check_source(text, label, disabled) for label, text in sources]
    return build_result(files, fail_on)


def _emit(text: str, output: str | None) -> None:
    if output:
        try:
            Path(output).write_text(text, encoding="utf-8")
        except OSError as exc:
            raise InputError(f"cannot write {output}: {exc.strerror or exc}") from exc
    else:
        sys.stdout.write(text)


def _rules(as_json: bool) -> int:
    rules = rule_list()
    if as_json:
        sys.stdout.write(json.dumps(rules, indent=2) + "\n")
        return EXIT_OK
    wid = max(len(r["id"]) for r in rules)
    wsev = max(len(r["severity"]) for r in rules)
    sys.stdout.write(f"{'RULE':<{wid}}  {'SEVERITY':<{wsev}}  {'WCAG':<8}  DESCRIPTION\n")
    for r in rules:
        wcag = f"{r['wcag']} {r['level']}"
        sys.stdout.write(
            f"{r['id']:<{wid}}  {r['severity']:<{wsev}}  {wcag:<8}  {r['description']}\n"
        )
    counts = {s: sum(1 for r in rules if r["severity"] == s) for s in ("error", "warning", "info")}
    sys.stdout.write(
        f"\n{len(rules)} rules: {counts['error']} error, {counts['warning']} warning,"
        f" {counts['info']} info.\n"
    )
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return EXIT_BAD_INPUT
    try:
        if args.command == "rules":
            return _rules(args.json)
        if args.command == "check":
            sources = collect_files(args.paths)
        else:
            which = "clean" if args.clean else "planted"
            sources = [(f"samples/{which}.html", sample_text(which))]
        result = run_check(sources, _disabled(args.disable), args.fail_on)
        _emit(render(result, args.format), args.output)
        return EXIT_GATE if result["failed"] else EXIT_OK
    except InputError as exc:
        sys.stderr.write(f"a11yscope: error: {exc}\n")
        return EXIT_BAD_INPUT
    except BrokenPipeError:  # pragma: no cover
        return EXIT_OK
