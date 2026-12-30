"""Section splitter tests on short hand-written snippets (no contract text)."""

from suits_of_armor.paralegal.sections import split_sections

NNBSP = "\u202f"

AGREEMENT = (
    "AGREEMENT AND PLAN OF MERGER   TABLE OF CONTENTS   "
    "ARTICLE I THE MERGER 1  Section 1.01 The Merger 1  Section 1.02 Closing 2   "
    "ARTICLE VII TERMINATION 9  Section 7.01 Termination 9  Section 7.02 Effect of Termination 10\n"
    "\n"
    "ARTICLE I THE MERGER\n"
    "Section 1.01      The Merger. Sub merges into the Company, as provided in Section 7.02(c).\n"
    "Section 1.02      Closing. The closing happens on the Closing Date.\n"
    "Section 1.03      Effective Time. The merger takes effect on filing.\n"
    "ARTICLE V COVENANTS\n"
    "Section 5.01      Conduct of Business. The Company runs its business normally.\n"
    "Section 5.02      Efforts. (a)   Each party shall use reasonable best efforts under Antitrust Laws.   "
    "(b)   Parent shall not be required to divest any assets.\n"
    "ARTICLE VII TERMINATION\n"
    "Section 7.01      Termination. This Agreement may be terminated:\n"
    "(a)   by mutual consent;\n"
    "(b)   by either party if the Merger is not consummated by June 1, 2022 (the \u201cOutside Date\u201d);\n"
    "Section 7.02      Effect of Termination. (a)   No liability survives.   "
    "(b)   The Company shall pay the Company Termination Fee.   "
    "(c)   Parent Termination Fee. Parent shall pay the Parent Termination Fee if (i) there is "
    "an Antitrust Failure and (ii) the Company is not in breach.   "
    "(d)   Interest accrues on late payment.\n"
    "Section 7.03      Amendment. This Agreement may be amended in writing.\n"
    "ARTICLE VIII GENERAL PROVISIONS\n"
    "Section 8.01      Notices. Notices go by email.\n"
    "Section 8.02      Counterparts. Signed in counterparts.\n"
    "Section 8.03      Governing Law. Delaware law governs.\n"
    "Section 8.04      Severability. Invalid terms are severed.\n"
    "IN WITNESS WHEREOF, the parties have signed this Agreement.\n"
    "[Signature Page to Agreement and Plan of Merger]\n"
    "Exhibit A   FORM OF CERTIFICATE OF INCORPORATION\n"
    "Section 1.1      Name. The name is Survivor Corp.\n"
    "Exhibit 2.1   AMENDMENT NO. 1 TO AGREEMENT AND PLAN OF MERGER\n"
    "This Amendment No. 1 to the Agreement and Plan of Merger amends Section 7.02(c).\n"
    "IN WITNESS WHEREOF, the parties have signed this Amendment.\n"
    "[Signature Page to Amendment No. 1 to Agreement and Plan of Merger]\n"
)


def test_finds_body_sections_not_contents_lines():
    doc = split_sections(AGREEMENT)
    numbers = [s.number for s in doc.sections]
    assert numbers == ["1.01", "1.02", "1.03", "5.01", "5.02", "7.01", "7.02", "7.03",
                       "8.01", "8.02", "8.03", "8.04"]
    toc_end = AGREEMENT.index("\n\nARTICLE I THE MERGER")
    assert all(s.start > toc_end for s in doc.sections)


def test_offsets_are_exact_and_titles_read():
    doc = split_sections(AGREEMENT)
    for s in doc.sections:
        assert AGREEMENT[s.start:].startswith("Section " + s.number)
    s702 = next(s for s in doc.sections if s.number == "7.02")
    assert s702.title == "Effect of Termination"
    assert s702.article == 7 and s702.article_title == "TERMINATION"


def test_reference_inside_a_sentence_is_not_a_heading():
    doc = split_sections(AGREEMENT)
    ref = AGREEMENT.index("Section 7.02(c).")
    assert all(s.start != ref for s in doc.sections)


def test_section_stops_before_next_article_heading():
    doc = split_sections(AGREEMENT)
    s502 = next(s for s in doc.sections if s.number == "5.02")
    assert "ARTICLE VII" not in AGREEMENT[s502.start:s502.end]


