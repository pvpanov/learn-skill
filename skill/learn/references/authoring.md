# Learn: what an explanation and a question have to do

Read before writing or changing anything the owner reads on a page: an explanation, a figure, a question, a side-question unit. These are the owner's requirements and the criteria the independent reader judges by. Moved unchanged from `SKILL.md` on 2026-11-16.

Sections cited by name: Start, Rules, Session shape, Close and Machine are in `SKILL.md`; "Prepare" is `prepare.md`; "What an explanation block has to do" and the question standard are in `authoring.md`; "Checks go on a page", "Text written during a session" and "One box per sub-question" are in `pages.md`; "Feedback on this skill", "Calendar" and "Scripts" are in `maintenance.md`.

**How a page is written is `prepare.md`, step 5**: design backward from the exit item, each item with its
response before the explanation in front of it, the author's attempt on the finished text, review of the page as
delivered. This file is the standard those steps are held to; it is not a list to tick, and a rule here is met by
the page, never by a sentence added for it.

**Two changes are waiting for the owner's word and are not in force** (recommended by the outside review,
`tutor-reviews/2026-12-10-astra-change-set-review.md`, section 6):
- *Check-ins without a forced box.* The pilot design (2026-12-12) settles the part that needs no script change:
  steps that serve one decision are one block, so a check sits at a meaningful boundary, not after every
  micro-step. In force now: every explanation block ends in a check (`check_explanations.py`
  fails a block without one). Proposed: a short question at each point where the owner can make a worthwhile
  prediction, choice or inference, and no box elsewhere. Its condition: read the longest stretch of exposition,
  find the earliest useful action it passes over and put the check there; a stretch that offers none is
  shortened, split better, or replaced by the clearer source passage. Until the owner decides, a block with no
  worthwhile action is shortened or merged with its neighbour, which the present check also accepts. Never a
  thin question to fill the slot.
- *A clear source passage assigned instead of paraphrased.* In force now: the page teaches every part itself.
  Proposed, as an option per part: the exact passage (link, pages), one question to read for, and an immediate
  application back on the page. Its condition: open the assignment as the owner would; if the passage depends on
  context or notation they lack, supply a short bridge on the page or teach the part there.

## Explanations (from "Example first, everywhere")

**What an explanation block has to do** (owner, 2026-11-09: "a bunch of factoids/high level logic; no textbook is
structured like that", "example and motivation would already come a long way. and don't overcompress the
material"; 2026-11-14: "a ton of essay-style text, not too many formulas, pretty much NO ... visuals", "essay-style
... needs to go for learning materials. don't even need complete sentences sometimes. also, ideally some itemized
lists"). These are the owner's requirements and the criteria the independent reader judges by. None of them is a
quota, a fixed order or a sentence to insert:

- **Notes, not essays.** Short lines, lists, fragments. Every step of the reasoning is on the page and each term
  is defined before use; what goes is the sentences around them.
- **A section opens with what is in hand and what is computed next, in the page's own symbols** (owner,
  2026-11-15, on the opener "A tiny state sensitivity is not yet a statement about a weight": "that's shit
  writing"). No negated abstraction ("X is not yet Y"), and no noun phrase standing in for a formula that could be
  written. A slot is never a reason for a sentence. The same holds for a whole part: it opens on the question
  that the part before it left open, everything in it serves that question, and practice notes and asides are
  cut or folded away after the part's exercises, labelled as outside the argument (owner, 2026-12-10, f155:
  "part 4 looks completely random and out of nowhere - not clear what point you're trying to make"; three
  reader rounds had passed it). Decided in the design, where a part the exit answer does not use is never
  written (`prepare.md`, step 5 A); the reader is asked for the weakest whole part and what removing it costs
  (fixture page-12).
- **An adapted part follows its source passage; an original part is marked as a bridge** (owner, 2026-12-10,
  f156, after reading the book section itself: "btw section 10.10.2 is way better written and easier to
  understand", "something was lost in the translation"). Keep the passage's opening question, its definitions
  and the reasoning that joins them, in its order and in the page's symbols, paraphrased closely (at most one
  short quoted phrase, with the section number and the link). The page adds what the passage lacks: the owner's
  example, the figure, the questions. Checked: every explanation block has a `SOURCE` line in the key's `DESIGN`
  block, a passage or `bridge: <what the source lacks>` (`prep-check`), so a part cannot escape comparison by
  naming no passage; `test_student.py <page> --out <report> --source --key <key>` puts passage and part side by
  side (`LOST`, `HARDER`); ready-check fails on a part not compared as it stands, a `LOST` without
  `LOST-EXPLAINED <block>: <reason>`, or a `HARDER yes` without `HARDER-OVERRULED <block>: <what the extra
  difficulty buys this owner>`.
