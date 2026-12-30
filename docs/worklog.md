# Work log

Every action taken on this project, in order, with the reason for it and what happened. Decisions that could change a result are in `docs/decisions.md`. This file records the steps.

Each entry has: **Action** (what was done), **Why** (the reasoning), **Result** (what happened, including failures).

---

## 2026-12-28, milestone 1

### 1. Looked at the starting state

- **Action:** Listed the local folder. Checked the GitHub repo `BK5102/suits-of-armor` with `git ls-remote`. Checked that `uv` and Python 3.12 are installed.
- **Why:** Before writing anything, I needed to know what already existed, so I would not overwrite the owner's work or duplicate the repo.
- **Result:** The local folder had only `PROMPT.md` (the kickoff) and was not a git repo. The GitHub repo had one commit ("Initial commit") with a `README.md`. `uv` and Python 3.12.3 are installed. The `gh` command-line tool is not installed.

### 2. Cloned the GitHub repo to a temporary folder

- **Action:** Cloned the repo into Claude's temporary scratch folder (outside the project) and read its files.
- **Why:** To see the repo's contents without touching the project folder. `gh` was not available, so a plain clone was the simplest read-only way.
- **Result:** The repo holds only `README.md` with the project name and description. The temporary copy is not used by the project.

### 3. Rechecked the kickoff's power table

> Superseded on 2026-12-28 by step 19: the 28% rate was wrong (decision D12). The entry is kept as a record of what was done.

- **Action:** Wrote two short scripts in the scratch folder. The first computed power with a two-proportion z-test. The second computed it exactly with Fisher's exact test.
- **Why:** The kickoff asks that every fact be verified before use. The table was going into `docs/decisions.md`, so I checked it first.
- **Result:** The z-test gave higher numbers than the kickoff (27% vs 19% in the top left cell). Fisher's exact test reproduced the kickoff's table exactly. Conclusion: the table is correct given a 28% comparison rate, and it uses the more cautious test. The 28% rate itself came from the kickoff and has no source.

### 4. Made the local folder a working copy of the GitHub repo

- **Action:** `git init -b main`, `git remote add origin https://github.com/BK5102/suits-of-armor`, `git fetch origin`, `git reset origin/main`, `git checkout -- README.md`.
- **Why:** The local folder was not a git repo, and the owner's repo already existed on GitHub. These commands link the folder to that repo instead of starting a new one. `git reset` (without `--hard`) moves the branch to the owner's commit without touching any local file, so `PROMPT.md` was safe. `git checkout -- README.md` then puts the repo's README into the folder.
- **Result:** Local history starts at the owner's "Initial commit". No new repo was created on GitHub. I did not explain this clearly at the time, and the owner asked whether a new repo had been made. It had not.

### 5. Wrote the milestone 1 files

