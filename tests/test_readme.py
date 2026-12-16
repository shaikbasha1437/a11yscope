"""The README stays in step with the package."""

from __future__ import annotations

import io
from contextlib import redirect_stdout
from pathlib import Path

from a11yscope.api import check_source
from a11yscope.cli import main
from a11yscope.report import build_result, render_markdown
from a11yscope.rules import RULES, rule_list
from a11yscope.samples import sample_text

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")


def test_readme_basics():
    assert README.startswith("# a11yscope")
    assert "not on PyPI yet" not in README
    assert "pip install a11yscope\n" in README
    assert (
        "[![PyPI](https://img.shields.io/pypi/v/a11yscope)](https://pypi.org/project/a11yscope/)"
        in README
    )
    assert 'pip install "a11yscope @ git+https://github.com/shaikbasha1437/a11yscope.git"' in README
    assert "https://shaikbasha1437.github.io/a11yscope/" in README
    for word in ("--json", "--markdown", "--sarif", "--html", "--fail-on", "a11yscope rules"):
        assert word in README, word
    assert "External stylesheets and computed browser styles are not evaluated" in README


def test_readme_rule_table_lists_every_rule():
    for rule in rule_list():
        row = (
            f"| {rule['id']} | {rule['severity']} | {rule['wcag']} {rule['level']} "
            f"| {rule['description']} |"
        )
        assert row in README, rule["id"]
    assert len(RULES) == 30


def test_readme_sample_output_is_real():
    out = io.StringIO()
    with redirect_stdout(out):
        assert main(["demo"]) == 1
    for line in out.getvalue().splitlines():
        if line.strip():
            assert line in README, line


def test_readme_sample_markdown_is_real():
    result = build_result([check_source(sample_text("planted"), "samples/planted.html")], "error")
    rows = [line for line in render_markdown(result).splitlines() if line.startswith("|")]
    for line in rows[:4]:
        assert line in README, line


def test_readme_cli_examples_run():
    for args in (["rules"], ["demo", "--fail-on", "none"], ["demo", "--clean"]):
        out = io.StringIO()
        with redirect_stdout(out):
            assert main(args) == 0
        assert out.getvalue().strip()


def test_examples_exist():
    workflow = (ROOT / "examples" / "github-actions.yml").read_text(encoding="utf-8")
    assert "pip install a11yscope\n" in workflow
    assert "git+https" not in workflow
    assert "not on PyPI yet" not in workflow
    assert (ROOT / "LICENSE").read_text().startswith("MIT License")
    assert "0.1.0" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
