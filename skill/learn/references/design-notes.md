# Design notes

These notes record why the skill is shaped this way. Read them when you change the skill, not when
running a session.

## Owner interview (2026-10-29)

- **Saved work.** Save the owner both busywork and illusion-of-learning work.
- **Traps.** All four kinds are wanted. Feedback on a wrong statement must be immediate. Coach the
  form of the answer as well as its content.
- **What works:** explaining, debate, and using the idea beyond the material. What fails:
  - passive video;
  - goal-less reading;
  - over-hand-holding;
  - re-testing what is already solid.
- **Time.** Weekdays: medium sessions morning and evening. Weekends: long sessions, morning and
  evening.
- **Papers.** ML/AI, econometrics and finance get depth. Other science is read out of curiosity.
- **Code.** The owner doesn't want to write code, but does own the methodology and data reasoning.
- **Bad days:** shrink the session, don't skip it.
- **Calendar.** Per-topic calendar events. Chosen against both reviewers' advice; the owner's
  reason was that the ICS check-in, never added to Google Calendar, got skipped.
- **Build.** Full v1 at once, with a feedback mechanism. First pilot: a paper (TabPFN). Then one
  pilot per category.

## Research basis (web, 2026-10-29)

- **Desirable difficulties** (Bjork): retrieval, spacing and interleaving hurt short-term performance
  and help long-term learning. Interleaving is weaker for complex material.
- **Bastani et al., PNAS 2025.** Unguardrailed GPT-4 raised practice scores 48% but cut later exam
  scores 17%. A tutor holding the solution and the common mistakes, giving hints only, mostly
  avoided the harm. Hence "prepare the key privately".
- **Productive failure** (Kapur 2021 meta-analysis). Attempting before instruction helps conceptual
  understanding and transfer. Hypercorrection: high-confidence errors, once corrected, are
  corrected best.
- **Conceptual change** (refutation texts, the KReC framework). The misconception and the correct
  idea must be active together. Surprise predicts revision. Hence predict, observe, explain.
- **Expertise reversal** (Kalyuga; Tetzlaff et al. 2025 meta-analysis). Guidance that helps novices
  hurts experts. Matching to "learning styles" has about zero effect.
- **Motor learning.** Chunked practice beats whole-piece repetition. Bad chunk boundaries persist as
  habits.
- **Keshav's three-pass paper reading.** Communication training: roleplay with feedback and a
  debrief. The evidence is small-scale, and simulated talk has an authenticity limit.

## Reviews of the design (2026-10-29)

Fable 5.1 and GPT-6 Astra reviewed the design independently. Both said:
- one skill, with a reference file per type;
- small local state;
- two scripts;
- cap the traps;
- cut tutor-written notes;
- no phone page in v1;
- defer Gemini until a validated need;
- validate through real use before building more.

Both flagged an earlier precedent: a careful curriculum that was never used.

Astra contributed:
- one merged review/error record;
- never planting errors in technique or safety advice, and never fabricating quotes;
- "decision first" is not universal (hard conversations).

Fable contributed:
- "If fewer than three of four pilots happen within a week, stop building; the skill is not the
  bottleneck";
- tag each practical judgement as measured or inferred.

## First real session (2026-10-31): the owner's critique

In the TabPFN pre-reading step the tutor graded open-ended framings like an exam: it marked a
missing "10k samples" scope and the shorthand "universal approximator" as errors, asked for a
metric and split before any dataset existed, required confidence tags on intentions, and added a
trivia guess. The owner: "you're demanding specificity WAY too early"; "wording corrections are
good, just not the core"; "I can be convinced that what you do is useful, but you need to explain".

