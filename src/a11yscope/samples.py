"""The bundled sample pages: a made-up garden club site with planted issues, and a clean page."""

from __future__ import annotations

from importlib import resources

SAMPLE_FILES = {
    "planted": "planted.html",
    "clean": "clean.html",
    "planted_list": "planted.json",
}


def sample_text(which: str) -> str:
    """Return the text of a bundled sample (planted, clean or planted_list)."""
    name = SAMPLE_FILES[which]
    return (resources.files(__package__) / "samples" / name).read_text(encoding="utf-8")