def test_lettered_paragraphs_and_lookup():
    doc = split_sections(AGREEMENT)
    s702 = next(s for s in doc.sections if s.number == "7.02")
    assert [p.label for p in s702.subsections] == ["a", "b", "c", "d"]
    start, end = doc.find("7.02(c)")
    assert AGREEMENT[start:end].startswith("(c)   Parent Termination Fee.")
    assert "(i) there is an Antitrust Failure" in AGREEMENT[start:end]
    # Leading zeros do not matter.
    assert doc.find("7.2(c)") == (start, end)
    assert doc.find("Section 7.02") == (s702.start, s702.end)
    assert doc.find("9.99") is None


def test_roman_numerals_are_not_taken_as_letters():
    doc = split_sections(AGREEMENT)
    s702 = next(s for s in doc.sections if s.number == "7.02")
    assert "i" not in [p.label for p in s702.subsections]


def test_main_agreement_exhibits_and_amendment():
    doc = split_sections(AGREEMENT)
    assert AGREEMENT[doc.main_end:].startswith("IN WITNESS WHEREOF, the parties have signed this Agreement.")
    assert [b.label for b in doc.attachments] == ["Exhibit A"]
    assert len(doc.amendments) == 1
    amend = doc.amendments[0]
    assert amend.label == "Amendment No. 1"
    assert AGREEMENT[amend.start:].startswith("Exhibit 2.1   AMENDMENT NO. 1")
    assert amend.end == len(AGREEMENT)
    # The exhibit's own "Section 1.1" is not part of the main agreement.
    assert all(s.start < doc.main_end for s in doc.sections)
    assert doc.part_at(amend.start + 5) == "amendment:Amendment No. 1"
    assert doc.part_at(doc.attachments[0].start + 5) == "attachment:Exhibit A"
    assert doc.part_at(doc.sections[0].start) == "main"


def _numbered_body(heading: str, n: int = 12) -> str:
    """n sections across two articles, using the given heading format."""
    lines = []
    for k in range(1, n + 1):
        art, sec = (1, k) if k <= n // 2 else (2, k - n // 2)
        lines.append(heading.format(art=art, sec=sec) + f"Topic {k}. Body text for topic {k}.")
    return "\n".join(lines) + "\nIN WITNESS WHEREOF, signed.\n"


def test_narrow_no_break_spaces_between_words():
    text = _numbered_body("Section {art}.{sec}" + NNBSP * 6)
    doc = split_sections(text)
    assert len(doc.sections) == 12


def test_spaced_out_numbers():
    text = _numbered_body("{art} . {sec}       ")
    doc = split_sections(text)
    assert [s.number for s in doc.sections][:3] == ["1.1", "1.2", "1.3"]


def test_heading_after_a_sentence_on_the_same_line():
    body = " ".join(
        f"Section {a}.{s}. Topic {a}{s}. Body text ends here." for a in (1, 2) for s in range(1, 7)
    )
    body = "ARTICLE I " + body + " The parties refer to Section 1.3. The end.\nIN WITNESS WHEREOF\n"
    doc = split_sections(body)
    assert len(doc.sections) == 12
    # "refer to Section 1.3." follows a lowercase word, so it is a reference.
    ref = body.index("refer to Section 1.3.") + len("refer to ")
    assert all(s.start != ref for s in doc.sections)


def test_dot_leader_contents_lines_are_skipped():
    toc = "\n".join(f"SECTION 1.{k} Topic {k}{'.' * 30} {k}" for k in range(1, 13))
    body = "\n".join(f"SECTION 1.{k}   Topic {k}. Real body {k}." for k in range(1, 13))
    text = toc + "\n" + body + "\nIN WITNESS WHEREOF\n"
    doc = split_sections(text)
    assert len(doc.sections) == 12
    assert all(s.start > len(toc) for s in doc.sections)


