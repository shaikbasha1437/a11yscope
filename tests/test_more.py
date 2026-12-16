"""Extra coverage: colour parsing, selectors, accessible names, focus and reports."""

from __future__ import annotations

import io
import os
from contextlib import redirect_stdout

import pytest

from a11yscope import check_html
from a11yscope.cli import main
from a11yscope.css import (
    contrast_ratio,
    matches,
    parse_color,
    parse_selector,
    parse_stylesheet,
    split_declarations,
)
from a11yscope.htmlparse import parse_html

PAGE = "<!doctype html><html lang=en><head><title>T</title></head><body>{}</body></html>"


def rules(html: str) -> list[str]:
    return [f["rule"] for f in check_html(PAGE.format(html))]


# ------------------------------------------------------------------ colours
@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("transparent", (0.0, 0.0, 0.0, 0.0)),
        ("currentcolor", "currentcolor"),
        ("#abcd", (170.0, 187.0, 204.0, 221 / 255)),
        ("#12345", None),
        ("#ggg", None),
        ("rgb(10%, 20%, 30%)", (25.5, 51.0, 76.5, 1.0)),
        ("rgb(1, 2)", None),
        ("rgb(a, 2, 3)", None),
        ("rgba(1, 2, 3, x)", None),
        ("rgb(300, -3, 20)", (255.0, 0.0, 20.0, 1.0)),
        ("hsl(1, 2, 3)", None),
        ("hsl(x, 2%, 3%)", None),
        ("hsl(120grad, 100%, 50%)", (51.0, 255.0, 0.0, 1.0)),
        ("nonsense", None),
    ],
)
def test_parse_color(value, expected):
    got = parse_color(value)
    if isinstance(expected, tuple) and isinstance(got, tuple):
        assert len(got) >= len(expected)
        for a, b in zip(got, expected, strict=False):
            assert a == pytest.approx(b, abs=0.01)
    else:
        assert got == expected


def test_hsl_units_and_hues():
    assert parse_color("hsl(3.14159rad, 100%, 50%)")[1] == pytest.approx(255, abs=0.01)
    assert parse_color("hsl(0.5turn, 100%, 50%)")[2] == pytest.approx(255, abs=0.01)
    assert parse_color("hsl(-120, 100%, 50%)")[2] == pytest.approx(255, abs=0.01)
    hues = [parse_color(f"hsl({h}, 50%, 50%)") for h in (30, 90, 150, 210, 270, 330)]
    assert all(len(h) == 4 for h in hues)
    assert parse_color("hsla(0, 100%, 50%, 50%)")[3] == 0.5
    assert parse_color("hsla(0, 100%, 50%, x)") is None


def test_contrast_symmetry():
    assert contrast_ratio(parse_color("red"), parse_color("blue")) == contrast_ratio(
        parse_color("blue"), parse_color("red")
    )


def test_declarations_and_stylesheets():
    decls = split_declarations('content: "a;b"; color: red ! important; junk; : x; y:')
    assert decls == [("content", '"a;b"', False), ("color", "red", True)]
    rules_, skipped = parse_stylesheet(
        "@media (min-width: 10px) { p { color: red } } @media print { p { color: blue } }"
        " @media screen { @media screen { p { color: x } } } @import 'a.css';"
        " @media screen and (max-width: 3px) { q { color: y } } p { color: red"
    )
    assert skipped
    sels = [s for s, _ in rules_]
    assert sels == ["p", "p"]


class _El:
    def __init__(self, tag, **attrs):
        self.tag = tag
        self.attrs = attrs
        self.kind = "element"
        self.parent = None

    def get(self, name):
        return self.attrs.get(name)

    def has(self, name):
        return name in self.attrs

    def ancestors(self):
        node = self.parent
        while node is not None:
            yield node
            node = node.parent


def test_selectors():
    for bad in ("", "p:hover", "> p", "p >", "p > > q", "..", "p[]", 'a[href="x" i]', "a[b"):
        assert parse_selector(bad) is None, bad
    el = _El(
        "a",
        href="/docs/file.pdf",
        rel="nofollow noopener",
        lang="en-GB",
        id="x",
        **{"class": "a b"},
    )
    assert matches(el, parse_selector('a[href$=".pdf"]'))
    assert not matches(el, parse_selector('a[href$=".png"]'))
    assert parse_selector('a[rel~="noopener"]') is None
    assert parse_selector('a[lang|="en"]') is None
    assert matches(el, parse_selector('a[href^="/docs"]'))
    assert matches(el, parse_selector('a[href*="file"]'))
    assert not matches(el, parse_selector("section > a"))
    assert matches(el, parse_selector("a[href]"))
    assert matches(el, parse_selector("a.a.b#x"))
    assert not matches(el, parse_selector("a.c"))
    assert not matches(el, parse_selector("a#y"))
    assert not matches(el, parse_selector("a[title]"))
    assert not matches(el, parse_selector('a[href^=""]'))
    assert not matches(el, parse_selector('a[href*="zz"]'))
    parent = _El("div", **{"class": "wrap"})
    el.parent = parent
    assert matches(el, parse_selector("div.wrap > a"))
    assert matches(el, parse_selector("div a"))
    assert not matches(el, parse_selector("section > a"))
    assert not matches(el, parse_selector("section a"))
    assert not matches(_El("a"), parse_selector("div > a"))


