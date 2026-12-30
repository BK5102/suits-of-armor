"""Split a merger agreement into numbered sections with exact offsets.

Plain code, no model. The input is the text from text.load_text.

How it works, in order:
1. Find every place that looks like a section heading ("Section 7.02  Effect
   of Termination." or "7.2  Termination."), at the start of a line or after a
   run of two or more spaces. A reference inside a sentence ("pursuant to
   Section 7.02(c)") is preceded by a single space, so it is not a heading.
2. Drop table-of-contents lines. A contents entry has a page number after its
   title ("Section 7.02 Effect of Termination 74 Section 7.03 ...").
3. Keep the longest run of headings whose numbers increase through the
   document. Exhibits and amendments restart their numbering, so they fall
   out of the run and do not pollute the main agreement.
4. The main agreement ends at the first "IN WITNESS WHEREOF" after the middle
   of that run. Anything after it is split into attachments (exhibits,
   annexes, schedules) and amendments to the merger agreement.
5. Inside each section, find lettered paragraphs (a), (b), (c) in order, so a
   reference such as "7.02(c)" can be resolved to offsets.
"""

from __future__ import annotations

import re
from bisect import bisect_right
from dataclasses import dataclass, field

# Any whitespace except a newline, plus the zero-width space. MAUD files use
# ordinary spaces, no-break spaces (U+00A0) and narrow no-break spaces
# (U+202F) between words, and zero-width spaces (U+200B) before references.
# A byte order mark (U+FEFF) at the start of a file is treated the same way.
_SP = r"(?:[^\S\n]|\u200b|\ufeff)"
# A heading starts at the beginning of a line (after optional spaces) or after
# two or more spaces. Group "lead" swallows the leading spaces so the heading
# start can be taken from group "kw".
_HEAD_START = rf"(?:^{_SP}*|(?<={_SP}{{2}}))"

SECTION_WORD_RE = re.compile(
    _HEAD_START
    + r"(?P<kw>(?:Section|SECTION|Sec\.|§)\s*)"
    + r"(?P<num>\d{1,2} ?\. ?\d{1,3})(?![\d(])\.?(?P<rest>"
    + _SP
    + r"+)",
    re.M,
)
# Some files put a body heading right after a single space: after a sentence
# ("...timely manner. Section 7.4. Termination by Parent.") or after the
# article title ("Termination 9.01 Termination."). _single_lead_ok decides
# whether such a match is a heading or a reference ("pursuant to Section 7.4.").
SINGLE_LEAD_RE = re.compile(
    r"(?<=\S )(?P<kw>(?:Section|SECTION)\s*)?(?P<num>\d{1,2} ?\. ?\d{1,3})(?![\d(])\.?"
    r"(?P<rest>" + _SP + r"+)"
)
BARE_NUMBER_RE = re.compile(
    _HEAD_START + r"(?P<kw>)(?P<num>\d{1,2} ?\. ?\d{1,2})(?![\d(])\.?(?P<rest>" + _SP + r"+)",
    re.M,
)
ARTICLE_RE = re.compile(
    _HEAD_START + r"(?P<kw>ARTICLE|Article)\s+(?P<num>[IVXLC]+|\d{1,2})\b\.?",
    re.M,
)
WITNESS_RE = re.compile(r"IN WITNESS WHEREOF", re.I)
ATTACHMENT_RE = re.compile(
    rf"^{_SP}*(?P<label>(?:Exhibit|EXHIBIT|Annex|ANNEX|Schedule|SCHEDULE|Appendix|APPENDIX)"
    rf"{_SP}+[A-Z0-9][\w.\-]*)",
    re.M,
)
AMENDMENT_TITLE_RE = re.compile(
    r"(?:(?:FIRST|SECOND|THIRD|FOURTH|FIFTH)\s+)?AMENDMENT(?:\s+NO\.?\s*\d+)?\s+TO\s+(?:THE\s+)?"
    r"(?:AMENDED\s+AND\s+RESTATED\s+)?"
    r"(?:AGREEMENT\s+AND\s+PLAN\s+OF\s+(?:MERGER|REORGANIZATION)|MERGER\s+AGREEMENT)",
    re.I,
)
# A lettered paragraph starts like a heading, or right after the end of a
# sentence ("Effect of Termination. (a) ...").
SUBSECTION_RE = re.compile(
    r"(?:" + _HEAD_START + r"|(?<=[.:;] ))\((?P<label>[a-z]{1,2})\)" + _SP + r"+", re.M
)

