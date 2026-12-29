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
