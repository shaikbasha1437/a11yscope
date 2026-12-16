"""A small CSS reader for inline styles and <style> blocks, and WCAG contrast maths.

Only the declarations needed for contrast are kept: color, background,
background-color, font-size, font-weight, opacity and display/visibility.
"""

from __future__ import annotations

import math
import re

NAMED_COLORS = {
    "aliceblue": "f0f8ff", "antiquewhite": "faebd7", "aqua": "00ffff", "aquamarine": "7fffd4",
    "azure": "f0ffff", "beige": "f5f5dc", "bisque": "ffe4c4", "black": "000000",
    "blanchedalmond": "ffebcd", "blue": "0000ff", "blueviolet": "8a2be2", "brown": "a52a2a",
    "burlywood": "deb887", "cadetblue": "5f9ea0", "chartreuse": "7fff00", "chocolate": "d2691e",
    "coral": "ff7f50", "cornflowerblue": "6495ed", "cornsilk": "fff8dc", "crimson": "dc143c",
    "cyan": "00ffff", "darkblue": "00008b", "darkcyan": "008b8b", "darkgoldenrod": "b8860b",
    "darkgray": "a9a9a9", "darkgreen": "006400", "darkgrey": "a9a9a9", "darkkhaki": "bdb76b",
    "darkmagenta": "8b008b", "darkolivegreen": "556b2f", "darkorange": "ff8c00",
    "darkorchid": "9932cc", "darkred": "8b0000", "darksalmon": "e9967a", "darkseagreen": "8fbc8f",
    "darkslateblue": "483d8b", "darkslategray": "2f4f4f", "darkslategrey": "2f4f4f",
    "darkturquoise": "00ced1", "darkviolet": "9400d3", "deeppink": "ff1493",
    "deepskyblue": "00bfff", "dimgray": "696969", "dimgrey": "696969", "dodgerblue": "1e90ff",
    "firebrick": "b22222", "floralwhite": "fffaf0", "forestgreen": "228b22", "fuchsia": "ff00ff",
    "gainsboro": "dcdcdc", "ghostwhite": "f8f8ff", "gold": "ffd700", "goldenrod": "daa520",
    "gray": "808080", "green": "008000", "greenyellow": "adff2f", "grey": "808080",
    "honeydew": "f0fff0", "hotpink": "ff69b4", "indianred": "cd5c5c", "indigo": "4b0082",
    "ivory": "fffff0", "khaki": "f0e68c", "lavender": "e6e6fa", "lavenderblush": "fff0f5",
    "lawngreen": "7cfc00", "lemonchiffon": "fffacd", "lightblue": "add8e6", "lightcoral": "f08080",
    "lightcyan": "e0ffff", "lightgoldenrodyellow": "fafad2", "lightgray": "d3d3d3",
    "lightgreen": "90ee90", "lightgrey": "d3d3d3", "lightpink": "ffb6c1", "lightsalmon": "ffa07a",
    "lightseagreen": "20b2aa", "lightskyblue": "87cefa", "lightslategray": "778899",
    "lightslategrey": "778899", "lightsteelblue": "b0c4de", "lightyellow": "ffffe0",
    "lime": "00ff00", "limegreen": "32cd32", "linen": "faf0e6", "magenta": "ff00ff",
    "maroon": "800000", "mediumaquamarine": "66cdaa", "mediumblue": "0000cd",
    "mediumorchid": "ba55d3", "mediumpurple": "9370db", "mediumseagreen": "3cb371",
    "mediumslateblue": "7b68ee", "mediumspringgreen": "00fa9a", "mediumturquoise": "48d1cc",
    "mediumvioletred": "c71585", "midnightblue": "191970", "mintcream": "f5fffa",
    "mistyrose": "ffe4e1", "moccasin": "ffe4b5", "navajowhite": "ffdead", "navy": "000080",
    "oldlace": "fdf5e6", "olive": "808000", "olivedrab": "6b8e23", "orange": "ffa500",
    "orangered": "ff4500", "orchid": "da70d6", "palegoldenrod": "eee8aa", "palegreen": "98fb98",
    "paleturquoise": "afeeee", "palevioletred": "db7093", "papayawhip": "ffefd5",
    "peachpuff": "ffdab9", "peru": "cd853f", "pink": "ffc0cb", "plum": "dda0dd",
    "powderblue": "b0e0e6", "purple": "800080", "rebeccapurple": "663399", "red": "ff0000",
    "rosybrown": "bc8f8f", "royalblue": "4169e1", "saddlebrown": "8b4513", "salmon": "fa8072",
    "sandybrown": "f4a460", "seagreen": "2e8b57", "seashell": "fff5ee", "sienna": "a0522d",
    "silver": "c0c0c0", "skyblue": "87ceeb", "slateblue": "6a5acd", "slategray": "708090",
    "slategrey": "708090", "snow": "fffafa", "springgreen": "00ff7f", "steelblue": "4682b4",
    "tan": "d2b48c", "teal": "008080", "thistle": "d8bfd8", "tomato": "ff6347",
    "turquoise": "40e0d0", "violet": "ee82ee", "wheat": "f5deb3", "white": "ffffff",
    "whitesmoke": "f5f5f5", "yellow": "ffff00", "yellowgreen": "9acd32",
}  # fmt: skip

