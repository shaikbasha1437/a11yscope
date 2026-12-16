"""Run the accessibility rules over a parsed HTML document."""

from __future__ import annotations

import math
import re

from .aria import ABSTRACT_ROLES, ARIA_ATTRIBUTES, ARIA_ROLES
from .css import (
    composite,
    contrast_ratio,
    matches,
    parse_color,
    parse_selector,
    parse_stylesheet,
    specificity,
    split_declarations,
)
from .htmlparse import Document, Node, parse_html
from .rules import RULES

WS = " \t\n\r\f\v\x1c\x1d\x1e\x1f\x85\xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000"
_WS_RE = re.compile("[" + re.escape(WS) + "]+")

HEADINGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}
LABELABLE_INPUT_SKIP = {"hidden"}
BUTTON_INPUTS = {"button", "submit", "reset"}
VAGUE_LINK_TEXTS = {
    "click here", "click", "here", "read more", "more", "learn more", "details", "more details",
    "link", "this link", "go", "continue", "read", "info", "more info", "more information",
    "see more", "view more", "see details", "view details", "find out more", "this", "page",
    "click this", "click to read more", "full story", "continue reading",
}  # fmt: skip

NEW_WINDOW_HINTS = (
    "new window",
    "new tab",
    "opens in",
    "opens a new",
    "external",
    "pop-up",
    "popup",
)


def collapse(s: str) -> str:
    return _WS_RE.sub(" ", s).strip(WS)


def _truthy_hidden(node: Node) -> bool:
    return (node.get("aria-hidden") or "").strip(WS).lower() == "true"


def is_hidden(node: Node) -> bool:
    """Hidden from everyone: hidden attribute, input type=hidden, or inside template/script/style."""
    cur: Node | None = node
    while cur is not None and cur.kind == "element":
        if cur.has("hidden"):
            return True
        if cur.tag == "input" and (cur.get("type") or "").lower() == "hidden":
            return True
        if cur.tag in ("template", "script", "style", "datalist"):
            return True
        cur = cur.parent
    return False


def role_of(node: Node) -> str | None:
    """The first valid role token, or None."""
    raw = node.get("role")
    if raw is None:
        return None
    for tok in _WS_RE.split(raw.strip(WS)):
        t = tok.lower()
        if t in ARIA_ROLES:
            return t
    return None


def input_type(node: Node) -> str:
    t = (node.get("type") or "text").strip(WS).lower()
    known = {
        "hidden", "text", "search", "tel", "url", "email", "password", "date", "month", "week",
        "time", "datetime-local", "number", "range", "color", "checkbox", "radio", "file",
        "submit", "image", "reset", "button",
    }  # fmt: skip
    return t if t in known else "text"


