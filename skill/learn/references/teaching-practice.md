# Learn: what the teaching literature says, tested against the owner's complaints

Written 2026-12-10 after the owner's complaint f158 ("i feel that i'm asking for the most basic tutoring
techniques ... can you check web for maybe similar stuff?"). Three sections: the principles, the test against
twelve complaints, and the gaps that have not been complained about yet.

How it was made:

- Every source cited was opened and read in the parts cited, on 2026-12-10, unless it is marked UNCHECKED. The
  list of what was not opened is at the end.
- Local files are in `$LEARN_HOME/sources/teaching/` (index: `INDEX.md` there). Below they are named
  `teaching/<file>`.
- The lane's files were read as they stood on 2026-12-10 at about 21:50 (`authoring.md` modified 21:45,
  `pages.md`, `maintenance.md`, `prepare.md` 21:46, `recurring-feedback.md` 21:47), while another session was
  editing them. Rules added that evening for f154 to f159 are counted as existing in section 3 and as new in
  section 2.
- The state before 2026-12-09 was taken from the dated quotes in the rules and from
  `references/archive/SKILL-2026-11-16-pre-cut.md`.

## Sources, and what kind of evidence each one is

The strength is given as the source itself states it. Principles below cite the short name.

| Short name | Source | What it is, in its own terms |
| --- | --- | --- |
| Rosenshine | Rosenshine 2012, `teaching/rosenshine-2012-principles-of-instruction.pdf` | Ten principles drawn from three bodies of research (cognitive science, observation of master teachers, studies of cognitive supports). No graded evidence level. |
| Merrill | Merrill 2002, `teaching/merrill-2002-first-principles-of-instruction.pdf` | A synthesis of what instructional design theories agree on. Says itself that support "can only come from evaluation studies". |
| IES 2007 | Pashler et al. 2007, `teaching/pashler-2007-ies-organizing-instruction-and-study.pdf` | A US government panel; each recommendation graded Strong, Moderate or Low. |
| IES 2012 | Woodward et al. 2012, `teaching/woodward-2012-ies-improving-mathematical-problem-solving.pdf` | Same kind of panel; grades Strong, Moderate, Minimal. |
| Mayer | Mayer 2023, `teaching/mayer-2023-research-based-principles-multimedia-instruction.pdf` | Median effect size d over a count of experimental tests per principle. States that most tests are short laboratory studies and that the principles have boundary conditions (strongest for learners new to the material). |
| Sweller | Sweller, van Merriënboer, Paas 2019, `teaching/sweller-vanmerrienboer-paas-2019-cognitive-architecture-20-years-later.pdf` | A review of experimental effects by the theory's authors. |
| CESE | NSW CESE 2017, `teaching/cese-2017-cognitive-load-theory-research-teachers-need.pdf` | A government summary; calls the worked example effect "supported by a substantial number of RCTs". |
| ICAP | Chi and Wylie 2014, `teaching/chi-wylie-2014-icap-framework.pdf` | A hypothesis, with the authors' review of studies consistent with it. |
| DfI | Deans for Impact, *The Science of Learning*, 2nd ed., `teaching/deans-for-impact-science-of-learning-2nd-edition.pdf` | A summary of cognitive science for teachers, with citations; no grading. |
| Shute | Shute 2007, `teaching/shute-2007-focus-on-formative-feedback-ets-rr-07-11.pdf` | A narrative review ending in 31 guidelines. Says "Equivocal findings are not presented"; reports the findings on timing as mixed. |
| Wisniewski | Wisniewski, Zierer, Hattie 2020, `teaching/wisniewski-zierer-hattie-2020-power-of-feedback-revisited.pdf` | A meta-analysis: 435 studies, 994 effect sizes, mean d = 0.48, high heterogeneity. |
| EEF | Education Endowment Foundation 2021, `teaching/eef-2021-teacher-feedback-to-improve-pupil-learning.pdf` | A guidance report based on an evidence review; calls the evidence on timing "inconclusive". |
| NBME | NBME item-writing manual, 2016 edition (read from a university copy, see `INDEX.md`; not saved) | Expert rules from reviewing examination items. No effect sizes. Written for multiple-choice items. |
| CWSEI | CU-SEI / CWSEI clicker guide, `teaching/cwsei-clicker-resource-guide.pdf` | A practitioner guide from observing university science courses. |
| Knuth | Knuth, Larrabee, Roberts 1987, `teaching/knuth-larrabee-roberts-1987-mathematical-writing.tex` | Expert practice (27 rules in section 1). Not experimental. |
| Plain language | Federal Plain Language Guidelines 2011, `teaching/plain-language-action-network-2011-federal-plain-language-guidelines.pdf` | A government writing guideline. Recommends testing the text on readers. |
| NISO | ANSI/NISO Z39.14-1997 (R2015), `teaching/niso-z39-14-1997-r2015-guidelines-for-abstracts.pdf` | A consensus standard for condensing a document. |
| UbD | Wiggins and McTighe 2012, `teaching/wiggins-mctighe-2012-ubd-framework-white-paper.pdf` | A design framework. The white paper reports no test of the framework. |
| Keller | Keller 1987 (read from a course-site copy, see `INDEX.md`; not saved) | A model built from motivation research; two field tests which the paper says had "many uncontrolled aspects". |
| INSPIRE | Wood and Tanner 2012, `teaching/wood-tanner-2012-lecturer-as-tutor-inspire.europepmc.xml` | A summary of Lepper and Woolverton's observations of expert human tutors. The primary study is UNCHECKED. |
| Line length | Nanavati and Bias 2005, `teaching/nanavati-bias-2005-optimal-line-length-literature-review.pdf` | A literature review. Reports that the findings conflict. |
| SRE | Google SRE book, ch. 15, https://sre.google/sre-book/postmortem-culture/ | A description of one company's engineering practice. |
| LearnLM | Jurenka et al. 2024, `teaching/jurenka-2024-towards-responsible-genai-education-learnlm.pdf` | A developer's report: interviews with learners and teachers, and evaluations of its own tutor model. |
| Kestin | Kestin et al. 2025, `teaching/kestin-2025-ai-tutoring-outperforms-active-learning.pdf` | One randomised trial in one university physics course. |