GPT-6 Astra reviewed it: the owner is mostly right; the failure was misalignment (mixing
comprehension, hypothesis generation, design and trivia, graded against unstated standards).
Evidence: prequestions help even when answered wrongly (Richland et al. 2009), so attempt-first
stays but incomplete foresight isn't penalised; hypercorrection (Butterfield & Metcalfe 2001)
covers checkable factual errors, not mandatory confidence on framings; added guidance becomes
redundant with expertise (Kalyuga et al. 1998). Astra also kept two points: scope matters for the
work decision (say it briefly), and the transfer warning is worth keeping. Resulting rules: prompt
kind, core-idea verdicts, no wording grading, specifics only when needed, confidence only on
checkable claims, one follow-up with a payoff, explain the purpose when asked.

## Language lane: Dutch (2026-11-08, Astra ×2 + Sol)

Reviews: `$LEARN_HOME/tutor-reviews/2026-11-08-astra-dutch.md`, `…-astra-dutch-2.md`, `…-sol-dutch.md`.
The owner delegated pedagogy and chose self-repair first, one error at a time. Sol preferred correction-first, but its own
evidence (Brown, Liu & Norouzian: direct ≈ indirect written CF on average) leaves the owner's preference
decisive. Astra bounded it (Lyster & Ranta 1997; Lyster & Saito 2010; Bitchener & Knoch 2010): at most 2
attempts per error, direct correction for unknown forms and typos. Spacing per Kim & Webb 2022: an immediate
check, then next day, ~1 week, ~3 weeks; no fixed ladder. Translation is a small diagnostic, not the main
drill; the week is a format portfolio (`$LEARN_HOME/topics/dutch/plan.md`). Rules live in
`practical.md` → Languages.

## TabPFN session 2 (2026-11-08): Astra review (`tutor-reviews/2026-11-08-astra.md`)

The session opened with two cold reviews on material the owner never worked through, with no
re-entry, and kept going after signs it wasn't working; the owner called it not useful. Astra: the
governing rule was wrong (testing as the default, teaching as the exception). Changes made: new
opening contract (understanding before retention); attempt-first is conditional; due reviews are
selected for the day's goal (~5 min) after orientation; invalid items are dropped, not failed;
feedback is informative, verdicts not compulsory, counterexamples only for specific misconceptions;
traps only where the owner can catch them, none planned by default; review items need a learning
opportunity plus evidence; a mechanism-first route for papers (`references/paper.md`); checks on a
page built in prep; logistics kept out of the slot. Kept against Astra's advice: none; its "delayed
retrieval after success" was reconciled with the owner's rule (recent material returns until
questioning shows it is known well).

## Borrowed from existing tutor skills

- **sigma** (`github.com/sanyuan0704/sanyuan-skills`): counterexamples for misconceptions; a
  discrimination exit test; recording profile patterns only after two sessions; interleaving.
- **teach** (`github.com/mattpocock/skills`): ground everything in the owner's why ("what do you
  want out of this"); "never trust parametric knowledge" (paper source discipline).
- **claude-tutor** (`github.com/kirilxd/claude-tutor`): a script owns the schema, because agents
  invent field names.

Not borrowed:
- full curricula and roadmaps, and gating on 80% mastery: the flows lesson, and the unit here is a
  session;
- (superseded) HTML lesson generation was rejected as "reading material"; study pages are now built in
  prep with per-answer Submit boxes and gated explanations;
- (superseded) SM-2 ease factors were rejected for a fixed 1/3/7/21-day ladder; the scheduler is now FSRS
  with again/hard/good/easy grades. FSRS's young stabilities assume Anki's same-day learning steps, which the
  script does not have, so with the 2-day floor every grade of a young item gave 2 days (owner, 2026-11-19, f136:
  "what's the point of repeating this endlessly"). `PASS_FLOOR` lifts the interval after a right answer;
  stability and difficulty stay pure FSRS.

### Second harvest (2026-11-09)