# A colour is (r, g, b, a) with r, g, b in 0..255 (floats) and a in 0..1.
TRANSPARENT = (0.0, 0.0, 0.0, 0.0)
UNKNOWN = "unknown"

_WS = " \t\n\r\f"


def _strip_ws(s: str) -> str:
    return s.strip(_WS)


def _num(tok: str) -> float | None:
    tok = _strip_ws(tok)
    pct = tok.endswith("%")
    if pct:
        tok = tok[:-1]
    if not re.fullmatch(r"[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)", tok):
        return None
    v = float(tok)
    return v / 100.0 if pct else v


def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else hi if v > hi else v


def parse_color(value: str):
    """Return (r, g, b, a), None for an unparseable value, or the string 'currentcolor'."""
    v = _strip_ws(value).lower()
    if v == "transparent":
        return TRANSPARENT
    if v == "currentcolor":
        return "currentcolor"
    if v in NAMED_COLORS:
        h = NAMED_COLORS[v]
        return (
            float(int(h[0:2], 16)),
            float(int(h[2:4], 16)),
            float(int(h[4:6], 16)),
            1.0,
        )
    m = re.fullmatch(r"#([0-9a-f]+)", v)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        if len(h) not in (6, 8):
            return None
        a = int(h[6:8], 16) / 255.0 if len(h) == 8 else 1.0
        return (
            float(int(h[0:2], 16)),
            float(int(h[2:4], 16)),
            float(int(h[4:6], 16)),
            a,
        )
    m = re.fullmatch(r"(rgba?)\((.*)\)", v)
    if m:
        body = m.group(2).replace("/", " ").replace(",", " ")
        parts = [p for p in re.split(r"[ \t\n\r\f]+", _strip_ws(body)) if p]
        if len(parts) not in (3, 4):
            return None
        comps = []
        for p in parts[:3]:
            n = _num(p)
            if n is None:
                return None
            comps.append(_clamp(n * 255.0 if p.endswith("%") else n, 0.0, 255.0))
        a = 1.0
        if len(parts) == 4:
            n = _num(parts[3])
            if n is None:
                return None
            a = _clamp(n, 0.0, 1.0)
        return (comps[0], comps[1], comps[2], a)
    m = re.fullmatch(r"(hsla?)\((.*)\)", v)
    if m:
        body = m.group(2).replace("/", " ").replace(",", " ")
        parts = [p for p in re.split(r"[ \t\n\r\f]+", _strip_ws(body)) if p]
        if len(parts) not in (3, 4):
            return None
        hue = parts[0]
        unit = ""
        for u in ("deg", "grad", "rad", "turn"):
            if hue.endswith(u):
                unit = u
                hue = hue[: -len(u)]
        h = _num(hue)
        s = _num(parts[1]) if parts[1].endswith("%") else None
        li = _num(parts[2]) if parts[2].endswith("%") else None
        if h is None or s is None or li is None:
            return None
        if unit == "grad":
            h = h * 0.9
        elif unit == "rad":
            h = h * 180.0 / math.pi
        elif unit == "turn":
            h = h * 360.0
        a = 1.0
        if len(parts) == 4:
            n = _num(parts[3])
            if n is None:
                return None
            a = _clamp(n, 0.0, 1.0)
        r, g, b = hsl_to_rgb(h, _clamp(s, 0.0, 1.0), _clamp(li, 0.0, 1.0))
        return (r, g, b, a)
    return None


