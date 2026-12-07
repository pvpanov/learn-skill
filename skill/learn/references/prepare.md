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
page pipeline below applies. The brief-only mode described next (`--mode source`) was tried once (stateful-nets
S2, 2026-11-15) and rejected by the owner; do not book it unless the owner asks for a reading-only session.

A source-based session is booked with `topic next` (a concept topic defaults to `--mode source`; `--mode page`
opts back into the page gate) and has two files, both checked by `prep-check` and so by `ready-check`:
- `prep/<date>.brief.md`: exactly what the owner is shown. A changelog since the last session, then one
  `## Read: <source, section, link>` heading per source section with at most five brief lines and one or two
  question lines (`Q1.`, `Q2.`), then the lab prediction. The script fails more than five lines or no question in a
  section, a question with more than one question mark, a section that opens with a negation, an abbreviation not
  spelled out at first use (those in `profile.md` or the topic goal are the owner's own and exempt), a missing
  link, and a `sources/` or `lab/` path that does not exist.
- `prep/<date>.tutor-only.md`: per question a `Checks:` line and an `Answer:` line solved from the stem alone, the
  local copy of the source (`sources/...`: read each section before naming it), and the lab's numbers.

The script cannot see whether a question is worth asking or whether its givens determine the answer: check each
one against the rejected examples in the topic's `log.md` yourself. An outside-model read of the brief is one
round at most unless the owner agrees to more (cost; owner, 2026-11-15).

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
4. **Key.** Write `topics/<slug>/prep/<date>.tutor-only.md`:
   - the minute-by-minute plan, with the session length in the title `(NN min)`. Core page items fit it at about
     5 min each; anything more is listed as `EXTRA (held)` and held on the page (owner, 2026-11-11, f069;
     `prep-check` enforces it: it counts the key's item rows, and for a key with no item table the page's answer
     boxes outside an "If time" / "EXTRA (held)" `<details>`, Ask boxes excluded). A row that carries only review
     items counts 3 min (pattern) or 1.5 min (word). **A rerun or a shorter cut of a key** (the owner has less time
     than the key's minutes) is a `## Run <date> (NN min)` section in the key that lists every card of that run
     as item rows; `prep-check` then counts those rows against those minutes (owner, 2026-11-15, f112: "you're
     also packing way too much into 20 minutes": 12 cards in a 20-min cut written as a note with no rows). No time-of-day framing ("tonight"): a session runs whenever the owner starts it (f068);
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
   - the expected answers, with locations in the source;
   - for papers and concepts, a glossary: one line per term the owner likely hasn't met, handed
     over before the reading, not after they get stuck;
   - 3–5 likely mistakes;
   - a trap only if the owner already has the knowledge to catch it (none is required);
   - the exit or transfer question with its pass criteria;
   - a 10-minute version for a low-energy day.

   Every non-trivial number you generate for a worked example, a key answer or a Fermi check comes from a
   calculation or simulation you actually ran; keep its inputs and output with the key (or in `lab/`). Then
   check units, assumptions and interpretation separately: running it proves the arithmetic, not the model.
   Numbers quoted from a paper are checked against the paper, not re-derived (borrow review, 2026-11-09).

   Reconcile it with `log.md` first (Start step 1): nothing already answered, no review that repeats a
   check from the last 2 days.
   
   The owner doesn't read it before the session.
5. **Draft, check, independent review, one revision, bind.** The same five steps for every topic type (method
   from the outside lane review of 2026-11-14, `tutor-reviews/2026-11-14-lane-rework/first-review/`). A draft may be written as
   connected reasoning (owner, 2026-11-14: "maybe you first generate it as you like, but later have workers that
   refine/revise/review the material carefully"); it is never what gets published.
   1. **Author: define the task and draft the whole session.** In the key: the one capability this session
      builds, the prerequisites the owner has demonstrated (`log.md`, `profile.md`), the gap, the scope. Then the
      explanations with the figures, formulas and worked examples the mechanism needs, each block's check
      question, the other questions, and the worked key. Compute every non-trivial number. Convert to notes.
      Render the page and look at every figure, light and dark. A background worker can draft or convert from a
      precise brief; the main session reads the diff.
      Write the **key excerpt** `topics/<slug>/prep/<date>.key-excerpt.md`: for each question box a `Checks:`
      line (one sentence: the understanding the question tests; the scripts refuse a key section without one),
      the expected answer with its derivation (`Steps:`, from what the page or the previous part's answer already
      gives), the accepted alternatives and the grading notes. No personal details and no session history: step 3
      sends it to an outside model.
      **Every file attached to an outside model call sits in a folder whose path has no user-profile part**
      (2026-11-16: a hand-run Astra prep review attached its prompt from the system temp folder, so the path the
      model saw carried the Windows account name; the file's content was clean). The scripts do this themselves
      (`check_explanations.send_dir`); a call made by hand (`ai ask` with an attachment) uses a folder outside the user profile,
      for example `<LEARN_HOME>/tutor-reviews/`, never the system temp folder or the scratchpad.
   2. **Scripts and a cheap model: mechanics and facts.** `check_page.py` (scripts parse, submit script, unique
      boxes, Ask box and check question per block, figures) and `render_check.py` (one Submit per box, a verdict
      shows under its box, figures draw). `check_page.py --review [--evidence <file>]` sends each block to a
      cheap model as a **factual audit**: claims and numbers that conflict with each other, with the block's own
      arithmetic, or with the evidence file (source excerpts with locations, calculation inputs and outputs). It
      lists discrepancies and what it could not verify. It does not judge teaching, and its CLEAR is not a
      teaching pass. Settle every discrepancy with a calculation or the source: fix the page, or note why the
      finding is wrong (measured 2026-11-14 on the fixtures: no missed error in 4 runs; 2 of 8 clean runs flagged,
      one of them by misreading a figure's axis). Because one run flips on unedited text, a flagged block is
      audited twice more and the majority of the three decides; an outvoted finding is printed as `UNCONFIRMED`
      and does not fail the block (measured 2026-11-15, 6 fixtures x 3 runs: no missed error in 6 runs, 1 of 12
      clean runs flagged, 0 of 6 fixtures wrong by majority). After an edit, re-audit only the edited blocks:
      `check_explanations.py --review <page> --only <id,id>`.
   3. **Two fresh contexts: blind solve and whole-page read, then the key comparison.**
      `python $S/test_student.py <page> --out <LEARN_HOME>/tutor-reviews/<date>-test-student-<slug>.md --learner
      "<one line from profile.md, no personal details>" [--notes <file: what is revealed during the session>]
      --key <key excerpt>`
      - The first context gets the page as the owner will see it and one line on who they are. No key, no author
        notes, no checklist, no earlier review, no claim that anything passed. It reads every section and every
        fold, answers every question from the page alone (what the givens determine; two admissible cases when
        they do not; an `IMPORTED-GIVENS` line per box for anything the answer needs that the stem does not
        state), applies the deletion test, names the first concrete reason
        the owner might reject the page, and lists objections as BLOCKING or MINOR. The `--learner` line says who the learner is; it never says
        what they will not read (the script refuses one that does, and one that holds personal details).
      - **Where the solver's work goes** (owner, 2026-11-14: "whatever cold reader we have should check for
        this"). An expert model decodes a vague ask without noticing, so before solving a box the reader restates
        it as Given / Find from the stem's literal words (its own device, not an authoring format) and compares:
        whatever it had to add, choose or look up is `DECODE <box>: ...` (`none`, `[same-answer] ...` or
        `[changes-answer] ...`). Then `EFFORT <box>: material | decoding | trivial`: the work is the subject,
        working out what is wanted, or none. `decoding`, or a DECODE entry that changes the answer, fails the
        round (`DECODE-BLOCKED: n`). `trivial` is information only.
      - The second context gets the page, the first one's recorded answers and the key excerpt, and returns
        CLEAR or BLOCKED per question, settling each difference with a derivation, a calculation or a
        counterexample. It checks the key itself too, and whether the question tests what its `Checks:` line says.

      Neither is asked whether the owner "would like" the page: an objection points at a line and says what
      could not be done with it.
   4. **Author: one revision, one verification round.** Cut before you rewrite. Every BLOCKING objection and
      every BLOCKED question is fixed, or the unit is removed. Then one more round on the whole changed page (a
      changed question gets a fresh blind solve that way; `--compare` reruns only the key comparison when only
      the key excerpt changed). If the second round still blocks on the same unit, stop: remove or redesign that
      unit, or bring it to the owner. Never polish toward a reviewer's preferred wording, and never add a
      sentence so that a reviewer passes.
      **Hard cap: three reader rounds per page per preparation** (owner, 2026-11-16: "i think we should cut at 3
      for the future", said while a fourth round was running on stateful-nets S2). The reader's verdicts vary
      between runs: rounds 2 and 3 there each raised new blockers on text an earlier round had passed. After the
      third round there is no further round and no further edit made for the reader: each remaining blocker is
      cut with its unit, overruled in writing, or taken to the owner in one line. A fix made after round 3
      (its blocks re-audited CLEAR) is bound to that round with `test_student.py <page> --out <report> --post-cap
      --why "<edited blocks; re-audit CLEAR>"`, which writes `EDITED-AFTER-CAP <page-hash>: <why>`; ready-check
      then passes the page-hash with a WARN, and the owner is told each such edit in a line. Rerun `--compare` if
      a question or the key changed. Below the cap the script refuses it: a fix there gets a new round.
      An objection you reject gets an `OVERRULED <where>: <reason>` line (`KEY-OVERRULED <question>:
      <derivation or counterexample>` for the comparison; `IMPORTED-OVERRULED <question>: <where the stem states
      it>` for an imported given, though putting the value in the stem is nearly always the fix;
      `DECODE-OVERRULED <question>: <reason>`) under that round, and the owner is told each one in a line when
      the page is presented. The scripts accept any overrule line with a reason; do not write one for "this is
      padded", "this takes decoding" or "the givens don't determine the answer" on your own judgement.
   5. **Script: bind and label.** `learn.py topic prep <slug> --status ready --note "<one line>"` runs
      `learn.py ready-check <slug> --date <date>` and refuses on any FAIL:
      - `prep-check`: the key's parts, the due reviews are page boxes and not chat, no next-day duplicate review,
        and the key is reconciled with `log.md`;
      - `check_page.py` and `render_check.py`;
      - the last reader round's page-hash equals the page as it stands (any edit after the round needs a new
        round), with BLOCKING 0 or every blocker overruled in writing;
      - where the page has question boxes: an `IMPORTED-GIVENS` line for every box in that round, each "none" or
        overruled in writing;
      - where the page has question boxes: a `DECODE` and an `EFFORT` line for every box, with no box `decoding`
        and no DECODE entry that changes the answer, or each overruled in writing;
      - where the page has question boxes: a `Checks:` line in every section of the key excerpt, and a key
        comparison in that round whose key-hash equals the key excerpt as it stands, with KEY-BLOCKED 0 or every
        one overruled in writing;
      - **the reader is calibrated**: with its prompt as it stands it flagged every must-flag fixture (below).
        Otherwise ready-check fails with "reader uncalibrated", whatever the round says.

      Passing means **prepared for owner use**. It does not mean the owner accepted anything; only their words
      after using it do ("Feedback on this skill"). `status` shows a session marked ready under an earlier gate
      as not prepared, with the command to run.

   **You do not review your own questions or explanations and report them clean** (owner, 2026-11-14: "you just
   can't properly review your ... questions"; "these would have been caught without me if you set it up
   properly"). "I re-read the rest and found nothing" is not evidence. The owner is never the first critical
   reader.

   What the gate does not cover:
   - **A page whose items are rendered from its database** (a drill book) has nothing static to read:
     ready-check warns, and nothing reads those items blind. To close it: export the session's items in page
     order to a static page and run the reader on that.
   - **The page-hash covers the page file** (text, questions, folds, inline figures). Not external image files,
     not held figures that are not on the page yet, not the order things are revealed in; the `--notes` file is
     how the reader learns about those.
   - **Text the tutor writes during the session** (Rules, "Text written during a session").
   - **The reader is a model, and an expert one: it does not feel what a learner feels.** It rated one question
     worth answering in three rounds; the owner could not interpret it in three wordings. So its judgement is
     measured, not assumed: `python $S/test_student.py --fixtures` runs it on small pages built from material the
     owner rejected (`scripts/tests/lane-fixtures/`; what each must trigger is in `expected.json`, never sent)
     and keeps the result per page in `calibration.json` with the hash of the reader's prompt. A changed prompt,
     a changed model or a missed must-flag page makes the reader uncalibrated, and ready-check then fails.
     `--judge <dir>` re-judges saved replies without a model call. Each rejection by the owner of something the
     reader passed becomes a fixture. Do not tune the prompt on the same cases more than twice: after that it is
     a recorded gap. Results and gaps: `references/recurring-feedback.md`, rule `test-student`.

   **A page reused across sittings opens on what is new** (owner, 2026-11-16, in the stateful-nets S2 session:
   "isn't part 1 basically the repetition of previous material? what's new?", "but why did you render them?").
   Parts worked in an earlier sitting are folded closed or moved to a reference section at the bottom, with their
   verdicts; they are not rewritten for the new sitting and no reader round is spent on them. Mark each such part's
   outer element `data-worked="<YYYY-MM-DD of that sitting>"`: the reader's copy, the page-hash and the answer-box
   lists leave it out (the reader sees a one-line placeholder), and `test_student.py` refuses a mark that is not a
   date before today. Never mark a part the owner has not worked. The due reviews are
   the check on the earlier parts ("and you already asked me refresher questions, presumably to test my
   understanding of those parts"): the parts themselves are not put in front of the owner again. On that page the
   worked parts 1 and 2 stood in full above the new parts, and one part 1 bullet took four reader rounds.

   Fix every FAIL in prep. **Slot time is never spent on tooling.** `--override "<why>"` is recorded on the session
   and shown by `status`. Use it only for a gate defect, never for a page defect.
**A gate-side FAIL is the tutor's to override, without asking the owner** (owner, 2026-11-16, waiting for the
stateful-nets S2 page while the tutor held it for their decision: "eta? would like the material soon", then "you
shouldn't need my permission next time"; that this is the permission meant is the tutor's reading). When every
remaining FAIL is gate-side (reader uncalibrated, a reviewer or script outage; a fix after the capped third round is
bound with `--post-cap`, not overridden) and the page side holds (prep-check, check_page, render_check, factual audit CLEAR, KEY-BLOCKED 0, every
remaining blocker cut, fixed or overruled in writing): record `--override` with the reasons, publish, and tell the
owner the override in one line when presenting. Never hold a finished page for the owner's decision on the gate.
`status` flags any booked session
   still `pending`, and prints its prep-check.

If something can't be prepared now (a long download, or the owner is away from the piano), say so
when booking. Don't let it surface when the slot starts.