- **Action:** Wrote `PLAN.md`, `CLAUDE.md`, `docs/decisions.md`, `.gitignore`, `.env.example`.
- **Why:** The kickoff asks for `PLAN.md`, `CLAUDE.md` and `docs/decisions.md` in milestone 1. I added `.gitignore` and `.env.example` because the kickoff requires no secrets in the repo and an `.env.example`, and the safest time to block `.env` from git is before any code exists. Neither file contains pipeline code.
- **Result:** Five files written. I checked them for em dashes (the kickoff's style rule) and found none.

### 6. Left PROMPT.md out of the commit

- **Action:** Did not add `PROMPT.md` to git.
- **Why:** It is the owner's source document, and committing it would publish it once pushed. That is the owner's call.
- **Result:** `PROMPT.md` is untracked. Waiting on the owner.

### 7. Committed locally, did not push

- **Action:** Commit `117fcb3`, "Milestone 1: plan, repo instructions, and proposed decisions".
- **Why:** The kickoff asks for small commits. Pushing makes the work public on GitHub, so I asked before pushing.
- **Result:** One local commit ahead of GitHub. Not pushed.

### 8. Set the local branch to track GitHub

- **Action:** `git branch -u origin/main`.
- **Why:** So `git status` shows how the local branch compares with GitHub ("ahead 1"), which makes it clear nothing has been pushed.
- **Result:** Local `main` tracks `origin/main`.

### 9. Recorded the owner's answers on fields

- **Action:** Marked D2.1 (antitrust only) and D2.2 (`yes` vs `conditional` rule) as APPROVED in `docs/decisions.md`, and rewrote the consequences.
- **Why:** The owner answered both questions on 2026-12-28.
- **Result:** A CFIUS-only fee is now `buyer_fee_other_triggers_only`. `effort_level` and `must_litigate` are read for antitrust. This matches MAUD's antitrust effort label.

### 10. Verified what "exhibit 2.1" means

- **Action:** Asked a web-fetch helper to read Regulation S-K Item 601 (17 CFR 229.601). The eCFR site redirected to a different host, so the helper did not follow it. It then read the Cornell Law copy at law.cornell.edu/cfr/text/17/229.601.
- **Why:** The owner asked what is unique about exhibit 2.1. I wanted the answer from the rule itself, not from memory.
- **Result:** Paragraph (b)(2) makes exhibit 2 the category for plans of acquisition, which is why merger agreements are exhibit 2. The ".1" is only a subpart number (Instruction 3 to the exhibit table allows numerical subparts). Paragraph (a)(5) allows schedules to be omitted. The helper read the page only through paragraph (b)(15), but everything we needed was in that part. Written up in D4.2.

### 11. Added reasoning to every decision

- **Action:** Rewrote `docs/decisions.md` so every entry has Decision, Why, Alternatives considered and Consequences. Added D4.2 (where agreement text comes from) and expanded D5 (the 10% limit) and D6.1 (where 28% came from).
- **Why:** The owner asked that the reasoning behind every action and decision be written down explicitly.
- **Result:** I also caught and fixed an error in my own D5 text: my example for the log scale had the comparison backwards.

### 12. Made documentation a standing rule

- **Action:** Added a rule to `CLAUDE.md` to log every action here and give every decision its reasoning. Saved the same instruction to Claude's memory for future sessions.
- **Why:** The owner asked for this on every action from now on, not just this round.
- **Result:** Rule 13 in `CLAUDE.md`.

### 13. Recorded the owner's second round of answers

- **Action:** Updated `docs/decisions.md`: D3 wording and `ambiguous_usg` handling APPROVED; D4.2 Option C APPROVED; D5 comparison cutoff (under 10%, with a 10% to 25% gap) APPROVED; D6.1 plan APPROVED. Rewrote the open questions list. Added the Option C lookup order to milestone 3 in `PLAN.md`.
- **Why:** The owner answered these on 2026-12-28. Only the parts the owner named were marked approved. The merger-of-equals rule and D5 matching steps 1 to 5 were not asked about directly in the last round, so they stay PROPOSED rather than being assumed approved.
- **Result:** D3 is approved but not yet frozen. Freezing happens at the start of milestone 3 by writing the commit hash into D3, so there is a fixed record of the rule as it stood before any candidate was collected.

### 14. Blocked PROMPT.md from git

- **Action:** Added `PROMPT.md` to `.gitignore`.
- **Why:** The owner said never to include it. Leaving it merely untracked would allow a later `git add -A` to commit it by accident. Ignoring it makes the rule hold without anyone needing to remember it. The trade-off is that `.gitignore` names the file, which reveals only that a file with that name exists.
- **Result:** `git status` no longer lists `PROMPT.md`.

### 15. A mistaken tool call

- **Action:** While editing, I sent an empty edit to the artifact publishing tool by mistake, instead of editing the local file.
- **Why:** An error on my part, not a planned step.
- **Result:** The tool rejected it (invalid slug). Nothing was published or changed. Logged here for completeness.

### 16. Searched for a published rate to replace the 28% guess

> Superseded on 2026-12-28 by step 19: the 28% rate was wrong (decision D12). The entry is kept as a record of what was done.

- **Action:** Ran two web searches for studies on how often merger agreements contain an antitrust buyer fee. Sent a web-fetch helper to read six candidate pages. The helper could not parse the Wilson Sonsini PDF, so I extracted its text myself with `pypdf` (a script in Claude's scratch folder, not in the repo) and searched it for the figures.
- **Why:** The owner approved the D6.1 plan: find a sourced rate, check that it matches our definition, and report power across a range. Search result summaries can be wrong, so every figure was read on its source page or in the PDF before being written down. The Composio search tool the user prefers was not usable here (its skill was not installed), so I used the built-in web search.
- **Result:**
  - Wilson Sonsini and NERA: a broad antitrust buyer fee in 51% of high-risk and 29% of low-risk deals; an antitrust-specific fee in 33.5% and 17.4%. The sample is not random (half high-risk by design, includes the firm's own deals). The PDF's summary table contradicts its text, so the text figures are used, and the conflict is noted in D6.1.
  - A&O Shearman: 88 of 822 strategic public deals from 2005 to 2014 (about 10.7%).
  - Fenwick gives a count with no total. The Ed Rock figure was secondhand and limited to high-risk deals. Neither is used.
  - Two pages failed: one Wilson Sonsini page returned HTTP 403, and a Harvard blog post had no frequency figure.
  - Conclusion: the comparison rate under our definition is plausibly about 11% to 29%. The kickoff's 28% is near the cautious end. It stays labeled as unsourced.

### 17. Computed power across the sourced range

> Superseded on 2026-12-28 by step 19: the 28% rate was wrong (decision D12). The entry is kept as a record of what was done.

- **Action:** Reused the Fisher's exact power script from step 3 for comparison rates of 10.7%, 17.4%, 28% and 29%, with group sizes of 30 vs 60 and 50 vs 100 (the 1 defense to 2 comparison ratio).
- **Why:** D6.1 calls for power across a range, so the plan does not rest on one number.
- **Result:** The table is in D6.1. At a 29% comparison rate, 30 defense deals can detect a defense rate of 60% (79% power) but not 45% (29% power). The script is in Claude's scratch folder for now. It will be added to the repo in milestone 3, when power is rerun by simulation for the matched design, so that every power number in the docs can be reproduced.

### 18. Looked up Harvey (legal AI tool) for the owner

- **Action:** One web search on Harvey's pricing, who can buy it, and whether it has an API.
- **Why:** The owner asked how Harvey could be used, whether it costs money, and how it would change scope. Pricing changes often, so I checked instead of answering from memory.
- **Result:** Harvey sells to firms on custom per-seat quotes through its sales team. No public price list or self-serve plan for individuals was found. Sources disagree on whether a public API exists. All of this came from third-party pages, not from Harvey's own documentation, so it is unverified. No decision has been made, so nothing was added to `docs/decisions.md`.

### 19. Corrected the 28% comparison rate (owner's instruction)

- **Action:**
  - Searched the repo for every mention of 28% and of the old power table. Found them only in `docs/decisions.md` (D6.1, D11) and `docs/worklog.md` (steps 3, 11, 16, 17). There was no README content, config, code or test to change. `PROMPT.md` also has them but is the owner's private file and was not edited.
  - Marked D6.1 as SUPERSEDED (kept, not deleted). Withdrew my earlier conclusion that 28% made the old table a cautious basis. Added superseded notes to work-log steps 3, 16 and 17 instead of rewriting them.
  - Added decision D12: what was wrong, why, what changed, the new power table, its sources, and the pilot.
  - Recorded the owner's approval of the merger-of-equals rule in D3, with its reasoning.
  - Added milestone 3b (pilot) to `PLAN.md`, removed the old "rerun power" step from milestone 3, and added a risk line.
  - Wrote `scripts/power_table.py` and `tests/test_power_table.py`, and added `pyproject.toml` (pytest and SciPy as development tools only) so the tests run with `uv run pytest`.
- **Why:**
  - The owner found that 28% came from MAUD effort labels, not buyer fee labels, and used the wrong total (132 instead of 153). A rate from a different field cannot plan the sample size.
  - Earlier entries are kept and marked, because deleting them would hide what was done and why.
  - The power table is now produced by code in the repo, so anyone can rerun it. SciPy checks our Fisher p-values independently, so the table does not rest only on code I wrote.
  - Verifying the Collins source: the web-fetch helper could not read the PDF, so I extracted its text with `pypdf` and found the quote on page 38.
- **Result:**
  - All 12 cells of the owner's table match my computation when rounded up to the smallest whole percent that reaches 80% power. Rounding to the nearest percent would differ by 1 point in 6 cells, so the script prints both the rounded-up value and the exact value.
  - 22 tests pass. `uv.lock` records the exact tool versions used, so the tests can be rerun the same way.
  - Collins's notes confirm 15% (2020), 16% (2021) and 22% (2022), citing a 2023 Cravath report that I have not opened. The Cravath sample (U.S. public targets, $100 million and up, HSR filing, efforts clause, 75% to 85% of all public deals) is close to our comparison pool.
  - Nothing committed yet: the owner asked to review the diff first.

## 2026-12-29

### 20. Recorded the Harvey decision, committed and pushed

- **Action:** Added D13 (Harvey not used) to `docs/decisions.md`. Committed all pending changes (the 28% correction, D12, the pilot step, the power script and tests, D13) and pushed every local commit to `origin/main` on GitHub.
- **Why:** The owner decided to skip Harvey, and asked to document, commit and push everything else. This is the first push. Until now the work existed only on this computer, and I had asked before pushing because it makes the work public.
- **Result:** See the commit list in git history. Tests passed before the commit (22 passed).

### 21. Built a shared code skeleton before starting parallel agents

- **Action:** Created the package `src/suits_of_armor/` with empty subpackages (secretary, paralegal, associates, partner, review, scoring, maud), `config.py` (paths, SEC rate limit, User-Agent from env, cost cap), `store.py` (DuckDB with the `raw_filings` table: append-only, duplicate documents skipped), `tests/test_store.py`, and a GitHub Actions workflow that runs pytest on push and pull request. Moved SciPy to a runtime dependency and added DuckDB, httpx, NumPy and Pydantic.
- **Why:** The owner asked for many agents working at once. If each agent built its own config, storage and dependency list, their work would collide when merged. One shared base, with each agent owning separate files, lets them work in parallel and merge cleanly. Dependencies are added now for the same reason: two agents editing `pyproject.toml` and `uv.lock` at once would conflict. The CI workflow has no schedule, so it never runs on its own; the weekly job comes later.
- **Result:** 24 tests pass.

### 22. Downloaded MAUD once to a shared, gitignored folder

- **Action:** Downloaded `data.zip` from github.com/TheAtticusProject/maud into `data/external/maud/` (gitignored) and extracted it there. SHA-256 of the zip: `75af5a33d038e9254864f043da38072490ffe11e8488d58d0a2dd39c8f554519`. 32,893,590 bytes. 152 contract text files, plus `MAUD_train/dev/test.csv` and `raw/main.csv`, `raw/abridged.csv`, `raw/counterfactual.csv`.
- **Why:** Two agents need MAUD. One download avoids duplicate work and guarantees both read the same bytes. The hash lets anyone confirm they have the same file. The folder is gitignored because it holds full contract text (CLAUDE.md rule 10).
- **Result:** 152 contract files confirmed, matching the kickoff's count of contract texts.

### 23. Split the code work across six parallel agents

- **Action:** Started six agents at once, each in its own git worktree (a separate copy of the repo on its own branch), each owning separate files:
  1. MAUD mapping (milestone 2): `src/suits_of_armor/maud/`.
  2. Secretary, the EDGAR client and candidate log (milestone 3 code only, no live requests): `src/suits_of_armor/secretary/`.
  3. Record schemas, the code quote check and the loud checks: `schemas.py`, `quotes.py`, `checks.py`.
  4. Statistics and matching: the D6 permutation test and bootstrap, the Clopper-Pearson interval for the pilot, and the D5 matching rule: `src/suits_of_armor/scoring/`.
  5. Fact checks for the D11 list: `docs/fact_checks.md`.
  6. Paralegal section finder, plain search code with no model: `src/suits_of_armor/paralegal/`.
- **Why:** These pieces do not depend on each other's code, so they can be built at the same time. Separate worktrees stop agents from overwriting each other. No agent edits the shared docs (`decisions.md`, `worklog.md`, `PLAN.md`); each reports its actions and proposed decisions, and I merge them into the docs. That keeps one consistent record. Excluded for now: the associates and senior partner, which call a paid model (D10 needs the owner's approval first), and the review tool, which depends on the schemas from agent 3. No agent calls SEC EDGAR live, because that needs `SEC_USER_AGENT` with the owner's email, which has not been provided.
- **Result:** All six worktrees actually started at c960630, the commit before the skeleton, not at 65f6032 as I told them. The code agents noticed and fast-forwarded to 65f6032 before starting; no work was lost. Each agent's result is in steps 24 to 29.

### 24. Merged agent 4: statistics and matching

- **Action:** Reviewed the code (in particular the within-set shuffle in `permutation_distribution`), then merged branch `worktree-agent-ade64b39a12853e23` with a merge commit. Also added `.claude/worktrees/` to `.gitignore`.
- **Why:** The review was to confirm the permutation test shuffles the defense label only within each matched set, as D6 requires. It does: each permutation picks, per set, which deal is called the defense deal. A merge commit (not a fast-forward) keeps each agent's work visible as one unit in the history. The worktree folders sit inside the repo and would otherwise show up as untracked files.
- **Result:** 53 tests passed. The agent's proposed choices are D16.

### 25. Merged agent 5: fact checks

- **Action:** Merged branch `worktree-agent-adaa28378315a8e97` (`docs/fact_checks.md`). Checked it for em dashes.
- **Why:** Every fact must be checked before the README uses it (kickoff section 11).
- **Result:** Nearly all facts verified at primary sources. Corrections: the 2022 efforts clause is section 5.7, not 5.9; the exact FTC date is secondary only. Recorded in D11. **One process issue:** agent 5 fetched four SEC pages with `curl` using a generic User-Agent with no contact details. The SEC asks automated clients to identify themselves with contact details, and our own rule (D1) is to use `SEC_USER_AGENT`. It was a handful of requests and caused no errors, but it did not follow our rule. Future SEC requests go only through the Secretary client, which refuses to run without `SEC_USER_AGENT`.

### 26. Merged agent 3: schema, quote check, loud checks

- **Action:** Reviewed `quotes.py` (normalization and the map back to original offsets), then merged branch `worktree-agent-acfd35969aa2b4d6b`.
- **Why:** The quote check is the core safeguard of the project ("code, not a model, checks quotes"), so it got a direct review.
- **Result:** 120 tests passed. Proposed choices are D15. The agent briefly created a file outside its assigned set (`tests/conftest.py`) and removed it before committing.

### 27. Merged agent 2: Secretary

- **Action:** Reviewed the rate limiter, then merged branch `worktree-agent-ab52e210d1cba975a`.
- **Why:** The rate limit protects us from being blocked by the SEC, so I checked that calls are spaced at least 0.2 seconds apart and cannot burst. They are.
- **Result:** 179 tests passed. Proposed choices are D14. The EDGAR formats were coded from documentation and tested on fakes only; they need a short live check once `SEC_USER_AGENT` is set. Amendment discovery is not wired into the locator yet.

### 28. Merged agent 1: MAUD mapping (milestone 2)

- **Action:** Checked that `data/derived/maud_mapping.csv` contains no contract text (it holds file names, match evidence and labels), merged branch `worktree-agent-ac5460e3fb8833f6d`, and ran the MAUD tests on the real files.
- **Why:** CLAUDE.md rule 10 forbids committing full contract text. The real-data tests are skipped in CI (MAUD is not in the repo), so I ran them locally.
- **Result:** 186 passed and 13 skipped in the normal run. 19 passed and 1 skipped with MAUD data (the skipped one is the optional 2-minute full remap, which the agent ran and which reproduced the CSV exactly). The 153 rows vs 152 files gap is explained (D8). All three trap facts are confirmed, plus a new one: the Cubic amendment also moves the Outside Date. Proposed choices are D8a to D8c.

### 29. Merged agent 6: Paralegal section finder

- **Action:** Merged branch `worktree-agent-a205c34f8b4c825bb` and ran all tests.
- **Why:** Last of the six agents. Its section finder will feed the associates in milestone 5.
- **Result:** 212 passed, 16 skipped (the skips are tests that need the MAUD files, which CI does not have). Proposed choices are D17.

### 30. Confirmed the Cubic amendment finding myself

- **Action:** Agent 6 reported that the Cubic amendment swaps "Antitrust Failure" for "Regulatory Failure". I read `contract_41.txt` directly: the amendment text (section 1.3(c)), the new "Regulatory Failure" and "Select Regulatory Laws" definitions, the "Investment Screening Laws" definition, and the original "Antitrust Failure" definition.
- **Why:** This changes the expected answer for two of the kickoff's three named traps. A claim from an agent is not enough to change a test the owner specified, so I checked the text first.
- **Result:** Confirmed. After the amendment, the Cubic buyer fee is tied to foreign investment screening laws, not antitrust. Under D2.1 and D2.3, the amended answer would be `buyer_fee_other_triggers_only`. Written up as D18 for the owner to decide. I did not change any test or code, because the traps came from the owner.

### 31. Committed the merged work locally

- **Action:** Committed the docs. Did not push the code.
- **Why:** The owner approved pushing the earlier docs, not the new code. The owner asked to stop for approval at the end of each milestone, and milestone 2 is now complete.
- **Result:** Local `main` is ahead of GitHub by the skeleton, six agent merges and the doc updates.

### 32. Pushed the 18 local commits

- **Action:** `git push origin main`.
- **Why:** The owner approved it.
- **Result:** GitHub matched local `main` at 5ecb664. GitHub Actions ran the tests on that push and passed.

### 33. Audited all work since the last review (owner's checklist)

- **Action:** Reviewed every file changed in `c960630..5ecb664` (66 files). Searched for TODOs, placeholders, debug prints, skip markers, swallowed errors and tautological assertions. Ran the full suite with the MAUD data and the slow remap, so no test was skipped. Ran a linter (ruff) and a type checker (mypy) one-off, because neither is configured in the project. Checked the places where modules from different agents meet: the schema's label values against the statistics code, and the text readers in the Secretary and the Paralegal.
- **Why:** The owner asked for a review that does not trust earlier summaries, including my own. Running the skipped tests matters because CI cannot run them (MAUD is not in the repo).
- **Result:**
  - Tests: 228 of 228 passed with MAUD data, 0 skipped, in 4 minutes 14 seconds.
  - No TODOs or unfinished logic. "PLACEHOLDER" appears only in test data and is labeled as such. `print` appears only in command-line entry points. The only `pass` in an exception handler (`secretary/http.py`) is a documented fallback.
  - Type check: 3 errors, all type annotations, not behavior. Fixed (step 34).
  - Lint: 37 style findings, no bugs. Most are auto-fixable modern-syntax suggestions. One (B023 in `scoring/matching.py`) flags a loop variable inside a helper function; it is safe because the helper is called within the same loop step. Not changed, because no lint rules are configured and mass reformatting would touch every agent's files. Recommendation: add a ruff configuration as a separate change.
  - Interfaces: the schema's label values (`StrEnum`) work directly with the statistics code. Gap found: the Paralegal reads files strictly as UTF-8 plain text, while EDGAR serves HTML that may be cp1252. A conversion step (HTML to stored text, with its own hash) is needed before the pipeline runs on EDGAR filings. Not a regression, because nothing connects them yet.
  - Mistakes found in this round's own work: a weak assertion of the form `assert not A or B` in my first draft of `tests/test_traps.py` (fixed), and the Paralegal coverage command silently reporting "files: 0" when given a bad folder (fixed, step 37).

### 34. Fixed three type errors

- **Action:** Added a type annotation in `maud/mapping.py`, and renamed two reused match variables in `paralegal/sections.py` and `paralegal/definitions.py`.
- **Why:** mypy flagged them. None changed behavior: in `sections.py` the pattern ends with `$`, so it always matches, and in `definitions.py` the `None` case was already handled.
- **Result:** mypy reports no issues in 30 source files. Tests unchanged.

### 35. Implemented D18: the Cubic trap tests

- **Action:** Wrote an answer key, `tests/fixtures/traps/maud_trap_gold.json`, with three cases (Perspecta, Cubic as first signed, Cubic after Amendment No. 1). Each case gives the expected answer and 3 to 6 exact quotes that prove it, each tagged with where it must appear. Wrote `tests/test_traps.py` with the two tests the owner asked for, a test that checks every quote against the contract text, and tests that need no data. Updated the schema fixtures (`tests/test_schemas.py`) and one check test (`tests/test_checks.py`) so the amended Cubic fee sits in `buyer_fee_other_usd`.
- **Why:** The owner chose option 2 in D18. Reviewing it as a dataset reviewer would: a label is only as good as its evidence. A test that checks only the expected label can pass even when the label is wrong. Tying each label to quotes that code must find in the right part of the contract makes a misread key fail its own test.
- **Result:** All trap tests pass on the real text. While building them I found that the amendment moves the Outside Date to July 31, 2021 but lets the Company extend it back to November 7, 2021. My earlier note in D11 had left out the extension; corrected.

### 36. Fixed a Paralegal bug found by the trap tests

- **Action:** The trap tests failed. The Cubic quotes for the fee amount and "Investment Screening Laws" were in Annex I, which the Paralegal labeled an attachment and whose definitions it ignored. Its page footers ("Annex I-3" to "Annex I-17") had also been read as 15 separate attachments. I changed `paralegal/sections.py` to merge page-footer labels into one block and to mark an annex as a definitions annex when its heading says so and the main agreement points to it. I changed `paralegal/definitions.py` to include definitions annexes. First version missed contract 114, whose pointer reads "meanings ascribed thereto in Annex A" rather than "defined in", so I widened the pointer to "defin" or "meaning". Added two unit tests.
- **Why:** The kickoff says answers are often split across a definitions annex. Skipping it means missing fee amounts and defined triggers. Requiring both a heading and a pointer keeps exhibits with their own definitions (a charter, a partnership agreement) out.
- **Result:** 34 of 152 MAUD contracts (22%) have a definitions annex; all were being skipped before. Every annex whose heading says "definitions" is now detected. Recorded in D17e.

### 37. Made the Paralegal coverage command fail loudly

- **Action:** `python -m suits_of_armor.paralegal.coverage` now exits with an error on a missing argument, a flag, or a folder with no contract files.
- **Why:** Checking the README's commands, I ran it with `--help` and it printed "files: 0" as if the run had succeeded. A silent empty result is the kind of failure this project is built to prevent.
- **Result:** Both bad inputs now exit with code 1 and a clear message.

### 38. Rewrote the README

- **Action:** Rewrote `README.md` in the owner's requested order: where the idea came from, problem, question, data, methods, solution, limitations, results, plus quickstart and related work. Each section gives the reasoning and why other approaches were not taken, with one-line analogies where the idea could be confusing.
- **Why:** The owner asked for a README that anyone can follow and that makes a strong, honest case to recruiters. Strength here comes from rigor, so every number in it is verified (fact checks, D8, D11, D12) or labeled as an assumption, and it states plainly that the headline finding does not exist yet.
- **Result:** No character names, firm names, images or quotes from the show (CLAUDE.md rule 12). No em dashes.

### 39. Final checks before committing

- **Action:** Reran the complete suite with the MAUD data and the full remap, reran the Paralegal coverage on all 152 MAUD files, and reran mypy.
- **Why:** The trap tests and the annex fix changed code after the first audit run, so the earlier numbers no longer proved anything.
- **Result:** 245 passed, 0 skipped (4 minutes). Without MAUD data, as CI runs: 224 passed, 21 skipped. Coverage unchanged where expected: efforts 152, termination 151, fee 150, definitions 152 (misses: contract 53 has no numbered sections, contract 88 is truncated, contract 30 calls its fee only "the Fee"). mypy: no issues. Committed locally; not pushed, pending the owner's review.

### 40. Pushed the audit commit

- **Action:** `git push origin main` (5ecb664..c9f504b), approved by the owner.
- **Result:** GitHub matches local `main`.

### 41. Added a linter (ruff) and the type checker (mypy) to the project and to CI

- **Action:** Added `ruff` and `mypy` to the dev dependencies, with settings in `pyproject.toml`. Rules chosen: E and W (style errors), F (real bugs such as unused or undefined names), I (import order), B (likely bugs), UP (modern Python 3.12 syntax), SIM (simpler code). Line length 110. Fixed every finding, then added "Lint" and "Type check" steps before the tests in `.github/workflows/tests.yml`.
- **Why:** The owner asked for it after the audit (step 33) found the project had no linter. Running both in CI means a style or type problem blocks a push the same way a failing test does. Rule set and line length are Claude's judgment: these catch bugs without forcing a reformat of every file.
- **What changed in the code, and why each is safe:**
  - Six `zip()` calls now say `strict=True`, so a length mismatch raises an error instead of silently dropping items. The one in `maud/data.py` would catch a malformed MAUD row; the full MAUD tests still pass, so no row is malformed. One test compared each item with the next, so it now uses `itertools.pairwise`.
  - Three Secretary enums moved from `(str, Enum)` to `StrEnum`, which the schema already uses. Comparisons and stored values are unchanged; only `str()` now gives the value ("kept") instead of "Status.KEPT", which is what the candidate log summary already assumed.
  - In `scoring/matching.py`, the helper inside the matching loop now binds the current defense deal explicitly. It was already correct (the helper is used within the same loop step), but the explicit binding removes any doubt.
  - Long lines were wrapped and one nested `if` was combined.
  - **A mistake caught:** ruff's automatic fix merged three readable `if` branches in `secretary/locator.py` into one 273-character condition. Behavior was the same but it was unreadable. Rewrote it as a short loop over (forms, window) pairs with the same behavior.
  - Rule UP046 (new generic class syntax) is turned off with a reason: pydantic generic models keep the `Generic[T]` form.
- **Not done:** `ruff format` would reformat 33 files. Skipped, because a mass reformat buries real changes in history. It can be a separate, format-only commit if the owner wants it.
- **Result:** ruff: all checks passed. mypy: no issues in 30 source files. Tests: 224 passed, 21 skipped without MAUD; the MAUD mapping, trap and section tests also pass with MAUD.