# ------------------------------------------------------------------ names and structure
def test_svg_and_role_img_names():
    assert rules('<a href="/x"><svg aria-label="Home"></svg></a>') == []
    assert rules('<a href="/x"><svg><title>Home</title></svg></a>') == []
    assert rules('<a href="/x"><svg></svg></a>') == ["link-name-missing"]
    assert rules('<a href="/x"><span role="img" aria-label="Home"></span></a>') == []
    assert rules('<a href="/x"><input type="image" alt="Home"></a>') == []
    assert rules("<button><span hidden>x</span><script>y</script></button>") == [
        "button-name-missing"
    ]


def test_labelledby_self_and_label_of_control():
    assert rules('<input id="s" aria-labelledby="s" value="x">') == ["form-label-missing"]
    assert rules('<span id="s" aria-label="Search"></span><input aria-labelledby="s">') == []
    assert rules('<label aria-label="Email"><input></label>') == []
    assert rules('<label title="Email"><input></label>') == []
    assert rules('<label for="e" aria-label="Email"></label><input id="e">') == []
    assert rules("<label><select><option>a</option></select></label>") == ["form-label-missing"]


def test_describedby_new_window():
    html = '<span id="nw">Opens in a new window</span><a href="/x" target="_blank" aria-describedby="nw">Docs</a>'
    assert "link-new-window" not in rules(html)


def test_buttons_and_inputs():
    assert rules('<a role="button" href="/x">Go</a>') == ["link-text-vague"]
    assert rules('<input type="reset">') == []
    assert rules('<input type="button" value="Go">') == []


def test_title_in_body_without_head():
    assert check_html("<!doctype html><html lang=en><body><title>T</title></body></html>") == []


def test_focusable_variants():
    assert rules('<div aria-hidden="true"><input type="text"></div>') == [
        "aria-hidden-focusable",
        "form-label-missing",
    ]
    assert rules('<div aria-hidden="true"><select></select></div>') == [
        "aria-hidden-focusable",
        "form-label-missing",
    ]
    assert rules('<div aria-hidden="true"><audio controls></audio></div>') == [
        "aria-hidden-focusable"
    ]
    assert rules('<div aria-hidden="true"><div contenteditable="true">e</div></div>') == [
        "aria-hidden-focusable"
    ]
    assert rules('<div aria-hidden="true"><details><summary>s</summary></details></div>') == [
        "aria-hidden-focusable"
    ]
    assert rules('<div aria-hidden="true" tabindex="abc"><span>x</span></div>') == []
    assert rules('<div aria-hidden="true"><button tabindex="-1">b</button></div>') == []
    assert rules('<div aria-hidden="true"><button disabled>b</button></div>') == []
    assert rules('<iframe aria-hidden="true" title="x"></iframe>') == ["aria-hidden-focusable"]


def test_roles_fallback_and_area_links():
    assert rules('<div role="widget button">x</div>') == []
    assert rules('<div role="widget">x</div>') == ["aria-role-invalid"]
    assert rules('<map><area href="/x" alt=""></map>') == ["area-alt-missing"]
    assert rules('<map><area href="/x" aria-label="Home"></map>') == []


def test_tables_presentation_scope():
    assert rules('<table role="none"><tr><th>h</th><td>d</td></tr></table>') == []
    assert rules("<table><tr><th>h</th><td>d</td></tr></table>") == ["th-scope-missing"]


def test_hidden_and_datalist():
    assert rules("<datalist><input></datalist>") == []
    assert rules('<input type="hidden"><template><img></template>') == []


