"""Suppress findings with ignore comments in the HTML.

Supported comments (rule ids separated by spaces or commas; no ids means every rule):

    <!-- a11yscope-disable img-alt-missing -->   from here on (until the matching enable)
    <!-- a11yscope-enable img-alt-missing -->
    <!-- a11yscope-disable-next-line link-text-vague -->   only on the next line
    <!-- a11yscope-disable-line tabindex-positive -->      only on the comment's own line
"""

from __future__ import annotations

import re

from .htmlparse import Node
from .rules import RULES

_DIRECTIVE = re.compile(
    r"^[ \t\n\r\f]*a11yscope-(disable-next-line|disable-line|disable|enable)\b(.*?)[ \t\n\r\f]*$",
    re.DOTALL,
)


def parse_directives(comments: list[Node]) -> tuple[list[dict], list[str]]:
    directives = []
    warnings: list[str] = []
    for c in comments:
        m = _DIRECTIVE.match(c.data)
        if not m:
            continue
        kind = m.group(1)
        rest = m.group(2).replace(",", " ")
        ids = [t for t in rest.split() if t]
        unknown = [t for t in ids if t not in RULES and t != "all"]
        for t in unknown:
            warnings.append(f"line {c.line}: unknown rule id '{t}' in a11yscope-{kind} comment")
        ids = [t for t in ids if t in RULES]
        all_rules = not [t for t in rest.split() if t] or "all" in rest.split()
        directives.append({"kind": kind, "rules": None if all_rules else set(ids), "line": c.line})
    return directives, warnings


def _covers(rules, rule: str) -> bool:
    return rules is None or rule in rules


def apply_suppressions(findings: list[dict], comments: list[Node]) -> tuple[list, list, list]:
    """Split findings into (active, suppressed, warnings)."""
    directives, warnings = parse_directives(comments)
    if not directives:
        return findings, [], warnings
    active, suppressed = [], []
    for f in findings:
        reason = _suppressed_by(f, directives)
        if reason is None:
            active.append(f)
        else:
            g = dict(f)
            g["suppressed_by"] = reason
            suppressed.append(g)
    return active, suppressed, warnings


def _suppressed_by(f: dict, directives: list[dict]) -> str | None:
    line = f["line"]
    rule = f["rule"]
    # range directives: replay state up to the finding's line. A directive on the same
    # line applies to findings on that line too (the comment usually sits above the element).
    disabled_all = False
    disabled: set[str] = set()
    for d in directives:
        if d["line"] > line:
            break
        if d["kind"] == "disable":
            if d["rules"] is None:
                disabled_all = True
            else:
                disabled |= d["rules"]
        elif d["kind"] == "enable":
            if d["rules"] is None:
                disabled_all = False
                disabled.clear()
            elif disabled_all:
                # re-enable only these rules: everything else stays off
                disabled_all = False
                disabled = set(RULES) - d["rules"]
            else:
                disabled -= d["rules"]
    if disabled_all or rule in disabled:
        return "disable comment"
    for d in directives:
        if d["kind"] == "disable-next-line" and d["line"] + 1 == line and _covers(d["rules"], rule):
            return "disable-next-line comment"
        if d["kind"] == "disable-line" and d["line"] == line and _covers(d["rules"], rule):
            return "disable-line comment"
    return None
