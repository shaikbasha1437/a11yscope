"""Library entry points."""

from __future__ import annotations

from .checker import Checker
from .htmlparse import parse_html
from .suppress import apply_suppressions


def check_source(text: str, path: str = "<stdin>", disabled: set[str] | None = None) -> dict:
    """Check one HTML document and return its findings, suppressed findings and warnings."""
    doc = parse_html(text)
    findings = Checker(doc).run()
    active, suppressed, warnings = apply_suppressions(findings, doc.comments)
    if disabled:
        kept = []
        for f in active:
            if f["rule"] in disabled:
                g = dict(f)
                g["suppressed_by"] = "--disable option"
                suppressed.append(g)
            else:
                kept.append(f)
        active = kept
        suppressed.sort(key=lambda f: (f["line"], f["column"], f["rule"]))
    return {
        "path": path,
        "findings": active,
        "suppressed": suppressed,
        "warnings": warnings,
    }


def check_html(text: str) -> list[dict]:
    """Return the active findings for one HTML document (ignore comments applied)."""
    return check_source(text)["findings"]