def hsl_to_rgb(h: float, s: float, li: float) -> tuple[float, float, float]:
    h = math.fmod(h, 360.0)
    if h < 0:
        h += 360.0
    c = (1 - abs(2 * li - 1)) * s
    hp = h / 60.0
    x = c * (1 - abs(math.fmod(hp, 2.0) - 1))
    if hp < 1:
        rp, gp, bp = c, x, 0.0
    elif hp < 2:
        rp, gp, bp = x, c, 0.0
    elif hp < 3:
        rp, gp, bp = 0.0, c, x
    elif hp < 4:
        rp, gp, bp = 0.0, x, c
    elif hp < 5:
        rp, gp, bp = x, 0.0, c
    else:
        rp, gp, bp = c, 0.0, x
    m = li - c / 2
    return ((rp + m) * 255.0, (gp + m) * 255.0, (bp + m) * 255.0)


def relative_luminance(rgb) -> float:
    def lin(c: float) -> float:
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * lin(rgb[0]) + 0.7152 * lin(rgb[1]) + 0.0722 * lin(rgb[2])


def contrast_ratio(fg, bg) -> float:
    l1 = relative_luminance(fg)
    l2 = relative_luminance(bg)
    lighter, darker = (l1, l2) if l1 >= l2 else (l2, l1)
    return (lighter + 0.05) / (darker + 0.05)


def composite(top, bottom):
    """Alpha-composite top over an opaque bottom."""
    a = top[3]
    return tuple(top[i] * a + bottom[i] * (1 - a) for i in range(3)) + (1.0,)


# ---------------------------------------------------------------- declarations

_PROPS = {
    "color",
    "background",
    "background-color",
    "background-image",
    "font-size",
    "font-weight",
    "font",
    "opacity",
    "display",
    "visibility",
}


def split_declarations(body: str) -> list[tuple[str, str, bool]]:
    """Split a declaration block into (property, value, important)."""
    out = []
    parts = []
    depth = 0
    quote = ""
    cur = ""
    for ch in body:
        if quote:
            cur += ch
            if ch == quote:
                quote = ""
            continue
        if ch in "\"'":
            quote = ch
            cur += ch
        elif ch == "(":
            depth += 1
            cur += ch
        elif ch == ")":
            depth = max(0, depth - 1)
            cur += ch
        elif ch == ";" and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    for part in parts:
        if ":" not in part:
            continue
        prop, value = part.split(":", 1)
        prop = _strip_ws(prop).lower()
        value = _strip_ws(value)
        important = False
        m = re.search(r"![ \t\n\r\f]*important[ \t\n\r\f]*$", value, re.IGNORECASE)
        if m:
            important = True
            value = _strip_ws(value[: m.start()])
        if prop and value:
            out.append((prop, value, important))
    return out


def _remove_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)


def parse_stylesheet(css: str) -> tuple[list[tuple[str, list]], bool]:
    """Return (rules, skipped_media) where rules are (selector_text, declarations).

    Rules inside @media blocks are used only when the condition is screen/all or absent;
    other at-rules (@supports, @keyframes, @import ...) are skipped.
    """
    css = _remove_comments(css)
    rules: list[tuple[str, list]] = []
    skipped = False

    def parse_block(s: str, allow_media: bool) -> None:
        nonlocal skipped
        i = 0
        n = len(s)
        while i < n:
            brace = s.find("{", i)
            if brace < 0:
                return
            prelude = _strip_ws(s[i:brace])
            # find matching close brace
            depth = 1
            j = brace + 1
            while j < n and depth:
                if s[j] == "{":
                    depth += 1
                elif s[j] == "}":
                    depth -= 1
                j += 1
            body = s[brace + 1 : j - 1] if depth == 0 else s[brace + 1 :]
            if prelude.startswith("@"):
                m = re.match(r"@media\b(.*)", prelude, re.IGNORECASE | re.DOTALL)
                if m and allow_media:
                    cond = _strip_ws(m.group(1)).lower()
                    if (
                        cond == ""
                        or re.fullmatch(
                            r"(?:only\s+)?(?:screen|all)(?:\s+and\s+\((?:min|max)-width\s*:[^)]*\))*",
                            cond,
                        )
                        or re.fullmatch(
                            r"\((?:min|max)-width\s*:[^)]*\)(?:\s+and\s+\((?:min|max)-width\s*:[^)]*\))*",
                            cond,
                        )
                    ):
                        parse_block(body, False)
                    else:
                        skipped = True
                else:
                    skipped = True
            elif prelude:
                rules.append((prelude, split_declarations(body)))
            i = j

    parse_block(css, True)
    return rules, skipped


