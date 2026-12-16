"""Command-line behaviour: inputs, formats, gates, exit codes and suppressions."""

from __future__ import annotations

import io
import json
import sys
from contextlib import redirect_stderr, redirect_stdout

from a11yscope.cli import main
from a11yscope.samples import sample_text


def run(args, stdin: str | None = None):
    out, err = io.StringIO(), io.StringIO()
    old = sys.stdin
    if stdin is not None:
        sys.stdin = io.TextIOWrapper(io.BytesIO(stdin.encode("utf-8")), encoding="utf-8")
    try:
        with redirect_stdout(out), redirect_stderr(err):
            code = main(args)
    finally:
        sys.stdin = old
    return code, out.getvalue(), err.getvalue()


def test_no_command_prints_help():
    code, out, _ = run([])
    assert code == 2
    assert "usage" in out


def test_version(capsys):
    try:
        main(["--version"])
    except SystemExit as exc:
        assert exc.code == 0
    assert "a11yscope 0.1.0" in capsys.readouterr().out


def test_rules():
    code, out, _ = run(["rules"])
    assert code == 0
    assert "30 rules: 18 error, 10 warning, 2 info." in out
    code, out, _ = run(["rules", "--json"])
    rules = json.loads(out)
    assert len(rules) == 30
    assert {"id", "severity", "wcag", "level", "criterion", "description"} == set(rules[0])


def test_demo_exit_codes():
    code, out, _ = run(["demo"])
    assert code == 1
    assert "Summary: 16 error, 9 warning, 2 info in 1 file (0 suppressed)" in out
    assert run(["demo", "--fail-on", "none"])[0] == 0
    assert run(["demo", "--clean"])[0] == 0
    code, out, _ = run(["demo", "--clean"])
    assert "No issues found." in out


def test_fail_on_warning(tmp_path):
    p = tmp_path / "w.html"
    p.write_text(
        '<html lang="en"><head><title>T</title></head><body><h1>A</h1><h3>B</h3></body></html>'
    )
    assert run(["check", str(p)])[0] == 0
    assert run(["check", str(p), "--fail-on", "warning"])[0] == 1
    assert run(["check", str(p), "--fail-on", "none"])[0] == 0


def test_formats():
    for flag, fmt in (
        ("--json", "json"),
        ("--markdown", "markdown"),
        ("--sarif", "sarif"),
        ("--html", "html"),
        ("--format", "text"),
    ):
        args = ["demo", flag] + ([fmt] if flag == "--format" else [])
        code, out, _ = run(args)
        assert code == 1
        if fmt == "json":
            data = json.loads(out)
            assert data["summary"]["error"] == 16
            assert data["files"][0]["path"] == "samples/planted.html"
        elif fmt == "sarif":
            data = json.loads(out)
            assert data["version"] == "2.1.0"
            assert len(data["runs"][0]["results"]) == 27
            assert data["runs"][0]["results"][0]["locations"][0]["physicalLocation"]["region"]
        elif fmt == "markdown":
            assert out.startswith("## a11yscope: accessibility check (fail)")
        elif fmt == "html":
            assert out.startswith("<!doctype html>")
            assert '<th scope="col">Severity</th>' in out
        else:
            assert out.startswith("samples/planted.html")


def test_html_report_escapes(tmp_path):
    p = tmp_path / "x.html"
    p.write_text(
        '<html lang="en"><head><title>T</title></head><body><p id="a<b>">1</p><p id="a<b>">2</p></body></html>'
    )
    code, out, _ = run(["check", str(p), "--html"])
    assert "a&lt;b&gt;" in out
    assert "a<b>" not in out


def test_stdin_and_dash():
    html = sample_text("planted")
    code, out, _ = run(["check"], stdin=html)
    assert code == 1
    assert out.startswith("<stdin>")
    code, out2, _ = run(["check", "-"], stdin=html)
    assert out2 == out


def test_stdin_bom_and_bad_encoding(monkeypatch):
    class S:
        buffer = io.BytesIO(b"\xef\xbb\xbf<html lang=en><title>t</title></html>")

    monkeypatch.setattr(sys, "stdin", S())
    out = io.StringIO()
    with redirect_stdout(out):
        assert main(["check", "--fail-on", "none"]) == 0

    class B:
        buffer = io.BytesIO(b"\xff\xfe\x00bad")

    monkeypatch.setattr(sys, "stdin", B())
    err = io.StringIO()
    with redirect_stderr(err), redirect_stdout(io.StringIO()):
        assert main(["check"]) == 2
    assert "not valid UTF-8" in err.getvalue()


