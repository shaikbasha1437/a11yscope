"""The bundled samples: every planted issue is found, nothing extra, and the clean page is clean."""

from __future__ import annotations

import json

from a11yscope.api import check_html
from a11yscope.rules import RULES
from a11yscope.samples import sample_text

PLANTED = json.loads(sample_text("planted_list"))


def _key(f):
    return (f["rule"], f["line"], f["column"])


def test_planted_list_is_not_empty():
    assert len(PLANTED) >= 25


def test_every_planted_issue_is_found():
    found = {_key(f) for f in check_html(sample_text("planted"))}
    missing = [p for p in PLANTED if (p["rule"], p["line"], p["column"]) not in found]
    print(f"planted issues found: {len(PLANTED) - len(missing)} of {len(PLANTED)}")
    assert not missing, missing


def test_planted_severities_match():
    sev = {_key(f): f["severity"] for f in check_html(sample_text("planted"))}
    for p in PLANTED:
        assert sev[(p["rule"], p["line"], p["column"])] == p["severity"], p


def test_no_findings_beyond_the_planted_issues():
    planted = {(p["rule"], p["line"], p["column"]) for p in PLANTED}
    extra = [f for f in check_html(sample_text("planted")) if _key(f) not in planted]
    print(f"extra findings on the planted page: {len(extra)}")
    assert extra == []


def test_clean_page_has_no_findings():
    found = check_html(sample_text("clean"))
    print(f"findings on the clean page: {len(found)}")
    assert found == []


def test_planted_issues_cover_the_requested_rules():
    rules = {p["rule"] for p in PLANTED}
    required = {
        "img-alt-missing", "img-alt-filename", "form-label-missing", "button-name-missing",
        "link-name-missing", "html-lang-missing", "title-empty", "heading-skipped",
        "heading-multiple-h1", "heading-empty", "id-duplicate", "iframe-title-missing",
        "tabindex-positive", "aria-attr-invalid", "aria-role-invalid", "aria-hidden-focusable",
        "table-header-missing", "th-scope-missing", "contrast-low", "media-autoplay",
        "viewport-zoom-disabled", "skip-link-missing", "link-new-window", "link-text-vague",
    }  # fmt: skip
    assert required <= rules, sorted(required - rules)
    assert rules <= set(RULES)
    assert {p["severity"] for p in PLANTED} == {"error", "warning", "info"}