148 ideas from 15 public tutor repos, filtered by two outside model reviews (Astra and Fable; the
candidate list and the reviews are private notes, not published).
Adopted:
- grade the unaided answer on four grades; a hint-dependent recall is `again` (both reviewers; Astra's form);
- `review result --retry`: the repair after reteaching is history, not a review (Astra);
- one source for numbers: `DOC_PINS` in `learn.py selftest` pins the doc phrases to the constants, and
  explicit first-due dates obey the `MIN_GAP_DAYS` floor unless `--allow-soon` says why;
- `check_explanations.py --calibrate`: the DeepSeek checklist reviewer measured on labelled fixtures;
- an accuracy item in the DeepSeek checklist and the Astra prep checklist;
- review fingerprints (`learn.py stamp`): ready-check fails a block changed since its Astra review (retired
  2026-11-14: the reader's round is bound to the whole page's hash instead; `--calibrate` now measures the
  factual audit, blind);
- prose: completion problems (fading), generated numbers come from code that ran, slip vs misconception,
  look at the figure image, grade the answer not the claim, a self-explanation box per reading brief.

Deferred ideas wait for named triggers; misgrade correction (`review amend`) waits for an actual
misrecorded grade.

## Out of scope / later

- **A phone page.** Revisit after the check-in freeze ends (2026-11-07), and only if a session was
  skipped because the PC was out of reach.
- **Speech-delivery metrics** from timestamped transcripts.
- **Gemini 4 Argon**, gated as described in `evidence.md`.
- **Seeding the profile from ChatGPT memories.** The owner pastes ChatGPT's answer in.

## Communication design review (Astra, 2026-11-08)

`$LEARN_HOME/tutor-reviews/2026-11-08-astra-comm-design.md`. Changes in `practical.md`: no per-turn
tags (debrief after 3–5 exchanges, observable vs possible effect); real attempts as behavioural experiments
(prediction → attempt → observed); one cue–action plan and one dropped safety behaviour per rep; varied
counterparts; pass criteria on behaviour, not outcomes; "interview questions are bad" replaced by follow-up
vs topic-switch (Huang 2017). Per-turn tags were the main risk: they train self-monitoring.

## Visuals, formulas, worked examples (Astra, 2026-11-14; f074, f075)

`$LEARN_HOME/tutor-reviews/2026-11-14-astra-visuals.md` (prompt, full reply, change table). The owner
rejected a prepared page that had passed every gate: about 3070 words in 4 blocks, 8 display formulas, 0 figures.
The lane had read "connected reasoning" as "continuous prose"; the 2026-11-09 gate (no bullets, paragraphs
averaging 25+ words) rewarded it.

Why each matters, as Astra put it with sources (the citations are Astra's and were not re-checked against the
papers):
- **Figure.** A diagram keeps related facts adjacent, so relations are read off instead of held in working
  memory (Larkin & Simon 1987); explanatory illustrations help most for learners new to the material (Mayer &
  Gallini 1990). It fails when decorative, or when it restates what the text already says (Ainsworth 2006).
- **Displayed formula.** The exact dependency is inspectable and reusable; a relation described in a sentence
  has to be rebuilt by the reader. Story-form helps only for simple problems (Koedinger & Nathan 2004).
- **Worked example.** Studying a worked case beats solving cold while a schema is new (Sweller & Cooper 1985;
  Barbieri et al. 2023, g = 0.48 over 55 studies), should fade into the learner's own steps (Atkinson, Renkl &
  Merrill 2003), and stops helping, then hurts, once the learner is expert (Kalyuga, Chandler & Sweller 1998).
  So R1 and R2 on the stateful-nets page stay optional refreshers.
- Graphic organisers and concept maps: Schroeder & Cenkci 2018 (g = 0.63, 58 comparisons). Seductive details
  hurt: Sundararajan & Adesope 2020.

Rule changes (SKILL.md "Study notes, not essays" and "Figures are prepared, computed and looked at"; Prepare
step 5; `check_explanations.py` (e)(g)(h); `render_check.py`; ledger row `visuals-formulas`):
- a block is a figure, displayed formulas, and steps as lists; fragments are fine; every reasoning step stays;
- figures come from a per-topic script with computed numbers and are looked at in a render before publishing;
- a figure or a later part that answers a question is held until that answer is in;
- the draft may be an essay; a figure pass and a notes pass convert it; reviewers check the result.