# ------------------------------------------------------------------ contrast paths
def test_contrast_more_paths():
    assert rules('<p style="color:#aaa;background-color:#fff">x</p>') == ["contrast-low"]
    assert rules('<p style="color:#aaa;background-color:transparent;background:#fff">x</p>') == [
        "contrast-low"
    ]
    assert rules('<p style="color:#aaa;background:transparent">x</p>') == ["contrast-low"]
    assert rules('<p style="color:#aaa;background:initial">x</p>') == ["contrast-low"]
    assert rules('<p style="color:#aaa;background:inherit">x</p>') == []
    assert rules('<p style="color:#aaa;background:var(--bg)">x</p>') == []
    assert rules('<p style="color:#aaa;background:rgb(a,b,c)">x</p>') == []
    assert rules('<p style="color:#aaa;background: #fff url(a.png)">x</p>') == []
    assert rules('<p style="color:rgba(0,0,0,.8);background:rgba(255,255,255,.5)">x</p>') == []
    assert (
        rules(
            '<div style="background:rgba(0,0,0,.5)"><p style="color:#fff;background:rgba(255,0,0,.5)">x</p></div>'
        )
        == []
    )
    assert rules('<p style="color:#aaa;background:#fff;background-image:url(x.png)">x</p>') == []
    assert rules('<p style="color:#aaa;background:#fff;opacity:50%">x</p>') == []
    assert rules('<p style="color:#aaa;background:#fff;opacity:abc">x</p>') == []
    assert rules('<div style="opacity:0.9"><p style="color:#aaa;background:#fff">x</p></div>') == [
        "contrast-low"
    ]
    assert rules('<p style="color:#aaa;background:#fff;visibility:hidden">x</p>') == []
    assert (
        rules('<div style="display:none"><p style="color:#aaa;background:#fff">x</p></div>') == []
    )
    assert rules('<style type="text/plain">p{color:#aaa;background:#fff}</style><p>x</p>') == []
    assert rules('<p style="color:#aaa;background:#fff"><option>o</option></p>') == []
    assert rules('<body bgcolor="zzz"><p style="color:#aaa">x</p></body>') == []
    assert rules('<body bgcolor="#fff"><p style="color:#aaa">x</p></body>') == ["contrast-low"]


def test_font_sizes():
    base = "color:#949494;background:#fff"
    assert rules(f'<p style="{base};font-size:x-large">x</p>') == []
    assert rules(f'<p style="{base};font-size:larger">x</p>') == ["contrast-low"]
    assert rules(
        f'<div style="font-size:larger"><p style="{base};font-size:larger">x</p></div>'
    ) == ["contrast-low"]
    assert rules(f'<p style="{base};font-size:smaller">x</p>') == ["contrast-low"]
    assert rules(f'<p style="{base};font-size:150%">x</p>') == []
    assert rules(f'<p style="{base};font-size:2rem">x</p>') == []
    assert rules(f'<p style="{base};font-size:2pc">x</p>') == []
    assert rules(f'<p style="{base};font-size:4ex">x</p>') == []
    assert rules(f'<p style="{base};font-size:bogus">x</p>') == ["contrast-low"]
    assert rules(f'<p style="{base};font-size:20">x</p>') == ["contrast-low"]
    assert rules(f'<p style="{base};font-weight:700;font-size:19px">x</p>') == []
    assert rules(f'<p style="{base};font-weight:bolder;font-size:19px">x</p>') == []
    assert rules(f'<b><span style="{base};font-size:19px">x</span></b>') == []
    assert rules(f'<div style="font: italic 2em serif"><p style="{base}">x</p></div>') == []
    assert rules(f'<div style="font: italic serif"><p style="{base}">x</p></div>') == [
        "contrast-low"
    ]
    assert rules(f'<h5 style="{base}">x</h5>') == ["contrast-low"]


def test_selector_lists_and_specificity():
    html = (
        "<style>p, .x { color: #000; background: #fff } p { color: #aaa }"
        " div:hover { color: red } :is(a, b) { color: red }</style>"
        '<p class="x">t</p>'
    )
    assert rules(html) == []


# ------------------------------------------------------------------ parser
def test_duplicate_attributes_first_wins():
    doc = parse_html('<img alt="first" alt="second" src=a.png>')
    assert doc.elements[0].get("alt") == "first"


def test_self_closing_and_void_end_tags():
    doc = parse_html("<div/><br></br><p>x</p>")
    assert [e.tag for e in doc.elements] == ["div", "br", "p"]
    assert doc.elements[0].children == []


def test_repr():
    doc = parse_html("<p>x</p>")
    assert "Node" in repr(doc.elements[0])


# ------------------------------------------------------------------ CLI extras
def test_stdin_without_buffer(monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO("<img>"))
    out = io.StringIO()
    with redirect_stdout(out):
        assert main(["check", "--fail-on", "none"]) == 0
    assert "img-alt-missing" in out.getvalue()


needs_root_check = pytest.mark.skipif(
    hasattr(os, "geteuid") and os.geteuid() == 0, reason="root can read unreadable files"
)


@needs_root_check
def test_unreadable_file(tmp_path):
    p = tmp_path / "locked.html"
    p.write_text("<p>x</p>")
    p.chmod(0)
    try:
        err = io.StringIO()
        from contextlib import redirect_stderr

        with redirect_stderr(err):
            assert main(["check", str(p)]) == 2
        assert "cannot read" in err.getvalue()
    finally:
        p.chmod(0o644)