def test_falls_back_to_article_headings_when_numbers_are_missing():
    arts = ["THE MERGER", "COVENANTS", "CONDITIONS", "TERMINATION"]
    roman = ["I", "II", "III", "IV"]
    text = "".join(
        f"ARTICLE {r}\n\n{t}\n\nTopic . Body text about {t.lower()}.\n" for r, t in zip(roman, arts, strict=True)
    ) + "IN WITNESS WHEREOF\n"
    doc = split_sections(text)
    assert [s.number for s in doc.sections] == ["1.0", "2.0", "3.0", "4.0"]
    assert doc.sections[3].title == "TERMINATION"
    assert any("article headings" in w for w in doc.warnings)


def test_signature_page_and_lowercase_mentions_are_not_amendments():
    body = _numbered_body("Section {art}.{sec}   ")
    tail = (
        "Exhibit B   VOTING AGREEMENT\n"
        "5.  Termination. This agreement ends upon any amendment to the Merger Agreement.\n"
        "[Signature Page to First Amendment to Agreement and Plan of Merger]\n"
    )
    doc = split_sections(body + tail)
    assert doc.amendments == []


def test_amendment_title_variants_make_one_block_per_number():
    body = _numbered_body("Section {art}.{sec}   ")
    tail = (
        "AMENDMENT NO. 1 TO AGREEMENT AND PLAN OF MERGER\n"
        "This AMENDMENT NO. 1 TO THE AGREEMENT AND PLAN OF MERGER changes the fee.\n"
        "SECOND AMENDMENT TO MERGER AGREEMENT\n"
        "This Second Amendment refers back to AMENDMENT NO. 1 TO MERGER AGREEMENT.\n"
    )
    doc = split_sections(body + tail)
    assert [b.label for b in doc.amendments] == ["Amendment No. 1", "Amendment No. 2"]
    assert doc.amendments[0].end == doc.amendments[1].start


def test_amendment_without_main_signature_block_ends_main_agreement():
    body = _numbered_body("Section {art}.{sec}   ").replace("IN WITNESS WHEREOF, signed.\n", "")
    tail = (
        "FIRST AMENDMENT TO AGREEMENT AND PLAN OF MERGER\n"
        "The fee is raised.\nIN WITNESS WHEREOF, signed.\n"
    )
    text = body + tail
    doc = split_sections(text)
    assert doc.main_end == text.index("FIRST AMENDMENT")
    assert len(doc.amendments) == 1


def test_bom_and_crlf_offsets_stay_exact():
    text = "\ufeff" + _numbered_body("Section {art}.{sec}   ").replace("\n", "\r\n")
    doc = split_sections(text)
    assert len(doc.sections) == 12
    for s in doc.sections:
        assert text[s.start:].startswith("Section " + s.number)


# Found by the trap tests on Cubic (2026-12-29): a definitions annex is part of
# the agreement, and its page footers ("Annex I-3") are not new attachments.
ANNEX_DOC = (
    "AGREEMENT AND PLAN OF MERGER\n"
    "Certain capitalized terms used in this Agreement are defined in Annex I.\n"
    + "".join(f"Section 1.{i} Topic {i}. Text of section 1.{i}.\n" for i in range(1, 12))
    + "IN WITNESS WHEREOF, the parties have signed.\n"
    "Annex I Defined Terms\n"
    "\u201cAlpha Term\u201d means the first thing.\n"
    "Annex I-2\n"
    "\u201cBeta Term\u201d means the second thing.\n"
    "Exhibit A Form of Charter\n"
    "\u201cGamma Term\u201d means a charter thing.\n"
)


def test_definitions_annex_is_one_block_and_marked():
    doc = split_sections(ANNEX_DOC)
    labels = [(b.label, b.is_definitions) for b in doc.attachments]
    assert labels == [("Annex I", True), ("Exhibit A", False)]
    assert doc.part_at(ANNEX_DOC.index("Beta Term")) == "definitions:Annex I"
    assert doc.part_at(ANNEX_DOC.index("Gamma Term")) == "attachment:Exhibit A"


def test_definitions_annex_terms_are_found_but_exhibit_terms_are_not():
    from suits_of_armor.paralegal.definitions import find_definitions

    defs = find_definitions(split_sections(ANNEX_DOC))
    assert "Alpha Term" in defs and "Beta Term" in defs
    assert "Gamma Term" not in defs
