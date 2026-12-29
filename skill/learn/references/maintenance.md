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
     owner**. It is accepted only on the owner's own words after they used the changed thing:
     `feedback accept <id> --quote "<their words>"`, or `feedback reopen <id> --quote "..."` when it did not
     hold. Never record acceptance on the owner's behalf; silence, a passing script and a reviewer's CLEAR are
     not acceptance. A row the owner has not spoken about is **held**, not accepted, once the change has stood
     for 2 logged sessions on a topic of the same type with no new row under its rule ("The queue drains", point 2).
- **Every failure that reached the owner names the gate it got past** (owner, 2026-12-10, f151: "overall need a
  system for filing this kind of general teaching failures to improve the learning lane overall"; the queue
  existed, but nothing recorded where a failure slipped through, and no fix was ever measured). `feedback add
  ... --escaped "<gate>"`, or `feedback tag ID --escaped "<gate>"` later: a script, the reader, the key
  comparison, a rule applied by hand, or `none: <why nothing looks at this>`. `feedback resolve` refuses an
  owner row without it, and refuses a change that does not mention that gate: the fix goes where the failure
  got through, not beside it.
- **A check is judged by what it caught and what got past it.** A row filed under a rule after one of the
  rule's checks existed is a miss for that check (`add` prints "check of fNNN did not catch fMMM"). When a check
  stops something in prep, record it: `feedback caught <row id of the check> --note "<what, where>"`.
  `feedback rules` shows each check with caught / got past; one that has been got past and never recorded
  catching anything is marked REPLACE, and `resolve --check` under that rule then needs `--replaces ID [ID
  ...]` (the old entry is retired) or `--extends "<why none of them is the one that failed here>"`. That is
  the stop on a rule growing a fourteenth check beside thirteen that did not work (`question-standard`, f150).