## 1. Principles

Only principles that change what the tutor writes. Grouped by the moment they apply.

### Deciding what a part is for

- **U1. Plan backward.** Fix what the learner will be able to do, then the question that will show it, then the
  part. A part or activity that serves neither is cut. The named failures are "treating the textbook as the
  curriculum" and activity "in which no clear priorities and purposes are apparent". Source: UbD (framework).
- **U2. Show the learner the task at the start.** Say what they will be able to do when the page is done, and
  show the kind of task. Source: Merrill ("Show task"; synthesis); Keller, confidence strategy C1.1 "clearly
  stated ... learning goals" (model); Gagné's second event, "inform learners of the objectives" (read on the NIU
  page only; primary UNCHECKED).
- **U3. Each part opens with the question it answers and why the reader should care now.** "Motivate the reader
  for what follows ... What does the reader know so far? What does the reader expect next, and why?" Source:
  Knuth rule 12 (expert practice); Plain language, "Start by stating the document's purpose and its bottom
  line" (guideline); Keller on relevance: "Why do I have to study this?" (model).
- **U4. Bring back the specific prior knowledge a part builds on before the new material.** "When instruction
  jumps immediately to this new material the learner feels overwhelmed." Source: Merrill (synthesis); Rosenshine
  principle 1; DfI; IES 2007 rec. 5a, pre-questions (Low).
- **U5. Leave out what does not serve the part's question, including true and interesting detail.** Source:
  Mayer, coherence: 18 of 19 tests, median d = 0.86. NBME calls the same thing in a question "window dressing".
- **U6. Pitch to what this learner already knows.** Guidance that helps a novice (worked steps, small pieces)
  costs an expert time and can lower learning: the expertise reversal effect. Source: Sweller (experimental
  effect); DfI.

### Writing an explanation

- **E1. A thing with several interacting parts is built up, not shown whole.** Present the elements one at a
  time, then the full interacting whole: the isolated elements effect, simple-to-complex sequencing. Source:
  Sweller (experimental effect, Pollock et al. 2002 as cited there); Rosenshine principle 2, "Present new
  material in small steps with student practice after each step".
- **E2. Name the main parts before explaining how they work together.** Learners first know "the names and
  characteristics of the main concepts". Source: Mayer, pre-training: 10 of 10 tests, median d = 0.78; the
  chapter says it may not apply to learners who already know the material.
- **E3. Define every variable when it first appears, and say a definition twice in complementary ways**
  (formula and words). Source: Knuth rule 11 (expert practice).
