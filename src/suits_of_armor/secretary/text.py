"""Turn EDGAR documents into plain text, and compare documents by content.

EDGAR exhibits are mostly HTML, some plain text. The Secretary only needs
text good enough to (a) recognize a merger agreement and (b) spot the same
agreement filed twice. Quote checking against the source is done elsewhere
and must use the stored raw bytes.
"""

from __future__ import annotations

import hashlib
import html
import re
from html.parser import HTMLParser

_BLOCK_TAGS = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "table", "title"}
_SKIP_TAGS = {"script", "style"}


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _SKIP_TAGS:
            self._skip += 1
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIP_TAGS and self._skip:
            self._skip -= 1
        elif tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.parts.append(data)


def decode(content: bytes) -> str:
    """Decode EDGAR bytes. Most are ASCII or UTF-8; older ones are Windows-1252."""
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError:
        return content.decode("cp1252", errors="replace")


def looks_like_html(text: str) -> bool:
    head = text[:2000].lower()
    return "<html" in head or "<body" in head or "<p" in head or "<div" in head or "<table" in head


def to_text(content: bytes | str) -> str:
    """Plain text with one line per block, whitespace collapsed within lines."""
    raw = decode(content) if isinstance(content, bytes) else content
    if looks_like_html(raw):
        parser = _TextExtractor()
        parser.feed(raw)
        parser.close()
        raw = "".join(parser.parts)
    else:
        raw = html.unescape(raw)
    raw = raw.replace("\xa0", " ")
    lines = (re.sub(r"[ \t\r\f\v]+", " ", line).strip() for line in raw.split("\n"))
    return "\n".join(line for line in lines if line)


def normalize(text: str) -> str:
    """Lowercase, letters and digits only, single spaces.

    Used to compare documents whose formatting differs (an 8-K exhibit and the
    same agreement as a proxy annex), not for quote checking.
    """
    text = text.lower().replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return text.strip()


def content_hash(text: str) -> str:
    return hashlib.sha256(normalize(text).encode("utf-8")).hexdigest()