# Contents-page tell: a page number followed by the next entry, or a page
# number at the end of the candidate title.
_TOC_RE = re.compile(
    r"\s\d{1,3}\s+(?:Section|SECTION|ARTICLE|Article|Exhibit|EXHIBIT|Annex|ANNEX|\d{1,2}\.\d)"
)
_TRAILING_PAGE_RE = re.compile(r"\s\d{1,3}\s*$")
# Also a contents tell: dot leaders ("The Merger......... 1"), or a page
# number right after the title ("Closing    2  Section 1.2").
_DOT_LEADER_RE = re.compile(r"\.{3,}|(?:\.\s){3,}")
_PAGE_AFTER_RE = re.compile(r"(?:[^\S\n]|\u200b)*\d{1,3}(?:(?:[^\S\n]|\u200b)|\n|$)")
_ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}


def roman_to_int(s: str) -> int:
    total, prev = 0, 0
    for ch in reversed(s.upper()):
        v = _ROMAN[ch]
        total = total - v if v < prev else total + v
        prev = max(prev, v)
    return total


def parse_section_key(section_id: str) -> tuple[int, int]:
    """'7.02' -> (7, 2). Leading zeros do not matter, so 7.2 and 7.02 are the same."""
    major, minor = section_id.split(".")[:2]
    return int(major), int(minor)


@dataclass(frozen=True)
class Subsection:
    label: str  # "c" for (c)
    start: int
    end: int


@dataclass
class Section:
    number: str  # as written, e.g. "7.02"
    title: str
    start: int  # heading start
    heading_end: int  # end of the heading line's title
    end: int
    article: int
    article_title: str = ""
    subsections: list[Subsection] = field(default_factory=list)

    @property
    def key(self) -> tuple[int, int]:
        return parse_section_key(self.number)


@dataclass(frozen=True)
class Block:
    """A stretch of text outside the main agreement: an exhibit or an amendment."""

    kind: str  # "attachment" or "amendment"
    label: str
    start: int
    end: int
    # True for an annex that holds the agreement's own definitions (for example
    # "Annex I Defined Terms"). It is part of the agreement, not a side document.
    is_definitions: bool = False


@dataclass
class Document:
    text: str
    sections: list[Section]
    main_start: int
    main_end: int
    attachments: list[Block]
    amendments: list[Block]
    warnings: list[str] = field(default_factory=list)

    def find(self, ref: str) -> tuple[int, int] | None:
        """Offsets for '7.02', '7.2' or '7.02(c)'. None if not found."""
        m = re.fullmatch(r"\s*(?:Section\s+)?(\d{1,2}\.\d{1,3})(?:\(([a-z]{1,2})\))?\s*", ref)
        if not m:
            return None
        key = parse_section_key(m.group(1))
        for s in self.sections:
            if s.key == key:
                if m.group(2) is None:
                    return s.start, s.end
                for sub in s.subsections:
                    if sub.label == m.group(2):
                        return sub.start, sub.end
                return None
        return None

    def section_at(self, pos: int) -> Section | None:
        starts = [s.start for s in self.sections]
        i = bisect_right(starts, pos) - 1
        if i >= 0 and self.sections[i].start <= pos < self.sections[i].end:
            return self.sections[i]
        return None

    def part_at(self, pos: int) -> str:
        for b in self.amendments:
            if b.start <= pos < b.end:
                return f"amendment:{b.label}"
        for b in self.attachments:
            if b.start <= pos < b.end:
                return f"{'definitions' if b.is_definitions else 'attachment'}:{b.label}"
        if pos < self.main_start:
            return "front"
        if pos < self.main_end:
            return "main"
        return "back"


@dataclass(frozen=True)
class _Candidate:
    pos: int
    number: str
    key: tuple[int, int]
    title: str
    heading_end: int
    titled: bool  # title ended with a period, as body headings do


def _read_title(text: str, pos: int) -> tuple[str, int, bool] | None:
    """Read the heading title that starts at pos. Returns (title, end, titled)."""
    window = text[pos : pos + 260]
    if not window or not (window[0].isupper() or window[0] in "“\""):
        return None
    # A period ends the title, unless it is part of an abbreviation such as U.S.
    for m in re.finditer(r"\.(?=\s|$)", window):
        before = window[: m.start()]
        if re.search(r"(?:^|[\s.])[A-Z]$", before) or before.endswith(("No", "Inc", "Co")):
            continue
        if "\n" in before.strip("\n"):
            break  # the period is on a later line: no period-terminated title
        if m.start() > 200:
            break
        return before.strip(), pos + m.start() + 1, True
    # No period: title runs to the next run of 2+ spaces or the end of the line.
    end = re.search(rf"{_SP}{{2,}}|\n|$", window)
    assert end is not None  # the pattern ends with $, so it always matches
    title = window[: end.start()].strip()
    return title, pos + len(window[: end.start()]), False


