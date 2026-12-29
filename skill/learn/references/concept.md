# Concepts and mechanisms

The aim is a causal model the owner can run in their head. They should be able to predict what
happens in a case they have not seen, and say why.

## A module built from a source (the one current procedure, 2026-12-12)

A concept lesson is a page in the usual format whose content, order, figures and exercises come from a vetted
source (owner, 2026-11-15, f103: the source feeds a module; it does not replace it). The first source-based
trial ran as "a pdf and inconveniently framed questions" in chat, with a reading brief and no page, and the
owner rejected it; that mode is retired (`prepare.md`). A reading-only session the owner asks for still
runs on a page: the sections linked, the brief, and a box per question. The page is prepared like any other
(`prepare.md`, steps 4 and 5), and an adapted part follows its passage (`authoring.md`).

- **Material:** a textbook chapter, paper or lecture notes, named with section numbers and a link. Check that the
  source exists and that the sections cover what you say before naming them; link it per section for depth. When a
  source passage already explains a step more clearly than a summary would, assign that passage directly
  (`SOURCE <id>: assigned: <file/pages and focus question>`) with a short notation bridge rather than writing a
  compressed paraphrase that drops causal steps.
- **Explanations:** open on a concrete problem or failure mode in the owner's domain (`STAKE`), show what breaks
  under the simpler alternative before introducing a new mechanism, and keep causal connectives (`because`, `so`,
  `but`) and non-trivial derivation assumptions (`Cov = 0`) in compact full sentences (`authoring.md` E1–E7).
- **Problems:** the source's own exercises, its claims to derive or reproduce, or problems the owner poses,
  each on the page where its idea appears.
- **Short check-ins along the reading are wanted** (owner, 2026-11-15 & `f169`: "questions don't have to be hard -
  simple ones still help maintain the attention"). Break exposition at natural prediction or decision boundaries
  (~1.5 min per check-in in `prep-check`): ask one plain conceptual question on a changed condition using the
  explanation block directly above (`[above]`) without re-dumping its formulas or worked totals into a bloated
  `Given:` footer (`f161`). Easy is fine; decoding cost or re-reading 60 words of duplicated givens is not.
- **The tutor's part besides the page:** answers to the owner's questions as they come, short, in the margin
  and in mathematical terms where the content is mathematical; the lab (below, "Building things"); grading
  the owner's solutions and derivations; a one-line note where the source is wrong or dated.

Why the source leads: stateful-nets S1 (2026-11-13 to 11-15) drew 18 feedback rows in two days. Tutor-written
questions for an expert were trivial, pedantic or cost more to decode than to answer, and the LLM cold reader
rated them worth answering. The source's order and exercises are the remedy; the page is how they are delivered.

## Loop: predict, observe, explain

1. **Elicit their model first, when they have one to test.** If the owner already knows something
   about the mechanism, they sketch how they think it works before you teach: a causal chain or
   diagram in words, plus one prediction with confidence. Misconceptions surface here; that's the
   point. If they have nothing to sketch, teach first (SKILL.md: "The right level of help") and
   use the prediction on the first contrasting case instead.
2. **Contrasting cases.** Give two situations that differ in one factor and have them predict both
   outcomes. Contrasts expose which variables their model actually uses.
3. **Observe.** Show the outcome in the cheapest form that is still honest:
   - a Fermi estimate they compute;
   - a real data series;
   - a toy simulation that you write and run.
   
   They predict before they see it.
4. **Explain the gap.** If the prediction failed, name the misconception and the correct idea in the
   same breath, side by side. Revision needs both active at once. Then they repair their model in
   their own words.
5. **Fresh case.** They predict a new situation without help. Getting it right means the repair
   held. If the jump is too large, put a completion problem in between: you set up the case and
   leave one causal step for them, then give the fresh case (borrow review, 2026-11-09).

## Building things

- **You write the code.** The owner chooses what varies, what stays fixed, what counts as evidence,
  and what result would surprise them.
- **Keep it toy-sized:** about 30–80 lines, fast to run, with thread caps set, and the guard check
  before anything long (see SKILL.md, Machine).
- **Real data.** Name the source and its measurement clock: when a value was known versus when it was
  published. For markets in particular:
  - look-ahead bias;
  - survivorship bias;
  - treating price action as evidence of a particular flow.
  
  Those three are the classic self-deceptions.
- **Pitfall experiments are worth more than tutorials.** "Where does this method break, and how
  would I notice?" For example: where does TabPFN degrade, or how does leakage inflate a score?

**Trap placement.** Put traps in your explanations, or in a plausible but wrong causal story you
offer. Never put them in data or simulation output presented as real.

## Exit test

One meaningful response (SKILL.md, Session shape), one of these:
- **Transfer:** apply the mechanism to a system the material didn't cover.
- **Teach-back under attack:** the owner explains it; you attack the weakest link until it holds or
  breaks.

## Review items worth adding

- the misconception, phrased as a prediction question whose naive answer is wrong;
- the conditions under which the mechanism reverses or stops mattering.
