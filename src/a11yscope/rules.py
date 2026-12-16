"""The rule catalog: stable ids, WCAG success criteria, levels and severities."""

from __future__ import annotations

SEVERITIES = ("error", "warning", "info")
SEV_ORDER = {"error": 0, "warning": 1, "info": 2}

WCAG_NAMES = {
    "1.1.1": "Non-text Content",
    "1.3.1": "Info and Relationships",
    "1.4.2": "Audio Control",
    "1.4.3": "Contrast (Minimum)",
    "1.4.4": "Resize Text",
    "2.4.1": "Bypass Blocks",
    "2.4.2": "Page Titled",
    "2.4.3": "Focus Order",
    "2.4.4": "Link Purpose (In Context)",
    "2.4.6": "Headings and Labels",
    "3.1.1": "Language of Page",
    "3.2.5": "Change on Request",
    "4.1.2": "Name, Role, Value",
}

# (id, severity, wcag, level, description)
_RULES = [
    (
        "img-alt-missing",
        "error",
        "1.1.1",
        "A",
        'Image has no alt attribute (alt="" marks a decorative image and is fine).',
    ),
    (
        "img-alt-filename",
        "warning",
        "1.1.1",
        "A",
        "Image alt text repeats the file name instead of describing the image.",
    ),
    (
        "area-alt-missing",
        "error",
        "1.1.1",
        "A",
        "Image map area with href has no alt text.",
    ),
    (
        "input-image-alt-missing",
        "error",
        "1.1.1",
        "A",
        "input type=image has no alt text.",
    ),
    (
        "object-label-missing",
        "warning",
        "1.1.1",
        "A",
        "object element has no text content or label describing it.",
    ),
    (
        "form-label-missing",
        "error",
        "4.1.2",
        "A",
        "Form control has no label (label for, wrapping label, aria-label, aria-labelledby or title).",
    ),
    (
        "label-for-missing-id",
        "warning",
        "1.3.1",
        "A",
        "label for attribute points to an id that does not exist.",
    ),
    ("button-name-missing", "error", "4.1.2", "A", "Button has no accessible name."),
    ("link-name-missing", "error", "4.1.2", "A", "Link has no accessible name."),
    (
        "link-text-vague",
        "warning",
        "2.4.4",
        "A",
        'Link text is vague (for example "click here" or "read more").',
    ),
    (
        "link-new-window",
        "info",
        "3.2.5",
        "AAA",
        "Link opens a new window or tab (target=_blank) without saying so.",
    ),
    ("html-lang-missing", "error", "3.1.1", "A", "html element has no lang attribute."),
    (
        "html-lang-invalid",
        "error",
        "3.1.1",
        "A",
        "html lang value does not look like a language tag (for example en or en-US).",
    ),
    ("title-missing", "error", "2.4.2", "A", "Document has no title element."),
    ("title-empty", "error", "2.4.2", "A", "Document title is empty."),
    ("heading-empty", "error", "2.4.6", "AA", "Heading has no text."),
    (
        "heading-skipped",
        "warning",
        "1.3.1",
        "A",
        "Heading level is skipped (for example h2 followed by h4).",
    ),
    (
        "heading-multiple-h1",
        "warning",
        "1.3.1",
        "A",
        "Page has more than one h1 heading.",
    ),
    ("id-duplicate", "error", "4.1.2", "A", "id value is used more than once."),
    (
        "iframe-title-missing",
        "error",
        "4.1.2",
        "A",
        "iframe has no title describing its content.",
    ),
    (
        "tabindex-positive",
        "warning",
        "2.4.3",
        "A",
        "Positive tabindex changes the natural focus order.",
    ),
    (
        "aria-attr-invalid",
        "error",
        "4.1.2",
        "A",
        "aria-* attribute name is not a valid ARIA attribute.",
    ),
    (
        "aria-role-invalid",
        "error",
        "4.1.2",
        "A",
        "role value is not a valid ARIA role.",
    ),
    (
        "aria-hidden-focusable",
        "error",
        "4.1.2",
        "A",
        "aria-hidden=true is set on a focusable element or hides focusable content.",
    ),
    (
        "table-header-missing",
        "warning",
        "1.3.1",
        "A",
        "Data table has no header cells (th).",
    ),
    ("th-scope-missing", "warning", "1.3.1", "A", "th element has no scope attribute."),
    (
        "contrast-low",
        "error",
        "1.4.3",
        "AA",
        "Text colour contrast is below 4.5:1 (3:1 for large text) in inline or style-block CSS.",
    ),
    ("media-autoplay", "warning", "1.4.2", "A", "audio or video autoplays with sound."),
    (
        "viewport-zoom-disabled",
        "error",
        "1.4.4",
        "AA",
        "meta viewport disables or limits zoom (user-scalable=no or maximum-scale below 2).",
    ),
    (
        "skip-link-missing",
        "info",
        "2.4.1",
        "A",
        "Page has navigation but no skip link to the main content.",
    ),
]

RULES: dict[str, dict] = {
    rid: {
        "id": rid,
        "severity": sev,
        "wcag": wcag,
        "level": level,
        "criterion": WCAG_NAMES[wcag],
        "description": desc,
    }
    for rid, sev, wcag, level, desc in _RULES
}


def rule_list() -> list[dict]:
    """The catalog as a list of dictionaries, in catalog order."""
    return [dict(r) for r in RULES.values()]
