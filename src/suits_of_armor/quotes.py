"""Check that a quote appears word for word in its source (CLAUDE.md rule 2).

Code, not a model, decides whether a quote is real. The comparison is exact
after a small, fixed set of normalizations. Each one exists because the same
visible text can be stored in more than one way, not to make near misses pass.

Normalizations (applied the same way to the quote and to the source):

1. Whitespace. Any run of whitespace (spaces, tabs, line breaks, non-breaking
   spaces and the other Unicode spaces that ``str.isspace`` accepts) becomes
   one space. Leading and trailing whitespace is dropped. Why: contract text
   is re-wrapped when HTML or PDF is turned into text, so line breaks fall in
   different places in different copies of the same sentence.
2. Typographic quotes. Curly single quotes and apostrophes become ``'``.
   Curly double quotes become ``"``. Why: EDGAR filings use both styles, and a
   person copying a quote often gets the other style.
3. Invisible formatting characters are removed: soft hyphen (U+00AD),
   zero-width space (U+200B), zero-width non-joiner and joiner (U+200C,
   U+200D), word joiner (U+2060) and byte order mark (U+FEFF). Why: they are
   not visible on the page, so a reader cannot copy or see them.
4. HTML character references (``&amp;``, ``&#8217;``, ``&nbsp;``) in the
   source or quote are decoded before the steps above. Why: text extracted
   from EDGAR HTML often keeps some entities, and ``&amp;`` and ``&`` are the
   same visible character.

Nothing else changes. Case, punctuation, hyphens, digits and dashes are
compared exactly. In particular a word split by a hyphen at a line break
("obli-\\ngations") does NOT match "obligations": rejoining it would mean
guessing whether the hyphen is part of the word (as in "non-\\nappealable"),
and a guess is not a word-for-word match. The quote must keep the hyphen
("obli- gations" matches, because the line break becomes a space).

Every match is reported as offsets into the ORIGINAL source text, so a reader
can open the source and see exactly which characters matched.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass

# A quote shorter than this, after normalization, is rejected. 20 characters is
# about three or four words. Shorter strings, such as "Termination Fee" or
# "$242,534,936", appear in many places and in many contracts, so finding one
# proves almost nothing about the answer (kickoff section 4a warns that short
# clauses match several contracts). A quote must be a real piece of a sentence.
MIN_QUOTE_CHARS = 20

_QUOTE_MAP = {
    "\u2018": "'",  # left single quotation mark
    "\u2019": "'",  # right single quotation mark, apostrophe
    "\u201a": "'",  # single low-9 quotation mark
    "\u201b": "'",  # single high-reversed-9 quotation mark
    "\u201c": '"',  # left double quotation mark
    "\u201d": '"',  # right double quotation mark
    "\u201e": '"',  # double low-9 quotation mark
    "\u201f": '"',  # double high-reversed-9 quotation mark
}

_INVISIBLE = frozenset("\u00ad\u200b\u200c\u200d\u2060\ufeff")

_ENTITY = re.compile(r"&(?:#[0-9]{1,7}|#[xX][0-9a-fA-F]{1,6}|[A-Za-z][A-Za-z0-9]{1,31});")


class QuoteTooShortError(ValueError):
    """The quote is empty or shorter than MIN_QUOTE_CHARS after normalization."""


@dataclass(frozen=True)
class Normalized:
    """Normalized text plus, for each normalized character, its span in the original."""

    text: str
    starts: tuple[int, ...]
    ends: tuple[int, ...]


@dataclass(frozen=True)
class QuoteResult:
    """Outcome of looking for one quote in one source."""

    found: bool
    normalized_quote: str
    spans: tuple[tuple[int, int], ...]  # (start, end) offsets in the original source

    @property
    def count(self) -> int:
        return len(self.spans)

    @property
    def unique(self) -> bool:
        return len(self.spans) == 1


def normalize(text: str) -> Normalized:
    """Apply the documented normalizations and keep a map back to the original."""
    out: list[str] = []
    starts: list[int] = []
    ends: list[int] = []
    pending_space: tuple[int, int] | None = None  # span of the whitespace run being collapsed

    i, n = 0, len(text)
    while i < n:
        j = i + 1
        chars = text[i]
        if chars == "&":
            m = _ENTITY.match(text, i)
            if m:
                decoded = html.unescape(m.group(0))
                if decoded != m.group(0):
                    chars, j = decoded, m.end()
        for ch in chars:
            if ch in _INVISIBLE:
                continue
            ch = _QUOTE_MAP.get(ch, ch)
            if ch.isspace():
                pending_space = (pending_space[0], j) if pending_space else (i, j)
                continue
            if pending_space is not None:
                if out:  # drop leading whitespace
                    out.append(" ")
                    starts.append(pending_space[0])
                    ends.append(pending_space[1])
                pending_space = None
            out.append(ch)
            starts.append(i)
            ends.append(j)
        i = j
    # Trailing whitespace is dropped by never flushing pending_space.
    return Normalized("".join(out), tuple(starts), tuple(ends))


def find_quote(quote: str, source: str | Normalized) -> QuoteResult:
    """Find every place the quote occurs in the source.

    Raises QuoteTooShortError for an empty or too-short quote, because such a
    quote cannot prove anything and must never count as found.
    """
    nq = normalize(quote).text
    if len(nq) < MIN_QUOTE_CHARS:
        raise QuoteTooShortError(
            f"Quote has {len(nq)} characters after normalization; the minimum is "
            f"{MIN_QUOTE_CHARS}: {nq!r}"
        )
    ns = source if isinstance(source, Normalized) else normalize(source)
    spans: list[tuple[int, int]] = []
    k = ns.text.find(nq)
    while k != -1:
        spans.append((ns.starts[k], ns.ends[k + len(nq) - 1]))
        k = ns.text.find(nq, k + 1)
    return QuoteResult(found=bool(spans), normalized_quote=nq, spans=tuple(spans))


def quote_in_any(quote: str, sources: list[str] | tuple[str, ...]) -> QuoteResult:
    """Look for a quote in several documents (an agreement and its amendments).

    Returns the first document's result that contains the quote, or a
    not-found result. Offsets refer to the document that matched; use
    ``which_source`` to know which one.
    """
    result = find_quote(quote, "")  # runs the length check even with no sources
    for src in sources:
        result = find_quote(quote, src)
        if result.found:
            return result
    return result


def which_source(quote: str, sources: list[str] | tuple[str, ...]) -> int | None:
    """Index of the first document that contains the quote, or None."""
    for idx, src in enumerate(sources):
        if find_quote(quote, src).found:
            return idx
    return None