Tutor's choice beyond Astra's advice: hard FAILs at 60/45/110/420 words instead of warnings at about 250/500,
and a no-figure exemption only for `practical` topics. One page of evidence; loosen if they force bad splits.
**Withdrawn the same day:** the hard limits, the figure-per-block rule and the formula quota were removed after
the outside lane review ("Lane rework after the outside lane review", below). What stands from this section is
why the three matter and that they are prepared in advance.

Not yet gated, guidance only, per topic type:
- **paper:** an annotated architecture or pipeline figure, the objective with one worked case, the decisive
  result as a figure or table;
- **language:** construction patterns, contrasting utterances side by side, timelines for tense;
- **practical:** a demonstration, notation synchronised with audio, two contrasting responses.

## Test student (owner, 2026-11-14; f080, behind it f076-f079)

A page passed every gate and three Astra rounds, and the owner was still the first reader to notice a trivial
leading question and an under-determined question with a wrong key. Every earlier review was a checklist the
author wrote about what the author already had in mind, pointed at the explanation blocks only; the questions
were reviewed by their author. The owner: "before you present questions and material, have a cold, very critical
'test student' try to go over it."

`scripts/test_student.py`: an independent model gets the page alone (no key, no checklist, no author notes), one
line on the learner and what is revealed during the session; it reads every section, answers every question and
lists BLOCKING and MINOR objections. `learn.py ready-check` needs a round on the page as it stands with no
blocking objection left unfixed or un-overruled (SKILL.md, Prepare step 5.7). The tutor compares the student's
answers with the key. Known limits are in `recurring-feedback.md`, rule `test-student`: the student's sense of
"trivial" is not yet calibrated against the owner's.
Since the lane rework (next section) it is Prepare step 5.3, runs for every topic type, and a second fresh
context does the key comparison instead of the tutor.

## Lane rework after the outside lane review (Astra, 2026-11-14; f079, f084)

The owner, after three complaints in one session had each been answered by patching the page and adding a rule and
a lint: "can you & astra maybe do a few sweeps over the material and the lane itself"; "not the questions, the lane
itself"; "i hope the meta-learning fixes that you're making are for all learning (not just this particular
course)". Brief, reply and the files as they stood before: `$LEARN_HOME/tutor-reviews/2026-11-14-lane-rework/`
(`first-review/`, `before/`; a second review was drafted in `second-review/` and not sent).

Astra's diagnosis: the lane "has built an increasingly elaborate test of compliance with its own instructions".
Three causes:
1. **Learner feedback turned into universal format laws.** "Not a factoid collection" became a minimum paragraph
   length; "too much essay" became word limits, a figure per block and a formula quota; the reviewer's failures
   became required sentences ("In the figure: ...", a decision line per block).
2. **Reviews shared the author's framing and had no independent solution.** Reviewers confirmed the presence of
   parts the author had chosen, and got the author's answer with each question.
3. **Procedural completion was recorded as acceptance.** "Ready means the gate passed"; feedback was marked
   resolved when a check passed, before the owner had seen the result.

What changed, for every topic type:
- **Removed as failures:** the mandatory beat order (why-hook first, example before the first formula), word
  limits (60/45/110/420), the formula quota, the caption length, a figure in every block, the body line pointing
  at every figure, the takeaway ending on a decision, the question lint (ask count, yes/no), the 35-70% target,
  the universal no-recall rule, the cheap model's nine-item teaching checklist, the Astra review file test
  (exists, 400 characters, the word "revis") and the block stamps. The deleted SKILL.md sections are kept
  verbatim in `tutor-reviews/2026-11-14-lane-rework/before/skill-sections-removed.md`.
