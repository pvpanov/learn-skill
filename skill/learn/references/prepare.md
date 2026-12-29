# Learn: preparing a session

Read before preparing or booking a session. Moved unchanged from `SKILL.md` on 2026-11-16.

Sections cited by name: Start, Rules, Session shape, Close and Machine are in `SKILL.md`; "Prepare" is `prepare.md`; "What an explanation block has to do" and the question standard are in `authoring.md`; "Checks go on a page", "Text written during a session" and "One box per sub-question" are in `pages.md`; "Feedback on this skill", "Calendar" and "Scripts" are in `maintenance.md`.

## Prepare (before the slot, never during it)

**Concept topics are built from a source, as modules** (owner, 2026-11-15, f103, correcting how the first
"source-based" decision was carried out: "when i asked you to use sources, it seems that you now just give a pdf
and inconveniently framed questinos. instead of just adjusting a few things about how you build modules"). The
lesson is a page in the usual format (notes, rendered formulas, labelled figures, worked numbers, answer boxes);
the source supplies its content, order, figures and exercises, and is linked per section for depth. The owner
can follow the module without opening the source. Its questions sit where the idea appears, carry their own
formulas (never "eq. 10.36"), and ask for reasoning rather than a number plugged into a formula just read. The
page pipeline below applies. The bare reading brief with no page (`--mode source`, tried once on stateful-nets
S2, 2026-11-15, and rejected by the owner) is retired (pilot design, 2026-12-12): its booking option and its
checks are gone, and a booking still marked `mode: source` fails `prep-check`.

The script cannot see whether a question is worth asking or whether its givens determine the answer: check each
one against the examples in the topic's `log.md` yourself, the rejected ones and the short checks the owner found
worthwhile (keep both: with only rejections on record, every easy question looks like a defect).

The owner should only have to think when the slot starts. Prepare every booked session as soon as
it is booked, in the same agent session:

1. **Sources.** Download them to `topics/<slug>/sources/`, naming the version. Extract text for
   quoting where that helps.
2. **Environment.** Experiments run in the shared venv `$LEARN_HOME/.venv` (uv, Python 3.12,
   torch cu128). Install what the next session might need and run a smoke test from
   `topics/<slug>/lab/`, with thread caps and the guard check from Machine.
   Tabular experiments on Kaggle data use the lane at `$LEARN_HOME/kaggle/` (its README):
   agree the spec (split, metric, drops, prediction) with the owner and write it before any run;
   never edit a spec after seeing results. TabPFN needs `memory_saving_mode=True` above a few
   thousand rows (10k train rows peaked at 10.1 GiB without it, 1.6–1.9 GiB with it).
3. **Hardware and accounts.** Check them now: the MIDI port, recording paths, licences, tokens,
   logins. Anything only the owner can do becomes a blocker. Run
   `learn.py topic prep <slug> --status blocked --note "<exact action>"`, and `status` will say it.
4. **Key.** Write `topics/<slug>/prep/<date>.tutor-only.md`. Before the plan, in this order (pilot design,
   2026-12-12):
   - **a performance:** what the owner will produce, what would make it convincing, and the consequential
     mistake that could hide behind a correct answer. Its answer, valid alternatives and hints are prepared, and
     the 10-minute version protects this task;
   - **the prerequisite** (`KNOWN` in the DESIGN block, step 5 A): what the owner actually did unaided and its
     limits. Where the tutor supplied the decisive step, the page supplies it when it is incidental or makes it
     the problem when it is central; a different skill can proceed;
   - **the level of help:** a new representation is taught with one motivating example (if needed, the setup
     worked and one consequential step left); familiar material starts at the choice or prediction;
   - **an older idea only where it fits:** before any reminder, a changed situation in which using it makes a
     difference; it replaces a review or is the main task, and only the case used is prepared. With no natural
     connection, a short separate retrieval or nothing; a connection is never invented;
   - **the decision left to the owner:** the deliverable, givens and standard of evidence. When choosing the
     method is the point, the method stays out of the heading, `Point:` line, warm-up, example and any hint
     shown before the attempt.

   Then:
   - **`Reviews: <ids>`** (or `Reviews: none`; one line per key, or per `## Run` section, which is the one
     checked; a printed `(X of Y min ...)` may follow): the due reviews this session takes, each with one enabled
     answer box of its own on the page (a `<textarea data-q>` whose label names only that id; comments, worked
     examples, Ask, disabled and read-only boxes do not count). A db page's review cards count only from their
     export (`ArtifactData list` saved under `topics/<slug>/prep/<run date>.cards/`); a card row in the key alone
     does not. `learn.py review list --due --topic <slug> --date <run date> --budget <min>` prints the selection in
     the pilot's order and the line to copy. Due items not selected keep their dates and stay in the queue; the
     page carries only the selection, plus at most a compact route to optional practice. `prep-check` fails a
     key with due items and no `Reviews:` line, a malformed or duplicated id, one that is not an active item of
     the topic or not due on the run date, a selected item without its own box or routed to chat, a box for an
     item not selected, and (where the ledger head has
     `Review-minutes:`) a selection over that many minutes per 30 minutes of session; `Review-cap-skip:
     <reason>` when the owner asked for more reviews;
   - the minute-by-minute plan, with the session length in the title `(NN min)`. Core page items fit it: key item
     table rows count 5 min each (3 min for a pattern-only review row, 1.5 min for a word-only review row), and
     for a key with no item table `prep-check` weights the page's core boxes by activity (`1.5 min` per quick
     check-in, `2 min` per cold review box, `5 min` per full exercise/exit box; Ask boxes and "If time" /
     "EXTRA (held)" `<details>` excluded) so frequent 1-minute check-ins (`f169`) do not crowd out exercises.
     **Bind the session to its exact study page** with `--page <page.html>` on `topic next` or `topic prep`
     whenever a topic folder holds more than one `.html` file (`prep-check <slug>` and `ready-check <slug>` pick
     the earliest booked session and its bound `page` automatically). **A rerun or a shorter cut of a key** (the
     owner has less time than the key's minutes) is a `## Run <date> (NN min)` section in the key that lists
     every card of that run as item rows; `prep-check` then counts those rows against those minutes (owner,
     2026-11-15, f112: "you're also packing way too much into 20 minutes": 12 cards in a 20-min cut written as a
     note with no rows). No time-of-day framing ("tonight"): a session runs whenever the owner starts it (f068);
   - for a topic that keeps a coverage ledger (`topics/<slug>/coverage.md`; `learn.py coverage <slug>` lists it,
     most overdue first): a `Coverage: <ids>` line naming the ledger rows this session does and a `Theme: <id>`
     line equal to the ledger's current theme, from which the session's words, text and task are taken;
     `prep-check` fails a key without these lines (`Coverage-skip:` / `Theme-skip: <reason>` when the owner asks
     for something else), and a ledger older than the last session in `log.md`. The main activity is not the
     tutor's choice. Where the ledger head has `Pick-from`, run `learn.py coverage <slug> --pick --date <key
     date>` first and build the session on the row it prints (`Picked: <id>` in the key, named in `Coverage:`);
     without `Pick-from`, at least one of the three most overdue outcome rows. Where it has `Mix-from`, the key
     also counts its core minutes by kind of work, `Mix: words 5, grammar 9, read 8, write 7`: grammar (outside a
     grammar lesson) and words each at most 35%, and another kind of work leads than in the key before (with a
     draw this holds for grammar only)
     (owner, 2026-11-22, f139; `references/practical.md`, "The main activity is drawn");
   - the `DESIGN` block and, per answer box, its answer, the mistaken belief and what it earns, the hints and
     the conclusion (step 5, A and B; `prep-check` fails a key written from 2026-12-10 on without them and
     warns on an older one). The exit item is one of the page's boxes;
   - for papers and concepts, a glossary: one line per term the owner likely hasn't met, handed
     over before the reading, not after they get stuck;
   - a trap only if the owner already has the knowledge to catch it (none is required);
   - a 10-minute version for a low-energy day.

   Every non-trivial number you generate for a worked example, a key answer or a Fermi check comes from a
   calculation or simulation you actually ran; keep its inputs and output with the key (or in `lab/`). Then
   check units, assumptions and interpretation separately: running it proves the arithmetic, not the model.
   Numbers quoted from a paper are checked against the paper, not re-derived (borrow review, 2026-11-09).

   Reconcile it with `log.md` first (Start step 1): nothing already answered, no review that repeats a
   check from the last 2 days. A session that runs on another day than its booking is rechecked with
   `prep-check <slug> <booked date> --run-date <day>`, and `status` does it for a booking whose date has passed.
   
   The owner doesn't read it before the session.
5. **Write the page: design, items, explanation, own attempt, review, bind.** For every topic whose page
   teaches (a drill book: `practical.md`). The order is the method. Pages written prose first passed every
   check and still failed in the sitting: of twelve complaints, seven had a rule that was not followed
   (`teaching-practice.md`, section 2; `tutor-reviews/2026-12-10-astra-change-set-review.md`). No step below is
   met by a label or a line that says "pass": each one ends in a changed page or a removed unit.

   **A. Design before prose, backward from the exit item** (in the key, before any page text).
   - *Exit item.* Write the page's last question and solve it. It differs from every case the page works by a
     changed condition that changes what can be concluded; the same calculation with another number is not a
     fresh case. It is on the page, its deciding step appears in no earlier example, hint or verdict, and the
     owner's first unaided answer to it is the evidence that the session worked.
   - *Known.* What the owner actually did independently on this topic, and its limits, cited from the
     `log.md` entry: an answer they gave unaided, not a page they were shown, a repaired answer or a step the
     tutor supplied. Where nothing is on record, name the prerequisite the page supplies.
   - *Route.* From the deciding step of the exit answer back to what is known: each step or conceptual bridge the
     owner needs in order to understand *why* the mechanism works (not merely to plug into the exit formula) is a
     part. For each part, name the source passage that teaches it (with optional `SOURCE-OMIT` for out-of-scope
     material in that line range), assign the source passage directly (`assigned: <location and focus question>`)
     when it is already clearer than a paraphrase, or mark it `bridge: <what the source lacks>`. Cut or merge any
     part that serves neither the exit performance nor a genuine conceptual bridge (never cut opening domain
     motivation or failure-before-repair setup merely because the exit could be computed mechanically without it).
   - *Order.* Open the page with the concrete stake in the learner's domain (`STAKE`) and the capability in plain
     words (not its answer). Introduce each part where the simpler design in hand fails a requirement, so the
     failure motivates the next piece.

   The key records it, and `prep-check` reads it (the passage of every explanation block, the log words, the
   exit box):

   ```
   DESIGN:
   - EXIT: <data-q label of the exit item>: <the condition changed against the worked cases>
   - KNOWN: <what the owner did unaided, and its limits> (log.md: "<words copied from that log entry>")
   - SOURCE <block id>[, <block id>]: <file> lines A-B [from "<first words>" to "<words after>"]
   - SOURCE-OMIT <block id>: <out-of-scope details in lines A-B deliberately omitted from this session>
   - SOURCE <block id>: assigned: <source file/pages and the focus question the owner reads for>
   - SOURCE <block id>: bridge: <what the source lacks and this block supplies>
   ```

   The quote is at least three words from one log entry (a bullet with its indented lines and child bullets),
   found nowhere else in the log and not in a heading. The reader then checks the claim, not only the quotation:
   the key excerpt (D) gets one `## KNOWN` section with exactly two lines, `Claim: <the DESIGN KNOWN claim as
   written>` and `Evidence: task: <the prompt the owner answered>; did: <what they did, with the quoted words>;
   help: <none | what the tutor supplied>`, at most 80 words. Nothing else from the log goes to the reader, and
   `help: none` is refused when the entry records a hint, correction or supplied step. The key comparison answers
   one `KNOWN-CHECK: SUPPORTED|UNSUPPORTED`; anything else (missing, both, unsupported) fails ready-check until the
   page supplies the step or makes it the problem. Where no safe evidence line can be written, or nothing is on
   record, the line is `KNOWN: nothing on record; the page supplies <the prerequisite>`, and the page does. Logs are
   never sent whole. No extra round.

   **B. Each item is written with its response, before the explanation in front of it.** Per answer box, in
   one pass: the ask; a full-credit answer; a belief a learner could plausibly hold and the answer that belief
   earns on this item under the grading criterion (a slip of arithmetic is not a belief); the hints (one to
   three: a nudge, a narrower question, one worked step; none states the answer; nobody adds one in the
   sitting); the conclusion a right answer makes visible. Then the page's `Point:` line: specific enough to
   orient, and it leaves the decision to the owner (no method named when choosing the method is the point). Only then the explanation the item needs. A sound
   alternative reading is accepted in the key or the stem is made unambiguous. The key, per box:

   ```
   ## <data-q label>
   Checks: <one sentence: the understanding the item tests>
   Answer: <full credit, with its steps; accepted alternatives>
   MISTAKE: <the belief> => <the answer it earns here>
   HINTS <data-q label>:
   1. ...
   CONCLUSION: <one sentence: what a right answer shows>
   ```

   **C. The author's attempt, on the finished text.** Attempt every item with only the wording in front of
   it, its `Point:` line and routine calculation. An item that earns full credit by copying, by a cue in the
   stem or by substitution is revised (change the case) or removed with its point stated in two lines.
   Incidental arithmetic is supplied; a calculation stays only when carrying it out is the stated skill
   (`CALCULATION-IS-THE-POINT <label>: ...` in the key). When one item fails, look for the same defect in its
   siblings. This attempt finds defects. It certifies nothing: the review below is not skipped because the
   attempt found none.

   **D. Review of the page as delivered.** Mechanics first (`check_page.py`, `render_check.py`, the factual
   audit), then a model that has not seen the key:
   - blind solve in the owner's order, then comparison with the key;
   - three questions, "none found" allowed: the first given the page never supplied; an item answerable
     without its idea, shown by the copied words or the substitution and the full-credit answer they earn; the
     weakest whole part and what removing it costs;
   - each adapted part beside its own passage: lost questions, definitions and reasoning, added difficulty;
   - the hints, one at a time, as a stuck learner gets them.

   **A finding blocks only when it is a demonstration you can replay**: try the shortcut against the key,
   solve the two readings, open the passage. Replay it before acting. A reproduced defect is repaired, or
   overruled in writing with the exact reason the demonstration fails. A deletion suggestion or "harder than
   the source" is an opinion: weigh it, and an overrule of "harder" names what the extra difficulty buys this
   owner. The review is bound to the delivered version: a changed stem reopens that item (FAIL until read), and a
   changed block lists every answer box after it as "re-read" (WARN), since an earlier edit can disclose or
   break a later item. Open one real hint and one
   verdict at the owner's window size.

   **Verdicts, in the sitting.** Shown at once. The first sentence is the one the page renders in bold, so it
   carries the judgement on the submitted reasoning: for a right answer the prepared `CONCLUSION` when it
   fits; for a partial or wrong one the step that mattered in what the owner wrote and its smallest repair.
   The repair stays visible; optional elaboration goes after it.

   **Commands and gates for D.**
   - *Key excerpt* `topics/<slug>/prep/<date>.key-excerpt.md`, cut from the key: per box `Checks:`, the
     expected answer with its `Steps:`, accepted alternatives, grading notes, and the `## KNOWN` section (A). No
     personal details and no session history beyond that section: it is sent to an outside model. Every file attached to an outside model call sits in a folder
     whose path has no user-profile part (a folder on a data drive, never the system temp folder or the
     scratchpad; the scripts do this themselves).
   - *Mechanics and facts.* `check_page.py` and `render_check.py`. `check_page.py --review [--evidence <file>]`
     sends each block to a cheap model as a factual audit (claims and numbers against each other, the block's
     arithmetic and the evidence file); it does not judge teaching. A flagged block is audited twice more and
     the majority decides; after an edit, `check_explanations.py --review <page> --only <id,id>`.
   - *Round.* `python $S/test_student.py <page> --out <LEARN_HOME>/tutor-reviews/<date>-test-student-<slug>.md
     --learner "<one line from profile.md, no personal details>" [--notes <file: what is revealed during the
     session>] --key <key excerpt>`. The first context gets the page and the learner line only and reads every
     section and fold. It checks opening domain motivation (`STAKE: <problem> | none`) and per-block explanation
     bridges (`TEACHING-GAP <block>: none | <step A -> step B => missing bridge>`), both of which block
     `ready-check` when missing/unaddressed (`STAKE-OVERRULED` / `GAP-ADDRESSED <block>` only with concrete
     evidence). Per box it writes `GIVEN <box>: <value> [stem | above: block | page: where | assumed: other value
     and its answer]`; cold review boxes owe `[stem]`, while check-ins and exercises may use `[above]` from the
     immediately preceding explanation block (only `[page]` and `[assumed]` block as imported givens). It answers
     the three questions (`UNSUPPORTED`, `SHORTCUT`, `WEAKEST-PART`) with findings or "none found";
     a finding is `FINDING <KIND> [DEMONSTRATED] <where>: ...` with a `REPLAY:` line, or `[OPINION]`. The script
     has the last word on the type: a demonstration bears on an answer or on the page's numbers, so `TERM`,
     `OTHER` and `WEAKEST-PART` findings are opinions, `UNSUPPORTED`, `SHORTCUT` and `GIVEAWAY` count as
     demonstrated only when they name an answer box, and a finding with no replay a person can carry out is an
     opinion. A box whose work is mostly calculation comes back as `ARITHMETIC <box>: yes` and blocks unless the
     key marks it `CALCULATION-IS-THE-POINT`. Practical pages whose static boxes are all live performance /
     recollection / roleplay / retake / log boxes (`data-kind="recollection|roleplay|retake|log"`) and carry no
     `data-explain` blocks owe no blind-solver round. The second context gets the page, the first one's answers
     and the key excerpt and returns CLEAR or BLOCKED per question with a derivation or counterexample.
   - *Single reads*, recorded under the last round and outside the cap: `--stem "<box>"` for a reworded stem
     (`STEM-READ`; a stem is never bound unread, f150), `--hints --key <key>` (writes `<page stem>.hints.json`
     and judges each hint, including any review box with an explicit `HINTS` block; any `"does not help"` hint
     blocks the ladder), `--source --key <key>` (each `SOURCE` passage beside its part, respecting `SOURCE-OMIT`:
     `LOST`, answered by putting it back or `LOST-EXPLAINED <block>: <reason>`; `HARDER`, answered by following
     the passage or `HARDER-OVERRULED <block>: <what the extra difficulty buys this owner>`—except when **more
     than half of a page's adapted blocks come back `HARDER: yes`, which fails non-overrulably**).
   - *One revision, then stop.* Cut before you rewrite; never add a sentence so that a reviewer passes. **Three
     reader rounds per page per preparation at most** (owner, 2026-11-16; the reader's verdicts vary between
     runs). After the third: cut the unit, overrule in writing, or take it to the owner in one line. A fix
     after the cap is bound with `--post-cap --why "<edited blocks; re-audit CLEAR>"` and told to the owner.
   - *Overrules* sit under the round (`OVERRULED <where>: <why the demonstration fails>` for a demonstrated
     finding, written after replaying it; `IMPORTED-OVERRULED`, `DECODE-OVERRULED`, `KEY-OVERRULED`,
     `STEM-OVERRULED` for the others) and the owner is told each one when the page is presented. The scripts
     accept any reason; "the givens do not determine the answer" is not yours to wave through. The line names for every finding are in `maintenance.md`
     (Scripts, `test_student.py`).
   - *Bind.* `learn.py topic prep <slug> --status ready --note "<one line>"` runs `learn.py ready-check <slug>
     --date <date>` and refuses on any FAIL: prep-check (key parts, `DESIGN`, the per-box lines, hints, the
     `Reviews:` selection against the queue with a box per selected item, key reconciled with `log.md`); `check_page.py` and `render_check.py`; the last
     round's page-hash equals the page, the three questions answered, and no demonstrated finding left or each overruled; the key comparison at
     the key excerpt as it stands, with its `KNOWN-CHECK` where KNOWN cites the log; hints and named passages passed as they stand; the reader calibrated on its
     fixtures (`python $S/test_student.py --fixtures`; otherwise "reader uncalibrated").

   Passing means **prepared for owner use**. It does not mean the owner accepted anything; only their words
   after using it do. `status` shows a session marked ready under an earlier gate as not prepared.

   **The owner is never the first critical reader** (owner, 2026-11-14: "you just can't properly review your
   ... questions"). "I re-read the rest and found nothing" is not evidence.

   What the gate does not cover:
   - **A page whose items are rendered from its database** (a drill book): ready-check warns, and nothing reads
     those items blind. To close it, export the session's items in page order to a static page and run the
     reader on that.
   - **The page-hash covers the page file**, not external image files, held figures or the order of reveal; the
     `--notes` file is how the reader learns about those.
   - **Text the tutor writes during the session** (verdicts, done-notes).
   - **The reader is an expert model and does not feel what a learner feels.** Its judgement is measured on
     pages built from material the owner rejected (`scripts/tests/lane-fixtures/`, `calibration.json`); it has
     never passed that measurement (`recurring-feedback.md`, rule `test-student`). This is why only a replayed
     demonstration blocks, and why a clean round is weak evidence.

   **Parts finished in an earlier sitting are not on the session page** (`pages.md`, f160): they move to their
   own page with their verdicts, and one linked line says what this page uses from them. The selected reviews
   are the check on them.

   Fix every FAIL in prep. **Slot time is never spent on tooling.** `learn.py topic prep --status ready --override
   "<why>"` mechanically **refuses** `--override` whenever any page-side FAIL remains (missing key/page, review or
   budget error, `check_page` or rendered layout/script error, missing hints/design, or any unresolved reader,
   key, hint, source, stake or teaching-gap finding); it permits `--override` only for gate-side blocks (`reader
   uncalibrated`, or an unavailable external runner/browser).
**A gate-side FAIL is the tutor's to override, without asking the owner** (owner, 2026-11-16: "you shouldn't
need my permission next time"). When every remaining FAIL is gate-side (reader uncalibrated, a reviewer or
script outage) and the page side holds (prep-check, check_page, render_check, factual audit CLEAR, key comparison
clear, every demonstrated defect repaired or overruled in writing): record `--override` with the reasons,
publish, and tell the owner in one line when presenting. Never hold a finished page for the owner's decision on
the gate. `status` flags any booked session still `pending`, and prints its prep-check.

If something can't be prepared now (a long download, or the owner is away from the piano), say so
when booking. Don't let it surface when the slot starts.