- **An abbreviation is a term: spell it out where it first appears** (owner, 2026-11-15, on "BPTT" used in a
  body line and a box heading without its long form: "word is introduced randomly w/o deabbreviation";
  "non-trivial abbreviations injected randomly"). Applies to pages, verdicts, chat answers and reading briefs, for
  every topic. Abbreviations the owner uses themselves (their profile and their own messages) need no expansion;
  field jargon the tutor brings in does, even when any expert reviewer would know it. The cold reader lists every
  abbreviation not expanded at first use (`test_student.py` prompt). Gap: no script check yet; an expert model
  reader may not notice what it already knows.
- **At its first visible use a quantity has its name, its symbol and its value together, and a symbol comes
  with its defining formula** (owner, 2026-11-15, f107: "do you understand that if you simply defined gamma
  mathematically, a lot of questions disappear?", "it's good to give the intuitive version, but ... needs to be
  accompanied by a precise formula"; 2026-12-09, f145: "you first use numbers, and only then define symbols
  (e.g. first use 0.94, then say that alpha = 0.94)"). Judge it where the owner first meets the quantity, in the
  sentence as rendered, not in a table of terms: `v_t = alpha v_(t-1) + (1 - alpha) r_t^2, alpha = 0.94 (the
  keep fraction)`, then the numbers (`alpha^10 = 0.94^10 = 0.54`). Never a bare number that a later line
  renames, and never "gamma = the largest slope" where `gamma := sup_z |phi'(z)|` can be written: the intuitive
  line and the formula, neither replacing the other. "Example first" still holds; the example names its
  quantities as it introduces them. A change of notation (from the source, or from an earlier part) is stated
  at the formula where the owner meets it. Pages, verdicts and chat answers, every topic. Gap: no script check;
  the reader's first-unsupported-given question is the only one that can see it.
- **A new construct is built from the one in hand, one requirement at a time** (owner, 2026-12-09, f146: "the
  jump from RNN to LSTM is a bit jarring ... i imagine that s, g, q, .. can be arrived at naturally"). A model,
  layer, estimator or method with several parts is never handed over whole. For each stage: show a requirement
  the design in hand cannot meet, demonstrate the failure in the running example (with the tied update
  `a s + (1 - a) x`, keeping all of `s` forces `a = 1` and leaves no weight for `x`), make the smallest change
  that meets it, and write the formula of the stage it gives. The full definition is the last line. Say where
  the design was a choice: name the alternative that would also meet the requirement and what this one was
  chosen for; "other designs are possible" says nothing. A part whose requirement cannot be stated is marked
  as convention or history. A later exercise that discovers a part's purpose is kept: the stage names the
  requirement and points to the exercise. Any topic. Model: stateful-nets S2, part 3, with its staged figure
  (`lab/make_s2_cell_build_figure.py`); a second model's staging proposal helped there
  (`tutor-reviews/2026-12-09-astra-lstm-construction.md`). Gap: no check.
- **A short check-in at each meaningful boundary** (owner, 2026-12-09, f147: "good to intersperse w/ more questions (to
  keep attention), they don't have to be too complex (but also not too simple); kind of check-in for attention";
  earlier, 2026-11-15: "simple ones still help maintain the attention"). An explanation is cut into blocks at the
  points where the owner can make a worthwhile choice, prediction or inference, and each block ends in a check-in
  box before the next begins; stages that serve one decision are one block (pilot design, 2026-12-12: no
  mechanical check after every micro-step). The section's real question comes after the last one. A check-in:
  - is conceptual and needs no calculator (the rule below, which holds for every question). The first set
    written that day asked for a cube root and for 0.94^9 x 0.02 and was replaced;
  - takes about a minute and has one output (a comparison, a set, yes or no with one line), stated with the
    mathematical objects named, never as an open "what happens and why";
  - is decided by the stage just read, with its givens in the stem, and needs one step of reasoning, not a
    statement copied from the line above;
  - where possible carries a distractor the stage has just disarmed (a quantity that looks relevant and is not);
  - never gives away the section's exit question: it may establish one step of it, not the argument (the
    reader, 2026-12-09: "where does the tied unit's new state lie" handed over the one-step fact the later
    refutation exercise rests on; its replacement, which of four gate settings the tied unit cannot reach, named
    the two operations the later construction exercise needs, and was replaced too: check a check-in against
    every later exercise of the section, and against the sentence just before it);
  - fixes what is compared and names the governing equation in the stem. Rejected by the reader the same day:
    "which moves faster after an event, which is noisier" (faster from which start, noisier by which measure),
    "does closing the gate affect the next state" (a route that exists, or a change that happens), and a product
    question whose two parts were both immediate. A conceptual question still has one determinate answer;
  - asks about the case its stem sets up, in plain words. Failed in front of the owner on 2026-12-10 (f150:
    "very strangely formulated", then "'within reach' - what does that mean"): a stem that invented a design
    the page never showed (g = f "the other way round"), spent a sentence on one day (f ~ 0, g ~ 0 "is then
    within reach") and then asked "which behaviour of the leaky unit on an ordinary day is lost". The owner
    answered about the day the stem described. No sentence about a case other than the one asked; no idiom
    where "the unit can produce these values" is meant; no "which behaviour is lost" without the candidate
    behaviours named. A check-in on its third rewording is cut and its point stated in two lines;
  - gets a `Checks:` line and an answer in the key like any question; no review item comes from it.
  `check_explanations.py` prints the words per block (INFO); it does not count questions, on purpose (lengths
  are judged by the reader). Seen on the stateful-nets S2 page, part 3 (four check-ins added the same day).
- **Every question is conceptual by default and says what it is for** (owner, 2026-12-09, f148: "don't make
  it about arithmetic", "better - conceptual"; 2026-12-10, f153, after a section question that was a 40th root,
  a logit and two linear equations: "not sure what i'm supposed to take out of Q3 other than do arithmetic",
  "or at least, make the point clear"). Check-ins, section questions and exit items alike ask for the idea:
  which of two, where does it lie, does it change, true or false with a one-line reason, a condition in
  symbols. Incidental arithmetic is supplied; a calculation is asked only when carrying it out is the skill,
  and then the key says so (`CALCULATION-IS-THE-POINT <label>: <what is practised>`). Every question box opens
  with `<p class="point">Point: ...</p>`: what the owner is meant to take from answering, specific enough to
  orient, without making the decision for them. When choosing the method is the point, the method stays out of
  the heading, the Point line, a warm-up, an example and any hint shown before the attempt; a check that names
  the method still tests execution (pilot design, 2026-12-12). Checked: `check_page.py` fails an open question box without
  the line; the author attempts each item by copying and substitution alone, the reader is asked for any
  item that earns full credit that way, and a box whose work is mostly calculation comes back from the reader
  as `ARITHMETIC <box>: yes` (`prepare.md`, step 5 C and D; fixture page-11).
- **In a stem of more than a sentence or two the ask comes first** (owner, 2026-12-10, f157: "X1 is formulated in a
  crappy way - the 'you may choose' etc should come after the ask"): what to produce and by what standard, then
  the target or definition, then the givens and what may be chosen. Checked: `check_page.py` warns on an open
  box whose stem runs past 40 words with no ask in its first sentence, and ready-check prints the warning (a
  warning, not a failure: practice-log boxes on skill pages are not questions).
- **Hints are written with the question** (owner, 2026-12-10, f159: "hints should be prepared ahead of time
  also"; "a limited number of them. when you make the question basically you also make the hint & have a
  critical student agent review the adequacy"). In the same pass as the stem and the key answer, the key gets
  `HINTS <data-q label>:` and one to three numbered lines: a nudge, a narrower question, one worked step; a
  one-minute check-in may have one or two; none states the answer, and the last still leaves the final step.
  A hint requested before any attempt is help: the item's grade is `again` (SKILL.md, Start).
  That number is the limit: nobody writes a further hint in the sitting. Checked: prep-check fails an open
  question box without them; `test_student.py <page> --out <report> --hints --key <key>` writes the page's
  hints file and has the reader judge each hint (`helps`, `does not help`, `gives the answer away`) and the
  ladder; ready-check fails until every open box's hints have passed as they stand.
- **Side questions are answered in the margin** (pilot design, 2026-12-12). A question the owner asks in a
  margin comment or in chat gets a direct answer there, held to the explanation standard above. It becomes a
  full unit (explanation, then a check box) only when the gap blocks progress or the owner asks for it.
- **Figures, displayed formulas and worked examples are prepared in advance,** wherever the mechanism needs them:
  a figure when structure, shape or change over time has to be seen; a displayed formula when a dependency has to
  be exact; a worked example with computed numbers when the general statement is hard to hold. A bare definition
  may need none. A mechanism told only in words is a defect.
- **Nothing is on the page to satisfy a check.** Deletion test: a sentence, list item, figure or fold that could
  go with no loss of understanding goes.
- **Pitched at this owner.** What they have shown they know is not explained again.
- **One set of numbers** across the figure, the formulas and the text, computed and not estimated.

Formal proofs only when the owner asks. Why figures, formulas and worked examples matter, with the evidence and
the cases where each hurts: `references/design-notes.md` ("Visuals, formulas, worked examples"). The earlier
mandatory beat order, word limits and formula quota, and why they were removed, are in the same file ("Lane
rework after the outside lane review").

**Figures are prepared, computed and looked at.** Each topic that has figures keeps a figure script
(`topics/<slug>/lab/make_figures.py` is the model: stdlib, numbers computed in the script, inline SVG styled by
the page's `fig-*` classes so it follows light and dark, `--inject <page>` fills `<!--FIG:name-->` markers).
Render the page and look at every figure before publishing (`render_check.py` only proves they draw; label
collisions and clipped legends need eyes). A figure that answers a question on the page is **held**: it sits at a
`<!--HELD:name-->` marker and goes on the page with `--reveal <page> <name>` plus a republish only after that
answer is in (measured results after the prediction, a fixed-point plot after the latch question). The same goes
for a later part that names what an earlier part asks the owner to invent: hide it until the earlier part is
submitted (the `tutor-submitted` event), not behind a fold. Before a prediction a figure may show the apparatus,
the definitions and an explicitly hypothetical example; never the measured curve, a ranking, or a caption that
interprets the result.

## Questions: the question standard (Explain-and-verify, step 4, in full)

4. **Check with a question the concept decides,** built only on what you've taught or stated as an
   assumption. What a question has to do, on every page and for every topic type (reviewer criteria, judged by
   the independent reader and the key comparison in Prepare step 5; not a form to fill in):
   - **The givens determine the answer,** or the question is deliberately open and says so. Solve it yourself
     from the stem alone and write that in the key. When two givens push the result in opposite directions,
     give magnitudes or ask for the comparison.
   - **The stem carries its own givens** (owner, 2026-11-14: "for c1 you didn't tell me what h0 is"; the value
     stood in a figure a hundred lines above the question): the initial state, the parameter values, what is held
     fixed, which trajectory or data. A value stated elsewhere on the page is restated in the stem, or the stem
     points to it by name and place. The reader says per box where each given its answer used came from
     (`GIVEN <box>: <value> [stem | page: where | assumed: ...]`), and the script fails a round with any given
     that is not `[stem]`. Before publishing, the tutor also reads **every assumption line of the blind
     solve as a possible missing given**: "I inherit X from an earlier section" reports a defect (the reader
     wrote exactly that about h0 in two rounds, and it was read past).
   - **The stem leaves no doubt about what is to be produced: one output, and the standard it is judged by.** The
     owner's time goes to the subject, never to working out the ask (owner, 2026-11-14 and 11-15, on four
     wordings of one part: "the question that follows is vague"; "you have the talent of making things hard to
     interpret"; "i will not answer this ... question b/c the bulk of thinking is understanding what you ...
     want from me. ask me in math terms. what understanding are you checking?"; "you ask trivial [things] in a
     way where i spend most of the time decoding you and not on the ... material").
     - Where the content is mathematical, the ask is stated mathematically: the objects are defined, and one
       quantity, bound, proof or construction is asked for (owner preference, `profile.md`). A question in words
       is fine when its ask is unambiguous. This is a requirement on what the stem does, not a format.
     - No open standard ("tell apart", "reliably", "matters": by what measure?). One box asks for one output.
     - The key says in one sentence what understanding the question checks (`Checks:`). If the sentence cannot
       be written, the question is cut. Say it when the owner asks.
     - **An easy question is fine** (owner, 2026-11-15: "it's ok if you ask simple questions btw, i can just go
       past them quickly. the problem is when you ask a trivial thing in a very non-trivial matter and a lot of
       time is spent decoding"). The defect is decoding cost out of proportion to content. A part whose answer
       follows in one step from the answer before it is usually better stated in that verdict than asked.
     - Writing a question out fully formally can give away its only step. When a question is hard to read and
       easy to answer, rewording is the wrong repair: state the point, or pose a harder problem.
     - The key states its approximations: "cannot distinguish" where two states only converge is an overclaim.

     The reader reports this per box (`DECODE` and `EFFORT` lines, Prepare step 5 D) and the script counts it.
   - **Pitched at this owner.** Difficulty comes from what they have demonstrated, not from a target percentage,
     and a misconception is not invented to justify a question.
   - **Not answerable from its own wording, from a cue in the stem, its `Point:` line, or by copying the line
     above it.** The author tries exactly that on the finished text (`prepare.md`, step 5 C); an item that earns
     full credit that way gets another case or goes.
   - **A sound alternative reading is accepted in the key, or the stem is made unambiguous.**
   - **Nothing before it gives its answer away,** and it gives away no later answer (held figures, hidden parts).
   - **Every number in it and in its key is computed.**

   Recall and yes/no questions are allowed when they do that job: a due review is recall by design, and a
   binary prediction with a one-sentence reason can be the best question on a page. Several parts are several
   boxes (Rules, "One box per sub-question").
   When the jump from the worked example to a full problem is too large, use a **completion problem**
   in between: work the setup, leave one meaningful step for the owner, then give a changed case to do
   alone. Bring the guidance back when a later task adds a new difficulty (fading: Renkl et al. 2002;
   borrow review, 2026-11-09).
