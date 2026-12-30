# Fact checks

This file checks facts from the kickoff (`PROMPT.md`) and decision D11 against their sources. Nothing here is a finding of the project. It only says whether a fact the README may use is true as stated.

Checked 2026-12-29 by Claude (agent 5).

**Status values**
- **VERIFIED**: read on the primary source.
- **SECONDARY**: read only in a secondary source, which is named.
- **UNVERIFIED**: not confirmed, with the reason.
- **DIFFERS**: the source says something different from the kickoff.

**How the pages were read.** SEC filings were fetched with `curl` using a generic User-Agent with no personal details, converted from HTML to text, and searched. PDFs were converted to text with `pypdf`. Quotes below are copied from that text. Section numbers come from the agreements themselves.

Facts about the MAUD files (Perspecta, Cubic, label counts, the 153 rows, contract lengths) are checked by the MAUD mapping work (milestone 2), not here.

---

## 1. Aerojet Rocketdyne and Lockheed Martin, December 2020

Sources:
- Agreement (8-K exhibit 2.1): https://www.sec.gov/Archives/edgar/data/40888/000119312520323102/d28186dex21.htm
- 8-K: https://www.sec.gov/Archives/edgar/data/40888/000119312520323102/d28186d8k.htm

| Claim in the kickoff | Status | Evidence |
|---|---|---|
| Seller fee of $150,000,000 | VERIFIED | Section 8.3(b): the Company "shall pay to Parent a non-refundable fee in the amount of $150,000,000 (such non-refundable fee being referred to as the 'Termination Fee')". The 8-K says the Company "will be required to pay Parent a termination fee of $150,000,000." |
| No buyer fee for antitrust failure is described | VERIFIED | Section 8.3 ("Expenses; Termination Fees") sets out only fees the Company pays to Parent. A search of the full agreement found no "Parent Termination Fee" and no clause where Parent pays a fee to the Company. The 8-K describes only the Company's fee. |
| Section 5.9 | VERIFIED | Title: "Reasonable Best Efforts; Consultation and Notice." This is the efforts clause for regulatory approval. 5.9(e) limits the divestitures Parent must accept. 5.9(g): "Parent shall have the unilateral right to determine whether or not the Parties will litigate with any Governmental Authorities". |
| Section 8.1 | VERIFIED | Title: "Termination." 8.1(b) sets the Outside Date of December 21, 2021, automatically extended to March 21, 2022 if only the conditions in Sections 6.6 and 7.5 remain unmet. |
| Section 8.3 | VERIFIED | Title: "Expenses; Termination Fees." |
| Agreement signed December 2020 | VERIFIED | 8-K: "On December 20, 2020, Aerojet Rocketdyne Holdings, Inc. ... entered into an Agreement and Plan of Merger". |

Note for labeling (not a project finding): 5.9(g) reads as `must_litigate = buyer_decides`. This is a reading of one clause and should be confirmed in the normal labeling process.

## 2. Aerojet Rocketdyne and L3Harris, December 2022

Sources:
- Agreement (8-K exhibit 2.1): https://www.sec.gov/Archives/edgar/data/40888/000119312522307848/d409467dex21.htm
- 8-K: https://www.sec.gov/Archives/edgar/data/40888/000119312522307848/d409467d8k.htm
- Closing: L3Harris press release, filed as exhibit 99.1: https://www.sec.gov/Archives/edgar/data/202058/000110465923085075/tm2322078d1_ex99-1.htm

| Claim in the kickoff | Status | Evidence |
|---|---|---|
| Seller fee of $95.6 million | VERIFIED | Section 7.3(a): "a fee of $95,600,000 in cash (the 'Company Termination Fee')". |
| Buyer fee of $406.3 million if antitrust approval fails | VERIFIED | Section 8.16 (Definitions): "'Parent Termination Fee' means an amount equal to $406,300,000." Section 7.3(b) sets the triggers. 7.3(b)(i) applies on termination at the outside date while antitrust conditions are unmet, "only as the result of a Legal Restraint issued or granted ... pursuant to the HSR Act or any other applicable antitrust Law" for 6.1(b). 7.3(b)(ii) applies on termination for an antitrust order or injunction. The 8-K: L3Harris "will be required to pay Aerojet Rocketdyne a termination fee of $406.3 million under certain circumstances if the Merger Agreement is terminated in connection with a failure to obtain the required clearance under the HSR Act." |
| Agreement signed December 2022 | VERIFIED | 8-K: "On December 17, 2022, Aerojet Rocketdyne Holdings, Inc. ... entered into an Agreement and Plan of Merger". |
| Outcome ("verify the outcome") | VERIFIED | L3Harris release dated "July 28, 2023": L3Harris "has completed its acquisition of Aerojet Rocketdyne". The deal closed. |

