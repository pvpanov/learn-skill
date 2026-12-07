# Learn: maintaining the lane (feedback, calendar, scripts)

Read after the slot and at every prep. During a slot, `SKILL.md` ("Feedback on this skill") limits the first rule below: record at once, change at once only what takes a minute or two, and repair the rest in the background or after the slot. Moved unchanged from `SKILL.md` on 2026-11-16.

Sections cited by name: Start, Rules, Session shape, Close and Machine are in `SKILL.md`; "Prepare" is `prepare.md`; "What an explanation block has to do" and the question standard are in `authoring.md`; "Checks go on a page", "Text written during a session" and "One box per sub-question" are in `pages.md`; "Feedback on this skill", "Calendar" and "Scripts" are in `maintenance.md`.

## Feedback on this skill

- **Act on it unprompted, in the same turn.** Any criticism of how you teach counts as feedback, whether or not
  it is labelled "learn feedback". Record it with `feedback add "<text>" --rule <slug>` (slugs: `feedback
  rules`), make the change, and tell the owner in one line what changed (they can revert it). Don't wait to be
  asked, and don't park clear feedback for a later session.
- **A complaint gets a replacement decision, not another appended rule:**
  1. Capture the rejected artifact (save the page or fragment as it stood) and the owner's exact words.
  2. Classify the failure: **functionality** (something on the page did not work), **correctness** (something
     was wrong), **learner fit** (trivial, padded, pitched wrong, under-determined) or **preference**.
  3. Amend the owner of that kind of failure: a script or template for functionality; the factual audit, the key
     comparison or the evidence for correctness; the reader's prompt for learner fit; `profile.md` for
     preference. Add a regression case that discriminates: a selftest case for a script; for learner fit, a page
     in `scripts/tests/lane-fixtures/` with its intended defect in `expected.json`, then
     `test_student.py --fixtures --only <name>`.
  4. Remove any rule the change supersedes or contradicts. Do not turn the complaint into a format law (a word
     limit, a quota, a required sentence): that is how this lane produced essays and then filler.
  5. `feedback resolve <id> --change "<what changed>"` records the change and leaves the row **awaiting the
     owner**. It closes only on the owner's own words after they used the changed thing:
     `feedback accept <id> --quote "<their words>"`, or `feedback reopen <id> --quote "..."` when it did not
     hold. Never record acceptance on the owner's behalf; silence, a passing script and a reviewer's CLEAR are
     not acceptance.
