"""Assemble the reading packet an associate gets for one contract.

A packet holds the efforts, termination and fee sections, the definitions of
the capitalized terms those sections use, and any amendment to the merger
agreement filed in the same file. Every piece keeps its section id and its
offsets into the source text, so text == source[start:end] always holds and
any later answer can be traced back to the contract.

Selection rules (plain code, no model):
- Sections in a "representations and warranties" article are skipped. Those
  articles state facts about the parties; the duties and fees live elsewhere.
- Efforts: sections scored by (mentions of an antitrust or government-approval
  word; bank deals say "Regulatory Approval") x (1 + mentions of "efforts"),
  times 4 when the title names efforts, approvals, filings or consummation.
  The top section always goes in. Up to two more go in if they score at
  least a quarter of the top, or if their title names efforts, regulatory or
  antitrust matters, filings, approvals or consents.
- Termination: every section whose title contains "terminat".
- Fees: sections that mention a termination fee (also called a termination
  payment, termination amount or break-up fee), with a fee, expense,
  termination or remedies title, or with at least two mentions.
- Definitions: terms used by the selected sections, then terms used by those
  definitions (two levels), plus Outside Date and End Date if defined.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from suits_of_armor.paralegal.definitions import (
    Definition,
    best_definition,
    find_definitions,
    terms_used,
)
from suits_of_armor.paralegal.sections import Document, Section, split_sections

EFFORTS_TITLE = re.compile(
    r"efforts|regulatory|antitrust|\bhsr\b|competition|filings|approvals|consents|"
    r"further\s+(?:assurances|action)|consummat|legal\s+conditions|regulatory\s+applications",
    re.I,
)
ANTITRUST_WORDS = re.compile(
    r"antitrust|\bHSR\b|Hart[-\s]Scott|competition\s+law|Regulatory\s+Law|"
    r"Governmental\s+(?:Entity|Authority)|Regulatory\s+Approval",
    re.I,
)
EFFORTS_WORD = re.compile(r"\befforts\b", re.I)
# Agreements name the fee differently: "Termination Fee", "Termination
# Payment" (contracts 5, 23, 37), "Break-Up Fee" (contract 6).
FEE_WORD = re.compile(r"termination\s+(?:fee|payment|amount)|break[-\s]?up\s+fee", re.I)
FEE_TITLE = re.compile(r"fee|expense|terminat|remed", re.I)
DEFINITIONS_TITLE = re.compile(r"definitions|defined\s+terms", re.I)
ALWAYS_TERMS = ("Outside Date", "End Date", "Termination Date")


@dataclass(frozen=True)
class PacketItem:
    kind: str  # "efforts", "termination", "fee", "amendment"
    section: str | None  # "5.9", or the amendment label
    title: str
    start: int
    end: int
    text: str


@dataclass(frozen=True)
class PacketDefinition:
    term: str
    kind: str
    section: str | None
    start: int
    end: int
    text: str
    target: str | None = None


@dataclass
class Packet:
    contract_id: str
    items: list[PacketItem]
    definitions: list[PacketDefinition]
    has_amendment: bool
    warnings: list[str] = field(default_factory=list)

    def kinds(self) -> set[str]:
        return {i.kind for i in self.items}

    def sections_of(self, kind: str) -> list[str]:
        return [i.section for i in self.items if i.kind == kind and i.section]


def _is_reps(s: Section) -> bool:
    return "REPRESENTATION" in s.article_title.upper()


def _is_definitions(s: Section) -> bool:
    return bool(DEFINITIONS_TITLE.search(s.title))


def _text(doc: Document, s: Section) -> str:
    return doc.text[s.start : s.end]


def select_efforts(doc: Document) -> list[Section]:
    pool = [s for s in doc.sections if not _is_reps(s) and not _is_definitions(s)]

    def score(s: Section) -> int:
        t = _text(doc, s)
        # Some efforts clauses never say "efforts" (contract 146, section
        # 6.02, says what the buyer must do instead), so efforts mentions add
        # weight but are not required.
        base = len(ANTITRUST_WORDS.findall(t)) * (1 + len(EFFORTS_WORD.findall(t)))
        # A title that names efforts, approvals or consummation counts four
        # times: long "Conduct of Business" sections otherwise win on volume.
        return base * 4 if EFFORTS_TITLE.search(s.title) else base

    scored = sorted((s for s in pool if score(s) > 0), key=score, reverse=True)
    if not scored:
        return []
    top = score(scored[0])
    # The best-scoring section always goes in, because titles vary a lot
    # (Perspecta's efforts clause is titled "Consummation of the Merger").
    # Others go in if they score at least a quarter of the best, or if their
    # title names efforts, regulatory matters, filings or approvals.
    chosen = [
        s for s in scored
        if s is scored[0] or score(s) * 4 >= top or EFFORTS_TITLE.search(s.title)
    ]
    return chosen[:3]


def select_termination(doc: Document) -> list[Section]:
    return [
        s for s in doc.sections
        if not _is_reps(s) and re.search(r"terminat", s.title, re.I)
    ]


def select_fees(doc: Document) -> list[Section]:
    out = []
    for s in doc.sections:
        if _is_reps(s) or _is_definitions(s):
            continue
        n = len(FEE_WORD.findall(_text(doc, s)))
        if n and (FEE_TITLE.search(s.title) or n >= 2):
            out.append((n, s))
    return [s for _, s in sorted(out, key=lambda x: (-x[0], x[1].start))]


def _resolve_terms(doc: Document, defs: dict[str, list[Definition]], passages: list[str],
                   levels: int = 2) -> list[Definition]:
    chosen: dict[str, Definition] = {}
    frontier = passages
    for _ in range(levels):
        new_texts = []
        for p in frontier:
            for term in terms_used(p, defs):
                if term in chosen:
                    continue
                d = best_definition(defs[term])
                chosen[term] = d
                new_texts.append(doc.text[d.start : d.end])
        frontier = new_texts
    for term in ALWAYS_TERMS:
        if term in defs and term not in chosen:
            chosen[term] = best_definition(defs[term])
    return sorted(chosen.values(), key=lambda d: d.start)


def build_packet(text: str, contract_id: str = "", doc: Document | None = None) -> Packet:
    doc = doc or split_sections(text)
    warnings = list(doc.warnings)
    items: list[PacketItem] = []
    seen: set[tuple[str, str]] = set()
    for kind, sections in (
        ("efforts", select_efforts(doc)),
        ("termination", select_termination(doc)),
        ("fee", select_fees(doc)),
    ):
        if not sections:
            warnings.append(f"no {kind} section found")
        for s in sections:
            if (kind, s.number) in seen:
                continue
            seen.add((kind, s.number))
            items.append(PacketItem(kind, s.number, s.title, s.start, s.end, _text(doc, s)))
    for b in doc.amendments:
        items.append(PacketItem("amendment", b.label, b.label, b.start, b.end, text[b.start : b.end]))

    defs = find_definitions(doc)
    if not defs:
        warnings.append("no definitions found")
    chosen = _resolve_terms(doc, defs, [i.text for i in items])
    pdefs = [
        PacketDefinition(d.term, d.kind, d.section, d.start, d.end, text[d.start : d.end], d.target)
        for d in chosen
    ]
    return Packet(contract_id, items, pdefs, bool(doc.amendments), warnings)