Note for labeling: 7.3(b) has the standard qualifiers in D2.2 (other conditions met, seller breach of 5.1 or 5.7 not the principal cause). Read under D2.2, it looks like `yes`. This should be confirmed in the normal labeling process.

The efforts section in the 2022 agreement is Section 5.7 ("Efforts"), not 5.9 as in 2020.

## 3. FTC suit and Lockheed termination

Sources:
- Lockheed Martin release, Feb. 13, 2022: https://news.lockheedmartin.com/2022-02-13-Lockheed-Martin-Terminates-Agreement-to-Acquire-Aerojet-Rocketdyne
- FTC release: https://www.ftc.gov/news-events/news/press-releases/2022/01/ftc-sues-block-lockheed-martin-corporations-44-billion-vertical-acquisition-aerojet-rocketdyne

| Claim in the kickoff | Status | Evidence |
|---|---|---|
| Lockheed terminated in February 2022 | VERIFIED | Lockheed release, "Feb. 13, 2022": Lockheed "today announced it has terminated its agreement to acquire Aerojet Rocketdyne Holdings, Inc." |
| FTC sued in January 2022 | VERIFIED (via Lockheed's release) | The same release says the decision "follows the U.S. Federal Trade Commission's (FTC) lawsuit filed late last month seeking a preliminary injunction". A release dated February 13 places the suit in late January 2022. |
| Exact date of the FTC suit | SECONDARY | The FTC's own page returned HTTP 404 to automated requests, so it was not read. Search results (TechCrunch and others, January 25, 2022) give January 25, 2022, and describe a $4.4 billion vertical acquisition and a 4-0 Commission vote. Use "January 2022" in the README unless the FTC page is read by hand. |

## 4. MAUD

Sources:
- Paper: https://arxiv.org/abs/2301.00876 and its PDF (https://arxiv.org/pdf/2301.00876)
- Hugging Face card: https://huggingface.co/datasets/theatticusproject/maud
- GitHub: https://github.com/TheAtticusProject/maud

| Claim in the kickoff | Status | Evidence |
|---|---|---|
| 152 merger agreements | VERIFIED | Paper: "MAUD consists of 47,457 annotations based on legal text extracted from 152 English-language public merger agreements." |
| CC BY 4.0 | VERIFIED | Paper, Appendix A.1: "MAUD is licensed under CC-BY 4.0." Hugging Face card: "license: cc-by-4.0". The GitHub repo has no license file (the GitHub license API returns "Not Found"), so cite the paper or Hugging Face for the license, not GitHub. |
| Cite Wang et al., arXiv 2301.00876 | VERIFIED | Title: "MAUD: An Expert-Annotated Legal NLP Dataset for Merger Agreement Understanding," Steven H. Wang and 9 other authors. |
| MAUD deals cluster around 2020 to 2021 | VERIFIED, with detail | Paper: the agreements "involve the acquisitions of most but not all of the U.S. public target companies exceeding $200 million in value that were closed in 2021." MAUD is built from the ABA 2021 Public Target Deal Points Study. |

Note: MAUD's size floor is $200 million, closed in 2021. Our rule is $100 million, signed 2010 to 2025. This supports the kickoff's point that MAUD should not be the comparison group.

## 5. Lin and Ricks, "How Deals Die"

Source: https://lawreview.uchicago.edu/sites/default/files/2026-06/Lin_%26_Ricks_ART%20%20-%20FINAL.pdf (University of Chicago Law Review, volume 93, page 867, per the page header "[93:867").

| Claim in the kickoff | Status | Evidence |
|---|---|---|
| Studies 5,058 merger agreements | VERIFIED | "Our analysis in this Article instead uses a first-of-its-kind data corpus of 5,058 definitive merger agreements involving U.S. public company targets signed between 1996 and 2020." Authors: Da Lin and Morgan Ricks. |

Not checked: whether their corpus is publicly released.

## 6. EDGAR full-text search coverage

Source: SEC FAQ, https://www.sec.gov/edgar/search/efts-faq.html

| Claim in the kickoff | Status | Evidence |
|---|---|---|
| Full-text search covers 2001 onward | VERIFIED | "Full-Text Search will allow you to search the full text of all EDGAR filings submitted electronically since 2001. The full text of a filing includes all data in the filing itself as well as all attachments (such as exhibits) to the filing." |

This matters for D4: full-text search reaches exhibits, so a search for merger agreement text will search exhibit 2.1 and others.

## 7. GitHub pausing scheduled workflows

Source: GitHub Docs, https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows

| Claim in the kickoff | Status | Evidence |
|---|---|---|
| GitHub pauses scheduled workflows in inactive public repos | VERIFIED | "In a public repository, scheduled workflows are automatically disabled when no repository activity has occurred in 60 days." |

The exact rule is 60 days with no repository activity.

## 8. Cravath report cited by Collins (the 15%, 16% and 22% rates in D12)

Source: Richard Hall and Maurio A. Fiore, Cravath, Swaine & Moore LLP, "U.S. Regulatory Merger Control Regimes: Negotiating With Deal Delays In Mind," The Legal 500 Country Comparative Guides, Hot Topic, Mergers & Acquisitions. PDF: https://www.cravath.com/a/web/6AFQbXEsPUgEC1BmuhpeWX/7GtaS8/legal-500-hot-topics-2023.pdf

| Claim | Status | Evidence |
|---|---|---|
| 22% in 2022, 16% in 2021, 15% in 2020 | VERIFIED | "Antitrust-specific triggers for RTFs are becoming increasingly common, with such terms appearing in over 22% of deals subject to heightened regulatory risk in 2022, up significantly from 16% in 2021 and 15% in 2020." |
| Sample definition (as Collins quoted it) | VERIFIED | Footnote 3: U.S. mergers and acquisitions of U.S. reporting companies (excluding REITs and debt-only issuers), announced deal value at signing of at least $100 million, a Hart-Scott-Rodino or other premerger filing required, and an agreement that specifies the efforts needed to get antitrust approval. "This data set includes 105 public deals for 2022, 120 public deals for 2021, 68 public deals for 2020 and 110 public deals for 2019. The deals in this data set represent 85% and 75% of all public U.S. M&A deals for 2022 and 2021, respectively." |
| Publication year 2023 | DIFFERS slightly | The PDF's file name says 2023, but its cover says "Country Comparative Guides 2022". Collins cites it as 2023. Cite it with both, or as the Legal 500 2022 guides. |

**Important for D12.** The source counts deals with **antitrust-specific** triggers for reverse termination fees. Our primary field (D2.1) also counts broad triggers that cover antitrust (for example, any "Regulatory Restraint"). So our rate could be somewhat higher than Cravath's for the same deals. D12 currently says Cravath "may not draw the line between antitrust triggers and other triggers exactly as D2.1 and D2.2 do"; the source now shows the direction of the difference.

## 9. Is there already an open, defense-specific dataset of merger terms?

Searched 2026-12-29: two web searches, and the Hugging Face dataset search API for "merger", "merger agreement", "defense" and "acquisition".

| What was found | What it is | Is it an open, defense-specific, quote-backed terms dataset? |
|---|---|---|
| MAUD (Atticus Project) | 152 public merger agreements, expert labels, CC BY 4.0. No buyer-pays-if-blocked label (per the kickoff; to be confirmed in milestone 2). | No. Not defense-specific. |
| Lin and Ricks corpus | 5,058 agreements, 1996 to 2020, on deal breakage. | No. Not defense-specific. Public release not checked. |
| Wilson Sonsini and NERA; Cravath | Law firm studies of risk-shifting terms. | No. Summary figures only, data not released. |
| Justia contracts library, aerospace and defense category | A list of agreements by industry: https://contracts.justia.com/categories/mergers-and-acquisitions/subcategories/merger-agreements/industries/aerospace-defense/ | No. A document library with no labeled terms. |
| GAO report on DoD merger reviews: https://www.gao.gov/assets/870/862510.pdf | Government review of DoD's merger assessments. | No. Not deal terms. |
| SIPRI arms industry consolidation work | Counts of deals among the largest arms companies. | No. Deal counts, not contract terms. |
| DACIS M&A service | Defense deal database. | No. Paid product. |
| Hugging Face datasets with "merger" in the name | Mostly unrelated (model merges, astrophysics). Four possibly related ones are gated and could not be read: HarshitKZ/mergers-acquisitions-2019-2026, areevai/mergerbench, relai-ai/mergeready-bench, regbase/regbase-merger-20261127. One (rkotcher/ner_merger_regulatory_approvals) has an empty card. | Unknown for the gated ones. |

**Conclusion.** No open, defense-specific, quote-backed dataset of merger agreement terms was found. This is a search result, not proof that none exists. The README should say "we did not find one" with the date, not "the first".

---

## Summary for the README

Safe to use as written, with the sources above:
- Aerojet 2020: $150,000,000 seller fee; no buyer fee for antitrust failure; sections 5.9, 8.1, 8.3.
- Aerojet 2022: $95.6 million seller fee (7.3(a)); $406.3 million buyer fee on antitrust failure (7.3(b), 8.16); closed July 28, 2023.
- Lockheed terminated February 13, 2022, after the FTC sued in late January 2022.
- MAUD: 152 agreements, CC BY 4.0 (cite the paper or Hugging Face).
- Lin and Ricks: 5,058 agreements.
- EDGAR full-text search: since 2001, including exhibits.
- GitHub: scheduled workflows disabled after 60 days without activity in public repos.
- Cravath: 15%, 16%, 22% (antitrust-specific triggers, 2020 to 2022).

Use with care:
- The FTC suit's exact date (January 25, 2022) is secondary only.
- The Cravath publication year (2022 guide cover, 2023 file name).
