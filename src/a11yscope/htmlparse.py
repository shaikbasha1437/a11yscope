"""Build a small element tree from HTML, keeping source positions and comments.

The tokenizer is the standard library's html.parser.HTMLParser; this module adds
tree building (with the common implied end tags), attribute maps and line/column
positions. The browser demo ships a JavaScript port of HTMLParser plus this tree
builder, and the parity tests require both to agree.
"""

from __future__ import annotations

from ._htmlparser import HTMLParser

VOID_ELEMENTS = frozenset(
    "area base br col embed hr img input link meta param source track wbr".split()
)

# Elements whose open start tag closes an earlier open element of the same kind,
# unless a boundary element is met first.
_CLOSE_SAME = {
    "li": ({"li"}, {"ul", "ol", "menu"}),
    "dt": ({"dt", "dd"}, {"dl"}),
    "dd": ({"dt", "dd"}, {"dl"}),
    "option": ({"option"}, {"select", "datalist", "optgroup"}),
    "tr": ({"tr"}, {"table", "thead", "tbody", "tfoot"}),
    "td": ({"td", "th"}, {"tr", "table"}),
    "th": ({"td", "th"}, {"tr", "table"}),
    "thead": ({"thead", "tbody", "tfoot"}, {"table"}),
    "tbody": ({"thead", "tbody", "tfoot"}, {"table"}),
    "tfoot": ({"thead", "tbody", "tfoot"}, {"table"}),
}
# Starting one of these closes an open <p>.
_P_CLOSERS = frozenset(
    "address article aside blockquote details dialog div dl fieldset figcaption figure "
    "footer form h1 h2 h3 h4 h5 h6 header hgroup hr main menu nav ol p pre section table "
    "ul".split()
)
_P_BOUNDARY = frozenset("button td th applet caption html marquee object template a".split())


class Node:
    """An element, a text run or a comment in the document tree."""

    __slots__ = (
        "kind",
        "tag",
        "attrs",
        "children",
        "parent",
        "line",
        "col",
        "data",
        "order",
    )

    def __init__(self, kind: str, tag: str = "", line: int = 1, col: int = 0):
        self.kind = kind  # "element", "text", "comment", "root"
        self.tag = tag
        self.attrs: dict[str, str | None] = {}
        self.children: list[Node] = []
        self.parent: Node | None = None
        self.line = line
        self.col = col  # 0-based offset in the line, as html.parser reports it
        self.data = ""
        self.order = 0

    def get(self, name: str) -> str | None:
        """Attribute value, "" for a bare attribute, None when absent."""
        if name not in self.attrs:
            return None
        value = self.attrs[name]
        return "" if value is None else value

    def has(self, name: str) -> bool:
        return name in self.attrs

    def ancestors(self):
        node = self.parent
        while node is not None and node.kind == "element":
            yield node
            node = node.parent

    def walk(self):
        """Elements in document order, including this node."""
        if self.kind == "element":
            yield self
        for child in self.children:
            yield from child.walk()

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Node({self.kind!r}, {self.tag!r}, {self.line}:{self.col})"


class Document:
    def __init__(self, root: Node, comments: list[Node], elements: list[Node]):
        self.root = root
        self.comments = comments
        self.elements = elements  # document order (order of start tags)


class _TreeBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("root")
        self.stack: list[Node] = [self.root]
        self.comments: list[Node] = []
        self.elements: list[Node] = []
        self.counter = 0

    def _append(self, node: Node, parent: Node) -> None:
        node.parent = parent
        parent.children.append(node)

    def _close_until(self, targets: set[str], boundaries: set[str] | frozenset[str]) -> None:
        for depth in range(len(self.stack) - 1, 0, -1):
            tag = self.stack[depth].tag
            if tag in targets:
                del self.stack[depth:]
                return
            if tag in boundaries and tag not in targets:
                return

    def _close_implied(self, tag: str) -> None:
        if tag in _CLOSE_SAME:
            targets, boundaries = _CLOSE_SAME[tag]
            self._close_until(set(targets), boundaries)
        if tag in _P_CLOSERS:
            self._close_until({"p"}, _P_BOUNDARY)

    def _new_element(self, tag, attrs) -> Node:
        line, col = self.getpos()
        self._close_implied(tag)
        node = Node("element", tag, line, col)
        for name, value in attrs:
            if name not in node.attrs:
                node.attrs[name] = value
        self.counter += 1
        node.order = self.counter
        self._append(node, self.stack[-1])
        self.elements.append(node)
        return node

    def handle_starttag(self, tag, attrs):
        node = self._new_element(tag, attrs)
        if tag not in VOID_ELEMENTS:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self._new_element(tag, attrs)

    def handle_endtag(self, tag):
        if tag in VOID_ELEMENTS:
            return
        for depth in range(len(self.stack) - 1, 0, -1):
            if self.stack[depth].tag == tag:
                del self.stack[depth:]
                return

    def handle_data(self, data):
        line, col = self.getpos()
        node = Node("text", "", line, col)
        node.data = data
        self._append(node, self.stack[-1])

    def handle_comment(self, data):
        line, col = self.getpos()
        node = Node("comment", "", line, col)
        node.data = data
        self._append(node, self.stack[-1])
        self.comments.append(node)


def parse_html(text: str) -> Document:
    """Parse HTML text into a Document."""
    builder = _TreeBuilder()
    builder.feed(text)
    builder.close()
    return Document(builder.root, builder.comments, builder.elements)