- **The owner can read the queue:** `feedback report` writes `feedback-report.html` in the learning home (plain
  HTML, no server): rules by count with their last occurrence, each check with whether it has ever caught
  anything, the gate each failure got past, open rows, repeats after a check existed, rows on watch, held and
  accepted rows. Every row is general; its topic appears only as "seen on". Rewrite it at each close and give
  the owner its `file:///` URI when they ask how the lane is doing.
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
     topic. Ask once, about a specific change, only when the session actually used it and its effect is
     uncertain (pilot design, 2026-12-12: no close-of-session process review and no per-fix confirmations),
     after the learning is done; record the owner's words with `feedback accept|reopen ID [ID ...] --quote`.
     Silence is not acceptance. Never ask mid-slot (f090).
     **Held** (owner, 2026-12-10; asked whether a row should close on its own after a number of sessions
     without a repeat instead of waiting for their words, with the tutor recommending yes: "do your
     recommendation"; 76 rows were awaiting, 1 accepted): a row in `awaiting-owner` becomes `held` once 2
     sessions on a topic of the same type (`concept`, `paper`, `practical`) have been logged after its change
     (`### <date>` headings in that type's `log.md`; sittings are not counted) and no new row has been filed under
     its rule since. The sweep runs in every `feedback` command
     and in `status`. `held` is not `accepted`: acceptance is still only the owner's quoted words, and `accept`
     and `reopen` work on a held row. A new row under the rule puts its held rows back to `awaiting-owner`
     (`hold_broken`), and `confirm` then lists them with "the rule came back". `confirm` therefore shows only
     changes still inside the 2-session same-type window or contradicted since.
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

## Pilot

The joint design of 12 December 2026 (Codex and Fable, approved by the owner), counted from the day it is
adopted (existing review records, ledgers and counts carry over unchanged), replaces the before / during /
close guidance in `SKILL.md` and the references, and the scripts enforce its parts together, so no failing check
is ignored to run it.

- **Scope.** The next **two technical and four Dutch main sittings**, in whatever order they occur. A technical
  one starts from an older technical idea already on record, and uses a later changed case when a real gap
  occurs. Partial or interrupted sittings are counted too, in the log, so they cannot drop out. No extra
  lessons are booked; a blocked skill is recorded as missing and the next feasible sample is used. No new
  learner forms. The examples printed in the design are exposed: the pilot uses unseen material.
- **Records:** only what exists: the decision lines in `log.md` (Close), the review records and `coverage.md`.
  No new ledger, rating scale or dashboard; no banks of variants, second scheduler or extra model panels.
- **At the end, four questions answered from the log:**
  1. *Was independent work reached?* First attempts, tutor-supplied solutions and unreached tasks, counted
     separately. Two main tasks lost to time means the lead-in is shortened before another run. Stops the owner
     asked for are kept apart.
  2. *Did the result change teaching?* A case where the tutor supplied a missing prerequisite, changed the next
     task or skipped material on evidence. If no separate cold opener changed a decision, the standing opener is
     dropped and later use embedded only where it fits.
  3. *What held after a gap?* The earlier answer next to the later changed case, with dates, assistance and
     reasoning; for Dutch, which first samples exist and what they show. A missing comparison stays unknown; a
     comparable task is repeated later before improvement is claimed.
  4. *What did it cost?* Time to the first substantial answer, lost feedback, repair time and prep effort,
     against comparable earlier sittings where timestamps allow; missing timings stay unknown. If prep grew, the
     least useful new step goes. A cue that earned independent credit, or a delivery fault that earned a failure,
     is corrected at once (`review result --correct`, `review ungraded`).
- **It is a feasibility pilot:** report actual cases and counts. Six sittings cannot show that the approach
  caused better retention or that any component earned a gain.
- **Acceptance replays** (run before live use, in disposable state: `learn.py selftest`, `test_student.py
  --selftest`): run-date selection and a stale booking, real boxes and omitted or invented selections, the review
  cap, a duplicate Submit, a retry that keeps the first answer, an ungraded or corrected grade restoring the
  schedule, an unanswered item keeping its date, a miss on one word leaving the others alone, combined-item
  supersession with its history, the baseline draw with an unavailable microphone, the KNOWN check, and record
  snapshots compared before and after. That the page delivers a hint and a verdict before a timed sample is
  checked in the session itself (`pages.md`).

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
| `learn.py` | State: `init`, `status` (a booking whose date has passed is a stale booking, rechecked against today's queue; per topic a `queue:` line with the due count, oldest date and planned minutes, and the baseline samples done, missing and blocked), `topic`, `review` (`result` grades one first attempt per item and day and refuses a second, a repeated Submit; grades only an active item that is due and was not met in the last 2 days; `--retry` records a repair, `--correct "why"` replaces today's grade from the schedule saved with it (retirement included); `ungraded ID --why` records no grade, keeps the date and undoes a grade made today, `--exposed` when the page gave the answer (counts as a meeting); reasons need words; a superseded item refuses grades, edits and defers; `review` writes hold `reviews.jsonl.lock`, released on exit, a stale one cleared; `supersede ID --why` closes a combined item with its history, and `add --supersedes ID` adds its parts, scheduled fresh; `add` refuses a `vocab` item with more than one target, and while more than one review block is due an item without `--error`; `edit --target` keeps one target and never changes a practised item's word; `add|edit --target` names the word a `vocab` item is after; `list --due --date D --budget MIN` prints the selection in the pilot's order and its `Reviews:` line), `prep-check` (`--run-date D`: the key's `Reviews:` line, one per key or per last `## Run` section, against the queue on the day the session runs, each selected item an active due item of the topic with one enabled answer box of its own (a db card only from its export in `prep/<date>.cards/`), a box only for a selected item, the minutes within the ledger's `Review-minutes`, unless `Review-cap-skip:`; due items not selected are listed and keep their dates; a legacy `mode: source` booking fails; includes the word-prompt check: an active `vocab` item fails with no target, a prompt that contains its target, or a prompt with no forcing form; and, for a topic with `coverage.md`, the coverage and theme checks), `coverage` (a topic's coverage ledger: rows owed, most overdue first; `--done ID …` stamps the rows a session did (a baseline row needs `--evidence` of an attempt, written under the ledger's `## Baseline samples`, dated no earlier than its draw and not in the future; a sampled row keeps its first sample and a `Baseline-blocked` row is refused), `--theme ID` starts the next theme; from the ledger's `Baseline-from`, `--pick` draws a baseline sample without replacement among the feasible missing rows, and a `--repick` that day excludes the earlier draw (all feasible rows repicked stops the draw instead of falling back); `--pick` draws the session's main activity by lot among the outcome rows, weighted by how overdue each is, kept in `picks.jsonl`, `--repick "why"` draws again; with `Pick-from` / `Mix-from` in the ledger head `prep-check` holds the key to the draw (`Picked:`) and to a `Mix:` count of its minutes by kind of work; `selftest_coverage`), `ready-check` (every topic type: functional checks + the independent reader's last round on the page as it stands + its key comparison, with its `KNOWN-CHECK` where the key's KNOWN cites the log; gate version 4 since 2026-12-12; the reading-brief mode with no page, `topic next --mode source`, was retired that day), `feedback` (`add [--escaped]`, `tag [--rule] [--escaped]`, `rules` = per rule each check with caught / got past and REPLACE flags, `caught ID --note`, `list`, `resolve` = changed and awaiting the owner (an owner row needs its escaped gate; `--replaces`/`--extends` when the rule has failed checks), `accept|reopen ID [ID ...] --quote`, `report` = the owner's HTML page, drain: `triage`, `handoff --to`, `confirm`, `queue --json`; the held sweep runs in each: held = 2 sessions logged after the change on a topic of the row's type with no repeat under the rule), `plan`/`cal` (calendar, off), `selftest` (includes pinned doc numbers, `DOC_PINS`, and `selftest_pilot`, the pilot's acceptance replays). `stamp` is retired (no-op). Stdlib only. Since 2026-12-10 prep-check fails an open question box with no `HINTS` block in the key or a hints file that differs from the key (f159), prep-check fails a key written from that day on without its `DESIGN:` block or a box's `Answer:` / `MISTAKE:` / `CONCLUSION:` lines (f158; one WARN on an older key), and ready-check fails on a demonstrated finding not overruled or one of the three questions left unanswered (typed rounds, f158; a round from before them is judged by its PURPOSE lines, f155), on an ARITHMETIC yes the key does not mark (f153), on hints the reader has not passed (f159) and on a named source passage not compared, with an unexplained LOST, or harder without a `HARDER-OVERRULED` line (f156); it warns with the list of answer boxes to re-read when a block changed after the round (f158). |
| `learn.py anki` | Opt-in per topic (`references/anki.md`): `enable SLUG --deck D --collection P [--python P] [--backup-dir D]` writes `$LEARN_HOME/anki.json` (own deck, not `Default`; an existing collection); `disable` (refused while items are in Anki); `check` (config, app closed, a probe of a copy); `seed [--file F] [--dry-run]` (cards for existing word items, splits, tutor-only; all or nothing, compare before write, idempotent); `push [--ids ...] [--dry-run]` (app closed, backups, write through `anki_bridge.py`, reopen and verify, then `status: anki`; a retry adopts a note by its guid; a dry run works on a copy); `pull` (cards and review logs from a copy into `topics/<slug>/anki-history.json`); `hard [--days N] [--top N]`; `list`; `unlink IDS|--all --why [--remove-notes] [--dry-run]` (rollback to the tutor queue, review log copied first). `review add|edit --answer/--extra/--front/--tutor-only`; `status` and `prep-check` carry the Anki lines. `selftest_anki` (fake bridge: failures before and after Anki's write, app open, note deleted, rollback, seed) and `selftest_anki_live` (a temporary real collection, skipped without Anki's Python; `LEARN_ANKI_PYTHON` overrides the path). |
| `anki_bridge.py` | Run by Anki's own Python: one JSON request, one JSON reply (`probe`, `push`, `pull`, `remove`; `test-create`/`test-answer` only in a folder holding `LEARN-ANKI-SELFTEST`). Collection API only, never an SQL write; refuses to create a collection, the `Default` deck and a note type with other fields. |
| `check_page.py` | Functional pre-publish check of a study page: inline and local `<script src>` scripts parse (`node --check`) with no raw U+2028/2029/FEFF/200B-200F/NUL or control characters; a missing local src fails; unique `textarea[data-q]`; answer boxes need a submit script; the page must not send the owner to a comment thread for a verdict; warns on one `.box.q` with several loose textareas. Runs `check_explanations.py` (mechanical) too; `--review [--evidence FILE]` adds its factual audit. Prints the `files` map to publish. It does not judge questions. `--assets DIR` (default `assets/`). Stdlib only; `--selftest`. Since 2026-12-10: FAILs an open question box with no `<p class="point">Point: ...</p>` line between the start of its box and its answer box (f153; not Ask or review boxes, `data-no-point`, or boxes with a verdict in `<page stem>.verdicts.json`), and WARNs on an open box whose stem runs past 40 words with no ask in its first sentence (f157; ready-check prints the warning). FAILs a fold that announces earlier, finished material and still holds answer boxes (f160). |
| `check_explanations.py` | `data-explain` blocks, functional only: margin comments on the page (`data-comments="on"` on the script tag) or, on older pages, an `.box.ask` with `data-q="Ask: ..."` directly after each block; a check question (`.box.q` or a non-Ask `textarea[data-q]`) before the next block or the end of the section; no empty or nested block, no empty `<figure>`, no display formula outside a marked block (or `.box.q`); a `concept` or `paper` page with blocks needs one drawn figure somewhere. Prints word, formula and figure counts per block as `INFO` (never a failure). `--review [--evidence FILE] [--only ID,ID]` sends each block to `ai ask ds` as a factual audit (discrepancies with evidence, UNVERIFIED claims; no teaching verdict); `--audit <file>` runs the same audit on any text, such as a verdict written in session. `--calibrate [--runs N]` measures the audit on labelled fixtures (`tests/explain-fixtures/`; the labels stay in the script, the model sees neutral names). Stdlib only; `--selftest`. |
| `test_student.py` | The independent reader and the key comparison (Prepare step 5 D), for every topic type. Round: sends the page alone (scripts stripped; no key, no checklist) plus a one-line learner description and optional session notes to a fresh model context (`--model`, default `astra`) that reads every section and fold, answers every question (determined or not, two admissible cases when not; per box a `DECODE <box>: none | [same-answer] ... | [changes-answer] ...` and an `EFFORT <box>: material | decoding | trivial` line written before solving, an `ARITHMETIC <box>: yes|no` line (f153; a yes fails unless the key holds `CALCULATION-IS-THE-POINT <box>: ...`), and per given its answer used one `GIVEN <box>: <value> [stem | page: <where> | assumed: <another value and its answer>]` line: everything not `[stem]` counts as imported), then answers three questions with findings or "none found" (`UNSUPPORTED`: the first fact the page had not supplied; `SHORTCUT`: a box that earns full credit without its idea, with the copied words or the substitution and the answer they earn; `WEAKEST-PART`: the weakest whole part and what removing it costs). A finding is `FINDING <KIND> [DEMONSTRATED|OPINION] <where>: ...` with a `REPLAY:` line; the script types it again (f158; in the first run with typed findings the reader marked 103 of 117 DEMONSTRATED): `TERM`, `OTHER` and `WEAKEST-PART` are opinions, `UNSUPPORTED`, `SHORTCUT` and `GIVEAWAY` are demonstrated only when their `<where>` names an answer box, and a replay under six words or a `SHORTCUT` on a box the key marks `CALCULATION-IS-THE-POINT` is an opinion. Appended to `--out` with the page fingerprint, `stem-hash` and `block-hash` lines and the counts `IMPORTED: n`, `DECODE-BLOCKED: n`, `ARITHMETIC: n`, `DEMONSTRATED: n`, `OPINION: n`, `QUESTIONS-MISSING: ...`. Exit 0 only with DEMONSTRATED 0, IMPORTED 0, DECODE-BLOCKED 0, no unmarked ARITHMETIC yes (EFFORT `trivial` and opinions do not count), every line present for every box, the three questions answered, and a calibrated reader. Reports from before 2026-12-10 (BLOCKING / MINOR objections, `IMPORTED-GIVENS`, `PURPOSE`, `OFF-TOPIC`, `PART-OVERRULED`) are still parsed and judged by their own lines. `--key <key excerpt>` adds a second fresh context that compares the recorded answers with the key and returns CLEAR or BLOCKED per question (`KEY-BLOCKED: n`); `--compare` reruns only that on the last round. Where the key's KNOWN quotes the log (`known_cite`: one entry, bullet with its continuation and child bullets, three words or more, no heading, quoted nowhere else), the key excerpt needs one `## KNOWN` section with `Claim:` (the DESIGN claim as written) and one `Evidence: task: ...; did: ...; help: ...` line (`known_excerpt_findings`; no other log text goes out; `help: none` refused when the entry records help), and the same comparison answers exactly one `KNOWN-CHECK: SUPPORTED|UNSUPPORTED <why>`: missing, mixed or UNSUPPORTED fails ready-check, with no overrule; the page then supplies the step (2026-12-12; `KEY_PROMPT` changed, `PROMPT` and so the calibration did not). Refuses a `--learner`/`--notes` text that exempts part of the page, personal details in anything it sends, a `*.tutor-only.md` key, and a key excerpt with a section that has no `Checks:` line. `--fixtures [--runs N] [--only NAME]` runs the reader on `tests/lane-fixtures/`, reports per page whether it did what `expected.json` asks, and records that in `calibration.json` with the prompt's hash (`calibration_status()`: read by ready-check); `--judge <dir>` re-judges saved replies. `--fingerprint`, `--key-hash`, `--content <page>`; `--selftest`. Each round also writes `stem-hash <box>: <hash>` per answer box; `--post-cap` refuses a page with a stem those lines do not cover, and `--stem "<box>" [--stem ...]` is the single reader call that covers it (`STEM-READ <box> <hash>: CLEAR|BLOCKED` under the last round; not a round; f150). The calculation-only box of f153 keeps its `ARITHMETIC` line (fixture page-11; asked as a `SHORTCUT` finding and as an `EFFORT` value on 2026-12-10, the reader did not find it) and the part with no stated question of f155 a `WEAKEST-PART` opinion (fixture page-12, expectation `weakest`, advisory); a changed prompt needs `--fixtures` again. A block edited after the round lists the answer boxes after it for a re-read (`reread_boxes`; `STEM-READ-AT <box> <page hash>` is written by `--stem` and clears a box; printed by `--post-cap`, a WARN in ready-check). Two more single reads under the last round, outside the cap: `--hints --key FILE` (f159: writes `<page stem>.hints.json` from the key's `HINTS <box>:` blocks, one to three each, and has the reader judge each hint and the ladder: `HINTS-READ <box> <hash>: OK|BLOCKED`) and `--source --key FILE` (f156: per `SOURCE-PASSAGE <block id>: <file> lines A-B [from "..." to "..."]` line of the key, the reader gets passage and part and reports `LOST` and `HARDER`: `SOURCE-COMPARED <block> <hash>: LOST n, HARDER yes|no`; `LOST-EXPLAINED <block>: <reason>`; `HARDER` is an opinion and `HARDER-OVERRULED <block>: <six words or more on what the extra difficulty buys this learner>` answers it; passages also come from the `SOURCE` lines of the key's `DESIGN:` block). `design_findings()` (run by `learn.py prep-check` on keys written from 2026-12-10, a WARN on older ones) checks that block and the per-box `Answer:`, `MISTAKE: <belief> => <answer it earns>`, `HINTS` and `CONCLUSION:` lines. |
| `render_check.py` | Loads a study page in headless Chrome with a fake `window.claude` and confirms one shared Submit button per `textarea[data-q]`, no script errors, and that every figure in an explanation block actually draws (folds opened; at least 120×40 px, an SVG with marks, a loaded `<img>`). A fake verdict must show under the first box with its first substantive sentence in bold (f158). It does not see label collisions: look at a screenshot. Run by `learn.py ready-check`; `--selftest`. Runs at a 1440 px window and fails a page whose widest explanation block uses under 60% of it, whose comment rail falls under its block, that scrolls sideways, or whose display formula scrolls while the window has room (f152; the summary prints `column X of W px` and how many display formulas were measured). |
| `check_cards.py` | Reads a dump of a db-driven page's `items` collection (`ArtifactData list` with `out_dir`) and FAILs every card the Submit fork left wrong: an answer or a fix with no `rounds`/`fb` on the card, `fb` without `fb.ok`, more hints than the card's `tutor.maxHints` (any hint where `tutor.rewrite` is false), an unanswered Ask question or quick check; lists the self-graded choice cards. Run by the main session on every `artifact-auto-react` notice. `--selftest`. (f114, f117, f124, f135) |
| `serve_page.py` | Local `127.0.0.1` HTTP study-page server, reactive submission waiter (`wait`) and inline verdict writer (`verdict`) for non-Claude harnesses (`agy`, Codex, pi). `submit-to-tutor.js` auto-detects `/__tutor/state`, posts Submits to `<page>.submissions.jsonl`, and streams `<page>.verdicts.json` under each box via SSE + poll while leaving `window.claude` untouched on `claude.ai`. Stdlib only; `--selftest`. Prepared hints (f159): `<page stem>.hints.json` is served at once on a Hint press (`prepared_hint: n` in the submission row; `/__tutor/state` carries `hints: {box: {max, used}}` for the "Hint 2 of 3" button; after the last, the last hint again and no new one). The page script shows a verdict's first substantive sentence in bold unless its opening line has bold of its own (`leadPlan` in `submit-to-tutor.js`, f154 / f158; `tests/test_lead.js`, run by `render_check.py --selftest`, which also fails a page whose folder holds a script that does not do it); the 300-character warning of `verdict` is gone. A running server needs a restart to load changed server code; the hints file itself is read on every request. |
| `midi_compare.py` | Compare a piano take with a reference `.mid`: wrong, missed and extra notes, hesitations, tempo drift, worst bars. Stdlib only; `--selftest`. |
| `midi_capture.py` | Record a take from the silent piano's MIDI out. Needs `mido` and `python-rtmidi`; unverified until the piano is connected. |

Assets (`<this skill>/assets/`, owner 2026-11-09): `submit-to-tutor.js` (the shared per-answer Submit; published
as a supporting file) and `page-skeleton.html` (tokens, dark mode, 16px gutter, review box, `.part` boxes).