def test_reports_with_suppressed_and_clean(tmp_path):
    html = "<!-- a11yscope-disable --><img><!-- a11yscope-enable --><p>ok</p>"
    monkey = tmp_path / "s.html"
    monkey.write_text(html)
    for fmt in ("--markdown", "--html", "--json"):
        out = io.StringIO()
        with redirect_stdout(out):
            assert main(["check", str(monkey), fmt, "--fail-on", "none"]) == 0
        assert "uppressed" in out.getvalue()
    clean = tmp_path / "c.html"
    clean.write_text("<!-- a11yscope-disable --><img>")
    out = io.StringIO()
    with redirect_stdout(out):
        main(["check", str(clean), "--html", "--fail-on", "none"])
    assert "No unsuppressed issues found." in out.getvalue()
    out = io.StringIO()
    with redirect_stdout(out):
        main(["check", str(clean), "--markdown", "--fail-on", "none"])
    assert "No unsuppressed issues found." in out.getvalue()
    out = io.StringIO()
    with redirect_stdout(out):
        main(["check", str(clean), "--fail-on", "none"])
    assert "No unsuppressed issues found." in out.getvalue()


def test_markdown_escapes_pipes(tmp_path):
    p = tmp_path / "p.html"
    p.write_text(
        '<html lang=en><title>t</title><body><p id="a|b">x</p><p id="a|b">y</p></body></html>'
    )
    out = io.StringIO()
    with redirect_stdout(out):
        main(["check", str(p), "--markdown"])
    assert "a\\|b" in out.getvalue()


# ------------------------------------------------------------------ remaining branches
def test_remaining_name_and_focus_branches():
    assert rules('<a href="/x"><svg><title><tspan>Home</tspan></title></svg></a>') == []
    assert rules('<img src="/" alt="logo">') == []
    assert rules('<a href="/x" aria-label="Pricing details">Read more</a>') == []
    assert rules('<a href="/x" aria-label="click here">Read more</a>') == ["link-text-vague"]
    assert rules('<a href="/x" target="_blank" aria-describedby="nope">Docs</a>') == [
        "link-new-window"
    ]
    assert rules('<div aria-hidden="true"><button aria-disabled="true">b</button></div>') == [
        "aria-hidden-focusable"
    ]
    assert rules('<table><tr><th id="h">h</th></tr><tr><td headers="h">d</td></tr></table>') == []
    assert rules("<th>h</th>") == ["th-scope-missing"]
    assert rules('<style media="print">p{color:#aaa;background:#fff}</style><p>x</p>') == []


def test_remaining_contrast_branches():
    base = "color:#949494;background:#fff"
    assert rules(f'<div style="font-size:bogus"><p style="{base}">x</p></div>') == ["contrast-low"]
    assert rules('<p style="color:#aaa;background:#fff;opacity:100%">x</p>') == ["contrast-low"]
    assert rules('<p style="color:#aaa;opacity:0.5">x</p>') == []
    assert rules('<p style="color:#aaa;background-color:currentcolor">x</p>') == []
    assert rules('<p style="color:#000;background:rgb(255, 255, 255) no-repeat">x</p>') == []
    assert rules('<p style="color:#aaa;background: ;">x</p>') == ["contrast-low"]
    assert rules('<p style="color:#aaa;background:currentcolor">x</p>') == []
    assert rules("<style>p{color:#000 !important;color:#aaa;background:#fff}</style><p>x</p>") == []
    assert (
        rules(
            '<div style="background:rgba(0,0,0,.2)">'
            '<p style="color:#000;background:rgba(255,255,255,.5)">x</p></div>'
        )
        == []
    )
    assert rules(f'<p style="{base};font-size:18pt">x</p>') == []
    assert rules(f'<div style="font: italic 2em serif"><p style="{base}">x</p></div>') == []


def test_unclosed_tags_at_end():
    doc = parse_html("<div><span>x")
    assert [e.tag for e in doc.elements] == ["div", "span"]
    doc = parse_html("<p>a<p>b</p></p>")
    assert [e.tag for e in doc.elements] == ["p", "p"]


def test_comments_do_not_contribute_to_names():
    assert rules("<button><!-- label --></button>") == ["button-name-missing"]
    assert rules('<a href="/x"><svg><title><!-- t --></title></svg></a>') == ["link-name-missing"]
    assert rules("<button><!-- c --><span>Save</span></button>") == []


def test_css_syntax_edges():
    rules_, skipped = parse_stylesheet("/* c */ @media screen {} p { color: red }")
    assert [s for s, _ in rules_] == ["p"]
    for bad in ("p >+ q", "p >> q", "p >"):
        assert parse_selector(bad) is None, bad
    el = _El("a", href="", **{"class": ""})
    assert not matches(el, parse_selector('a[href$=""]'))
    assert not matches(el, parse_selector('a[href*=""]'))
    assert not matches(el, parse_selector("a[href][title]"))
