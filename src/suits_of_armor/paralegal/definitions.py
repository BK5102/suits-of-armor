"""Build a map of defined terms and their definitions, with offsets.

Three kinds of definition are found:
- "means": “Outside Date” means ... (the usual definitions-section style, also
  used inline, as in Cubic's “Antitrust Failure” means ...).
- "reference": “Burdensome Condition” has the meaning set forth in Section 5.9.
  The target section is recorded so the caller can follow it.
- "inline": a term defined in parentheses inside a sentence, such as
  ... the date that is nine months after the date hereof (the “Outside Date”).
  The definition is the sentence that contains the parentheses.

Straight and curly quotes are both accepted.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from suits_of_armor.paralegal.sections import Document

_Q_OPEN = "[“\"]"
_Q_CLOSE = "[”\"]"
_TERM = rf"{_Q_OPEN}(?P<term>[A-Z0-9][^“”\"\n]{{0,80}}?){_Q_CLOSE}"

MEANS_RE = re.compile(
    _TERM + r"\s*(?:,\s*)?(?:shall\s+)?(?:means?|includes?|refers?\s+to)\b"
)
REFERENCE_RE = re.compile(
    _TERM
    + r"\s*(?:shall\s+)?(?:has|have)\s+the\s+(?:respective\s+)?meanings?\s+"
    + r"(?:set\s+forth|ascribed(?:\s+to\s+(?:such\s+term|it))?"
    + r"|given(?:\s+to\s+(?:such\s+term|it))?|assigned|specified|provided)"
    + r"[^.\n]{0,80}?(?:Section|Article)\s+(?P<target>[\dIVX]+(?:\.\d+)?(?:\([a-z]+\))?)"
)
INLINE_RE = re.compile(
    r"\((?:such\s+\w+,?\s+|as\s+so\s+extended,?\s+|each\s+(?:an?\s+)?|collectively,?\s+(?:the\s+)?|"
    r"together,?\s+(?:the\s+)?|the\s+|an?\s+|any\s+such\s+\w+,?\s+)?"
    + _TERM
    + r"[^)]{0,40}\)"
)
_DEFINITIONS_TITLE = re.compile(r"definitions|defined\s+terms", re.I)
_JOINER_RE = re.compile(r"(?:and/or|or|and)(?:[^\S\n]|\u200b)+")
_SENTENCE_END = re.compile(r"(?<![A-Z])(?<!\bNo)(?<!\bInc)\.(?=\s+[A-Z(“\"]|\s*\n|\s*$)")


@dataclass(frozen=True)
class Definition:
    term: str
    kind: str  # "means", "reference", "inline"
    start: int
    end: int
    term_start: int
    section: str | None
    target: str | None = None  # for "reference": the section it points to


def _sentence_bounds(text: str, pos: int, lo: int, hi: int) -> tuple[int, int]:
    """The sentence around pos, limited to [lo, hi)."""
    s = lo
    for m in _SENTENCE_END.finditer(text, lo, pos):
        s = m.end()
    nxt = _SENTENCE_END.search(text, pos, hi)
    e = nxt.end() if nxt else hi
    while s < e and (text[s].isspace() or text[s] == "\u200b"):
        s += 1
    return s, e


def _line_end(text: str, pos: int) -> int:
    e = text.find("\n", pos)
    return len(text) if e == -1 else e


def find_definitions(doc: Document) -> dict[str, list[Definition]]:
    """Every definition in the main agreement, its definitions annex, and its amendments.

    Other attachments (exhibits such as a rights agreement amendment) are
    skipped, because their terms do not define the merger agreement's words.
    A definitions annex ("Annex I Defined Terms") is part of the agreement, so
    it is included (found by the trap tests on Cubic, 2026-12-29).
    """
    text = doc.text
    spans = (
        [(doc.main_start, doc.main_end)]
        + [(b.start, b.end) for b in doc.attachments if b.is_definitions]
        + [(b.start, b.end) for b in doc.amendments]
    )
    found: list[Definition] = []
    for lo, hi in spans:
        means = list(MEANS_RE.finditer(text, lo, hi))
        refs = list(REFERENCE_RE.finditer(text, lo, hi))
        starts = sorted(m.start() for m in means + refs)
        for m in means:
            sec = doc.section_at(m.start())
            sec_end = sec.end if sec else hi
            nxt = next((s for s in starts if s > m.start()), hi)
            line_end = _line_end(text, m.end())
            # In a definitions section, a definition runs to the next
            # definition, or to the end of the section for the last one.
            # Elsewhere (an inline "means" inside a covenant), it runs to the
            # next definition only if that is close by, else to the end of
            # its paragraph line.
            in_defs_section = bool(sec and _DEFINITIONS_TITLE.search(sec.title))
            if nxt < sec_end and (in_defs_section or text.count("\n", m.start(), nxt) <= 40):
                end = nxt
            elif in_defs_section:
                end = sec_end
            else:
                end = line_end
            end = min(end, sec_end, hi)
            end = len(text[:end].rstrip())
            found.append(Definition(m.group("term"), "means", m.start(), end, m.start("term"),
                                    sec.number if sec else None))
        for m in refs:
            sec = doc.section_at(m.start())
            found.append(Definition(m.group("term"), "reference", m.start(), m.end(),
                                    m.start("term"), sec.number if sec else None, m.group("target")))
        for m in INLINE_RE.finditer(text, lo, hi):
            sec = doc.section_at(m.start())
            # The sentence around the parentheses, kept inside its own line
            # (MAUD paragraphs are lines) and its own section.
            line_lo = text.rfind("\n", 0, m.start()) + 1
            s_lo = max(line_lo, sec.heading_end if sec else lo)
            s_hi = min(_line_end(text, m.start()), sec.end if sec else hi)
            s, e = _sentence_bounds(text, m.start(), s_lo, s_hi)
            # Termination lists separate items with semicolons, not periods.
            # A parenthetical definition refers to its own item, so stop there.
            semi = text.rfind(";", s, m.start())
            if semi != -1:
                s = semi + 1
                while s < e and (text[s].isspace() or text[s] == "\u200b"):
                    s += 1
                # Drop the joining word left over from the list ("; or (b) ...").
                joiner = _JOINER_RE.match(text, s, e)
                if joiner:
                    s = joiner.end()
            semi = text.find(";", m.end(), e)
            if semi != -1:
                e = semi + 1
            found.append(Definition(m.group("term"), "inline", s, e, m.start("term"),
                                    sec.number if sec else None))
    out: dict[str, list[Definition]] = {}
    for d in sorted(found, key=lambda d: d.start):
        out.setdefault(d.term, []).append(d)
    return out


def best_definition(defs: list[Definition]) -> Definition:
    """Prefer a full definition over a pointer to one."""
    order = {"means": 0, "inline": 1, "reference": 2}
    return sorted(defs, key=lambda d: (order[d.kind], d.start))[0]


def terms_used(passage: str, definitions: dict[str, list[Definition]]) -> list[str]:
    """Defined terms that appear in the passage, in order of first appearance.

    At the same position the longer term comes first.

    A term inside a longer term that also appears (Termination Fee inside
    Parent Termination Fee) is still listed, because both may matter.
    """
    used = []
    for term in definitions:
        if len(term) < 2:
            continue
        m = re.search(rf"(?<![A-Za-z]){re.escape(term)}(?![A-Za-z])", passage)
        if m:
            used.append((m.start(), -len(term), term))
    return [t for _, _, t in sorted(used)]
