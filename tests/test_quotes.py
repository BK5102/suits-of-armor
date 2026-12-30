import pytest

from suits_of_armor import quotes as q

SOURCE = (
    "Section 8.3 Termination Fees.\n"
    "(b) In the event that this Agreement is terminated\n"
    "pursuant to Section 8.1(c), Parent shall pay to the Company\n"
    "a fee of $95,600,000 (the \u201cParent Termination Fee\u201d).\n"
    "The Company\u2019s right to receive the Parent Termination Fee shall be the sole remedy.\n"
)


def test_exact_match_returns_original_offsets():
    quote = "Parent shall pay to the Company"
    r = q.find_quote(quote, SOURCE)
    assert r.found and r.unique
    start, end = r.spans[0]
    assert SOURCE[start:end] == quote


def test_line_breaks_and_whitespace_runs_match():
    quote = "this Agreement is terminated pursuant to Section 8.1(c)"
    r = q.find_quote(quote, SOURCE)
    assert r.found
    start, end = r.spans[0]
    assert SOURCE[start:end] == "this Agreement is terminated\npursuant to Section 8.1(c)"


def test_curly_quotes_match_straight_quotes_both_ways():
    assert q.find_quote('a fee of $95,600,000 (the "Parent Termination Fee")', SOURCE).found
    straight_source = SOURCE.replace("\u201c", '"').replace("\u201d", '"')
    assert q.find_quote("(the \u201cParent Termination Fee\u201d)", straight_source).found
    assert q.find_quote("The Company's right to receive the Parent", SOURCE).found


def test_non_breaking_space_and_html_entities():
    html_text = "Parent&nbsp;shall pay&#160;to the Company the Parent Termination Fee &amp; costs"
    r = q.find_quote("Parent shall pay to the Company the Parent Termination Fee & costs", html_text)
    assert r.found
    start, end = r.spans[0]
    assert html_text[start:end] == html_text  # offsets cover the entities in the original
    nbsp_text = "Parent\u00a0shall pay to the Company the fee"
    assert q.find_quote("Parent shall pay to the Company", nbsp_text).found


def test_invisible_soft_hyphen_is_ignored():
    text = "the Out\u00adside Date shall be extended automatically"
    assert q.find_quote("the Outside Date shall be extended", text).found


def test_hyphenated_line_break_does_not_rejoin():
    text = "Parent shall use reasonable best efforts to satisfy its obli-\ngations under this Section"
    assert not q.find_quote("satisfy its obligations under this Section", text).found
    # Keeping the hyphen matches, because the line break becomes one space.
    assert q.find_quote("satisfy its obli- gations under this Section", text).found


def test_multiple_occurrences_are_all_reported():
    # "the Parent Termination Fee" appears once per copy of SOURCE (the other
    # mention is preceded by an opening quote mark, not "the ").
    r = q.find_quote("the Parent Termination Fee", SOURCE + SOURCE)
    assert r.found and not r.unique
    assert r.count == 2
    doubled = SOURCE + SOURCE
    assert all(doubled[s:e] == "the Parent Termination Fee" for s, e in r.spans)


def test_near_miss_fails():
    # One digit different from the source.
    assert not q.find_quote("a fee of $95,600,001 (the", SOURCE).found
    # Case differs.
    assert not q.find_quote("parent shall pay to the company", SOURCE).found
    # Punctuation differs.
    assert not q.find_quote("pursuant to Section 8.1(c) Parent shall pay", SOURCE).found


@pytest.mark.parametrize("quote", ["", "   \n ", "Termination Fee", "$242,534,936"])
def test_empty_and_short_quotes_are_rejected(quote):
    with pytest.raises(q.QuoteTooShortError):
        q.find_quote(quote, SOURCE)


def test_quote_in_amendment_is_found_and_located():
    amendment = "Section 1. The amount of the Parent Termination Fee is hereby increased."
    docs = [SOURCE, amendment]
    assert q.quote_in_any("The amount of the Parent Termination Fee is hereby", docs).found
    assert q.which_source("The amount of the Parent Termination Fee is hereby", docs) == 1
    assert q.which_source("this text appears in neither document", docs) is None


def test_quote_in_any_still_rejects_short_quote_with_no_documents():
    with pytest.raises(q.QuoteTooShortError):
        q.quote_in_any("short", [])