- **Every lane fix is for all learning** (owner, 2026-11-14: "i hope the meta-learning fixes that you're making
  are for all learning (not just this particular course)"). The change goes into the shared skill, scripts or
  templates, holds for every topic type, and is checked against at least two topics of different type before it
  is reported. Patching the page that exposed the problem is not a fix.
- **A repeat must name its check** (owner, 2026-11-09: "don't just patch this particular piece - you need to
  repair the lane too"). When `add` prints `REPEAT of fNNN`, the earlier fix failed: `feedback resolve` then needs
  `--check "<script that now enforces it>"` (the script must exist), or `--no-check-possible "<why>"` for tone
  or judgement, which also goes on `SESSION_CHECKLIST` in `learn.py` so `status` prints it every session.
  `references/recurring-feedback.md` is the ledger: one row per rule, with the times given, the current
  enforcement and the gap. Update it with every change.
- **Continuously, without blocking the chat** (owner, 2026-11-09: "continuous response to feedback needs to
  happen. you can background a repairing job"). During a live session, a fix that takes more than a minute or
  two goes to a background agent and the session continues; say in one line that it is running, and in one
  line when it lands.
- **The queue drains on a schedule, not on memory** (owner, 2026-11-15: "do you have a mechanism to drain the
  feedback?", "should be a recurring mechanism"; rows had sat open for a week and 24 changes were never put to
  the owner). Three fixed points:
  1. **Every prep:** `feedback triage` lists open rows oldest first; a row open more than 3 days is OVERDUE
     (`status`, `prep-check` and `ready-check` warn, never fail). Each ends as a change (`feedback resolve`; a
     row an earlier change already covers is resolved naming that change), a pointer to the lane that owns it
     (`feedback handoff ID --to <lane>`), or one question for the owner.
  2. **Every session close:** `feedback confirm --topic <slug>` lists the changes awaiting the owner on that
     topic. If the session used any of them, ask once, as one batched line ("these changed: hold / didn't hold /
     not used yet"), after the learning is done; record the owner's words with `feedback accept|reopen ID [ID
     ...] --quote`. Never ask mid-slot (f090).
  3. **Weekly (Sunday ai-hub check-in):** the check-in reads `feedback queue --json` and raises an item when
     rows are overdue or a change has waited more than 7 days, so the queue is put to the owner even in weeks
     with no session. `checkin` skill: that item is answered with `feedback confirm` and `triage`.
- Only feedback that is ambiguous, or that conflicts with an earlier owner decision, waits: ask
  one question, then apply.
- Log your own friction too, such as a broken script, rules that clash or an exercise that misfired,
  with `--source tutor`, and fix it the same way when the fix is clear.
- Feedback about the owner (how they learn) goes in `profile.md`; feedback about the process goes in
  the skill.
- When you ask another model (Astra, Fable) to review the tutoring, save the prompt and its verdict
  as `tutor-reviews/<date>-<reviewer>.md` and summarise the resulting rule changes in
  `references/design-notes.md`. Nothing about the owner's feedback lives only in chat.

## Calendar (per-topic events)

**Off (owner, 2026-11-09): no calendar events for learning.** Don't run `plan` or create/update events; all
learning events were deleted. A day has a rough agenda and sessions "happen when they happen": at start, check the
time and offer options that fit.

`learn.py plan` and `cal record|forget` still exist and are tested, but nothing in a session calls them while
this is off. If the owner turns events back on, the old procedure is in git history (SKILL.md before 2026-11-09): one event
per booked session in the `slots.json` slots, due-review *counts* only (never prompts), synced through the
Google Calendar connector.

## Scripts

| Script | Use |
| --- | --- |
| `learn.py` | State: `init`, `status`, `topic`, `review` (`result --retry` for repairs; `add|edit --target` names the word a `vocab` item is after), `prep-check` (includes the word-prompt check: an active `vocab` item fails with no target, a prompt that contains its target, or a prompt with no forcing form; and, for a topic with `coverage.md`, the coverage and theme checks), `coverage` (a topic's coverage ledger: rows owed, most overdue first; `--done ID …` stamps the rows a session did, `--theme ID` starts the next theme; `--pick` draws the session's main activity by lot among the outcome rows, weighted by how overdue each is, kept in `picks.jsonl`, `--repick "why"` draws again; with `Pick-from` / `Mix-from` in the ledger head `prep-check` holds the key to the draw (`Picked:`) and to a `Mix:` count of its minutes by kind of work; `selftest_coverage`), `ready-check` (page sessions, every topic type: functional checks + the independent reader's last round on the page as it stands + its key comparison; source-based sessions, `topic next --mode source` and the default for concept topics: the brief and key checks, no page and no reader round), `feedback` (`add`, `tag`, `rules`, `list`, `resolve` = changed and awaiting the owner, `accept|reopen ID [ID ...] --quote`, drain: `triage`, `handoff --to`, `confirm`, `queue --json`), `plan`/`cal` (calendar, off), `selftest` (includes pinned doc numbers, `DOC_PINS`). `stamp` is retired (no-op). Stdlib only. |
| `check_page.py` | Functional pre-publish check of a study page: inline and local `<script src>` scripts parse (`node --check`) with no raw U+2028/2029/FEFF/200B-200F/NUL or control characters; a missing local src fails; unique `textarea[data-q]`; answer boxes need a submit script; the page must not send the owner to a comment thread for a verdict; warns on one `.box.q` with several loose textareas. Runs `check_explanations.py` (mechanical) too; `--review [--evidence FILE]` adds its factual audit. Prints the `files` map to publish. It does not judge questions. `--assets DIR` (default `assets/`). Stdlib only; `--selftest`. |
| `check_explanations.py` | `data-explain` blocks, functional only: an `.box.ask` with `data-q="Ask: ..."` directly after each block; a check question (`.box.q` or a non-Ask `textarea[data-q]`) before the next block or the end of the section; no empty or nested block, no empty `<figure>`, no display formula outside a marked block (or `.box.q`); a `concept` or `paper` page with blocks needs one drawn figure somewhere. Prints word, formula and figure counts per block as `INFO` (never a failure). `--review [--evidence FILE] [--only ID,ID]` sends each block to `ai ask ds` as a factual audit (discrepancies with evidence, UNVERIFIED claims; no teaching verdict); `--audit <file>` runs the same audit on any text, such as a verdict written in session. `--calibrate [--runs N]` measures the audit on labelled fixtures (`tests/explain-fixtures/`; the labels stay in the script, the model sees neutral names). Stdlib only; `--selftest`. |
| `test_student.py` | The independent reader and the key comparison (Prepare step 5.3), for every topic type. Round: sends the page alone (scripts stripped; no key, no checklist) plus a one-line learner description and optional session notes to a fresh model context (`--model`, default `astra`) that reads every section and fold, answers every question (determined or not, two admissible cases when not; per box a `DECODE <box>: none | [same-answer] ... | [changes-answer] ...` and an `EFFORT <box>: material | decoding | trivial` line written before solving, and one `IMPORTED-GIVENS <box>: none | <list>` line for what the answer needs and the stem does not state), applies a deletion test and lists BLOCKING and MINOR objections; appended with the page fingerprint and the `IMPORTED: n` and `DECODE-BLOCKED: n` counts to `--out`. Exit 0 only with BLOCKING 0, IMPORTED 0, DECODE-BLOCKED 0 (EFFORT `trivial` does not count), every line present for every box, and a calibrated reader. `--key <key excerpt>` adds a second fresh context that compares the recorded answers with the key and returns CLEAR or BLOCKED per question (`KEY-BLOCKED: n`); `--compare` reruns only that on the last round. Refuses a `--learner`/`--notes` text that exempts part of the page, personal details in anything it sends, a `*.tutor-only.md` key, and a key excerpt with a section that has no `Checks:` line. `--fixtures [--runs N] [--only NAME]` runs the reader on `tests/lane-fixtures/`, reports per page whether it did what `expected.json` asks, and records that in `calibration.json` with the prompt's hash (`calibration_status()`: read by ready-check); `--judge <dir>` re-judges saved replies. `--fingerprint`, `--key-hash`, `--content <page>`; `--selftest`. |
| `render_check.py` | Loads a study page in headless Chrome with a fake `window.claude` and confirms one shared Submit button per `textarea[data-q]`, no script errors, and that every figure in an explanation block actually draws (folds opened; at least 120×40 px, an SVG with marks, a loaded `<img>`). It does not see label collisions: look at a screenshot. Run by `learn.py ready-check`; `--selftest`. |
| `check_cards.py` | Reads a dump of a db-driven page's `items` collection (`ArtifactData list` with `out_dir`) and FAILs every card the Submit fork left wrong: an answer or a fix with no `rounds`/`fb` on the card, `fb` without `fb.ok`, more hints than the card's `tutor.maxHints` (any hint where `tutor.rewrite` is false), an unanswered Ask question or quick check; lists the self-graded choice cards. Run by the main session on every `artifact-auto-react` notice. `--selftest`. (f114, f117, f124, f135) |
| `serve_page.py` | Local `127.0.0.1` HTTP study-page server, reactive submission waiter (`wait`) and inline verdict writer (`verdict`) for non-Claude harnesses (`agy`, Codex, pi). `submit-to-tutor.js` auto-detects `/__tutor/state`, posts Submits to `<page>.submissions.jsonl`, and streams `<page>.verdicts.json` under each box via SSE + poll while leaving `window.claude` untouched on `claude.ai`. Stdlib only; `--selftest`. |
| `midi_compare.py` | Compare a piano take with a reference `.mid`: wrong, missed and extra notes, hesitations, tempo drift, worst bars. Stdlib only; `--selftest`. |
| `midi_capture.py` | Record a take from the silent piano's MIDI out. Needs `mido` and `python-rtmidi`; unverified until the piano is connected. |

Assets (`<this skill>/assets/`, owner 2026-11-09): `submit-to-tutor.js` (the shared per-answer Submit; published
as a supporting file) and `page-skeleton.html` (tokens, dark mode, 16px gutter, review box, `.part` boxes).