- **E4. Tie the concrete example to the abstract statement explicitly, and move from concrete to abstract.**
  Source: IES 2007 rec. 4 (Moderate); DfI ("start with concrete examples and then gradually 'fade out'").
  Together with E3: the example leads, and it names its quantities as it introduces them.
- **E5. Show, with the thinking behind each step; for a concept, show a case that is one and a near case that
  is not.** Source: Merrill, demonstration principle, "examples and nonexamples for concepts" (synthesis);
  Rosenshine principle 4 (models and worked examples); IES 2007 rec. 2, alternate worked examples with problems
  (Moderate).
- **E6. Formulas are tied together by words that carry the logic.** "Don't use the style of homework papers, in
  which a sequence of formulas is merely listed. Tie the concepts together with a running commentary." Test: the
  sentence still reads when each formula is replaced by "blah". Source: Knuth rules 10 and 13 (expert practice).
- **E7. One name for one thing, one thing per name, the same notation throughout.** Source: Knuth rule 14;
  Plain language, "Use the same term consistently" (guideline); LearnLM rubric, no contradiction with earlier
  turns (developer's rubric).
- **E8. Words sit next to the figure or formula they explain.** Source: Mayer, spatial contiguity: 9 of 9 tests,
  median d = 0.82; CESE: split attention "should be eliminated wherever possible".

### Adapting a source

- **S1. A condensed version keeps the source's purpose, method, results and conclusions, and adds no claim the
  source does not make.** "Do not include information or claims not contained in the document itself." Source:
  NISO (consensus standard).
- **S2. Shortening must not remove the links between statements.** The sentences that say why one line follows
  from another are content. Source: Knuth rule 10 (expert practice). Research on text cohesion (McNamara et al.
  1996: readers new to a subject learn more from the more connected version) is UNCHECKED, known from a search
  summary only.
- **S3. Select by the outcome, then keep what is selected whole.** The source is not the curriculum (U1), but a
  passage that is kept keeps its question and all its definitions. Source: UbD (framework); NISO.
- **S4. Terms and abbreviations are defined at first use in the adapted text, and a change of notation is
  stated.** Source: NISO; Knuth rule 14.

### Writing a question

- **Q1. One question, one important point, and the author can say what it is.** "Each item should focus on an
  important concept or testing point." Source: NBME rule 1 (expert rules).
- **Q2. Ask for the idea to be used, not for a fact or a routine calculation.** Question forms that do this:
  why, what caused it, what if, what if not, how does X compare with Y, what is the evidence. Source: IES 2007
  rec. 7 (Strong; it adds that such questions are most useful once the basic content is known); NBME rule 2;
  CWSEI (most questions should test understanding, prediction or use in a new context, not recall or "Do a
  calculation"; practitioner guide).
- **Q3. A question that can be answered by copying engages the learner less than one that makes them produce
  something the text does not contain.** Source: ICAP (hypothesis with supporting review).
- **Q4. The question can be answered from its own text, and the sentence that asks is focused, closed and
  clear.** Source: NBME rule 3.
- **Q5. Nothing in the question that is not needed to answer it; no trick, no vague term, no detail that points
  the wrong way.** Source: NBME ("window dressing", "red herrings", not "tricky"); IES 2012 rec. 1, deal with
  the problem's "context or language" before it gets in the way (Minimal).
- **Q6. In an instruction, the main point comes before the conditions.** "Place the main idea before exceptions
  and conditions." Source: Plain language (guideline). NBME rule 5 says the opposite for a case-based
  multiple-choice item: the case first, the asking sentence last.
- **Q7. The question practises what the stated outcome says** (U1). Source: Merrill, application principle
  (synthesis); UbD.
- **Q8. Say what a question is for when posing it.** Source: CWSEI ("often with some remark about its purpose";
  practitioner guide).
- **Q9. Between a worked example and a full problem, a problem with some steps done; withdraw the help as the
  learner shows skill.** Source: Sweller (completion problem and guidance fading effects); IES 2007 rec. 2
  (Moderate).
- **Q10. Most answers should come out right, and none should be empty.** Rosenshine: the "optimal success rate
  ... appears to be about 80 percent". CWSEI: "By far the most common failing is to make questions that are too
  easy". INSPIRE: problems "challenging but soluble with effort".
- **Q11. Have someone else read the question before the learner does, and ask them to say it back in their own
  words.** Source: NBME rule 5 ("ask a colleague to review"); Plain language, paraphrase testing.

### Writing feedback on an answer

- **F1. About the answer, not the person; praise sparingly or not at all.** Source: Shute guidelines 1 and
  "Use praise sparingly, if at all" (narrative review); EEF; Wisniewski: reinforcement or punishment d = 0.24.
- **F2. Right or wrong first, then what, how and why.** "Feedback is more effective the more information it
  contains": high-information feedback d = 0.99, corrective feedback d = 0.46. Source: Wisniewski
  (meta-analysis); Shute guideline 2.
- **F3. In pieces small enough to take in; as simple as it can be; tied to the goal.** "Present elaborated
  feedback in manageable units"; "Keep feedback as simple as possible but no simpler"; "Reduce uncertainty
  between performance and goals". Source: Shute guidelines 3 to 6.
- **F4. It answers three questions: what was the goal, how did this answer do, what next.** Source: Hattie and
  Timperley 2007 as restated in Wisniewski and EEF (primary UNCHECKED).
- **F5. The learner gets a chance to use it.** Source: EEF (guidance report).
- **F6. Timing is not settled.** Immediate for hard tasks and procedures; delayed can serve transfer and
  learners who are already proficient. Source: Shute (mixed findings); EEF ("inconclusive"); DfI.
- **F7. Hints go from general to specific and do not always end in the answer.** Source: Shute guideline 16;
  INSPIRE (specific hints as a last resort).
- **F8. Do not interrupt a learner who is working.** Source: Shute guideline 15.

### Pacing and attention

- **T1. Small steps, with something for the learner to do after each.** "Presenting too much material at once
  may confuse students because their working memory will be unable to process it." Source: Rosenshine principle
  2; Mayer, segmenting (learner-paced segments): 7 of 7 tests, median d = 0.67.
- **T2. Many questions, spread through the material, and every answer looked at.** Source: Rosenshine
  principles 3 and 6; CWSEI: questions "distributed throughout", attention "often starts waning after about 10
  minutes of straight lecturing" (practitioner guide); LearnLM: learners asked for "short communications that
  guide them in small steps" and "frequent assessments".
- **T3. Success keeps the learner going.** "Motivation grows when students experience success ... breaking
  complex tasks into manageable steps." Source: DfI; Keller, confidence (model).
- **T4. Old material returns after a gap, as questions.** Source: IES 2007 rec. 1 (spacing, Moderate) and 5b
  (quizzing, Strong). Already the basis of the lane's reviews (`design-notes.md`).

### Layout

- **L1. Mark the structure and the main point.** Outline, headings, pointer words, highlighting of the
  essential material. Source: Mayer, signaling: 26 of 28 tests, median d = 0.70.
- **L2. The most important thing first**, in the document, the paragraph and the sentence. Source: Plain
  language (guideline).
- **L3. A note sits beside the thing it is about** (E8). Source: Mayer, spatial contiguity.
- **L4. Important formulas are displayed.** Source: Knuth rule 16.
- **L5. Moderate line length.** The review recommends 55 to 75 characters per line on screen; readers prefer
  45 to 60; it found "no significant effect of line length ... on comprehension"; longer lines need more space
  between lines. WCAG 2.1 criterion 1.4.8 (level AAA) sets a ceiling of 80 characters. Source: Line length
  (review, conflicting findings); https://www.w3.org/WAI/WCAG21/Understanding/visual-presentation.html.

### Improving the process

- **I1. Each failure gets a written record: cause, and the change that prevents it; the record is reviewed.**
  The fix goes into the system, not into a resolve to be more careful: "you can fix systems and processes to
  better support people making the right choices". "An unreviewed postmortem might as well never have existed."
  Source: SRE (industry practice).
- **I2. For a defect that reached the user, ask which check should have caught it and repair that check.**
  Known in software testing as escape analysis. Source: search summaries only; no primary source opened
  (UNCHECKED).
- **I3. Written instructions alone do not make a model tutor well; structure does.** LearnLM: "most pedagogy is
  too nuanced to be explained with prompting", and prompting "produced unreliable and inconsistent results".
  Kestin: "a system prompt could not reliably provide enough structure to scaffold problems with multiple
  parts", so the platform led students through each part in a fixed sequence and gave the model pre-written
  solutions. Source: developer's report; one trial.
- **I4. The author is the wrong judge of whether the text is clear.** "What is obvious to them is not always
  obvious to their students" (DfI, "curse of knowledge"). Test on a reader (Q11).
- **I5. A short checklist of the few steps that are skipped and costly works; a long one is not read.** Source:
  Gawande and Boorman's checklist guidance, known from a search summary only (UNCHECKED).

## 2. Test set: the twelve complaints

For each: the principles that predict it, the rule the lane had before 2026-12-09, and the verdict.

| # | Complaint | Predicted by | Rule before 2026-12-09 (first words, file, date) | Verdict |
| --- | --- | --- | --- | --- |
| 1 | LSTM cell shown whole (f146) | E1, U4, T1 | "Segment long concepts at conceptual boundaries" and "Central distinction and mechanism, contrasted with what they know" (`SKILL.md`, in the 2026-11-16 archive) | General rule existed and was not followed. The technique (build the new thing from the one in hand, one requirement at a time) was missing. |
| 2 | A number used before its symbol (f145) | E3, E2, E4 | "A symbol is introduced by its mathematical definition ... every symbol and every named quantity ... gets both at first use" (`authoring.md`, 2026-11-15); "each term is defined before use" | Covered by the wording, and not followed. A second rule pulled the other way ("put the worked example before the general statement and formulas") and nothing said how the two fit. That reconciliation was missing. |
| 3 | Long explanation with no short questions (f147) | T1, T2, Q3 | "Short questions along the reading are wanted" (`concept.md`, 2026-11-15, the owner's own words); "and then by its own check question" (`SKILL.md`, 2026-11-14) | Existed and was not followed. |
| 4 | Arithmetic where a conceptual question was wanted; "make the point clear" (f148, f153) | Q1, Q2, Q8 | "ask for reasoning rather than a number plugged into a formula just read" (`prepare.md` and `SKILL.md`, 2026-11-15); "The key says in one sentence what understanding the question checks" | Existed and was not followed. The repair of 2026-12-09 was then scoped to check-ins, and the complaint came back the next day on a section question. |
| 5 | Stem set up one case and asked about another; an idiom ("within reach"); a design the page never showed (f150) | Q4, Q5, E7 | "The stem leaves no doubt about what is to be produced" (`authoring.md`, 2026-11-14); "built only on what you've taught or stated as an assumption" | Existed and was not followed. The gate was bypassed: a stem reworded after the last reader round was bound without being read. |
| 6 | A question whose whole content was a thin point stated just above | Q1, Q3, Q10 | "Not answerable from its own wording, from a cue in the stem, or by copying the line above it"; "A part whose answer follows in one step ... is usually better stated in that verdict than asked" (`authoring.md`, 2026-11-15) | Existed and was not followed. |
| 7 | "Part 4" with no stated purpose, a repeated example, unrelated practical notes (f155) | U1, U3, U5 | "A section opens with what is in hand and what is computed next" (2026-11-15); "Nothing is on the page to satisfy a check. Deletion test"; "no detours onto side material" | Existed and was not followed. Three reader rounds read the part and passed it. The same complaint was made on 2026-11-15 (f105: "you randomly jump into pascanu bound - why?"). |
| 8 | The textbook section was "way better written"; "something was lost in the translation" (f156) | S1, S2, S3 | "the source supplies its content, order, figures and exercises" (`prepare.md` and `SKILL.md`, 2026-11-15); "don't overcompress the material" (2026-11-09) | Existed and was not followed. Nothing compared a part with its passage. |
| 9 | Long stem: setup and freedoms first, the ask last (f157) | Q6, L2 | None on order. The question standard fixed what a stem contains. | Missing. The literature is split: Plain language agrees with the owner, NBME puts the ask last. |
| 10 | The takeaway of a verdict was not marked (f154) | L1, F2, F3 | "Feedback is immediate and informative: correct consequential errors at once, on the core idea (mechanism and relevance ... first, why in 1-2 lines)" (`SKILL.md`) | Order and brevity existed and were not followed (the point sat in the last paragraph of a long verdict). The visual mark was missing. |
| 11 | Narrow column with wide margins; a margin comment wanted in place of an "anything unclear?" box (f152, f149) | L3 for the margin note. L5 predicts the opposite of the column complaint. | None on either. | Missing. For the column, reading the literature would not have helped: it recommends the narrower line. |
| 12 | Feedback given one item at a time and given again; fixes were prose rules that did not stop repeats (f158) | I1, I2, I3 | "A repeat must name its check" (`maintenance.md`, 2026-11-09); "A complaint gets a replacement decision, not another appended rule" (2026-11-14) | Existed and was not followed. The owner asked the same thing on 2026-11-14 (f077: "has noone really considered this before? there must be better learning lanes on the web"). |

**Count.** Of 12: **7 had a rule that was not followed** (3, 4, 5, 6, 7, 8, 12). **3 had the general rule but
not the technique** (1, 2, 10). **2 had no rule** (9, 11).

**What that means.** Mostly missing enforcement. By mid-November the owner's own complaints had already put
most of these rules on the books, in words close to the literature's. The ledger says the same: 125 of its 160
rows are marked as repeats of an earlier row. The ways a rule failed to hold were:

- the check was skipped (5: bound without a reader);
- the check ran and did not detect it (7: three reader rounds);
- no check compared the right two things (8: page against source);
- the rule was written narrower than the complaint (4: check-ins only);
- the text was written in the sitting, where no gate applies (10: verdicts).

The owner is also right that the techniques are basic. Eleven of the twelve are stated in standard sources
(Rosenshine, Merrill, the IES guides, the NBME manual, Shute, Knuth, the plain language guidelines). The lane's
research notes (`design-notes.md`, `evidence.md`) covered how memory is built (retrieval, spacing, difficulty,
worked examples) and never the writing of explanations, questions and feedback, so those rules arrived one
complaint at a time. Where knowledge was missing on 2026-12-09 it was at the level of technique and layout: how
to stage a construction, how to order a stem, how to mark a verdict, how wide to set the column.

## 3. Gaps not yet complained about

### Where the owner's preference and the literature disagree

The owner's preference wins in every one of these. They are listed so that nobody "corrects" the lane toward
the literature.

| Owner's preference | What the literature says | Note |
| --- | --- | --- |
| A wide text column (f152) | 55 to 75 characters per line; WCAG ceiling 80 (L5) | The same review found no significant effect of line length on comprehension, so the cost is small. It says longer lines need more space between lines: worth doing. |
| Notes, lists and fragments, not connected prose (f075) | Knuth rule 10: a running commentary; S2 | The lane already says "Every step of the reasoning is on the page". Complaint 8 shows what happens when the linking words go with the padding. Keep "because", "so", "but" where they carry a step. |
| The ask first in a long stem (f157) | NBME rule 5: the asking sentence last | Plain language supports the owner. NBME writes for case vignettes with answer options. |
| Teach directly; no questioning as a way of withholding (`SKILL.md`, "never make failed attempts the price of instruction") | INSPIRE: over 90% of expert tutors' remarks were questions, hints came before explanations; Chi's tutoring studies (via Wood and Tanner) | Clark, Kirschner and Sweller 2012 (`teaching/clark-kirschner-sweller-2012-fully-guided-instruction.pdf`) support the owner for new material. |
| Conceptual questions, no arithmetic (f148, f153) | IES 2007 rec. 7: deep questions work best after the basic content is mastered; Rosenshine: practice to fluency | The lane's exception (`CALCULATION-IS-THE-POINT`) already covers the case where carrying out the procedure is the skill. |
| Never ask the owner to restate or explain an answer already given (`SKILL.md`, "Don't grade wording") | Rosenshine principle 3 (ask how the answer was found); INSPIRE "Reflective"; Mayer, self-explaining d = 0.61 | "True or false with a one-line reason" keeps most of the benefit inside the owner's rule. |
| No praise (`SKILL.md`) | INSPIRE "Encouraging"; LearnLM rubric "be encouraging" | Shute and Wisniewski agree with the owner. |
| Verdict at once, always | Delayed feedback can serve transfer for proficient learners (F6) | The sources call this unsettled. |

No conflict, though it can look like one: "easy questions are fine" (f096) against CWSEI's "too easy". The
owner also said "not too simple" (f147) and rejected an empty question (complaint 6). Rosenshine's 80% success
rate is on the owner's side. The line is: easy is fine, empty is not.

### Already complained about, and still without a check

Not new gaps, but the likeliest source of a repeat. From the "Gap:" lines in `authoring.md` as read:

- staged construction (complaint 1): "Gap: no check";
- abbreviations spelled out: "no script check yet; an expert model reader may not notice what it already knows";
- the `Point:` line: "nothing judges whether a Point line is a good one except the reader";
- source comparison (complaint 8): "a part whose key names no passage is not compared";
- stem order (complaint 9): a warning, not a failure.

### Ranked gaps

Ranked by how likely each is to produce the next complaint. Weights come from the ledger's rule counts
(`feedback.jsonl`, 160 rows on 2026-12-10): `page-submit` 21 (mostly page mechanics), `question-standard` 13,
`feedback-loop` 13, `visuals-formulas` 9, `explain-and-verify` 8, `example-first` 7, `test-student` 7,
`verdict-core-idea` 5, `verify-claims` 5, `text-level` 4.

**1. A rule that stays prose reaches neither the pages already prepared nor the text written in a sitting, and
the rule file grows by a bullet per complaint.** (I1, I2, I3, I5; weight: `feedback-loop` 13, 125 of 160 rows
are repeats.)

- Lane now: `maintenance.md` says "A complaint gets a replacement decision, not another appended rule".
  `authoring.md` gained six bullets on 2026-12-09 and 12-10 and is 212 lines, each rule carrying its history. A
  page marked ready under an earlier gate shows as not prepared (`prepare.md`), but a rule with no check changes
  no gate: that is how f153 followed f148 within a day.
- Change: (a) `authoring.md` opens with one screen: one line per rule, each ending in the name of the check that
  enforces it or the words "prose only"; quotes and history move to `design-notes.md`. (b) `learn.py feedback
  report` prints the prose-only rules and refuses to close a row as fixed when its rule slug has two or more
  rows and the fix is prose only. (c) A rule that is added or widened bumps the gate version even when its only
  check is the reader prompt, so queued pages are read again.
- Where: `authoring.md`, `maintenance.md`, `learn.py`. Checkable by script: (b) and (c) fully; (a) in form
  (every rule line names a check or says "prose only").

**2. A verdict is written in the sitting with no prepared takeaway and no shape.** (F2, F3, F4, L1, I3; weight:
`verdict-core-idea` 5, `verify-claims` 5, where f088 records "three factual errors in one day in verdicts and
done-notes, none in prepared material".)

- Lane now: core idea first (`SKILL.md`); the page shows a verdict's first substantive
  sentence in bold (`pages.md`, f158), and the key carries a `CONCLUSION:` line per box for it (`prepare.md` step 5 B).
  Hints are prepared with the question (f159).
- Change: the key carries, per question, `TAKEAWAY <label>:` one sentence saying what a right answer shows, and
  the two or three likely mistakes each with its one-line correction (`SKILL.md` already asks for the mistakes).
  A verdict is: the verdict word; the takeaway in bold as its first line; then at most three short lines; then,
  if there is one, the next thing to do. Anything longer goes in a fold.
- Where: `authoring.md` (rule), `prepare.md` step 5.1 (key), `learn.py prep-check` (script: the line exists),
  `serve_page.py verdict` (script: bold text starts within the first 200 characters; length warning), the
  reader in its `--hints` pass (reader only: does the takeaway match the `Point:` and `Checks:` lines).

**3. The page never tells the learner where it is going, and nothing checks that each part and question leads
there.** (U1, U2, U3, Q7, L1; weight: `explain-and-verify` 8, `example-first` 7; f105, f122, f155 and f160 are
all "why is this here".)

- Lane now: the key names "the one capability this session builds" (`prepare.md`), for the tutor only. Each
  part states its own question and the reader reports `PURPOSE` and `OFF-TOPIC` (f155). There is no page-level
  outcome on the page and no check that parts and questions serve the exit question.
- Change: the page opens with two to four lines: what the owner will be able to do at the end (the kind of
  exit task, without its answer), and one line per part naming the question it answers. The reader adds one
  line per part and per question box: `SERVES <label>: <the step of the exit task it builds> | none`; `none`
  blocks.
- Where: `authoring.md` (rule), `assets/page-skeleton.html` (the place for it), `check_page.py` (script:
  present), reader prompt in `scripts/test_student.py` (reader only: alignment).
- Caution: `authoring.md` says "a slot is never a reason for a sentence". The opener must be the real exit
  task and must pass the deletion test, or it becomes the next ritual line.

**4. Nothing holds a term or a symbol to one meaning across a page, its verdicts and the topic's other pages.**
(E7, S4; weight: `visuals-formulas` 9, `text-level` 4; in complaint 5 both "within reach" and "the other way
round" were new wordings for things the page already had names for.)

- Lane now: "One set of numbers"; a departure from the source's notation is stated under the formula
  (2026-12-10). No rule on synonyms or on a symbol reused with a second meaning.
- Change: the key keeps a `TERMS:` table for the topic (symbol or term, meaning, where introduced). A stem, a
  hint and a verdict use only the page's names for the page's objects.
- Where: `authoring.md` (rule), `prepare.md` (key), `check_explanations.py` (script: a symbol defined twice
  with different right-hand sides; a listed synonym used), reader prompt (reader only: "two names for one
  thing, or one name for two things: list them").

**5. A concept is shown by an example and not by the near case where it stops applying.** (E5, Q2; weight:
`question-standard` 13.)

- Lane now: "use contrasting cases when the boundary matters" (`SKILL.md`, Explain-and-verify step 3) and the
  contrasting cases in `concept.md`; prose, no check. Since 2026-12-09 every question is conceptual by default
  ("which of two", "does it change"), and such a question is fair only when the explanation has shown where the
  boundary lies.
- Change: a block that introduces a definition or a condition shows one case that meets it and one near miss
  that fails, each named as such, unless the boundary is the block's own question. Reader line: `BOUNDARY
  <block>: shown | asked | not needed | missing`.
- Where: `authoring.md` (rule), reader prompt in `scripts/test_student.py`. Reader only.

**6. Nobody looks at whether the questions land at the right difficulty.** (Q10, T3; weight: f147 "not too
complex (but also not too simple)", f096, f123.)

- Lane now: "Difficulty comes from what they have demonstrated, not from a target percentage". The verdicts
  (`right`, `partial`, `wrong`) are stored per box and never summarised.
- Change: at the close, `learn.py` prints for the page the share of boxes right on the first submit. A page
  where every box was right in one line, or where fewer than about six in ten were right, is noted in the next
  prep. Information for the author, not a target to hit.
- Where: `learn.py` (close or `status`), `prepare.md`. Fully by script.

**7. A figure and the lines that use it can sit far apart.** (E8, L3; weight: `visuals-formulas` 9.)

- Lane now: figures are prepared, computed and looked at; a figure that answers a question is held. Nothing on
  where a figure sits relative to its text, or on labels inside the figure against a separate legend.
- Change: a figure sits directly before or after the first block that reads it, with its labels on the figure;
  a verdict that leans on a formula restates it.
- Where: `authoring.md`; `render_check.py` can warn when a figure and the first block that names it are more
  than one window height apart (script, heuristic); the rest is for the reader.

**8. A part with several new objects does not name them before the mechanism.** (E2.) Lowest: Mayer's chapter
says the effect may vanish for learners who know the field, the lane already hands over a glossary for papers
(`paper-glossary`), and a naming line is easy to turn into filler. Change, only for a part that introduces four
or more new symbols: one line listing them with a few words each, before the first formula. Where:
`authoring.md`; `check_explanations.py` can count new symbols per block (script).

## Not opened (UNCHECKED)

Cited above only through another source, or not at all:

- Hattie and Timperley 2007, "The Power of Feedback" (through Wisniewski and EEF).
- Gagné, Briggs and Wager 1992 (through the NIU page).
- Lepper and Woolverton 2002, the INSPIRE study (through Wood and Tanner).
- Haladyna, Downing and Rodriguez 2002, the 31 item-writing guidelines (search summaries only: 27 textbooks and
  27 studies; a later review reportedly found most guidelines not empirically based).
- Crouch and Mazur 2001 and Mazur's ConcepTests (download refused).
- VanLehn 2011 (download refused; a search summary gives human tutoring d = 0.79 and step-based tutoring
  systems d = 0.76 against no tutoring).
- Graesser, Person and Magliano 1995; Anderson, Corbett, Koedinger and Pelletier 1995 (not obtained).
- Ausubel's advance organizers (search summaries only; the two reported effect sizes, 0.21 and 0.41, disagree).
- McNamara, Kintsch, Songer and Kintsch 1996 on text cohesion (search summary only).
- Gawande and Boorman, "A Checklist for Checklists" (server error); software escape analysis (no primary
  source).
- Halmos 1970, "How to Write Mathematics" (not obtained).
- NBME Item-Writing Guide, 6th edition (a form stands in front of it; the 2016 edition was read from a
  university copy).
- Keller's 1987 paper was read from a course-site copy, not the publisher's.
- "LearnLM: Improving Gemini for Learning" (arXiv 2412.16429) is saved; only its abstract and introduction were
  read.
- The books under "Worth buying" in `INDEX.md` were not opened.