_REFERENCE_WORDS = {"Section", "Sections", "SECTION", "SECTIONS", "Article", "ARTICLE"}


def _single_lead_ok(text: str, pos: int, title: str) -> bool:
    """A single-space heading must follow sentence punctuation or a capitalized
    word (an article title), and have a short title. References follow
    lowercase words such as "to", "under" or "and"."""
    before = text[max(0, pos - 40) : pos].rstrip()
    if not before:
        return False
    if len(title) > 100 or len(title.split()) > 14:
        return False
    if before[-1] in ".:;)":
        return True
    word = re.split(r"\s", before)[-1]
    return word[:1].isupper() and word not in _REFERENCE_WORDS


def _candidates(text: str) -> list[_Candidate]:
    found: dict[int, _Candidate] = {}
    for rx, needs_period in (
        (SECTION_WORD_RE, False), (BARE_NUMBER_RE, True), (SINGLE_LEAD_RE, True)
    ):
        for m in rx.finditer(text):
            pos = m.start("kw") if m.group("kw") else m.start("num")
            if pos in found:
                continue
            read = _read_title(text, m.end())
            if read is None:
                continue
            title, hend, titled = read
            if needs_period and not titled:
                continue
            if rx is SINGLE_LEAD_RE and not _single_lead_ok(text, pos, title):
                continue
            if not title or _TOC_RE.search(title) or _DOT_LEADER_RE.search(title):
                continue
            if _PAGE_AFTER_RE.match(text, hend):
                continue
            # Without a closing period, a number at the end of the title is a
            # page number ("Closing 2"). With one, the page number would come
            # after the period, which _PAGE_AFTER_RE checks above.
            if not titled and (len(title) > 120 or _TRAILING_PAGE_RE.search(title)):
                continue
            # Some files space out the number ("1 . 2"); store it as "1.2".
            number = re.sub(r"\s", "", m.group("num"))
            found[pos] = _Candidate(pos, number, parse_section_key(number), title, hend, titled)
    return sorted(found.values(), key=lambda c: c.pos)


def _increasing_run(cands: list[_Candidate]) -> list[_Candidate]:
    """Longest chain with strictly increasing (article, section) numbers.

    Ties go to the chain with more period-terminated titles, then to the one
    that sits later in the document (body headings come after the contents).
    """
    n = len(cands)
    if n == 0:
        return []
    best = [(1, int(c.titled), c.pos) for c in cands]
    prev = [-1] * n
    for i in range(n):
        for j in range(i):
            if cands[j].key < cands[i].key:
                score = (best[j][0] + 1, best[j][1] + int(cands[i].titled), cands[i].pos)
                if score > best[i]:
                    best[i], prev[i] = score, j
    i = max(range(n), key=lambda k: best[k])
    chain = []
    while i != -1:
        chain.append(cands[i])
        i = prev[i]
    return chain[::-1]


def _next_label(label: str) -> str:
    """a -> b ... z -> aa -> bb ... (the doubled-letter style used after z)."""
    if label == "z":
        return "aa"
    if len(label) == 2:
        return chr(ord(label[0]) + 1) * 2 if label[0] != "z" else "zz"
    return chr(ord(label) + 1)


def _subsections(text: str, start: int, end: int) -> list[Subsection]:
    body = [m for m in SUBSECTION_RE.finditer(text, start, end)]
    labels_after = [m.group("label") for m in body]
    accepted: list[tuple[str, int]] = []
    expected = "a"
    for idx, m in enumerate(body):
        label = m.group("label")
        if label != expected:
            continue
        if label == "i" and "j" not in labels_after[idx + 1 :]:
            continue  # more likely a roman numeral (i) than the letter i
        accepted.append((label, m.start("label") - 1))
        expected = _next_label(expected)
    out = []
    for k, (label, s) in enumerate(accepted):
        e = accepted[k + 1][1] if k + 1 < len(accepted) else end
        out.append(Subsection(label, s, e))
    return out


MIN_NUMBERED_SECTIONS = 10