- **Kept as reviewer criteria** (SKILL.md "What an explanation block has to do", Explain-and-verify item 4):
  notes not essays; figures, formulas and worked examples prepared where the mechanism needs them; nothing on the
  page to satisfy a check (deletion test); pitched at the owner; the givens determine the answer; nothing leaks.
- **Prepare is five steps:** author drafts the whole session and a key excerpt; scripts check function and a cheap
  model audits facts against evidence; two fresh contexts (blind solve and whole-page read with no key, then the
  key comparison); one revision and one verification round; a script binds the verdicts to the page hash and the
  key hash and labels the session "prepared for owner use".
- **Feedback states:** open, awaiting-owner, held, accepted or reopened. Only the owner's quoted words accept a
  row; `held` (2026-12-10) is a change that stood 2 sessions on a topic of the same type (concept, paper,
  practical) without a repeat under its rule.
  A complaint gets a replacement decision (capture, classify, amend the owner of that failure, add a regression
  case, remove what it supersedes).
- **Fixtures:** `scripts/tests/lane-fixtures/` holds the rejected material as small pages with neutral names; what
  each must trigger is in `expected.json`, which is never sent.

Added the same day from the owner's later feedback (each one a functional rule or a reviewer criterion, with a
fixture where one could be built):
- a check question after every explanation block's Ask box (f085; `check_explanations.py`);
- the stem carries its own givens: an `IMPORTED-GIVENS` line per answer box, counted by the script (f086; page-07);
- the stem leaves no doubt about what is to be produced (one output and its standard); mathematical content is
  asked mathematically; a key states what each question checks and its approximations (f087, f089, f091;
  pages 07 to 09). The outside model's own rewording of the question
  (`tutor-reviews/2026-11-14-lane-rework/question-wording-consult/`) was refused by the owner as well, and the
  fully formal version turned out to have no step left in it: the part was withdrawn and its content stated.
  A first rule drawn from that consult ("information, decision, one output") and a "Given / Find" authoring
  format were both dropped the same night as format laws;
- where the solver's work goes: the reader writes a `DECODE` and an `EFFORT` line per box before solving, and a
  box whose work is decoding fails the round (owner: "i spend most of the time decoding you and not on the
  material"; "whatever cold reader we have should check for this"). Easy questions do not fail (owner,
  2026-11-15: "it's ok if you ask simple questions"). An expert model decodes without noticing, so the reader
  is only trusted after it has flagged the must-flag fixtures with its prompt as it stands
  (`calibration.json`; ready-check fails "reader uncalibrated" until then). As written on 2026-11-15 that run
  has not been made: the mechanism is built and unmeasured;
- text written during a session (verdicts, done-notes) is page content: `check_explanations.py --audit` (f088).

Not adopted from the review, or open:
- **Unannounced traps stay for now.** Astra would remove them as a default ("this lane currently struggles to
  distinguish accidental errors from reliable instruction"). It is the owner's call; the Traps table is unchanged.
- **Three runs per critical case, all caught, no blocker on controls** as the release criterion: not met and not
  run in full. Results so far are in `recurring-feedback.md`, row `test-student`.
- **Exemplar set of owner-accepted pages:** none exists yet. The one control page is a fragment the reviewer
  proposed; the reader blocked its question as too elementary in the one run made (with an earlier prompt, in
  which an easy question was a blocking defect).
- **Owner decision, 2026-11-15:** concept topics go source-based (a vetted textbook or paper as the material,
  its exercises or the owner's problems; the tutor answers, runs labs and grades). Prepared explanation pages
  with tutor-written questions are no longer the default there (`references/concept.md`). The gate above still
  applies to any page that does carry static explanations or questions.
- **Hashes of external figures and reveal behaviour:** not bound; the reader is told through `--notes`.
- **Database-rendered pages** (the drill book) are not read by the independent reader.
- SKILL.md still carries dated owner quotes next to the rules they produced. Astra would move all chronology out;
  they were kept where the quote is the rule's only precise statement.
