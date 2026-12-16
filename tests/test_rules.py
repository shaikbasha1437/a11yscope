"""Each rule, and the valid patterns that must not be flagged."""

from __future__ import annotations

import pytest

from a11yscope.api import check_html
from a11yscope.css import contrast_ratio, parse_color

PAGE = "<!doctype html><html lang=en><head><title>T</title></head><body>{}</body></html>"


def rules(html: str, page: bool = True) -> list[str]:
    return [f["rule"] for f in check_html(PAGE.format(html) if page else html)]


def findings(html: str) -> list[dict]:
    return check_html(PAGE.format(html))


# ------------------------------------------------------------------ images
@pytest.mark.parametrize(
    "html",
    [
        '<img src="a.png" alt="A red bicycle">',
        '<img src="a.png" alt="">',
        "<img src='a.png' alt>",
        '<img src="a.png" role="presentation">',
        '<img src="a.png" role="none">',
        '<img src="a.png" aria-label="Chart of rainfall">',
        '<img src="a.png" title="Chart">',
        '<span id="c">Chart</span><img src="a.png" aria-labelledby="c">',
        '<div hidden><img src="a.png"></div>',
    ],
)
def test_images_ok(html):
    assert "img-alt-missing" not in rules(html)


def test_image_missing_alt():
    assert rules('<img src="a.png">') == ["img-alt-missing"]


@pytest.mark.parametrize(
    "html",
    [
        '<img src="photo.jpg" alt="photo.jpg">',
        '<img src="/x/Photo.JPG" alt="photo">',
        '<img src="a.png" alt="IMG_2031.png">',
        '<img alt="banner.svg">',
    ],
)
def test_alt_filename(html):
    assert "img-alt-filename" in rules(html)


def test_alt_words_not_filename():
    assert "img-alt-filename" not in rules('<img src="cat.png" alt="A cat sleeping">')


def test_area_and_input_image_and_object():
    assert "area-alt-missing" in rules('<map name=m><area href="/a" shape=rect></map>')
    assert "area-alt-missing" not in rules('<map name=m><area href="/a" alt="Home"></map>')
    assert "area-alt-missing" not in rules("<map name=m><area shape=rect></map>")
    assert "input-image-alt-missing" in rules('<input type="image" src="go.png">')
    assert "input-image-alt-missing" not in rules('<input type="image" src="go.png" alt="Go">')
    assert "object-label-missing" in rules('<object data="x.swf"></object>')
    assert "object-label-missing" not in rules('<object data="x.swf">A movie</object>')


# ------------------------------------------------------------------ forms
@pytest.mark.parametrize(
    "html",
    [
        '<label for="n">Name</label><input id="n">',
        '<label>Name <input name="n"></label>',
        '<input aria-label="Name">',
        '<span id="l">Name</span><input aria-labelledby="l">',
        '<input title="Name">',
        '<input type="hidden" name="x">',
        '<input type="submit">',
        '<input type="reset">',
        '<input type="image" alt="Go">',
        "<label>Choice <select><option>a</option></select></label>",
        '<textarea aria-label="Notes"></textarea>',
        '<input type="TEXT" id="a"><label for="a">A</label>',
        "<div hidden><input></div>",
        '<label for="n"><span>Name</span></label><input id="n">',
    ],
)
def test_forms_ok(html):
    assert "form-label-missing" not in rules(html)


@pytest.mark.parametrize(
    "html",
    [
        "<input>",
        '<input placeholder="Name">',
        "<select></select>",
        "<textarea></textarea>",
        '<input type="checkbox">',
        '<label for="other">Name</label><input id="n">',
        '<label for="n"></label><input id="n">',
        '<input aria-label=" ">',
        '<input aria-labelledby="missing">',
    ],
)
def test_forms_missing(html):
    assert "form-label-missing" in rules(html)


def test_label_for_missing_id():
    assert "label-for-missing-id" in rules('<label for="nope">Name</label>')
    assert "label-for-missing-id" in rules('<label for="">Name</label><input>')
    assert "label-for-missing-id" not in rules('<label for="n">Name</label><input id="n">')