def test_directory(tmp_path):
    (tmp_path / "b.html").write_text(sample_text("clean"))
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "a.htm").write_text(sample_text("planted"))
    (tmp_path / "notes.txt").write_text("<img>")
    code, out, _ = run(["check", str(tmp_path), "--json"])
    data = json.loads(out)
    assert code == 1
    assert [f["path"].split("/")[-1] for f in data["files"]] == ["b.html", "a.htm"]
    assert data["summary"]["files"] == 2


def test_bad_inputs(tmp_path):
    code, _, err = run(["check", str(tmp_path / "missing.html")])
    assert code == 2 and "no such file" in err
    empty = tmp_path / "empty"
    empty.mkdir()
    code, _, err = run(["check", str(empty)])
    assert code == 2 and "no HTML files" in err
    bad = tmp_path / "bad.html"
    bad.write_bytes(b"\xff\xfe")
    code, _, err = run(["check", str(bad)])
    assert code == 2 and "UTF-8" in err
    code, _, err = run(["check", str(bad), "--disable", "no-such-rule"])
    assert code == 2
    good = tmp_path / "g.html"
    good.write_text("<p>x</p>")
    code, _, err = run(["check", str(good), "--disable", "no-such-rule"])
    assert code == 2 and "unknown rule id: no-such-rule" in err
    code, _, err = run(["check", str(good), "-o", str(tmp_path)])
    assert code == 2 and "cannot write" in err


def test_output_file(tmp_path):
    target = tmp_path / "out.json"
    code, out, _ = run(["demo", "--json", "-o", str(target)])
    assert code == 1 and out == ""
    assert json.loads(target.read_text())["summary"]["error"] == 16


def test_disable_option():
    code, out, _ = run(["demo", "--disable", "contrast-low,skip-link-missing", "--json"])
    data = json.loads(out)
    assert data["summary"]["suppressed"] == 3
    assert all(f["suppressed_by"] == "--disable option" for f in data["files"][0]["suppressed"])
    code, out, _ = run(["demo", "--disable", "contrast-low", "--disable", "img-alt-missing"])
    assert "(3 suppressed)" in out
    assert "Suppressed:" in out


def test_ignore_comments():
    html = (
        "<html lang=en><head><title>t</title></head><body>\n"
        "<!-- a11yscope-disable img-alt-missing -->\n"
        "<img src=a.png>\n"
        "<!-- a11yscope-enable img-alt-missing -->\n"
        "<img src=b.png>\n"
        "<!-- a11yscope-disable-next-line -->\n"
        "<img src=c.png>\n"
        "<div tabindex=3>x</div> <!-- a11yscope-disable-line tabindex-positive -->\n"
        "<!-- a11yscope-disable all -->\n"
        "<button></button>\n"
        "<!-- a11yscope-enable -->\n"
        "<!-- a11yscope-disable bogus -->\n"
        "</body></html>"
    )
    code, out, _ = run(["check", "--json", "--fail-on", "none"], stdin=html)
    f = json.loads(out)["files"][0]
    assert [x["line"] for x in f["findings"]] == [5]
    assert sorted(x["line"] for x in f["suppressed"]) == [3, 7, 8, 10]
    assert f["warnings"] == ["line 12: unknown rule id 'bogus' in a11yscope-disable comment"]
    code, text, _ = run(["check", "--fail-on", "none"], stdin=html)
    assert "warning: line 12" in text
    assert "No unsuppressed" not in text


def test_disable_all_then_enable_one():
    html = (
        "<!-- a11yscope-disable -->\n<img src=a.png>\n"
        "<!-- a11yscope-enable img-alt-missing -->\n<img src=b.png><button></button>\n"
    )
    code, out, _ = run(["check", "--json", "--fail-on", "none"], stdin=html)
    f = json.loads(out)["files"][0]
    assert [(x["rule"], x["line"]) for x in f["findings"]] == [("img-alt-missing", 4)]


def test_module_entry(monkeypatch):
    import runpy

    monkeypatch.setattr(sys, "argv", ["a11yscope", "rules"])
    try:
        runpy.run_module("a11yscope", run_name="__main__")
    except SystemExit as exc:
        assert exc.code == 0
