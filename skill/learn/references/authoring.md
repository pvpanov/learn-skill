# Learn: what an explanation and a question have to do

Read before writing or changing anything the owner reads on a page: an explanation, a figure, a question, a side-question unit. These are the owner's requirements and the criteria the independent reader judges by. Moved unchanged from `SKILL.md` on 2026-11-16.

Sections cited by name: Start, Rules, Session shape, Close and Machine are in `SKILL.md`; "Prepare" is `prepare.md`; "What an explanation block has to do" and the question standard are in `authoring.md`; "Checks go on a page", "Text written during a session" and "One box per sub-question" are in `pages.md`; "Feedback on this skill", "Calendar" and "Scripts" are in `maintenance.md`.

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
  written. That opener was written to fill a "why" slot: a slot is never a reason for a sentence.
- **An abbreviation is a term: spell it out where it first appears** (owner, 2026-11-15, on "BPTT" used in a
  body line and a box heading without its long form: "word is introduced randomly w/o deabbreviation";
  "non-trivial abbreviations injected randomly"). Applies to pages, verdicts, chat answers and reading briefs, for
  every topic. Abbreviations the owner uses themselves (their profile and their own messages) need no expansion;
  field jargon the tutor brings in does, even when any expert reviewer would know it. The cold reader lists every
  abbreviation not expanded at first use (`test_student.py` prompt). Gap: no script check yet; an expert model
  reader may not notice what it already knows.
- **A symbol is introduced by its mathematical definition** (owner, 2026-11-15, f107: "do you understand that if
  you simply defined gamma mathematically, a lot of questions disappear?"). The page said "gamma = the largest
  slope of the nonlinearity" and drew two questions in a row (why is it 1 for tanh; what "the slopes are the
  diagonal entries" means) that `gamma := sup_z |phi'(z)|` and `J_t = diag(phi'(z_t)) W` would have answered.
  Owner, same day: "it's good to give the intuitive version, but (and it's a rule for the lane) needs to be
  accompanied by a precise formula". So where the content is mathematical, every symbol and every named
  quantity (spectral radius, 2-norm, sigmoid, "direct effect") gets both at first use: the intuitive line and
  the defining formula. Neither replaces the other. Applies to pages, verdicts and chat answers, for every topic.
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
     points to it by name and place. The reader reports this per box (`IMPORTED-GIVENS <box>: ...`) and the
     script fails a round with any. Before publishing, the tutor also reads **every assumption line of the blind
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

     The reader reports this per box (`DECODE` and `EFFORT` lines, Prepare step 5.3) and the script counts it.
   - **Pitched at this owner.** Difficulty comes from what they have demonstrated, not from a target percentage,
     and a misconception is not invented to justify a question.
   - **Not answerable from its own wording, from a cue in the stem, or by copying the line above it.**
   - **Nothing before it gives its answer away,** and it gives away no later answer (held figures, hidden parts).
   - **Every number in it and in its key is computed.**

   Recall and yes/no questions are allowed when they do that job: a due review is recall by design, and a
   binary prediction with a one-sentence reason can be the best question on a page. Several parts are several
   boxes (Rules, "One box per sub-question").
   When the jump from the worked example to a full problem is too large, use a **completion problem**
   in between: work the setup, leave one meaningful step for the owner, then give a changed case to do
   alone. Bring the guidance back when a later task adds a new difficulty (fading: Renkl et al. 2002;
   borrow review, 2026-11-09).