# ---------------------------------------------------------------- selectors

_COMPOUND = re.compile(r"^(\*|[a-zA-Z][\w-]*)?((?:[.#][\w-]+|\[[^\]]*\])*)$")


def parse_selector(sel: str):
    """Parse a simple selector into a list of (combinator, compound) or None if unsupported."""
    sel = _strip_ws(sel)
    if not sel or any(c in sel for c in ":+~|"):
        return None
    tokens = re.split(r"(\s*>\s*|\s+)", sel)
    parts = []
    combinator = " "
    expect_compound = True
    for tok in tokens:
        if tok == "":
            continue
        if not expect_compound:
            if ">" in tok:
                combinator = ">"
            elif re.fullmatch(r"\s+", tok):
                combinator = " "
            else:
                return None
            expect_compound = True
            continue
        if re.fullmatch(r"\s*", tok) or ">" in tok:
            return None
        m = _COMPOUND.match(tok)
        if not m:
            return None
        tag = m.group(1)
        rest = m.group(2) or ""
        outside = re.sub(r"\[[^\]]*\]", "", rest)
        classes = re.findall(r"\.([\w-]+)", outside)
        ids = re.findall(r"#([\w-]+)", outside)
        attrs = []
        for a in re.findall(r"\[([^\]]*)\]", rest):
            am = re.fullmatch(
                r"\s*([\w-]+)\s*(?:([~|^$*]?=)\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s]*))\s*(i)?)?\s*",
                a,
            )
            if not am or am.group(6):
                return None
            val = None
            if am.group(2):
                val = (
                    am.group(3)
                    if am.group(3) is not None
                    else (am.group(4) if am.group(4) is not None else (am.group(5) or ""))
                )
            attrs.append((am.group(1).lower(), am.group(2), val))
        parts.append(
            (
                combinator,
                {
                    "tag": None if tag in (None, "*") else tag.lower(),
                    "classes": classes,
                    "ids": ids,
                    "attrs": attrs,
                },
            )
        )
        expect_compound = False
    if expect_compound or not parts:
        return None
    return parts


def _classes(node) -> list[str]:
    return [c for c in re.split(r"[ \t\n\r\f]+", node.get("class") or "") if c]


def _match_compound(node, comp) -> bool:
    if comp["tag"] is not None and node.tag != comp["tag"]:
        return False
    if comp["ids"]:
        nid = node.get("id")
        for i in comp["ids"]:
            if nid != i:
                return False
    if comp["classes"]:
        cls = _classes(node)
        for c in comp["classes"]:
            if c not in cls:
                return False
    for name, op, val in comp["attrs"]:
        if not node.has(name):
            return False
        if op is None:
            continue
        actual = node.get(name) or ""
        if op == "=":
            if actual != val:
                return False
        elif op == "~=":
            if not val or val not in re.split(r"[ \t\n\r\f]+", actual):
                return False
        elif op == "^=":
            if not val or not actual.startswith(val):
                return False
        elif op == "$=":
            if not val or not actual.endswith(val):
                return False
        elif op == "*=":
            if not val or val not in actual:
                return False
        elif op == "|=":
            if actual != val and not actual.startswith(val + "-"):
                return False
    return True


def matches(node, parts) -> bool:
    """Whether an element matches a parsed selector (right to left)."""
    idx = len(parts) - 1
    if not _match_compound(node, parts[idx][1]):
        return False
    current = node
    while idx > 0:
        combinator = parts[idx][0]
        target = parts[idx - 1][1]
        if combinator == ">":
            parent = current.parent
            if parent is None or parent.kind != "element" or not _match_compound(parent, target):
                return False
            current = parent
        else:
            found = None
            for anc in current.ancestors():
                if _match_compound(anc, target):
                    found = anc
                    break
            if found is None:
                return False
            current = found
        idx -= 1
    return True


def specificity(parts) -> tuple[int, int, int]:
    a = b = c = 0
    for _, comp in parts:
        a += len(comp["ids"])
        b += len(comp["classes"]) + len(comp["attrs"])
        c += 1 if comp["tag"] else 0
    return (a, b, c)
