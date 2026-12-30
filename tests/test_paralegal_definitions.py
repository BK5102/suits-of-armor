"""Definitions, keywords and packet tests on hand-written snippets."""

from suits_of_armor.paralegal.definitions import best_definition, find_definitions, terms_used
from suits_of_armor.paralegal.keywords import find_keywords
from suits_of_armor.paralegal.packet import build_packet
from suits_of_armor.paralegal.sections import split_sections

L, R = "\u201c", "\u201d"

TEXT = (
    "ARTICLE I DEFINITIONS\n"
    "Section 1.01      Definitions. As used in this Agreement:\n"
    f"{L}Antitrust Laws{R} means the HSR Act and any other competition law.\n"
    f"{L}Burdensome Condition{R} has the meaning set forth in Section 5.02(b).\n"
    f"{L}Parent Termination Fee{R} means an amount equal to $50,000,000.\n"
    f"{L}Regulatory Failure{R} means a failure to obtain approval under Antitrust Laws (i) by the\n"
    "Outside Date or (ii) because of a final order.\n"
    "Section 1.02      Interpretation. Words in the singular include the plural.\n"
    "ARTICLE III REPRESENTATIONS AND WARRANTIES OF THE COMPANY\n"
    "Section 3.01      Required Filings. No filing under Antitrust Laws is needed, and the Company "
    "has used efforts to comply.\n"
    "Section 3.02      Organization. The Company is duly organized.\n"
    "ARTICLE V COVENANTS\n"
    "Section 5.01      Conduct of Business. The Company runs its business normally and uses "
    "efforts to keep its staff.\n"
    "Section 5.02      Regulatory Efforts. (a)   Each party shall use reasonable best efforts to "
    "obtain clearance under Antitrust Laws and the HSR Act.   (b)   Parent shall not be required to "
    "accept any condition that would have a material adverse effect (a "
    f"{L}Burdensome Condition{R}).   (c)   Parent shall litigate any suit under Antitrust Laws.\n"
    "Section 5.03      Public Announcements. Press releases need consent.\n"
    "ARTICLE VII TERMINATION\n"
    "Section 7.01      Termination. This Agreement may be terminated:   (a)   by mutual consent; or   "
    "(b)   by either party if the Merger is not consummated by March 1, 2023 "
    f"(the {L}Outside Date{R}); provided that it may be extended once.\n"
    "Section 7.02      Termination Fees. (a)   If this Agreement is terminated because of a "
    "Regulatory Failure, Parent shall pay the Parent Termination Fee.   (b)   No other fee is owed.\n"
    "Section 7.03      Notices. Notices go by email.\n"
    "Section 7.04      Counterparts. Signed in counterparts.\n"
    "IN WITNESS WHEREOF, signed.\n"
    "AMENDMENT NO. 1 TO AGREEMENT AND PLAN OF MERGER\n"
    "Section 7.02(a) is amended so that the Parent Termination Fee is $75,000,000.\n"
)


def test_means_definitions_with_offsets():
    doc = split_sections(TEXT)
    defs = find_definitions(doc)
    d = best_definition(defs["Parent Termination Fee"])
    assert d.kind == "means" and d.section == "1.01"
    assert TEXT[d.start:d.end] == f"{L}Parent Termination Fee{R} means an amount equal to $50,000,000."
    assert TEXT[d.term_start:].startswith("Parent Termination Fee")


def test_multi_line_definition_runs_to_next_definition():
    doc = split_sections(TEXT)
    d = best_definition(find_definitions(doc)["Regulatory Failure"])
    assert TEXT[d.start:d.end].endswith("because of a final order.")


def test_reference_definition_records_target():
    doc = split_sections(TEXT)
    refs = [d for d in find_definitions(doc)["Burdensome Condition"] if d.kind == "reference"]
    assert refs and refs[0].target == "5.02(b)"


def test_inline_definition_is_its_own_clause_and_preferred_over_reference():
    doc = split_sections(TEXT)
    defs = find_definitions(doc)
    od = best_definition(defs["Outside Date"])
    assert od.kind == "inline" and od.section == "7.01"
    assert TEXT[od.start:od.end] == (
        "(b)   by either party if the Merger is not consummated by March 1, 2023 "
        f"(the {L}Outside Date{R});"
    )
    assert best_definition(defs["Burdensome Condition"]).kind == "inline"


def test_terms_used_in_a_passage():
    doc = split_sections(TEXT)
    defs = find_definitions(doc)
    passage = "If terminated because of a Regulatory Failure, Parent pays the Parent Termination Fee."
    assert terms_used(passage, defs) == ["Regulatory Failure", "Parent Termination Fee"]


def test_keyword_hits_know_their_section_and_paragraph():
    doc = split_sections(TEXT)
    hits = find_keywords(doc, ["litigat", "HSR", "Outside Date"])
    lit = [h for h in hits if h.term == "litigat"]
    assert len(lit) == 1
    assert lit[0].section == "5.02" and lit[0].paragraph == "5.02(c)" and lit[0].part == "main"
    assert TEXT[lit[0].paragraph_start:lit[0].paragraph_end].startswith("(c)   Parent shall litigate")
    assert TEXT[lit[0].start:lit[0].end] == "litigat"
    assert {h.section for h in hits if h.term == "HSR"} == {"1.01", "5.02"}


def test_keyword_hit_in_amendment_is_marked():
    doc = split_sections(TEXT)
    amend = [h for h in find_keywords(doc, ["Parent Termination Fee"]) if h.part.startswith("amendment")]
    assert len(amend) == 1 and amend[0].section is None


def test_packet_selects_sections_and_keeps_exact_offsets():
    p = build_packet(TEXT, "synthetic")
    assert p.sections_of("efforts")[0] == "5.02"
    assert "3.01" not in p.sections_of("efforts")  # representations are skipped
    assert p.sections_of("termination") == ["7.01", "7.02"]
    assert p.sections_of("fee") == ["7.02"]
    assert p.has_amendment and "amendment" in p.kinds()
    for item in p.items:
        assert item.text == TEXT[item.start:item.end]
    for d in p.definitions:
        assert d.text == TEXT[d.start:d.end]


def test_packet_definitions_follow_terms_two_levels_deep():
    p = build_packet(TEXT, "synthetic")
    terms = {d.term for d in p.definitions}
    # Used in 7.02 -> Regulatory Failure, Parent Termination Fee.
    # Used in the Regulatory Failure definition -> Antitrust Laws, Outside Date.
    assert {"Regulatory Failure", "Parent Termination Fee", "Antitrust Laws", "Outside Date"} <= terms


def test_packet_warns_when_parts_are_missing():
    p = build_packet("Nothing here looks like an agreement.", "empty")
    assert "no efforts section found" in p.warnings
    assert p.items == [] and p.definitions == []