# ------------------------------------------------------------------ buttons and links
@pytest.mark.parametrize(
    "html",
    [
        "<button>Save</button>",
        '<button aria-label="Close"><svg aria-hidden="true"></svg></button>',
        '<button><img src="x.png" alt="Close"></button>',
        "<button><svg><title>Close</title></svg></button>",
        '<button title="Close"></button>',
        '<div role="button" tabindex="0">Open</div>',
        '<input type="button" value="Go">',
        '<input type="submit">',
        '<button><span aria-hidden="true">x</span> Menu</button>',
    ],
)
def test_buttons_ok(html):
    assert "button-name-missing" not in rules(html)


def test_buttons_missing():
    assert "button-name-missing" in rules("<button></button>")
    assert "button-name-missing" in rules('<button><span aria-hidden="true">x</span></button>')
    assert "button-name-missing" in rules('<div role="button"></div>')
    assert "button-name-missing" in rules('<input type="button">')
    assert "button-name-missing" not in rules('<input type="button" aria-label="Go">')


def test_links():
    assert rules('<a href="/x"></a>') == ["link-name-missing"]
    assert rules('<a href="/x"><img src="i.png" alt=""></a>') == ["link-name-missing"]
    assert rules('<a href="/x"><img src="i.png" alt="Home"></a>') == []
    assert rules('<a href="/x" aria-label="Home"></a>') == []
    assert rules("<a>not a link</a>") == []
    assert rules('<span role="link" tabindex="0"></span>') == ["link-name-missing"]


@pytest.mark.parametrize(
    "text", ["click here", "Click here!", "read more", "Read more &raquo;", "more", "Learn more"]
)
def test_vague_links(text):
    assert "link-text-vague" in rules(f'<a href="/x">{text}</a>')


def test_vague_link_with_descriptive_aria_label():
    assert "link-text-vague" not in rules(
        '<a href="/x" aria-label="More about pricing">read more</a>'
    )
    assert "link-text-vague" in rules('<a href="/x" aria-label="read more">read more</a>')
    assert "link-text-vague" not in rules('<a href="/x">Read more about pricing</a>')


def test_new_window():
    assert "link-new-window" in rules('<a href="/x" target="_blank">Docs</a>')
    assert "link-new-window" in rules('<a href="/x" target="_BLANK">Docs</a>')
    assert "link-new-window" not in rules(
        '<a href="/x" target="_blank">Docs (opens in a new tab)</a>'
    )
    assert "link-new-window" not in rules(
        '<a href="/x" target="_blank" title="New window">Docs</a>'
    )
    assert "link-new-window" not in rules('<a href="/x" target="_self">Docs</a>')
    assert "link-new-window" not in rules(
        '<a href="/x" target="_blank">Docs <span class="vh">(opens in a new window)</span></a>'
    )


# ------------------------------------------------------------------ document
def test_lang():
    assert rules(
        "<!doctype html><html><head><title>T</title></head><body></body></html>", False
    ) == ["html-lang-missing"]
    assert rules('<html lang=""><head><title>T</title></head></html>', False) == [
        "html-lang-missing"
    ]
    for bad in ("english", "en_US", "123", "e", "en-"):
        assert rules(
            f'<!doctype html><html lang="{bad}"><head><title>T</title></head></html>', False
        ) == ["html-lang-invalid"], bad
    for good in ("en", "en-US", "zh-Hans-CN", "pt-BR", "fil"):
        assert (
            rules(f'<!doctype html><html lang="{good}"><head><title>T</title></head></html>', False)
            == []
        ), good
    assert (
        rules('<!doctype html><html xml:lang="fr"><head><title>T</title></head></html>', False)
        == []
    )
    assert rules("<p>fragment without html</p>", False) == []


def test_title():
    assert rules("<!doctype html><html lang=en><head></head><body></body></html>", False) == [
        "title-missing"
    ]
    assert rules("<!doctype html><html lang=en><body></body></html>", False) == ["title-missing"]
    assert rules(
        "<!doctype html><html lang=en><head><title> </title></head><body></body></html>", False
    ) == ["title-empty"]
    assert rules(
        "<!doctype html><html lang=en><body><svg><title></title></svg></body></html>", False
    ) == ["title-missing"]