class Checker:
    def __init__(self, doc: Document):
        self.doc = doc
        self.elements = doc.elements
        self.uses_classes = any(e.has("class") for e in self.elements)
        self.has_links = any(
            e.tag == "link" and "stylesheet" in (e.get("rel") or "").lower() for e in self.elements
        )
        self.findings: list[dict] = []
        self.ids: dict[str, Node] = {}
        self.labels_for: dict[str, list[Node]] = {}
        for el in self.elements:
            i = el.get("id")
            if i is not None and i != "" and i not in self.ids:
                self.ids[i] = el
        for el in self.elements:
            if el.tag == "label":
                f = el.get("for")
                if f:
                    self.labels_for.setdefault(f, []).append(el)

    # ------------------------------------------------------------ helpers
    def add(self, rule: str, node: Node, message: str, fix: str) -> None:
        r = RULES[rule]
        self.findings.append(
            {
                "rule": rule,
                "severity": r["severity"],
                "wcag": r["wcag"],
                "level": r["level"],
                "line": node.line,
                "column": node.col + 1,
                "element": node.tag if node.kind == "element" else "",
                "message": message,
                "fix": fix,
                "_order": node.order,
            }
        )

    def text_content(self, node: Node, in_label_of: Node | None = None) -> str:
        """Text used for accessible names: includes alt text and svg titles, skips hidden parts."""
        parts: list[str] = []

        def visit(n: Node, top: bool) -> None:
            for c in n.children:
                if c.kind == "text":
                    parts.append(c.data)
                elif c.kind == "element":
                    if c.has("hidden") or _truthy_hidden(c):
                        continue
                    if c.tag in ("script", "style", "template", "noscript"):
                        continue
                    if c.tag == "img" or (c.tag == "input" and input_type(c) == "image"):
                        parts.append(" " + (c.get("alt") or "") + " ")
                        continue
                    if c is in_label_of:
                        continue
                    r = role_of(c)
                    if r in ("img", "presentation", "none") and (c.get("aria-label") or "").strip(
                        WS
                    ):
                        parts.append(" " + c.get("aria-label") + " ")
                        continue
                    if c.tag == "svg":
                        title = next((t for t in c.walk() if t.tag == "title"), None)
                        label = (c.get("aria-label") or "").strip(WS)
                        if label:
                            parts.append(" " + label + " ")
                        elif title is not None:
                            parts.append(" " + self._raw_text(title) + " ")
                        continue
                    visit(c, False)

        visit(node, True)
        return collapse("".join(parts))

    def _raw_text(self, node: Node) -> str:
        out = []
        for c in node.children:
            if c.kind == "text":
                out.append(c.data)
            elif c.kind == "element":
                out.append(self._raw_text(c))
        return "".join(out)

    def labelledby_text(self, node: Node) -> str:
        ref = node.get("aria-labelledby")
        if ref is None:
            return ""
        parts = []
        for i in _WS_RE.split(ref.strip(WS)):
            target = self.ids.get(i)
            if target is None:
                continue
            if target is node:
                parts.append(self.text_content(target))
                continue
            label = (target.get("aria-label") or "").strip(WS)
            parts.append(label if label else self.text_content(target))
        return collapse(" ".join(parts))

    def aria_name(self, node: Node) -> str:
        by = self.labelledby_text(node)
        if by:
            return by
        return collapse(node.get("aria-label") or "")

    def title_name(self, node: Node) -> str:
        return collapse(node.get("title") or "")

    # ------------------------------------------------------------ images
    def check_images(self) -> None:
        for el in self.elements:
            if el.tag != "img" or is_hidden(el):
                continue
            r = role_of(el)
            if el.has("alt"):
                alt = collapse(el.get("alt") or "")
                if alt and self._alt_is_filename(alt, el.get("src") or ""):
                    self.add(
                        "img-alt-filename",
                        el,
                        f'Image alt text "{alt}" repeats the file name.',
                        'Describe what the image shows, or use alt="" if it is decorative.',
                    )
                continue
            if r in ("presentation", "none"):
                continue
            if self.aria_name(el) or self.title_name(el):
                continue
            self.add(
                "img-alt-missing",
                el,
                "Image has no alt attribute.",
                'Add alt text that describes the image, or alt="" if it is purely decorative.',
            )
        for el in self.elements:
            if el.tag == "area" and el.has("href") and not is_hidden(el):
                if not collapse(el.get("alt") or "") and not self.aria_name(el):
                    self.add(
                        "area-alt-missing",
                        el,
                        "Image map area has no alt text.",
                        "Add an alt attribute that describes where the area links to.",
                    )
            if el.tag == "input" and input_type(el) == "image" and not is_hidden(el):
                if (
                    not collapse(el.get("alt") or "")
                    and not self.aria_name(el)
                    and not self.title_name(el)
                ):
                    self.add(
                        "input-image-alt-missing",
                        el,
                        "Image button (input type=image) has no alt text.",
                        "Add an alt attribute that describes the button's action.",
                    )
            if el.tag == "object" and not is_hidden(el):
                if not self.text_content(el) and not self.aria_name(el) and not self.title_name(el):
                    self.add(
                        "object-label-missing",
                        el,
                        "object element has no accessible description.",
                        "Put fallback text inside the object element, or add aria-label.",
                    )

    @staticmethod
    def _alt_is_filename(alt: str, src: str) -> bool:
        a = alt.lower()
        ext = r"\.(?:jpe?g|png|gif|svg|webp|bmp|avif|tiff?|ico)"
        if re.search(ext + r"$", a):
            return True
        base = src.split("?")[0].split("#")[0].rsplit("/", 1)[-1].lower()
        if not base:
            return False
        stem = re.sub(ext + r"$", "", base)
        return a == base or (a == stem and len(stem) > 0 and src != "")

    # ------------------------------------------------------------ forms
    def _label_text_for(self, el: Node) -> str:
        parts = []
        i = el.get("id")
        if i:
            for lab in self.labels_for.get(i, []):
                parts.append(self.text_content(lab))
                if not parts[-1]:
                    parts.append(self.aria_name(lab) or self.title_name(lab))
        for anc in el.ancestors():
            if anc.tag == "label":
                parts.append(self.text_content(anc, in_label_of=el))
                if not collapse(" ".join(parts)):
                    parts.append(self.aria_name(anc) or self.title_name(anc))
                break
        return collapse(" ".join(parts))

    def check_forms(self) -> None:
        for el in self.elements:
            is_control = el.tag in ("select", "textarea") or (
                el.tag == "input"
                and input_type(el) not in LABELABLE_INPUT_SKIP
                and input_type(el) not in BUTTON_INPUTS
                and input_type(el) != "image"
            )
            if not is_control or is_hidden(el):
                continue
            if self.aria_name(el) or self._label_text_for(el) or self.title_name(el):
                continue
            kind = el.tag if el.tag != "input" else f"input type={input_type(el)}"
            self.add(
                "form-label-missing",
                el,
                f"Form control ({kind}) has no label.",
                'Add a <label for="id">, wrap the control in a <label>, or add aria-label.',
            )
        ids = {el.get("id") for el in self.elements if el.get("id")}
        for el in self.elements:
            if el.tag == "label" and el.has("for"):
                f = el.get("for") or ""
                if f.strip(WS) == "" or f not in ids:
                    self.add(
                        "label-for-missing-id",
                        el,
                        f'Label for="{f}" does not match any element id.',
                        "Point the for attribute at the id of the control it labels.",
                    )

    # ------------------------------------------------------------ buttons and links
    def _content_name(self, el: Node) -> str:
        return self.aria_name(el) or self.text_content(el) or self.title_name(el)

    def check_buttons(self) -> None:
        for el in self.elements:
            if is_hidden(el):
                continue
            if el.tag == "button" or role_of(el) == "button":
                if el.tag in ("input", "img", "a"):
                    pass
                elif not self._content_name(el):
                    self.add(
                        "button-name-missing",
                        el,
                        "Button has no accessible name.",
                        "Add text inside the button, or an aria-label if it only shows an icon.",
                    )
                    continue
            if el.tag == "input" and input_type(el) in BUTTON_INPUTS:
                t = input_type(el)
                value = collapse(el.get("value") or "")
                if (
                    t == "button"
                    and not value
                    and not self.aria_name(el)
                    and not self.title_name(el)
                ):
                    self.add(
                        "button-name-missing",
                        el,
                        "Button (input type=button) has no value or label.",
                        "Set the value attribute to the button text, or add aria-label.",
                    )

    def _is_link(self, el: Node) -> bool:
        if el.tag in ("a", "area"):
            return el.has("href")
        return role_of(el) == "link"

    def check_links(self) -> None:
        for el in self.elements:
            if not self._is_link(el) or is_hidden(el) or el.tag == "area":
                continue
            name = self._content_name(el)
            if not name:
                # svg inside or aria-labelledby covered; image links use alt (in text_content)
                self.add(
                    "link-name-missing",
                    el,
                    "Link has no accessible name.",
                    "Add link text, or alt text on the image inside, or an aria-label.",
                )
                continue
            key = name.lower().strip(WS + ".!?>\u00bb\u203a:\u2026")
            key = collapse(key.replace("\u2192", " "))
            if key in VAGUE_LINK_TEXTS and not self._has_context_label(el):
                self.add(
                    "link-text-vague",
                    el,
                    f'Link text "{name}" does not say where the link goes.',
                    "Use link text that describes the destination, or add a descriptive aria-label.",
                )
            if (el.get("target") or "").strip(WS).lower() == "_blank":
                hint = " ".join(
                    [
                        name,
                        el.get("title") or "",
                        el.get("aria-description") or "",
                        self._describedby_text(el),
                        self.text_content(el),
                    ]
                ).lower()
                if not any(h in hint for h in NEW_WINDOW_HINTS):
                    self.add(
                        "link-new-window",
                        el,
                        "Link opens a new window or tab without telling the user.",
                        'Say so in the link text or a visually hidden span, e.g. "(opens in a new tab)".',
                    )

    def _has_context_label(self, el: Node) -> bool:
        # An aria-label/labelledby that is itself descriptive overrides vague text.
        aria = self.aria_name(el)
        if aria and collapse(aria.lower().strip(WS + ".!?")) not in VAGUE_LINK_TEXTS:
            return True
        return False

    def _describedby_text(self, el: Node) -> str:
        ref = el.get("aria-describedby")
        if not ref:
            return ""
        parts = []
        for i in _WS_RE.split(ref.strip(WS)):
            t = self.ids.get(i)
            if t is not None:
                parts.append(self.text_content(t))
        return " ".join(parts)

    # ------------------------------------------------------------ document level
    def _html(self) -> Node | None:
        return next((e for e in self.elements if e.tag == "html"), None)

    def check_lang(self) -> None:
        html = self._html()
        if html is None:
            return
        lang = html.get("lang")
        if lang is None:
            lang = html.get("xml:lang")
        if lang is None or collapse(lang) == "":
            self.add(
                "html-lang-missing",
                html,
                "The html element has no lang attribute.",
                'Add lang to <html>, for example <html lang="en">.',
            )
            return
        value = collapse(lang)
        if not re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{1,8})*", value):
            self.add(
                "html-lang-invalid",
                html,
                f'lang="{value}" does not look like a language tag.',
                "Use a BCP 47 tag such as en, en-US or pt-BR.",
            )

    def check_title(self) -> None:
        if self._html() is None:
            return
        head = next((e for e in self.elements if e.tag == "head"), None)
        title = None
        scope = head if head is not None else None
        if scope is not None:
            for c in scope.children:
                if c.kind == "element" and c.tag == "title":
                    title = c
                    break
        else:
            title = next(
                (
                    e
                    for e in self.elements
                    if e.tag == "title" and not any(a.tag == "svg" for a in e.ancestors())
                ),
                None,
            )
        html = self._html()
        if title is None:
            self.add(
                "title-missing",
                html,
                "The document has no title element.",
                "Add a <title> inside <head> that describes the page.",
            )
        elif collapse(self._raw_text(title)) == "":
            self.add(
                "title-empty",
                title,
                "The document title is empty.",
                "Put a short description of the page inside <title>.",
            )

    def check_headings(self) -> None:
        prev = 0
        h1s: list[Node] = []
        for el in self.elements:
            level = HEADINGS.get(el.tag)
            if level is None and role_of(el) == "heading":
                raw = (el.get("aria-level") or "").strip(WS)
                level = int(raw) if re.fullmatch(r"[0-9]+", raw) and int(raw) >= 1 else 2
            if level is None or is_hidden(el) or _truthy_hidden(el):
                continue
            if not self._content_name(el):
                self.add(
                    "heading-empty",
                    el,
                    "Heading has no text.",
                    "Add text to the heading, or remove it if it is only used for styling.",
                )
            if prev and level > prev + 1:
                self.add(
                    "heading-skipped",
                    el,
                    f"Heading level jumps from h{prev} to h{level}.",
                    f"Use h{prev + 1} here, or reorder the headings so levels increase by one.",
                )
            prev = level
            if el.tag == "h1" or (role_of(el) == "heading" and level == 1):
                h1s.append(el)
        for extra in h1s[1:]:
            self.add(
                "heading-multiple-h1",
                extra,
                "Page has more than one h1 heading.",
                "Keep a single h1 for the page title and use h2 for the next level.",
            )

    def check_ids(self) -> None:
        seen: dict[str, Node] = {}
        for el in self.elements:
            i = el.get("id")
            if i is None or i == "":
                continue
            if i in seen:
                self.add(
                    "id-duplicate",
                    el,
                    f'id="{i}" is already used on line {seen[i].line}.',
                    "Give each element a unique id; labels and ARIA references need unique ids.",
                )
            else:
                seen[i] = el

    def check_frames_and_tabindex(self) -> None:
        for el in self.elements:
            if el.tag == "iframe" and not is_hidden(el) and not _truthy_hidden(el):
                if not collapse(el.get("title") or "") and not self.aria_name(el):
                    self.add(
                        "iframe-title-missing",
                        el,
                        "iframe has no title.",
                        "Add a title attribute that describes the frame's content.",
                    )
            ti = el.get("tabindex")
            if ti is not None and not is_hidden(el):
                t = ti.strip(WS)
                if re.fullmatch(r"\+?[0-9]+", t) and int(t) > 0:
                    self.add(
                        "tabindex-positive",
                        el,
                        f'tabindex="{t}" puts this element ahead of the natural focus order.',
                        'Use tabindex="0" and place the element in the right spot in the markup.',
                    )

    def check_aria(self) -> None:
        for el in self.elements:
            for name in el.attrs:
                if name.startswith("aria-") and name not in ARIA_ATTRIBUTES:
                    self.add(
                        "aria-attr-invalid",
                        el,
                        f"{name} is not a valid ARIA attribute.",
                        "Remove the attribute or correct its spelling (see the WAI-ARIA attribute list).",
                    )
            raw = el.get("role")
            if raw is not None:
                tokens = [t.lower() for t in _WS_RE.split(raw.strip(WS)) if t]
                bad = [t for t in tokens if t not in ARIA_ROLES]
                if not any(t in ARIA_ROLES for t in tokens):
                    bad = [t for t in bad if t not in ABSTRACT_ROLES] or (bad if tokens else [""])
                    if tokens == []:
                        bad = []
                    shown = ", ".join(bad)
                    if bad:
                        self.add(
                            "aria-role-invalid",
                            el,
                            f'role="{shown}" is not a valid ARIA role.',
                            "Use a valid WAI-ARIA role, or remove the role attribute.",
                        )
            if _truthy_hidden(el) and not is_hidden(el):
                if self.is_focusable(el):
                    self.add(
                        "aria-hidden-focusable",
                        el,
                        "aria-hidden=true is set on a focusable element.",
                        "Remove aria-hidden, or take the element out of the tab order.",
                    )
                else:
                    inner = next(
                        (
                            d
                            for d in el.walk()
                            if d is not el and self.is_focusable(d) and not is_hidden(d)
                        ),
                        None,
                    )
                    if inner is not None:
                        self.add(
                            "aria-hidden-focusable",
                            el,
                            f"aria-hidden=true hides a focusable <{inner.tag}> (line {inner.line}).",
                            "Move aria-hidden off the container, or take the focusable content out of the tab order.",
                        )

    def is_focusable(self, el: Node) -> bool:
        if (el.get("aria-disabled") or "").lower() == "true":
            pass
        ti = el.get("tabindex")
        if ti is not None:
            t = ti.strip(WS)
            if re.fullmatch(r"[+-]?[0-9]+", t):
                return int(t) >= 0 and not el.has("disabled")
        if el.has("disabled"):
            return False
        if el.tag in ("a", "area"):
            return el.has("href")
        if el.tag in ("button", "select", "textarea", "summary"):
            return True
        if el.tag == "input":
            return input_type(el) != "hidden"
        if el.tag == "iframe":
            return True
        if el.tag in ("audio", "video"):
            return el.has("controls")
        ce = el.get("contenteditable")
        if ce is not None and ce.strip(WS).lower() in ("", "true", "plaintext-only"):
            return True
        if el.tag == "details":
            return False
        return False

    def check_tables(self) -> None:
        for el in self.elements:
            if el.tag == "table" and not is_hidden(el):
                r = role_of(el)
                if r in ("presentation", "none"):
                    continue
                cells = [
                    d for d in el.walk() if d.tag in ("td", "th") and self._owner_table(d) is el
                ]
                if not cells:
                    continue
                has_th = any(d.tag == "th" for d in cells) or any(
                    role_of(d) in ("columnheader", "rowheader") for d in cells
                )
                if not has_th:
                    self.add(
                        "table-header-missing",
                        el,
                        "Table has no header cells (th).",
                        'Use <th scope="col"> or <th scope="row"> for header cells, or role="presentation" if the table is only for layout.',
                    )
            if el.tag == "th" and not is_hidden(el) and not el.has("scope"):
                table = self._owner_table(el)
                if table is not None and role_of(table) in ("presentation", "none"):
                    continue
                if el.has("id") and self._referenced_by_headers(el.get("id") or ""):
                    continue
                self.add(
                    "th-scope-missing",
                    el,
                    "th element has no scope attribute.",
                    'Add scope="col" or scope="row" so screen readers can associate cells with headers.',
                )

    def _referenced_by_headers(self, i: str) -> bool:
        for el in self.elements:
            h = el.get("headers")
            if h and i in _WS_RE.split(h.strip(WS)):
                return True
        return False

    @staticmethod
    def _owner_table(cell: Node) -> Node | None:
        for anc in cell.ancestors():
            if anc.tag == "table":
                return anc
        return None

    def check_media_viewport_skip(self) -> None:
        for el in self.elements:
            if el.tag in ("audio", "video") and el.has("autoplay") and not el.has("muted"):
                self.add(
                    "media-autoplay",
                    el,
                    f"{el.tag} autoplays with sound.",
                    "Remove autoplay, or add muted and let users start playback themselves.",
                )
            if el.tag == "meta" and (el.get("name") or "").strip(WS).lower() == "viewport":
                content = (el.get("content") or "").lower()
                problems = []
                m = re.search(r"user-scalable\s*=\s*([^,;\s]+)", content)
                if m and m.group(1) in ("no", "0"):
                    problems.append("user-scalable=" + m.group(1))
                m = re.search(r"maximum-scale\s*=\s*([0-9]*\.?[0-9]+)", content)
                if m and float(m.group(1)) < 2:
                    problems.append("maximum-scale=" + m.group(1))
                if problems:
                    self.add(
                        "viewport-zoom-disabled",
                        el,
                        "Viewport setting limits zoom: " + ", ".join(problems) + ".",
                        'Use <meta name="viewport" content="width=device-width, initial-scale=1"> without user-scalable=no or maximum-scale.',
                    )
        self._check_skip_link()

    def _check_skip_link(self) -> None:
        if self._html() is None:
            return
        navs = [
            e
            for e in self.elements
            if (e.tag == "nav" or role_of(e) == "navigation") and not is_hidden(e)
        ]
        if not navs:
            return
        nav_links = sum(1 for n in navs for d in n.walk() if d.tag == "a" and d.has("href"))
        if nav_links < 2:
            return
        ids = self.ids
        links = [e for e in self.elements if e.tag == "a" and e.has("href")]
        for a in links[:5]:
            href = (a.get("href") or "").strip(WS)
            if href.startswith("#") and len(href) > 1 and href[1:] in ids:
                return
        target = navs[0]
        self.add(
            "skip-link-missing",
            target,
            "Page has navigation but no skip link before it.",
            'Add a link such as <a href="#main">Skip to main content</a> as the first focusable element.',
        )

    # ------------------------------------------------------------ contrast
    def check_contrast(self) -> None:
        rules = []  # (specificity, order, parsed selector, declarations)
        order = 0
        for st in self.elements:
            if st.tag != "style":
                continue
            if (st.get("type") or "text/css").strip(WS).lower() not in ("text/css", ""):
                continue
            media = st.get("media")
            if media is not None and media.strip(WS).lower() not in (
                "",
                "all",
                "screen",
            ):
                continue
            css = "".join(c.data for c in st.children if c.kind == "text")
            parsed, _ = parse_stylesheet(css)
            for sel_text, decls in parsed:
                for one in _split_selector_list(sel_text):
                    ps = parse_selector(one)
                    order += 1
                    if ps is None:
                        continue
                    rules.append((specificity(ps), order, ps, decls))
        styled = []
        for el in self.elements:
            if self._has_direct_text(el):
                styled.append(el)
        if not styled:
            return
        cache: dict[int, dict] = {}

        def computed(el: Node) -> dict:
            key = id(el)
            if key in cache:
                return cache[key]
            matched = []
            for spec, order_, ps, decls in rules:
                if matches(el, ps):
                    matched.append((spec, order_, decls))
            matched.sort(key=lambda m: (m[0], m[1]))
            props: dict[str, tuple[str, bool, int]] = {}
            rank = 0
            for spec, order_, decls in matched:
                for prop, value, important in decls:
                    rank += 1
                    _set_prop(props, prop, value, important, rank, spec, order_)
            if el.has("style"):
                for prop, value, important in split_declarations(el.get("style") or ""):
                    rank += 1
                    old = props.get(prop)
                    if old is None or important or not old[1]:
                        props[prop] = (value, important, rank)
            cache[key] = props
            return props

        for el in styled:
            if is_hidden(el) or _truthy_hidden(el) or self._css_hidden(el, computed):
                continue
            if el.tag in ("option", "optgroup", "title"):
                continue
            self._contrast_for(el, computed)

    def _css_hidden(self, el: Node, computed) -> bool:
        cur: Node | None = el
        while cur is not None and cur.kind == "element":
            p = computed(cur)
            if "display" in p and p["display"][0].strip(WS).lower() == "none":
                return True
            if "visibility" in p and p["visibility"][0].strip(WS).lower() in (
                "hidden",
                "collapse",
            ):
                return True
            cur = cur.parent
        return False

    @staticmethod
    def _has_direct_text(el: Node) -> bool:
        return any(c.kind == "text" and collapse(c.data) for c in el.children)

    def _inherited(self, el: Node, computed, names: tuple[str, ...]):
        cur: Node | None = el
        while cur is not None and cur.kind == "element":
            p = computed(cur)
            best = None
            for n in names:
                if n in p and (best is None or p[n][2] > best[1][2]):
                    best = (n, p[n])
            if best is not None:
                return cur, best[0], best[1][0]
            cur = cur.parent
        return None, None, None

    def _contrast_for(self, el: Node, computed) -> None:
        _, _, color_raw = self._inherited(el, computed, ("color",))
        if color_raw is None:
            return
        fg = parse_color(color_raw)
        if fg is None or fg == "currentcolor":
            return
        # background: walk up, collecting layers until an opaque one is found
        layers = []
        cur: Node | None = el
        base = None
        while cur is not None and cur.kind == "element":
            bg = self._own_background(cur, computed)
            if bg == "unknown":
                return
            op = self._own_opacity(cur, computed)
            if op is None:
                return
            if bg is not None:
                if op < 1:
                    return
                layers.append(bg)
                if bg[3] >= 1:
                    base = bg
                    break
            elif op < 1:
                return
            cur = cur.parent
        if base is None:
            # No opaque background was found. The browser canvas is white unless the page
            # sets its background through CSS we cannot see (external stylesheets, classes
            # defined elsewhere), so only assume white when no stylesheet is involved.
            if self.uses_classes or self.has_links:
                return
            base = (255.0, 255.0, 255.0, 1.0)
        result = base
        top = layers[:-1] if layers and base is layers[-1] else layers
        for layer in reversed(top):
            result = composite(layer, result)
        bg_final = result
        fg_final = fg if fg[3] >= 1 else composite(fg, bg_final)
        ratio = contrast_ratio(fg_final, bg_final)
        large = self._is_large_text(el, computed)
        threshold = 3.0 if large else 4.5
        shown = math.floor(ratio * 100 + 1e-9) / 100
        if shown < threshold:
            self.add(
                "contrast-low",
                el,
                f"Text contrast is {shown:.2f}:1, below {threshold:g}:1"
                + (" for large text." if large else " for normal text."),
                "Darken the text or lighten the background until the contrast ratio is high enough.",
            )

    def _own_background(self, el: Node, computed):
        p = computed(el)
        cands = []
        if (
            el.tag == "body"
            and el.has("bgcolor")
            and "background" not in p
            and "background-color" not in p
        ):
            raw = (el.get("bgcolor") or "").strip(WS)
            c = parse_color(
                raw
                if raw.startswith("#") or not re.fullmatch(r"[0-9a-fA-F]{3,6}", raw)
                else "#" + raw
            )
            return c if c is not None else "unknown"
        for n in ("background", "background-color"):
            if n in p:
                cands.append((p[n][2], n, p[n][0]))
        if "background-image" in p and p["background-image"][0].strip(WS).lower() != "none":
            if not cands or p["background-image"][2] > max(c[0] for c in cands):
                return "unknown"
        if not cands:
            return None
        _, name, value = max(cands, key=lambda c: c[0])
        if name == "background-color":
            c = parse_color(value)
            if c is None or c == "currentcolor":
                return "unknown"
            return None if c[3] == 0 else c
        return _background_shorthand_color(value)

    def _own_opacity(self, el: Node, computed):
        p = computed(el)
        if "opacity" not in p:
            return 1.0
        v = p["opacity"][0].strip(WS)
        try:
            if v.endswith("%"):
                return float(v[:-1]) / 100.0
            return float(v)
        except ValueError:
            return None

    def _is_large_text(self, el: Node, computed) -> bool:
        size = self._font_size_px(el, computed)
        _, _, weight = self._inherited(el, computed, ("font-weight",))
        bold = False
        if weight is not None:
            w = weight.strip(WS).lower()
            bold = w in ("bold", "bolder") or (w.isdigit() and int(w) >= 700)
        elif any(a.tag in ("b", "strong") for a in [el, *el.ancestors()]):
            bold = True
        return size >= 24.0 or (bold and size >= 18.6667)

    def _font_size_px(self, el: Node, computed) -> float:
        # returns px; default 16
        chain = []
        cur: Node | None = el
        while cur is not None and cur.kind == "element":
            chain.append(cur)
            cur = cur.parent
        size = 16.0
        for node in reversed(chain):
            p = computed(node)
            raw = None
            if "font-size" in p:
                raw = p["font-size"][0]
            elif "font" in p:
                m = re.search(r"(\d*\.?\d+(?:px|pt|em|rem|%))", p["font"][0])
                raw = m.group(1) if m else None
            if raw is None:
                if node.tag in _FONT_SCALE and node is not el or (node.tag in _FONT_SCALE):
                    size = size * _FONT_SCALE[node.tag]
                continue
            parsed = _length_px(raw.strip(WS).lower(), size)
            if parsed is not None:
                size = parsed
        return size

    # ------------------------------------------------------------ run
    def run(self) -> list[dict]:
        self.check_lang()
        self.check_title()
        self.check_images()
        self.check_forms()
        self.check_buttons()
        self.check_links()
        self.check_headings()
        self.check_ids()
        self.check_frames_and_tabindex()
        self.check_aria()
        self.check_tables()
        self.check_media_viewport_skip()
        self.check_contrast()
        self.findings.sort(key=lambda f: (f["line"], f["column"], f["_order"], f["rule"]))
        for f in self.findings:
            del f["_order"]
        return self.findings


