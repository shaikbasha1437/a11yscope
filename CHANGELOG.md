# Changelog

## 0.1.0 (2026-12-16)

First version.

- Checks HTML files, directories of HTML files or stdin for accessibility issues, using only the Python standard library.
- 30 rules, each with a stable id, WCAG 2.x success criterion and level, and severity (error, warning, info). Every finding has a line and column and a suggested fix.
- Colour contrast from inline styles, `<style>` blocks and `bgcolor`, using the WCAG contrast ratio with 4.5:1 for normal text and 3:1 for large text.
- Output formats: text, JSON, Markdown, SARIF 2.1.0 and a standalone HTML report.
- CI gate `--fail-on error|warning|none`; exit codes 0 (ok), 1 (threshold hit) and 2 (bad input).
- Ignore comments (`a11yscope-disable`, `a11yscope-enable`, `a11yscope-disable-next-line`, `a11yscope-disable-line`) and `--disable`.
- CLI commands: `check`, `rules`, `demo` (bundled sample page with planted issues, or `--clean`).
- In-browser demo on GitHub Pages: a JavaScript port checked against the Python package by parity tests.