def split_sections(text: str) -> Document:
    warnings: list[str] = []
    chain = _increasing_run(_candidates(text))
    if len(chain) < MIN_NUMBERED_SECTIONS:
        # Some files lost their section numbers in conversion (contract 53
        # reads "Termination .  This Agreement may be terminated..."). Fall
        # back to article headings, which survive more often.
        art_chain = _article_chain(text)
        if len(art_chain) > len(chain):
            return _article_document(text, art_chain, len(chain))
    if not chain:
        return Document(text, [], 0, len(text), [], [], ["no section headings found"])

    # End of the main agreement.
    mid = chain[len(chain) // 2].pos
    w = WITNESS_RE.search(text, mid)
    if w:
        main_end = text.rfind("\n", 0, w.start()) + 1
    else:
        main_end = len(text)
    # An amendment title also ends the main agreement. Some files have no
    # signature block for the main agreement, so the first IN WITNESS WHEREOF
    # sits inside the amendment (contract 140).
    first_amendment = _first_amendment_title(text, mid)
    if first_amendment is not None and first_amendment < main_end:
        main_end = first_amendment
    if not w and first_amendment is None:
        warnings.append("no IN WITNESS WHEREOF found; main agreement runs to end of text")
    chain = [c for c in chain if c.pos < main_end]

    # Article headings: the last one before the first section of each article.
    articles = [
        (m.start("kw"), _article_number(m.group("num")), m.end()) for m in ARTICLE_RE.finditer(text)
    ]
    article_start: dict[int, tuple[int, str]] = {}
    for idx, c in enumerate(chain):
        major = c.key[0]
        if major in article_start:
            continue
        lo = chain[idx - 1].heading_end if idx > 0 else 0
        hits = [a for a in articles if a[1] == major and lo <= a[0] < c.pos]
        if hits:
            a_pos, _, a_end = hits[-1]
            title = text[a_end : c.pos].strip().strip(".").strip()
            title = re.split(r"\s{2,}|\n", title)[0] if title else ""
            article_start[major] = (a_pos, title)

    sections: list[Section] = []
    for idx, c in enumerate(chain):
        nxt = chain[idx + 1].pos if idx + 1 < len(chain) else main_end
        # Stop before the next article's heading if it sits between the two sections.
        if idx + 1 < len(chain) and chain[idx + 1].key[0] != c.key[0]:
            a = article_start.get(chain[idx + 1].key[0])
            if a and c.pos < a[0] < nxt:
                nxt = a[0]
        sections.append(
            Section(
                number=c.number, title=c.title, start=c.pos, heading_end=c.heading_end,
                end=nxt, article=c.key[0],
                article_title=article_start.get(c.key[0], (0, ""))[1],
            )
        )
    for s in sections:
        s.subsections = _subsections(text, s.heading_end, s.end)

    main_start = article_start.get(sections[0].article, (sections[0].start, ""))[0]
    amendments = _amendment_blocks(text, main_end)
    attachments = _attachment_blocks(text, main_end, amendments)
    if len(sections) < 10:
        warnings.append(f"only {len(sections)} sections found")
    return Document(text, sections, main_start, main_end, attachments, amendments, warnings)


def _article_chain(text: str) -> list[_Candidate]:
    """Article headings that are not contents lines, in increasing order."""
    cands = []
    for m in ARTICLE_RE.finditer(text):
        after = text[m.end() : m.end() + 200]
        if _DOT_LEADER_RE.search(after.split("\n")[0]) or _TOC_RE.search(after.split("\n")[0]):
            continue
        # Title: the rest of the line, or the next non-empty line.
        lines = [ln.strip() for ln in after.split("\n")]
        title = next((ln for ln in lines if ln), "")[:80]
        if not title or _PAGE_AFTER_RE.fullmatch(title):
            continue
        n = _article_number(m.group("num"))
        cands.append(_Candidate(m.start("kw"), f"{n}.0", (n, 0), title, m.end(), True))
    return _increasing_run(cands)


def _article_document(text: str, chain: list[_Candidate], numbered_found: int) -> Document:
    mid = chain[len(chain) // 2].pos
    w = WITNESS_RE.search(text, mid)
    main_end = (text.rfind("\n", 0, w.start()) + 1) if w else len(text)
    chain = [c for c in chain if c.pos < main_end]
    sections = []
    for idx, c in enumerate(chain):
        end = chain[idx + 1].pos if idx + 1 < len(chain) else main_end
        sections.append(Section(c.number, c.title, c.pos, c.heading_end, end, c.key[0], c.title))
    amendments = _amendment_blocks(text, main_end)
    warnings = [
        f"only {numbered_found} numbered section headings found; split by article headings "
        "instead, so section ids are article numbers (7.0 means ARTICLE VII)"
    ]
    return Document(text, sections, chain[0].pos, main_end,
                    _attachment_blocks(text, main_end, amendments), amendments, warnings)


def _article_number(s: str) -> int:
    return int(s) if s.isdigit() else roman_to_int(s)


def _line_start(text: str, pos: int) -> int:
    return text.rfind("\n", 0, pos) + 1


_ORDINALS = {"FIRST": 1, "SECOND": 2, "THIRD": 3, "FOURTH": 4, "FIFTH": 5}


def _amendment_number(title: str) -> int:
    t = title.upper()
    m = re.search(r"NO\.?\s*(\d+)", t)
    if m:
        return int(m.group(1))
    first = t.split()[0]
    return _ORDINALS.get(first, 1)


def _is_amendment_title(text: str, m: re.Match) -> bool:
    """A real title, not a mention.

    Accept an all-caps match, or a capitalized match that starts a line or
    follows two or more spaces. Reject signature-page lines
    ("[Signature Page to First Amendment to ...]") and lowercase mentions
    inside other documents ("any amendment to the Merger Agreement").
    """
    before = text[max(0, m.start() - 20) : m.start()]
    if re.search(r"(?:Page|PAGE)\s+to\s*$", before) or before.rstrip().endswith("["):
        return False
    if m.group(0).isupper():
        return True
    at_heading = re.search(r"(?:^|\n|(?:[^\S\n]|\u200b){2})(?:[^\S\n]|\u200b)*$", before) is not None
    return at_heading and m.group(0)[0].isupper()


def _first_amendment_title(text: str, start: int) -> int | None:
    for m in AMENDMENT_TITLE_RE.finditer(text, start):
        if _is_amendment_title(text, m):
            return _line_start(text, m.start())
    return None


def _amendment_blocks(text: str, main_end: int) -> list[Block]:
    """Amendments to the merger agreement filed after the main agreement.

    Each amendment is keyed by its number (FIRST or NO. 1 -> 1; no number -> 1).
    A block starts at the first title of each number and runs to the next
    block or the end of the text, so it keeps its own exhibits.
    """
    starts: list[tuple[int, str]] = []
    seen: set[int] = set()
    for m in AMENDMENT_TITLE_RE.finditer(text, main_end):
        if not _is_amendment_title(text, m):
            continue
        number = _amendment_number(m.group(0))
        if number in seen:
            continue
        seen.add(number)
        starts.append((_line_start(text, m.start()), f"Amendment No. {number}"))
    starts.sort()
    blocks = []
    for k, (s0, label) in enumerate(starts):
        e = starts[k + 1][0] if k + 1 < len(starts) else len(text)
        if e > s0:
            blocks.append(Block("amendment", label, s0, e))
    return blocks


def _attachment_blocks(text: str, main_end: int, amendments: list[Block]) -> list[Block]:
    first_amendment = amendments[0].start if amendments else len(text)
    marks = [
        (m.start(), m.group("label"))
        for m in ATTACHMENT_RE.finditer(text, main_end, first_amendment)
    ]
    blocks: list[Block] = []
    for k, (s, label) in enumerate(marks):
        e = marks[k + 1][0] if k + 1 < len(marks) else first_amendment
        label = re.sub(r"\s+", " ", label)
        # A label like "Annex I-6" right after "Annex I" is a page footer inside
        # the same annex, not a new attachment. Merge it into the open block.
        root = _PAGE_SUFFIX_RE.sub("", label)
        if blocks and root != label and _PAGE_SUFFIX_RE.sub("", blocks[-1].label).lower() == root.lower():
            blocks[-1] = Block("attachment", blocks[-1].label, blocks[-1].start, e)
            continue
        blocks.append(Block("attachment", label, s, e))
    main = text[:main_end]
    return [
        Block(b.kind, b.label, b.start, b.end, _is_definitions_annex(text, b, main)) for b in blocks
    ]


_PAGE_SUFFIX_RE = re.compile(r"-\d+$")
_DEFINITIONS_HEADING_RE = re.compile(r"\b(?:certain\s+)?definitions\b|\bdefined\s+terms\b", re.I)


def _is_definitions_annex(text: str, block: Block, main: str) -> bool:
    """An annex holds the agreement's own definitions when its heading says so
    ("Annex I Defined Terms", "ANNEX A DEFINITIONS") and the main agreement
    points to it ("terms ... are defined in Annex I", or "have the meanings
    ascribed thereto in Annex A"). Both are required, so an
    exhibit that merely contains definitions (a charter, a partnership
    agreement) is not mistaken for part of the merger agreement."""
    heading = text[block.start:block.start + 200]
    if not _DEFINITIONS_HEADING_RE.search(heading):
        return False
    label = re.escape(block.label)
    pointer = re.compile(
        rf"(?:defin|meaning)\w*[^.]{{0,150}}\b{label}\b|\b{label}\b[^.]{{0,150}}(?:defin|meaning)", re.I
    )
    return pointer.search(main) is not None