_FONT_SCALE = {
    "h1": 2.0, "h2": 1.5, "h3": 1.17, "h4": 1.0, "h5": 0.83, "h6": 0.67,
    "small": 0.8333, "big": 1.2,
}  # fmt: skip

_ABS_SIZES = {
    "xx-small": 9.0, "x-small": 10.0, "small": 13.0, "medium": 16.0, "large": 18.0,
    "x-large": 24.0, "xx-large": 32.0, "xxx-large": 48.0,
}  # fmt: skip


def _length_px(raw: str, parent: float) -> float | None:
    if raw in _ABS_SIZES:
        return _ABS_SIZES[raw]
    if raw == "smaller":
        return parent / 1.2
    if raw == "larger":
        return parent * 1.2
    m = re.fullmatch(r"([+-]?(?:\d+\.?\d*|\.\d+))(px|pt|pc|em|rem|%|ex|ch)?", raw)
    if not m:
        return None
    v = float(m.group(1))
    unit = m.group(2) or ""
    if unit == "px" or unit == "":
        return v if unit == "px" else None
    if unit == "pt":
        return v * 96.0 / 72.0
    if unit == "pc":
        return v * 16.0
    if unit == "em":
        return v * parent
    if unit == "rem":
        return v * 16.0
    if unit == "%":
        return v * parent / 100.0
    if unit in ("ex", "ch"):
        return v * parent / 2.0
    return None


