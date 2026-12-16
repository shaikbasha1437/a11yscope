"""Fixture pages for the Python/JavaScript parity tests."""

from __future__ import annotations

import random

from a11yscope.samples import sample_text

FRAGMENTS = [
    '<img src="a.png">',
    '<img src="b.jpg" alt="b.jpg">',
    '<img alt="">',
    '<img src="c.png" role="presentation">',
    '<img src="d.png" aria-labelledby="nope">',
    "<input type=text>",
    "<label for=q>Q</label><input id=q>",
    "<label>Q <select><option>a<option>b</select></label>",
    "<label for=zz>Z</label>",
    "<button></button>",
    '<button aria-label="Close"><svg aria-hidden="true"></svg></button>',
    "<input type=button>",
    "<a href=/a></a>",
    "<a href=/b>read more</a>",
    "<a href=/c target=_blank>Site</a>",
    "<a href=/d target=_blank>Site (opens in a new tab)</a>",
    "<a>anchor without href</a>",
    "<h1>T</h1>",
    "<h3>U</h3>",
    "<h2></h2>",
    '<div role="heading" aria-level="4">R</div>',
    '<p id="x">1</p><p id="x">2</p>',
    '<iframe src="m.html"></iframe>',
    '<span tabindex="4">s</span>',
    '<span tabindex="+2">s</span>',
    '<i aria-lable="x" role="foo"></i>',
    '<div role="button presentation">p</div>',
    '<div aria-hidden="true"><button>b</button></div>',
    '<div aria-hidden="TRUE"><a href="/h">h</a></div>',
    "<table><tr><td>1</td></tr></table>",
    "<table><tr><th>h</th><td>d</td></tr></table>",
    '<table role="presentation"><tr><td>1</td></tr></table>',
    '<p style="color:#aaa">grey</p>',
    '<p style="color:#777;background:#fff;font-size:30px">big</p>',
    '<div style="background:black"><span style="color:#333">d</span></div>',
    '<strong style="color:#949494;background:#fff">b</strong>',
    '<p style="color:rgba(0,0,0,.35);background:#fff">alpha</p>',
    '<p style="color:hsl(0,0%,60%);background-color:#fff">hsl</p>',
    '<p style="opacity:0.5;color:#000;background:#fff">o</p>',
    '<p style="color:#999;background:linear-gradient(#fff,#000)">g</p>',
    "<video autoplay></video>",
    "<audio autoplay muted></audio>",
    '<meta name="viewport" content="user-scalable=no">',
    '<meta name="viewport" content="width=device-width, maximum-scale=1.5">',
    '<nav><a href="/1">a</a><a href="/2">b</a></nav>',
    '<a href="#main">skip</a><nav><a href="/1">a</a><a href="/2">b</a></nav>',
    "<ul><li>a<li>b</ul>",
    "<style>p{color:#999} .z{background:#fff}</style>",
    '<p class="z">c</p>',
    '<style media="print">p{color:#ccc;background:#fff}</style>',
    '<style>@media screen { p.k, div > span { color: #bbb; background: #fff } }</style><p class="k">k</p>',
    "<style>div > p { color: #aaa; background: white }</style><div><p>dp</p></div>",
    '<style>a[href^="/x"] { color: #bbb; background: #fff }</style><a href="/xy">lnk</a>',
    "<svg><title>t</title></svg>",
    '<map name="m"><area href="/x"></map>',
    '<input type="image" src="g.png">',
    '<object data="x.swf"></object>',
    "<select></select>",
    '<textarea title="T"></textarea>',
    '<div role="button"></div>',
    '<div role="link" tabindex="0"></div>',
    '<h1 style="color: rgb(200,200,200); background: white">H</h1>',
    '<body bgcolor="000"><p style="color:#111">bg</p></body>',
    '<p style="font: bold 14pt serif; color:#949494; background:#fff">f</p>',
    '<p style="font-size:1.5em; color:#949494; background:#fff">e</p>',
    '<small style="color:#888; background:#fff">s</small>',
    "Tom &amp; Jerry &nbsp; &#65; &notit; &unknown;",
    "<!-- a11yscope-disable -->\n<img>\n<!-- a11yscope-enable img-alt-missing -->\n<img><button></button>\n",
    "<!-- a11yscope-disable-next-line link-text-vague, img-alt-missing -->\n<a href=/z>click here</a><img>\n",
    '<div tabindex="2">x</div> <!-- a11yscope-disable-line -->\n',
    "<!-- a11yscope-disable bogus-rule --><img>",
    "<script>if (a<b) document.write('</p>');</script>",
    "<textarea><b>not bold</b></textarea>",
    '<p title="a&amp;b">t</p>',
    "<!-- unterminated comment",
    "<p>unclosed <b>bold",
    "<div hidden><img src=x></div>",
    '<span aria-hidden="true">hidden text</span><a href="/q"><span aria-hidden="true">i</span></a>',
]

HEADS = [
    "<!doctype html><html><head><title></title></head><body>",
    '<!doctype html><html lang="english"><head></head><body>',
    "",
    '<!doctype html><html lang="en-GB"><head><title>T</title></head><body>',
    "<!DOCTYPE html><html lang=en><head><meta charset=utf-8><title>Ok</title></head><body>",
]


def _cases() -> list[dict]:
    cases: list[dict] = []
    for which in ("planted", "clean"):
        for fail_on in ("error", "warning", "none"):
            cases.append(
                {
                    "name": f"sample-{which}-{fail_on}",
                    "text": sample_text(which),
                    "path": f"samples/{which}.html",
                    "failOn": fail_on,
                }
            )
    cases.append(
        {
            "name": "sample-planted-disabled",
            "text": sample_text("planted"),
            "path": "samples/planted.html",
            "disabled": ["contrast-low", "skip-link-missing"],
        }
    )
    for i, frag in enumerate(FRAGMENTS):
        head = HEADS[i % len(HEADS)]
        text = head + frag + ("</body></html>" if head else "")
        cases.append({"name": f"fragment-{i}", "text": text, "path": "fragment.html"})
        cases.append(
            {
                "name": f"fragment-{i}-multiline",
                "text": text.replace("><", ">\n<"),
                "path": "fragment.html",
                "failOn": "warning",
            }
        )
    rng = random.Random(20261216)
    for n in range(250):
        head = rng.choice(HEADS)
        body = "".join(rng.choice(FRAGMENTS) for _ in range(rng.randint(1, 7)))
        if rng.random() < 0.5:
            body = body.replace("><", ">\n<")
        text = head + body + ("</body></html>" if head and rng.random() < 0.8 else "")
        case = {
            "name": f"random-{n}",
            "text": text,
            "path": f"page-{n}.html",
            "failOn": rng.choice(["error", "warning", "none"]),
        }
        if rng.random() < 0.15:
            case["disabled"] = [rng.choice(["contrast-low", "img-alt-missing", "heading-skipped"])]
        cases.append(case)
    for n, text in enumerate(
        [
            "",
            "plain text only",
            "<html",
            "<<<>>>",
            "<!-->",
            "<![CDATA[x]]>",
            "</> </3> <?pi?>",
            "<p a=b/c d='e' f=\"g\">x</p>",
            "<IMG SRC=A.PNG>",
            "<a href=x/>y</a>",
        ]
    ):
        cases.append({"name": f"odd-{n}", "text": text, "path": "odd.html"})
    return cases


CASES = _cases()


def job() -> dict:
    return {"cases": CASES}