def test_headings():
    assert rules("<h1>A</h1><h3>B</h3>") == ["heading-skipped"]
    assert rules("<h2>A</h2><h3>B</h3><h4>C</h4>") == []
    assert rules("<h1>A</h1><h2>B</h2><h1>C</h1>") == ["heading-multiple-h1"]
    assert rules("<h1>A</h1><h2></h2>") == ["heading-empty"]
    assert rules('<h2><img src="a.png" alt="Logo"></h2>') == []
    assert rules(
        '<div role="heading" aria-level="2">A</div><div role="heading" aria-level="5">B</div>'
    ) == ["heading-skipped"]
    assert rules("<div hidden><h1></h1></div>") == []


def test_ids():
    f = findings('<p id="a">x</p><p id="a">y</p><p id="a">z</p>')
    assert [x["rule"] for x in f] == ["id-duplicate", "id-duplicate"]
    assert "line 1" in f[0]["message"]
    assert rules('<p id="">x</p><p id="">y</p>') == []


def test_iframe_and_tabindex():
    assert rules('<iframe src="m.html"></iframe>') == ["iframe-title-missing"]
    assert rules('<iframe src="m.html" title="Map"></iframe>') == []
    assert rules('<iframe src="m.html" aria-label="Map"></iframe>') == []
    assert rules('<iframe src="m.html" aria-hidden="true"></iframe>') == ["aria-hidden-focusable"]
    assert rules('<div tabindex="1">x</div>') == ["tabindex-positive"]
    assert rules('<div tabindex="0">x</div><div tabindex="-1">y</div>') == []


# ------------------------------------------------------------------ ARIA
def test_aria():
    assert rules('<div aria-labeledby="x">y</div>') == ["aria-attr-invalid"]
    assert rules('<div aria-labelledby="x" aria-describedby="x">y</div>') == []
    assert rules('<div role="buton">y</div>') == ["aria-role-invalid"]
    assert rules('<div role="button tabindex">y</div>') == []
    assert rules('<div role="button presentation">y</div>') == []
    assert rules('<div role="doc-chapter">y</div>') == []
    assert rules('<div role="">y</div>') == []
    assert rules('<div role="widget">y</div>') == ["aria-role-invalid"]
    assert rules('<button aria-hidden="true">x</button>') == ["aria-hidden-focusable"]
    assert rules('<a href="/x" aria-hidden="true">x</a>') == ["aria-hidden-focusable"]
    assert rules('<div aria-hidden="true"><a href="/x">x</a></div>') == ["aria-hidden-focusable"]
    assert rules('<div aria-hidden="true"><span>x</span></div>') == []
    assert rules('<div aria-hidden="true"><a>x</a><button disabled>y</button></div>') == []
    assert rules('<div aria-hidden="true" tabindex="-1">x</div>') == []
    assert rules('<div aria-hidden="false"><button>b</button></div>') == []
    assert rules('<div aria-hidden="true"><span tabindex="0">x</span></div>') == [
        "aria-hidden-focusable"
    ]


def test_tables():
    assert rules("<table><tr><td>a</td></tr></table>") == ["table-header-missing"]
    assert rules('<table role="presentation"><tr><td>a</td></tr></table>') == []
    assert rules("<table></table>") == []
    assert rules("<table><tr><th>a</th></tr></table>") == ["th-scope-missing"]
    assert rules('<table><tr><th scope="col">a</th></tr></table>') == []
    assert rules('<table><tr><th id="h">a</th></tr><tr><td headers="h">b</td></tr></table>') == []
    assert rules('<table><tr><td role="columnheader">a</td></tr></table>') == []
    assert rules(
        '<table><tr><td>outer<table><tr><th scope="row">i</th></tr></table></td></tr></table>'
    ) == ["table-header-missing"]


