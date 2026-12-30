"""Find the search terms from the hand-check guide, with where each hit sits.

Terms come from the kickoff (section 5, step 2) plus a few more that mark
blocked-deal fees and efforts clauses. Each hit records its offsets, the
section and lettered paragraph around it, and which part of the file it is in
(main agreement, amendment, exhibit), so a reader can jump straight to it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from suits_of_armor.paralegal.sections import Document

# name -> (pattern, case sensitive?)
# Kickoff terms first, then the extra terms for this task.
KEYWORDS: dict[str, tuple[str, bool]] = {
    "Termination Fee": (r"termination\s+fee", False),
    "Antitrust": (r"antitrust", False),
    "HSR": (r"\bHSR\b|Hart[-\s]Scott[-\s]Rodino", True),
    "hold separate": (r"hold\s+separate", False),
    "divest": (r"divest", False),
    "litigat": (r"litigat", False),
    "Outside Date": (r"outside\s+date", False),
    "End Date": (r"end\s+date", False),
    "Amendment": (r"\bamendment", False),
    "Parent Termination Fee": (r"parent\s+termination\s+fee", False),
    "Reverse Termination Fee": (r"reverse\s+termination\s+fee", False),
    "Regulatory": (r"regulatory", False),
    "Antitrust Failure": (r"antitrust\s+failure", False),
    "Restraint": (r"\brestraint", False),
    "Burdensome Condition": (r"burdensome\s+condition", False),
    "Efforts": (r"\befforts\b", False),
    # Other names for a termination fee found in MAUD (contracts 5, 6, 23, 37).
    "Termination Payment": (r"termination\s+payment", False),
    "Break-Up Fee": (r"break[-\s]?up\s+fee", False),
}

_COMPILED = {
    name: re.compile(pat, 0 if cs else re.I) for name, (pat, cs) in KEYWORDS.items()
}


@dataclass(frozen=True)
class Hit:
    term: str
    start: int
    end: int
    part: str  # "main", "amendment:...", "attachment:...", "front", "back"
    section: str | None  # e.g. "7.02"
    paragraph: str | None  # e.g. "7.02(c)", or the section id when no lettered paragraph
    paragraph_start: int
    paragraph_end: int


def _line_bounds(text: str, pos: int) -> tuple[int, int]:
    s = text.rfind("\n", 0, pos) + 1
    e = text.find("\n", pos)
    return s, (len(text) if e == -1 else e)


def locate(doc: Document, pos: int) -> tuple[str | None, str | None, int, int]:
    """Section id, paragraph id and paragraph offsets for a position."""
    sec = doc.section_at(pos)
    if sec is None:
        s, e = _line_bounds(doc.text, pos)
        return None, None, s, e
    for sub in sec.subsections:
        if sub.start <= pos < sub.end:
            return sec.number, f"{sec.number}({sub.label})", sub.start, sub.end
    first = sec.subsections[0].start if sec.subsections else sec.end
    if pos < first:
        return sec.number, sec.number, sec.start, first
    return sec.number, sec.number, sec.start, sec.end


def find_keywords(doc: Document, terms: list[str] | None = None) -> list[Hit]:
    names = terms or list(KEYWORDS)
    hits: list[Hit] = []
    for name in names:
        rx = _COMPILED[name]
        for m in rx.finditer(doc.text):
            section, para, ps, pe = locate(doc, m.start())
            hits.append(Hit(name, m.start(), m.end(), doc.part_at(m.start()), section, para, ps, pe))
    hits.sort(key=lambda h: (h.start, h.term))
    return hits


def count_by_section(hits: list[Hit]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for h in hits:
        if h.section is None:
            continue
        out.setdefault(h.section, {}).setdefault(h.term, 0)
        out[h.section][h.term] += 1
    return out