def _split_selector_list(sel: str) -> list[str]:
    out = []
    depth = 0
    cur = ""
    for ch in sel:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    return [s for s in out if s.strip(WS)]


def _set_prop(props, prop, value, important, rank, spec, order) -> None:
    old = props.get(prop)
    if old is None:
        props[prop] = (value, important, rank)
        return
    if old[1] and not important:
        return
    props[prop] = (value, important, rank)


def _background_shorthand_color(value: str):
    v = value.strip(WS)
    low = v.lower()
    if "url(" in low or "gradient(" in low or "image(" in low or "var(" in low:
        # an image or gradient is painted: background cannot be determined
        return "unknown"
    tokens = []
    depth = 0
    cur = ""
    for ch in v:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch in WS and depth == 0:
            if cur:
                tokens.append(cur)
                cur = ""
        else:
            cur += ch
    if cur:
        tokens.append(cur)
    if not tokens:
        return "unknown"
    first = tokens[0]
    if first.lower() in ("inherit", "initial", "unset", "revert"):
        return "unknown" if first.lower() != "initial" else (0.0, 0.0, 0.0, 0.0)
    c = parse_color(first)
    if c is None or c == "currentcolor":
        return "unknown"
    return None if c[3] == 0 else c


def check_html(text: str) -> list[dict]:
    """Check HTML text and return the findings, sorted by location."""
    return Checker(parse_html(text)).run()
