# a11yscope

Check HTML pages for accessibility issues. Each issue comes with a stable rule id, the WCAG success criterion it relates to, a severity (error, warning or info), its line and column, and a suggested fix.

[![PyPI](https://img.shields.io/pypi/v/a11yscope)](https://pypi.org/project/a11yscope/)
[![CI](https://github.com/shaikbasha1437/a11yscope/actions/workflows/ci.yml/badge.svg)](https://github.com/shaikbasha1437/a11yscope/actions/workflows/ci.yml)

Install from PyPI:

```bash
pip install a11yscope
```

Or install from GitHub:

```bash
pip install "a11yscope @ git+https://github.com/shaikbasha1437/a11yscope.git"
```

**Live demo:** <https://shaikbasha1437.github.io/a11yscope/> (runs entirely in your browser).

- No dependencies: the parser is a vendored copy of Python 3.13's `html.parser`, so results are the same on Python 3.11, 3.12 and 3.13.
- Input: one or more HTML files, directories (every `.html`, `.htm` and `.xhtml` file inside, recursively), or stdin.
- Output: text, JSON (`--json`), Markdown (`--markdown`), SARIF 2.1.0 (`--sarif`, for GitHub code scanning) and a standalone HTML report (`--html`).
- CI gate: `--fail-on error|warning|none`.

## Command line

```bash
a11yscope check index.html                 # one file
a11yscope check site/                      # every HTML file in a directory
cat page.html | a11yscope check -          # stdin
a11yscope check site/ --json               # JSON report
a11yscope check site/ --markdown           # Markdown table for a pull request comment
a11yscope check site/ --sarif -o a11y.sarif
a11yscope check site/ --html -o a11y.html
a11yscope check site/ --fail-on warning    # also fail on warnings
a11yscope check site/ --disable skip-link-missing,link-new-window
a11yscope rules                            # list the rules
a11yscope demo                             # check the bundled sample page
a11yscope demo --clean                     # check the bundled clean page
```

Exit codes: `0` ok, `1` the `--fail-on` threshold was hit, `2` bad input (missing file, unreadable file, unknown rule id).

### Example

`a11yscope demo` checks the bundled sample, a made-up garden club page with planted issues:

```text
samples/planted.html
       2:1  ERROR    html-lang-missing  (WCAG 3.1.1 A)
                     The html element has no lang attribute.
                     Fix: Add lang to <html>, for example <html lang="en">.
       5:1  ERROR    viewport-zoom-disabled  (WCAG 1.4.4 AA)
                     Viewport setting limits zoom: maximum-scale=1.
                     Fix: Use <meta name="viewport" content="width=device-width, initial-scale=1"> without user-scalable=no or maximum-scale.
       6:1  ERROR    title-empty  (WCAG 2.4.2 A)
                     The document title is empty.
                     Fix: Put a short description of the page inside <title>.
      15:1  INFO     skip-link-missing  (WCAG 2.4.1 A)
                     Page has navigation but no skip link before it.
                     Fix: Add a link such as <a href="#main">Skip to main content</a> as the first focusable element.
      19:3  ERROR    img-alt-missing  (WCAG 1.1.1 A)
                     Image has no alt attribute.
                     Fix: Add alt text that describes the image, or alt="" if it is purely decorative.
      20:3  WARNING  img-alt-filename  (WCAG 1.1.1 A)
                     Image alt text "tulips.png" repeats the file name.
                     Fix: Describe what the image shows, or use alt="" if it is decorative.
      23:3  WARNING  heading-skipped  (WCAG 1.3.1 A)
                     Heading level jumps from h1 to h3.
                     Fix: Use h2 here, or reorder the headings so levels increase by one.
      24:3  ERROR    contrast-low  (WCAG 1.4.3 AA)
                     Text contrast is 2.84:1, below 4.5:1 for normal text.
                     Fix: Darken the text or lighten the background until the contrast ratio is high enough.
     25:23  ERROR    contrast-low  (WCAG 1.4.3 AA)
                     Text contrast is 3.99:1, below 4.5:1 for normal text.
                     Fix: Darken the text or lighten the background until the contrast ratio is high enough.
      28:5  ERROR    form-label-missing  (WCAG 4.1.2 A)
                     Form control (input type=text) has no label.
                     Fix: Add a <label for="id">, wrap the control in a <label>, or add aria-label.
      29:5  WARNING  label-for-missing-id  (WCAG 1.3.1 A)
                     Label for="email" does not match any element id.
                     Fix: Point the for attribute at the id of the control it labels.
      30:5  ERROR    form-label-missing  (WCAG 4.1.2 A)
                     Form control (input type=email) has no label.
                     Fix: Add a <label for="id">, wrap the control in a <label>, or add aria-label.
      31:5  ERROR    button-name-missing  (WCAG 4.1.2 A)
                     Button has no accessible name.
                     Fix: Add text inside the button, or an aria-label if it only shows an icon.
     34:46  WARNING  link-text-vague  (WCAG 2.4.4 A)
                     Link text "Click here" does not say where the link goes.
                     Fix: Use link text that describes the destination, or add a descriptive aria-label.
      35:6  ERROR    link-name-missing  (WCAG 4.1.2 A)
                     Link has no accessible name.
                     Fix: Add link text, or alt text on the image inside, or an aria-label.
     35:29  INFO     link-new-window  (WCAG 3.2.5 AAA)
                     Link opens a new window or tab without telling the user.
                     Fix: Say so in the link text or a visually hidden span, e.g. "(opens in a new tab)".
      37:3  ERROR    heading-empty  (WCAG 2.4.6 AA)
                     Heading has no text.
                     Fix: Add text to the heading, or remove it if it is only used for styling.
      38:3  WARNING  heading-multiple-h1  (WCAG 1.3.1 A)
                     Page has more than one h1 heading.
                     Fix: Keep a single h1 for the page title and use h2 for the next level.
      39:3  WARNING  table-header-missing  (WCAG 1.3.1 A)
                     Table has no header cells (th).
                     Fix: Use <th scope="col"> or <th scope="row"> for header cells, or role="presentation" if the table is only for layout.
      44:9  WARNING  th-scope-missing  (WCAG 1.3.1 A)
                     th element has no scope attribute.
                     Fix: Add scope="col" or scope="row" so screen readers can associate cells with headers.
      48:3  ERROR    iframe-title-missing  (WCAG 4.1.2 A)
                     iframe has no title.
                     Fix: Add a title attribute that describes the frame's content.
      50:3  ERROR    id-duplicate  (WCAG 4.1.2 A)
                     id="notice" is already used on line 49.
                     Fix: Give each element a unique id; labels and ARIA references need unique ids.
      51:3  WARNING  tabindex-positive  (WCAG 2.4.3 A)
                     tabindex="2" puts this element ahead of the natural focus order.
                     Fix: Use tabindex="0" and place the element in the right spot in the markup.
      52:3  ERROR    aria-attr-invalid  (WCAG 4.1.2 A)
                     aria-labeledby is not a valid ARIA attribute.
                     Fix: Remove the attribute or correct its spelling (see the WAI-ARIA attribute list).
      52:3  ERROR    aria-role-invalid  (WCAG 4.1.2 A)
                     role="bannerish" is not a valid ARIA role.
                     Fix: Use a valid WAI-ARIA role, or remove the role attribute.
      53:3  ERROR    aria-hidden-focusable  (WCAG 4.1.2 A)
                     aria-hidden=true hides a focusable <a> (line 53).
                     Fix: Move aria-hidden off the container, or take the focusable content out of the tab order.
      54:3  WARNING  media-autoplay  (WCAG 1.4.2 A)
                     video autoplays with sound.
                     Fix: Remove autoplay, or add muted and let users start playback themselves.

Summary: 16 error, 9 warning, 2 info in 1 file (0 suppressed)
Result: FAIL (fail-on error)
```

The same result as Markdown (`a11yscope demo --markdown`), first rows:

```markdown
## a11yscope: accessibility check (fail)

**16 error**, 9 warning, 2 info in 1 file, 0 suppressed.

### `samples/planted.html`

| Severity | Rule | WCAG | Line | Issue | Fix |
| --- | --- | --- | --- | --- | --- |
| error | `html-lang-missing` | 3.1.1 A | 2:1 | The html element has no lang attribute. | Add lang to <html>, for example <html lang="en">. |
| error | `viewport-zoom-disabled` | 1.4.4 AA | 5:1 | Viewport setting limits zoom: maximum-scale=1. | Use <meta name="viewport" content="width=device-width, initial-scale=1"> without user-scalable=no or maximum-scale. |
```

## Suppressing rules

Put an ignore comment in the HTML. Rule ids are separated by spaces or commas; leaving them out applies the comment to every rule.

```html
<!-- a11yscope-disable img-alt-missing -->   <!-- from here on, until the matching enable -->
<img src="chart.png">
<!-- a11yscope-enable img-alt-missing -->

<!-- a11yscope-disable-next-line link-text-vague -->
<a href="/archive">Read more</a>

<div tabindex="2">...</div> <!-- a11yscope-disable-line tabindex-positive -->
```

`--disable RULE[,RULE...]` suppresses rules for the whole run. Suppressed findings are listed separately in the text and JSON reports and counted in the summary.

## Library

```python
from a11yscope import check_html
from a11yscope.api import check_source
from a11yscope.report import build_result, render

for finding in check_html(open("index.html", encoding="utf-8").read()):
    print(finding["line"], finding["rule"], finding["message"])

result = build_result([check_source("<img src='a.png'>", "page.html")], "error")
print(render(result, "markdown"))
```

Each finding is a dictionary with `rule`, `severity`, `wcag`, `level`, `line`, `column`, `element`, `message` and `fix`.

## GitHub Actions

See [`examples/github-actions.yml`](examples/github-actions.yml). It installs a11yscope from PyPI, writes Markdown and SARIF reports, adds the Markdown to the job summary and fails on errors.

## Rules

| Rule | Severity | WCAG | What it checks |
| --- | --- | --- | --- |
| img-alt-missing | error | 1.1.1 A | Image has no alt attribute (alt="" marks a decorative image and is fine). |
| img-alt-filename | warning | 1.1.1 A | Image alt text repeats the file name instead of describing the image. |
| area-alt-missing | error | 1.1.1 A | Image map area with href has no alt text. |
| input-image-alt-missing | error | 1.1.1 A | input type=image has no alt text. |
| object-label-missing | warning | 1.1.1 A | object element has no text content or label describing it. |
| form-label-missing | error | 4.1.2 A | Form control has no label (label for, wrapping label, aria-label, aria-labelledby or title). |
| label-for-missing-id | warning | 1.3.1 A | label for attribute points to an id that does not exist. |
| button-name-missing | error | 4.1.2 A | Button has no accessible name. |
| link-name-missing | error | 4.1.2 A | Link has no accessible name. |
| link-text-vague | warning | 2.4.4 A | Link text is vague (for example "click here" or "read more"). |
| link-new-window | info | 3.2.5 AAA | Link opens a new window or tab (target=_blank) without saying so. |
| html-lang-missing | error | 3.1.1 A | html element has no lang attribute. |
| html-lang-invalid | error | 3.1.1 A | html lang value does not look like a language tag (for example en or en-US). |
| title-missing | error | 2.4.2 A | Document has no title element. |
| title-empty | error | 2.4.2 A | Document title is empty. |
| heading-empty | error | 2.4.6 AA | Heading has no text. |
| heading-skipped | warning | 1.3.1 A | Heading level is skipped (for example h2 followed by h4). |
| heading-multiple-h1 | warning | 1.3.1 A | Page has more than one h1 heading. |
| id-duplicate | error | 4.1.2 A | id value is used more than once. |
| iframe-title-missing | error | 4.1.2 A | iframe has no title describing its content. |
| tabindex-positive | warning | 2.4.3 A | Positive tabindex changes the natural focus order. |
| aria-attr-invalid | error | 4.1.2 A | aria-* attribute name is not a valid ARIA attribute. |
| aria-role-invalid | error | 4.1.2 A | role value is not a valid ARIA role. |
| aria-hidden-focusable | error | 4.1.2 A | aria-hidden=true is set on a focusable element or hides focusable content. |
| table-header-missing | warning | 1.3.1 A | Data table has no header cells (th). |
| th-scope-missing | warning | 1.3.1 A | th element has no scope attribute. |
| contrast-low | error | 1.4.3 AA | Text colour contrast is below 4.5:1 (3:1 for large text) in inline or style-block CSS. |
| media-autoplay | warning | 1.4.2 A | audio or video autoplays with sound. |
| viewport-zoom-disabled | error | 1.4.4 AA | meta viewport disables or limits zoom (user-scalable=no or maximum-scale below 2). |
| skip-link-missing | info | 2.4.1 A | Page has navigation but no skip link to the main content. |

How some rules decide:

- **Images.** `alt=""` marks a decorative image and is fine. An image without `alt` is also accepted when it has `role="presentation"` or `role="none"`, or an accessible name from `aria-label`, `aria-labelledby` or `title`.
- **Form labels.** A control counts as labelled when a `<label for="id">` with text points to it, a `<label>` wraps it, or it has `aria-label`, `aria-labelledby` or `title`. `placeholder` alone is not a label. Submit, reset and button inputs are named by their value.
- **Accessible names** of buttons and links include text, image `alt` text, SVG `<title>`, `aria-label`, `aria-labelledby` and `title`. Content that is `hidden` or `aria-hidden="true"` is not counted.
- **Hidden content.** Elements with the `hidden` attribute, `input type="hidden"`, and content inside `<template>`, `<script>`, `<style>` or `<datalist>` are skipped.
- **Language.** `lang` is checked on the `<html>` element (`xml:lang` is accepted too). The value must look like a BCP 47 tag such as `en`, `en-US` or `zh-Hans-CN`.
- **Contrast** uses the WCAG relative luminance formula. Text below 4.5:1 is flagged, or below 3:1 for large text (at least 24px, or at least 18.67px and bold). Colours can be hex, `rgb()`/`rgba()`, `hsl()`/`hsla()` or named colours; semi-transparent colours are blended over the background behind them. Font sizes in `px`, `pt`, `em`, `rem` and `%` are followed, including the browser default sizes of headings.

## Limits

- Automated checks catch only some accessibility problems. Passing a11yscope does not mean a page is accessible; test with a keyboard and a screen reader too.
- Colour contrast is checked only where both the text colour and the background can be worked out from inline `style` attributes, `<style>` blocks and the `bgcolor` attribute. **External stylesheets and computed browser styles are not evaluated.** Background images and gradients are skipped. When no background is set anywhere and the page uses classes or a linked stylesheet, the background is treated as unknown rather than assumed white.
- The checker reads static HTML. Content added later by JavaScript is not seen.
- Accessible name calculation is simplified: it does not apply CSS-generated content, and `aria-labelledby` is followed one level.
- Selectors with pseudo-classes, sibling combinators or namespaces are ignored for contrast.

## Browser demo

The [demo page](https://shaikbasha1437.github.io/a11yscope/) is a JavaScript port of the checker. Paste HTML or open a file, filter issues by severity, select a line number to jump to the highlighted line, and copy the report in any format. Parity tests run the same pages through Python and JavaScript and require identical findings and reports.

## Development

```bash
pip install -e ".[test]"
ruff check src tests scripts && ruff format --check src tests scripts
pytest --cov
python scripts/build_demo_data.py   # regenerate docs/rules.js and docs/samples.js
python scripts/build_entities.py    # regenerate docs/entities.js
```

## License

MIT