def test_media_viewport_skip():
    assert rules('<video autoplay src="v.mp4"></video>') == ["media-autoplay"]
    assert rules("<audio autoplay muted></audio>") == []
    assert rules("<video controls></video>") == []
    vp = '<meta name="viewport" content="{}">'
    assert rules(vp.format("width=device-width, user-scalable=no")) == ["viewport-zoom-disabled"]
    assert rules(vp.format("maximum-scale=1.0")) == ["viewport-zoom-disabled"]
    assert rules(vp.format("maximum-scale=5, user-scalable=yes")) == []
    assert rules(vp.format("width=device-width, initial-scale=1")) == []
    nav = '<nav><a href="/a">A</a> <a href="/b">B</a></nav><main id="main">x</main>'
    assert rules(nav) == ["skip-link-missing"]
    assert rules('<a href="#main">Skip to content</a>' + nav) == []
    assert rules('<nav><a href="/a">A</a></nav>') == []


# ------------------------------------------------------------------ contrast
def test_contrast_ratio_values():
    black, white = parse_color("#000"), parse_color("white")
    assert round(contrast_ratio(black, white), 2) == 21.0
    assert round(contrast_ratio(parse_color("#777777"), white), 2) == 4.48
    assert round(contrast_ratio(parse_color("#767676"), white), 2) == 4.54
    assert round(contrast_ratio(white, parse_color("#777")), 2) == 4.48


def test_contrast_rule():
    assert rules('<p style="color:#999;background:#fff">x</p>') == ["contrast-low"]
    assert rules('<p style="color:#767676;background:#fff">x</p>') == []
    assert rules('<p style="color:#777;background:#fff">x</p>') == ["contrast-low"]
    # large text only needs 3:1
    assert rules('<p style="color:#949494;background:#fff;font-size:24px">x</p>') == []
    assert rules('<p style="color:#949494;background:#fff">x</p>') == ["contrast-low"]
    assert (
        rules('<p style="color:#949494;background:#fff;font-size:19px;font-weight:bold">x</p>')
        == []
    )
    assert rules('<h1 style="color:#949494;background:#fff">x</h1>') == []
    assert rules('<p style="color:rgb(153,153,153);background-color:white">x</p>') == [
        "contrast-low"
    ]
    assert rules('<div style="background:#000"><p style="color:#222">x</p></div>') == [
        "contrast-low"
    ]
    f = findings('<p style="color:#999;background:#fff">x</p>')
    assert f[0]["message"] == "Text contrast is 2.84:1, below 4.5:1 for normal text."


def test_contrast_style_block_and_unknowns():
    assert rules("<style>p { color: #aaa; background: #fff }</style><p>x</p>") == ["contrast-low"]
    assert rules('<style>.a { color: #aaa } .a { background: #fff }</style><p class="a">x</p>') == [
        "contrast-low"
    ]
    assert (
        rules(
            '<style>#a { color: #000 } p { color: #aaa; background: #fff }</style><p id="a">x</p>'
        )
        == []
    )
    assert rules(
        '<style>p { color: #aaa !important; background:#fff } </style><p style="color:#000">x</p>'
    ) == ["contrast-low"]
    # unknown background: classes or linked stylesheets without a known background
    assert rules('<p class="muted" style="color:#999">x</p>') == []
    assert rules('<link rel="stylesheet" href="site.css"><p style="color:#999">x</p>') == []
    # no classes, no links: default white canvas
    assert rules('<p style="color:#999">x</p>') == ["contrast-low"]
    # background image: unknown
    assert rules('<p style="color:#999;background:url(a.png)">x</p>') == []
    assert rules('<p style="color:#999;background:#fff;display:none">x</p>') == []
    assert rules('<style media="print">p{color:#ccc;background:#fff}</style><p>x</p>') == []
    assert rules('<p style="color:var(--x);background:#fff">x</p>') == []


def test_contrast_alpha_and_bgcolor():
    assert rules('<p style="color:rgba(0,0,0,0.3);background:#fff">x</p>') == ["contrast-low"]
    assert rules('<body bgcolor="#000000"><p style="color:#111">x</p></body>') == ["contrast-low"]
    assert rules('<body bgcolor="000000"><p style="color:#fff">x</p></body>') == []
