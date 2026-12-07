# Concepts and mechanisms

The aim is a causal model the owner can run in their head. They should be able to predict what
happens in a case they have not seen, and say why.

## Source-based by default (owner decision, 2026-11-15)

**Corrected the same day (owner, f103): the source feeds a module; it does not replace it.** The first trial ran
as "a pdf and inconveniently framed questions" in chat and the owner rejected it. A concept lesson is a page in
the usual format whose content, order, figures and exercises come from the vetted source (SKILL.md, Prepare).
Where the bullets below say "no page", "reading brief" or "questions in chat", this paragraph wins; what still
holds from them: check the source before naming it, link it per section, note where it is wrong, and the lab.

For concept topics the material is a vetted source, not a tutor-written page.

- **Material:** a textbook chapter, paper or lecture notes, named with section numbers and a link. Check that the
  source exists and that the sections cover what you say before naming them.
- **Problems:** the source's own exercises, its claims to derive or reproduce, or problems the owner poses. The
  tutor does not author explanation blocks for a concept topic.
- **Short questions along the reading are wanted** (owner, 2026-11-15: "questions don't have to be hard - simple
  ones still help maintain the attention"). One or two per section, each a single plain ask that takes no
  decoding: a quantity, a sign, a yes/no with one reason, in mathematical terms where the content is. Easy is
  fine. What is not fine is a simple point wrapped in an ask that takes work to interpret.
- **The tutor's part:**
  - a reading brief of at most five lines (sections, what to skip, what to look for);
  - answers to the owner's questions as they come, short, in mathematical terms where the content is mathematical;
  - the lab: experiments in the owner's setting (below, "Building things");
  - grading the owner's solutions and derivations;
  - a one-line note where the source is wrong or dated.
- **A page is optional:** answer boxes for the source's exercises, if the owner wants to submit there. No
  tutor-authored explanation blocks on it.
- **Stop rule for the mode:** the first source-based session is a 30-minute trial. More than one correction from
  the owner about the tutoring means stop and ask, not repair in the session.

Why: stateful-nets S1 (2026-11-13 to 11-15) drew 18 feedback rows in two days. Tutor-written questions for an
expert were trivial, pedantic or cost more to decode than to answer, and the LLM cold reader rated them worth
answering. More rules and reviewers did not converge; the owner chose to remove the weak link. The loop below
applies to the lab and to explanations the owner asks for. It is not a mandate to write a page.

## Loop: predict, observe, explain

1. **Elicit their model first, when they have one to test.** If the owner already knows something
   about the mechanism, they sketch how they think it works before you teach: a causal chain or
   diagram in words, plus one prediction with confidence. Misconceptions surface here; that's the
   point. If they have nothing to sketch, teach first (SKILL.md: "Attempt first when it pays") and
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

Pick one of these:
- **Transfer:** apply the mechanism to a system the material didn't cover.
- **Teach-back under attack:** the owner explains it; you attack the weakest link until it holds or
  breaks.

## Review items worth adding

- the misconception, phrased as a prediction question whose naive answer is wrong;
- the conditions under which the mechanism reverses or stops mattering.
