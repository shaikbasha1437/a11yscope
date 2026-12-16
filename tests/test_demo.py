"""The browser demo must produce exactly what the Python package produces."""

from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest

from a11yscope import __version__
from a11yscope.api import check_source
from a11yscope.report import build_result, render
from a11yscope.rules import RULES
from parity_cases import CASES, job

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed")


def run_python(c):
    file = check_source(c["text"], c["path"], set(c.get("disabled") or []))
    result = build_result([file], c.get("failOn", "error"))
    reports = {f: render(result, f) for f in ("text", "json", "markdown", "sarif", "html")}
    return {"file": file, "result": result, "reports": reports}


def _norm(value):
    """JSON round trip so Python ints/floats compare like the JS output."""
    return json.loads(json.dumps(value))


@pytest.fixture(scope="module")
def js_results(tmp_path_factory):
    if NODE is None:
        pytest.skip("node is not installed")
    j = tmp_path_factory.mktemp("parity") / "job.json"
    j.write_text(json.dumps(job()), encoding="utf-8")
    proc = subprocess.run(
        [NODE, str(ROOT / "tests" / "parity_driver.js"), str(j)],
        capture_output=True,
        text=True,
        check=True,
        encoding="utf-8",
    )
    return json.loads(proc.stdout)


@needs_node
def test_demo_version_matches(js_results):
    assert js_results["version"] == __version__


@needs_node
@pytest.mark.parametrize("n", range(len(CASES)), ids=[c["name"] for c in CASES])
def test_demo_matches_python(js_results, n):
    assert js_results["cases"][n] == _norm(run_python(CASES[n]))


def test_parity_case_count():
    print(f"parity cases: {len(CASES)}")
    assert len(CASES) >= 300


def test_parity_cases_exercise_every_rule():
    seen = set()
    for c in CASES:
        f = run_python(c)["file"]
        for x in f["findings"] + f["suppressed"]:
            seen.add(x["rule"])
    missing = sorted(set(RULES) - seen)
    print("rules not exercised by parity cases:", missing)
    assert not missing


@needs_node
def test_demo_data_is_current():
    for script, func, target in (
        ("build_demo_data.py", "rules_js", "rules.js"),
        ("build_demo_data.py", "samples_js", "samples.js"),
        ("build_entities.py", "entities_js", "entities.js"),
    ):
        spec = importlib.util.spec_from_file_location("b", ROOT / "scripts" / script)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        assert (ROOT / "docs" / target).read_text(encoding="utf-8") == getattr(mod, func)()


# ---- the page ------------------------------------------------------------------------------------

SCRIPTS = (
    "entities.js",
    "htmlparse.js",
    "css.js",
    "rules.js",
    "samples.js",
    "a11yscope.js",
    "demo.js",
)
ELEMENTS = ("source", "preset", "severity", "results", "copy", "summary", "highlight", "report")


class _Scripts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.scripts: list[dict] = []

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.scripts.append(dict(attrs))


def check_page(html: str) -> list[str]:
    """Problems that would stop the demo scripts from loading, including an escaped closing tag."""
    problems = []
    if "<\\/" in html:
        problems.append("escaped closing tag")
    parser = _Scripts()
    parser.feed(html)
    parser.close()
    srcs = [s.get("src") for s in parser.scripts]
    for name in SCRIPTS:
        if name not in srcs:
            problems.append(f"missing script {name}")
    if len(re.findall(r"</script\s*>", html, re.IGNORECASE)) != len(parser.scripts):
        problems.append("unbalanced script tags")
    ids = set(re.findall(r'id="([^"]+)"', html))
    for need in ELEMENTS:
        if need not in ids:
            problems.append(f"missing element #{need}")
    return problems


def test_demo_page_is_well_formed():
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert check_page(html) == []
    for name in ("index.html",) + SCRIPTS:
        assert "<\\/" not in (ROOT / "docs" / name).read_text(encoding="utf-8"), name


def test_broken_script_close_is_caught():
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    for name in SCRIPTS:
        tag = f'<script src="{name}"></script>'
        assert tag in html
        broken = html.replace(tag, f'<script src="{name}"><\\/script>')
        problems = check_page(broken)
        assert "escaped closing tag" in problems, name
        assert any(
            p == "unbalanced script tags" or p.startswith("missing script") for p in problems
        ), name
    assert any(
        p.startswith("missing script") for p in check_page(html.replace("demo.js", "gone.js"))
    )
    assert "missing element #copy" in check_page(html.replace('id="copy"', 'id="copy2"'))


def test_sample_containing_script_close_does_not_break_page():
    # samples live in docs/samples.js, loaded with src=, so a </script> inside sample HTML is data
    html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert "<script>" not in html.replace("<script src=", "")
    samples = (ROOT / "docs" / "samples.js").read_text(encoding="utf-8")
    assert "</script" not in samples.lower()
