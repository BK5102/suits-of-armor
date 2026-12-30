"""Find a deal's merger agreement wherever it was filed (decision D4.2, Option C).

The unit is the deal, not the exhibit. For a deal we list candidate documents
from the target's and the buyer's filings, rank them in the D4.2 order, and
check each by its text until one looks like the merger agreement.

D4.2 priority order (lower tier is tried first):
  1. target 8-K, exhibit 2.x
  2. buyer 8-K, exhibit 2.x
  3. target or buyer 8-K, exhibit 10.x or 99.x
  4. merger proxy (DEFM14A), where the agreement is usually Annex A
  5. tender offer filing (SC TO-T), its exhibit, usually EX-99.(D)(1)

Filing windows and the extra proxy-like forms in PROXY_FORMS are proposals
(see the Secretary report), not approved decisions.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum

from suits_of_armor.secretary import edgar
from suits_of_armor.secretary.http import SecClient
from suits_of_armor.secretary.text import content_hash, normalize, to_text

EIGHT_K_FORMS = {"8-K", "8-K/A"}
# DEFM14A is in D4.2. DEFM14C (information statement), PREM14A (preliminary
# proxy), S-4 and 424B3 (stock deals) also carry the agreement as an annex.
# Adding them is PROPOSED; tier 4 keeps DEFM14A first within the tier.
PROXY_FORMS = ("DEFM14A", "DEFM14C", "PREM14A", "S-4", "S-4/A", "424B3")
TENDER_FORMS = {"SC TO-T", "SC TO-T/A"}

# PROPOSED windows, in days relative to the signing date.
EIGHT_K_WINDOW = (-3, 15)  # Item 1.01 8-Ks are due within four business days
PROXY_WINDOW = (0, 365)
TENDER_WINDOW = (0, 120)


@dataclass(frozen=True)
class Deal:
    target_cik: str
    signing_date: date
    buyer_cik: str | None = None
    target_name: str = ""
    buyer_name: str = ""


@dataclass(frozen=True)
class CandidateFiling:
    role: str  # "target" or "buyer"
    cik: str
    filing: edgar.FilingRef


@dataclass(frozen=True)
class CandidateDocument:
    role: str
    cik: str
    accession_number: str
    form: str
    doc_type: str  # exhibit type from the filing index, e.g. "EX-2.1", or the form for a main document
    url: str
    filed_date: date | None
    description: str = ""
    seq: str = ""

    @property
    def tier(self) -> int | None:
        return document_tier(self.role, self.form, self.doc_type)


def _in_window(d: date | None, signing: date, window: tuple[int, int]) -> bool:
    return d is not None and signing + timedelta(days=window[0]) <= d <= signing + timedelta(days=window[1])


def _base_form(form: str) -> str:
    return form.upper().strip()


def candidate_filings(
    deal: Deal,
    target: edgar.CompanySubmissions,
    buyer: edgar.CompanySubmissions | None = None,
) -> list[CandidateFiling]:
    """Filings that might hold the agreement, from the target and (if known) the buyer."""
    out: list[CandidateFiling] = []
    sources: list[tuple[str, edgar.CompanySubmissions]] = [("target", target)]
    if buyer is not None:
        sources.append(("buyer", buyer))
    for role, subs in sources:
        for f in subs.filings:
            form = _base_form(f.form)
            if form in EIGHT_K_FORMS and _in_window(f.filed_date, deal.signing_date, EIGHT_K_WINDOW):
                out.append(CandidateFiling(role, subs.cik, f))
            elif form in PROXY_FORMS and _in_window(f.filed_date, deal.signing_date, PROXY_WINDOW):
                out.append(CandidateFiling(role, subs.cik, f))
            elif form in TENDER_FORMS and _in_window(f.filed_date, deal.signing_date, TENDER_WINDOW):
                out.append(CandidateFiling(role, subs.cik, f))
    return out


def _exhibit_family(doc_type: str) -> str | None:
    m = re.match(r"^EX-(\d+)", doc_type.upper().strip())
    return m.group(1) if m else None


def document_tier(role: str, form: str, doc_type: str) -> int | None:
    """D4.2 tier for one document, or None if it is not a candidate."""
    form = _base_form(form)
    family = _exhibit_family(doc_type)
    if form in EIGHT_K_FORMS:
        if family == "2":
            return 1 if role == "target" else 2
        if family in ("10", "99"):
            return 3
        return None
    if form in PROXY_FORMS:
        # The agreement is an annex inside the main proxy document, or a separate exhibit file.
        if family is None and doc_type.upper().strip() in PROXY_FORMS:
            return 4
        if family in ("2", "99"):
            return 4
        return None
    if form in TENDER_FORMS:
        if family == "99":
            return 5
        return None
    return None


def rank_documents(docs: Iterable[CandidateDocument]) -> list[CandidateDocument]:
    """Sort candidates into D4.2 order and drop non-candidates.

    Within a tier: target before buyer, DEFM14A before other proxy forms,
    earlier filing first, then the filing's own sequence number.
    """
    def key(d: CandidateDocument) -> tuple:
        form = _base_form(d.form)
        proxy_rank = PROXY_FORMS.index(form) if form in PROXY_FORMS else 0
        seq = int(d.seq) if d.seq.isdigit() else 999
        return (d.tier, 0 if d.role == "target" else 1, proxy_rank, d.filed_date or date.max, seq)

    return sorted((d for d in docs if d.tier is not None), key=key)


# recognizing a merger agreement -------------------------------------------


class DocKind(str, Enum):
    MERGER_AGREEMENT = "merger_agreement"
    AMENDMENT = "amendment"
    OTHER = "other"


# Titles of agreements often filed next to a merger agreement. Many of these
# mention the merger agreement in their recitals, so we classify by whichever
# title appears FIRST in the opening text, not by whether a phrase appears at all.
_MERGER_TITLES = [
    r"agreement and plan of merger",
    r"agreement and plan of reorganization",
    r"agreement and plan of merger and reorganization",
    r"merger agreement",
    r"plan of merger",
    r"business combination agreement",
    r"transaction agreement",
]
_AMENDMENT_TITLES = [
    r"amendment (no\.?|number) ?\w* to (the )?(amended and restated )?agreement and plan of (merger|reorganization)",
    r"amendment (no\.?|number) ?\w* to (the )?merger agreement",
    r"(first|second|third|fourth|fifth) amendment to (the )?(agreement and plan of (merger|reorganization)|merger agreement)",
]
_OTHER_TITLES = [
    r"credit agreement",
    r"loan agreement",
    r"commitment letter",
    r"voting agreement",
    r"voting and support agreement",
    r"support agreement",
    r"tender and support agreement",
    r"tender agreement",
    r"stockholders agreement",
    r"shareholders agreement",
    r"employment agreement",
    r"severance agreement",
    r"retention agreement",
    r"guarantee",
    r"limited guaranty",
    r"equity commitment",
    r"confidentiality agreement",
    r"registration rights agreement",
    r"indenture",
    r"press release",
    r"joint press release",
    r"letter agreement",
    r"asset purchase agreement",
    r"stock purchase agreement",
    r"securities purchase agreement",
]

OPENING_LINES = 60
MAX_TITLE_LINE = 200
_SENTENCE_MARKERS = (" is entered into", " is made", " hereby", " dated as of", " whereas", " is ", " are ")
_EXHIBIT_PREFIX = re.compile(r"^(exhibit|ex\.?)\s*[0-9a-z.()]+\s*[:.-]?\s*")


def _title_of(line: str) -> DocKind | None:
    """The kind of title a line is, or None if the line is not a title.

    A title line starts with a known agreement title (after an optional
    "Exhibit 2.1" prefix), is short, and is not a sentence. Requiring this
    stops a sentence such as "This Voting Agreement is entered into in
    connection with the Agreement and Plan of Merger" from counting as a
    merger agreement title.
    """
    flat = re.sub(r"\s+", " ", line.lower()).strip(" .:-*")
    flat = _EXHIBIT_PREFIX.sub("", flat)
    if not flat or len(flat) > MAX_TITLE_LINE:
        return None
    if any(m in f" {flat} " for m in _SENTENCE_MARKERS):
        return None
    for kind, patterns in (
        (DocKind.AMENDMENT, _AMENDMENT_TITLES),
        (DocKind.MERGER_AGREEMENT, _MERGER_TITLES),
        (DocKind.OTHER, _OTHER_TITLES),
    ):
        if any(re.match(p, flat) for p in patterns):
            return kind
    return None


def classify_document(text: str) -> tuple[DocKind, str]:
    """Decide what a document is from its first title line. Returns (kind, reason).

    Expects plain text with one line per block (secretary.text.to_text).
    """
    for line in text.splitlines()[:OPENING_LINES]:
        kind = _title_of(line)
        if kind is DocKind.AMENDMENT:
            return kind, f"first title line is an amendment to a merger agreement: {line.strip()[:80]!r}"
        if kind is DocKind.MERGER_AGREEMENT:
            return kind, f"first title line is a merger agreement: {line.strip()[:80]!r}"
        if kind is DocKind.OTHER:
            return kind, f"first title line is a different document: {line.strip()[:80]!r}"
    return DocKind.OTHER, f"no known title in the first {OPENING_LINES} lines"


def looks_like_merger_agreement(text: str) -> bool:
    return classify_document(text)[0] is DocKind.MERGER_AGREEMENT


def proxy_has_agreement_annex(text: str) -> bool:
    """True if a proxy-style document has an annex titled as a merger agreement.

    A proxy mentions the merger agreement on almost every page, so a mention
    proves nothing. We look for an "Annex" heading followed closely by a
    merger agreement title, which is how the annexed agreement begins.
    """
    flat = re.sub(r"\s+", " ", text.lower())
    titles = "|".join(_MERGER_TITLES)
    return re.search(rf"\bannex [a-z]\b.{{0,300}}?({titles})", flat) is not None


# duplicates ----------------------------------------------------------------


def duplicate_groups(texts: dict[str, str]) -> list[list[str]]:
    """Groups of document ids whose normalized text is identical (same agreement, filed twice)."""
    by_hash: dict[str, list[str]] = {}
    for doc_id, text in texts.items():
        by_hash.setdefault(content_hash(text), []).append(doc_id)
    return [sorted(ids) for ids in by_hash.values() if len(ids) > 1]


def contained_in(agreement_text: str, container_text: str, *, passages: int = 5, length: int = 300) -> bool:
    """True if long passages of the agreement all appear inside a larger document.

    A proxy statement holds the agreement as an annex among hundreds of other
    pages, so whole-document hashes never match. Several long passages taken
    from across the agreement must all appear in the container. Long passages
    are used because short clauses repeat across unrelated agreements.
    """
    a = normalize(agreement_text)
    c = normalize(container_text)
    if len(a) < length:
        return a in c
    step = max(1, (len(a) - length) // max(1, passages - 1))
    starts = [min(i * step, len(a) - length) for i in range(passages)]
    return all(a[s : s + length] in c for s in starts)


# orchestration (network) ---------------------------------------------------


@dataclass(frozen=True)
class LocateResult:
    agreement: CandidateDocument | None
    checked: tuple[tuple[CandidateDocument, DocKind, str], ...]  # every document checked, with the decision


def list_candidate_documents(client: SecClient, filings: Iterable[CandidateFiling]) -> list[CandidateDocument]:
    docs: list[CandidateDocument] = []
    for cf in filings:
        for d in edgar.filing_index(client, cf.cik, cf.filing.accession_number):
            docs.append(
                CandidateDocument(
                    role=cf.role, cik=cf.cik, accession_number=cf.filing.accession_number,
                    form=cf.filing.form, doc_type=d.doc_type, url=d.url,
                    filed_date=cf.filing.filed_date, description=d.description, seq=d.seq,
                )
            )
    return rank_documents(docs)


def locate_agreement(client: SecClient, deal: Deal) -> LocateResult:
    """Check candidates in D4.2 order; return the first that reads as a merger agreement.

    Every document checked is returned with its decision, so the candidate log
    can record why each one was kept or passed over.
    """
    target = edgar.company_submissions(client, deal.target_cik)
    buyer = edgar.company_submissions(client, deal.buyer_cik) if deal.buyer_cik else None
    docs = list_candidate_documents(client, candidate_filings(deal, target, buyer))
    checked: list[tuple[CandidateDocument, DocKind, str]] = []
    for doc in docs:
        text = to_text(client.get_bytes(doc.url))
        if doc.tier == 4 and doc.doc_type.upper().strip() in PROXY_FORMS:
            # A proxy statement opens with a cover letter; the agreement is an annex further in,
            # so it is judged by its annex, not by its opening lines.
            if proxy_has_agreement_annex(text):
                kind, reason = DocKind.MERGER_AGREEMENT, "proxy has an annex titled as a merger agreement"
            else:
                kind, reason = DocKind.OTHER, "proxy has no annex titled as a merger agreement"
        else:
            kind, reason = classify_document(text)
        checked.append((doc, kind, reason))
        if kind is DocKind.MERGER_AGREEMENT:
            return LocateResult(doc, tuple(checked))
    return LocateResult(None, tuple(checked))
