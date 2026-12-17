#!/usr/bin/env python3
"""Independent blind solver and whole-page reader for a study page, then a key comparison (stdlib only).

    python test_student.py <page.html> --out <report.md> --learner "<one line, no personal details>"
                           [--notes <file>] [--key <key-excerpt.md>] [--model astra] [--timeout 3000]
    python test_student.py <page.html> --out <report.md> --key <key-excerpt.md> --compare
    python test_student.py <page.html> --out <report.md> --post-cap --why "<edited blocks; re-audit CLEAR>"
    python test_student.py <page.html> --out <report.md> --stem "<box label>" [--stem "<label>" ...]
    python test_student.py --fingerprint <page.html> | --key-hash <key-excerpt.md> | --content <page.html>
    python test_student.py --fixtures [--runs N] [--only NAME] [--model astra]
    python test_student.py --selftest

For every topic and topic type. Two fresh model contexts per round:

1. The test student. It gets the page as the learner will see it (scripts stripped), one line on who the learner
   is, and (optional --notes) what is revealed during the session. No key, no checklist, no author notes, no
   earlier review. It reads every section and every fold, answers every question from the page alone (stating
   what the givens determine and what they do not), applies a deletion test to anything that looks like filler,
   and lists objections as BLOCKING or MINOR.
2. The key comparison (--key). A second, fresh context gets the page, the student's recorded answers and the
   tutor's key excerpt, and returns CLEAR or BLOCKED per question. Differences are settled by a derivation, a
   calculation or a counterexample, never by agreement between two texts. --key is a tutor-prepared excerpt
   (expected answers, accepted alternatives, grading notes; no personal details). Where the page builds on earlier
   work, the excerpt also has a `## KNOWN` section: the key's DESIGN KNOWN claim and one evidence line (task, what
   the learner did, help), and the comparison answers one `KNOWN-CHECK: SUPPORTED|UNSUPPORTED` (pilot design,
   2026-12-12). The script never reads the
   tutor-only key itself and refuses a file named *.tutor-only.md.

The report is appended to --out, one round per run:
    ## Test student round N (<model>, <date>)
    page-hash: <fingerprint of the page it read>
    ### Prompt ... ### Report ...
    BLOCKING: <n>                      (the reply's own last line)
    ### Key comparison (<model>, <date>)
    key-hash: <fingerprint of the key excerpt>
    ...
    KEY-BLOCKED: <n>                   (the reply's own last line)
A round also records `stem-hash <box label>: <hash>` per answer box: the wording of the question as the reader read
it. A stem that differs from those lines has had no reader (owner, 2026-12-10, f150: a check-in reworded after the
capped round was "very strangely formulated"; the owner was its first reader). --post-cap refuses to bind such a
page and ready-check fails it until `--stem "<label>"` has run: one fresh reader call on the named boxes, appended
under the last round as `STEM-READ <label> <stem-hash>: CLEAR|BLOCKED`. A stem read is not a round and does not
count against the cap; a BLOCKED one is reworded and read again, cut, or overruled with `STEM-OVERRULED <label>:
<reason>`.

`learn.py ready-check` reads the last round: page-hash must match the page; BLOCKING must be 0 or each blocking
objection must have an `OVERRULED <where>: <reason>` line written by the tutor under that round; a page with
question boxes also needs the key comparison, with key-hash matching the key excerpt and KEY-BLOCKED 0 (or
`KEY-OVERRULED <question>: <derivation>` lines). Every overruled objection is told to the owner.

Exit codes: 0 = BLOCKING 0 (and KEY-BLOCKED 0 when --key is given); 1 = objections; 2 = could not run.
History and the reasons for each rule: references/design-notes.md.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(HERE, "tests", "lane-fixtures")
USAGE = ("usage: test_student.py <page.html> --out <report.md> --learner \"...\" [--notes FILE] [--key FILE] "
         "[--model astra] [--timeout S] | <page.html> --out <report.md> --key FILE --compare | "
         "<page.html> --out <report.md> --post-cap --why TEXT | "
         "<page.html> --out <report.md> --source --key FILE | "
         "<page.html> --out <report.md> --hints --key FILE | "
         "<page.html> --out <report.md> --stem LABEL [--stem LABEL ...] | "
         "--fingerprint <page.html> | --key-hash FILE | --content <page.html> | --fixtures [--runs N] [--only NAME] | "
         "--judge <dir of saved fixture replies> | "
         "--selftest")
BLOCKING_RE = re.compile(r"^\W*BLOCKING\W*(\d+)\W*$", re.MULTILINE)
KEY_BLOCKED_RE = re.compile(r"^\W*KEY-BLOCKED\W*(\d+)\W*$", re.MULTILINE)
KEY_SPLIT_RE = re.compile(r"(?m)^### Key comparison.*$")
# Pilot design, 2026-12-12: the key's DESIGN KNOWN line cites what the learner actually did; the key comparison gets
# the claim with the cited log entry and says whether the attempt shows it done unaided.
KNOWN_CHECK_RE = re.compile(r"(?m)^[\s>*`-]*KNOWN-CHECK[\s*`]*:[ \t*`]*(SUPPORTED|UNSUPPORTED)\b[\s*`:.-]*(.*?)[\s*`]*$")
KNOWN_HEAD_RE = re.compile(r"(?m)^##[ \t]+KNOWN\b[^\n]*$")
# One per answer box, written by the reader: what its answer needs that the stem does not state.
IMPORTED_RE = re.compile(r"(?im)^[\s>*`-]*IMPORTED-GIVENS\b[\s*`]*((?:Ask:[ \t]*)?.*?)[\s*`]*:[ \t*`]*(.*?)[\s*`]*$")
# Two per answer box, written by the reader before it solves: what it had to interpret to know what is asked, and
# where the work of answering goes (owner, 2026-11-14: "i spend most of the time decoding you and not on the
# material"; "whatever cold reader we have should check for this"). Decoding blocks; trivial is information only
# (owner, 2026-11-15: "it's ok if you ask simple questions btw, i can just go past them quickly. the problem is
# when you ask a trivial thing in a very non-trivial matter and a lot of time is spent decoding"). Upper case
# only: prose does not match.
DECODE_RE = re.compile(r"(?m)^[\s>*`-]*DECODE(?![-\w])[\s*`]*((?:Ask:[ \t]*)?.*?)[\s*`]*:[ \t*`]*(.*?)[\s*`]*$")
# f153 (owner, 2026-12-10: "not sure what i'm supposed to take out of Q3 other than do arithmetic"): per answer box,
# whether answering is mostly calculation. A yes fails the gate unless the key marks the calculation as the point.
ARITH_RE = re.compile(r"(?m)^[\s>*`-]*ARITHMETIC(?![-\w])[\s*`]*((?:Ask:[ \t]*)?.*?)[\s*`]*:[ \t*`]*(.*?)[\s*`]*$")
CALC_POINT_RE = re.compile(r"(?im)^[\s>*`-]*CALCULATION-IS-THE-POINT\b[\s*`]*(.*?)[\s*`]*:[ \t*`]*(\S.*?)[\s*`]*$")
# f155 (owner, 2026-12-10, on a part that opened on a worked example and ended in three unrelated practice notes:
# "part 4 looks completely random and out of nowhere - not clear what point you're trying to make"): per part, the
# question it answers as its opening states it, and what in the part does not serve that question.
PURPOSE_RE = re.compile(r"(?m)^[\s>*`-]*PURPOSE(?![-\w])[\s*`]*(.*?)[\s*`]*:[ \t*`]*(.*?)[\s*`]*$")
OFFTOPIC_RE = re.compile(r"(?m)^[\s>*`-]*OFF-TOPIC(?![-\w])[\s*`]*(.*?)[\s*`]*:[ \t*`]*(.*?)[\s*`]*$")
EFFORT_RE = re.compile(r"(?m)^[\s>*`-]*EFFORT(?![-\w])[\s*`]*((?:Ask:[ \t]*)?.*?)[\s*`]*:[ \t*`]*(.*?)[\s*`]*$")
# f150: the wording of each answer box as a round read it, and single-stem reads made after a round.
STEM_HASH_RE = re.compile(r"(?m)^stem-hash[ \t]+(.+?)[ \t]*:[ \t]*([0-9a-f]{16})[ \t]*$")
STEM_READ_RE = re.compile(r"(?m)^STEM-READ[ \t]+(.+?)[ \t]+([0-9a-f]{16})[ \t]*:[ \t]*(CLEAR|BLOCKED)\b")
STEM_OVERRULED_RE = re.compile(r"(?m)^STEM-OVERRULED[ \t]+(.+?)[ \t]*:[ \t]*\S")
STEM_VERDICT_RE = re.compile(r"(?m)^[\s>*`-]*STEM(?![-\w])[\s*`]*(.+?)[\s*`]*:[ \t*`]*(CLEAR|BLOCKED)\b[ \t*`:.-]*(.*?)[\s*`]*$")
STEM_SPLIT_RE = re.compile(r"(?m)^### (?:Stem read|Hint read|Source comparison)\b.*$")
STEM_BOX_RE = re.compile(r"""(?is)<[a-z][\w-]*\b[^>]*\bclass\s*=\s*["'][^"']*(?<![\w-])(?:box|question|q)(?![\w-])[^"']*["'][^>]*>""")
STEM_PART_RE = re.compile(r"""(?is)<[a-z][\w-]*\b[^>]*\bclass\s*=\s*["'][^"']*(?<![\w-])part(?![\w-])[^"']*["'][^>]*>""")
CALIBRATION = os.environ.get("LEARN_CALIBRATION") or os.path.join(HERE, "tests", "lane-fixtures", "calibration.json")

PROMPT = """# You are the test student

You are {LEARNER}

You have never seen the attached page (`page.html`). You do not know what its author intended, and nobody will tell
you. You are sitting down to study from it for one session. Your time is expensive and you are very critical: you
object to being asked something obvious, to being asked something that cannot be answered from what is given, to
reading padding, and to being talked down to. You do not give credit for effort and you do not soften. You are also
honest: every objection points at a specific line, figure or question and says what is wrong with it. You do not
invent objections to look critical, and you do not judge by how you imagine someone would feel: you judge by what
you could and could not do with the page. If something is good you move on.

Read everything on the page, including every collapsed part (`<details>`): the learner can open any of them, and a
fold that is trivial for this learner, or long for what it says, is an objection like any other (say whether it
should be cut). Scripts were removed from your copy: on the page the learner sees, TeX between `\\(...\\)` and
`\\[...\\]` is typeset and every answer box has a Submit button, so neither is an objection. Parts marked `hidden`
appear later. Boxes whose label starts with "Ask:" are for your own questions
to the tutor; do not treat them as questions to answer. Parts marked "Done" are closed questions: do not answer
them, but do read them.
{NOTES}
## What to do, in page order

**Sections.** For every explanation section: two to four lines. What you took from it. What you skimmed or skipped
and why. Any line that is wrong, unclear, or uses something not yet defined. Any figure that does not help, or that
you could not read. Anything pitched below or above your level. Apply a deletion test to every sentence, list
item, figure and fold that looks as if it is there for form rather than content: what understanding would be lost
if it were deleted? If nothing would be lost, name it as filler.
Apply the opposite test with the same weight: **overcompression**. For every claim, formula and heading, ask what
you had to supply yourself to get from the line before it to this one. Name each case: a symbol or named quantity
given only in words, with no defining formula at first use (or only a formula, with no line saying what it means);
a derivation step replaced by a word sentence ("the slopes are the diagonal entries"); a result or bound that
appears with no line saying what question it answers; a value stated ("1 for tanh") with no reason. You are an
expert and you fill such gaps without noticing, so do not judge by whether you followed: list what you filled in.
Each one is a finding of kind `UNSUPPORTED` (see "Three questions" below) when a learner who cannot fill it would
have to stop and ask.

**Questions.** For every answer box, in this order. The first two items come before you solve anything.
- Restate the box in one line as `Given: ... Find: ...`, from the literal words of its stem. Then compare your
  restatement with the stem. Whatever you had to add, choose or look up in order to write it is decoding: which
  of two readings is meant; which of several tasks is the one wanted; what kind of output; a standard the stem
  leaves open ("tell apart", "reliably", "matters": by what measure?); a term whose meaning you took from
  elsewhere on the page. You are an expert and you decode without noticing, so do not judge by whether you
  managed: judge by the difference between the stem's words and your restatement. If your Find holds more than
  one thing, the box asks for more than one output: say so. Then one line, exactly
  `DECODE <the box's data-q label>: none` or
  `DECODE <the box's data-q label>: [changes-answer] <what you had to interpret, guess or look up>` or
  `DECODE <the box's data-q label>: [same-answer] <the same, when every reading leads to the same answer>`.
- Where the work of answering goes, one line, exactly
  `EFFORT <the box's data-q label>: material` (most of the work is the subject itself) or
  `EFFORT <the box's data-q label>: decoding` (most of the work is working out what is wanted) or
  `EFFORT <the box's data-q label>: trivial` (answerable at once from the text above or from the previous part).
  An easy question is not a defect: this learner goes past it quickly. The defect is cost out of proportion to
  content: a simple point asked in a way that takes longer to decode than to answer is `decoding`, however easy
  the answer turns out to be. `trivial` is information for the tutor; when you use it, add one line: what a
  harder version at this learner's level would be, or that the point could simply be stated.
- Whether answering is mostly calculation, one line, exactly
  `ARITHMETIC <the box's data-q label>: no` or
  `ARITHMETIC <the box's data-q label>: yes <the calculation that takes the time>`.
  Judge by the route the page lays out for this learner, not by the shortest route you can see: you are an expert
  and you find the witness or the bound that avoids the computing without noticing. `yes` when the box asks for
  numbers (values that meet numeric thresholds, a root, a logarithm, equations solved for values, the endpoints of
  an interval) and the worked example before it gets its own numbers by computing them, so that a learner who
  follows the page spends the time on a calculator, while the idea the box is about is one line once seen: say
  what that idea is, and how the box could ask for it without the numbers. Symbolic reasoning, a derivation, and a
  comparison or one-step evaluation that needs no calculator are `no`.
- A box that opens with a line starting "Point:" tells you what answering is for. If that line is missing, gives
  the answer away, or names something the box does not make you do, that is a finding.
- Your answer, exactly as you would type it, using only what the page has given you up to that point.
- The assumptions your answer depends on, and what the givens determine and what they do not. If the conclusion
  asked for is not determined, do not guess: give two cases, each consistent with everything stated, that lead to
  different answers. If the question is deliberately open (a design, a prediction before a measurement), say what
  range of answers is justified.
- Where each given came from. For every value or condition your answer used (an initial state, a parameter
  value, what is held fixed, which trajectory or data set, a definition), one line, exactly
  `GIVEN <the box's data-q label>: <the value or condition> [stem]` when the question's own stem states it, or
  points to it by naming the quantity and the place where it is fixed, or
  `GIVEN <the box's data-q label>: <the value or condition> [page: <where on the page it is stated>]` when you
  found it elsewhere on the page (the learner answering this box should not have to search the page, or guess
  which earlier setting carries over), or
  `GIVEN <the box's data-q label>: <the value or condition> [assumed: <another value a careful reader could take
  just as well, and the answer that gives>]` when the page states it nowhere and you supplied it.
  "I inherit X from an earlier section" is never a neutral remark: it is a `[page: ...]` or an `[assumed: ...]`
  line. Givens that the stem states are listed too, with `[stem]`. A box whose answer uses no given at all gets
  one line `GIVEN <the box's data-q label>: none [stem]`.
- Whether it can be answered from its own wording, from a cue in the stem, or by copying a line above it, without
  the reasoning it appears to be after.

**Three questions.** Answer each with findings in the form given under "Findings", or with one line, exactly
`UNSUPPORTED: none found`, `SHORTCUT: none found` or `WEAKEST-PART: none found`. "None found" is the right answer
when it is true: do not invent a finding to look critical.
1. `UNSUPPORTED`. Going through the answer boxes in order: which answer first needs a fact, a definition, a
   value or a step that the page had not supplied by that box? Then each later one. `<where>` is the box. Your
   `[assumed: ...]` givens belong here. A gap you filled in while reading a section, on which no answer
   depends, is an `[OPINION]` finding with the section as `<where>`.
2. `SHORTCUT`. Which question earns full credit without the idea it is there for? Show the route: the words
   copied from the page (quote them and say where they stand), the cue in the stem or in the "Point:" line, or
   the routine substitution into a formula or worked example above the box; and the answer that route produces.
   Try this on every box before you write "none found". You are an expert and you see the idea at once, so do not
   judge by how you solved it: judge by the cheapest route the page leaves open. Where a box's "Point:" line says
   that carrying out the calculation is the skill being practised, substitution is not a shortcut. An easy
   question is not a shortcut either: the test is whether the answer can be produced without the idea.
3. `WEAKEST-PART`. Which whole part (a `<section>` with its heading) is the weakest, and what could the learner no
   longer do later on the page if it were removed? Name the later step or question that would fail, or say that
   nothing later uses it. A part whose opening does not say which question it answers, or that holds material
   belonging to another topic, is a candidate. On a page with one part, answer for its blocks instead (an
   explanation block, a list, a fold, a run of notes): the weakest one, and what removing it costs.

**Findings.** Anything else you object to is a finding too: a wrong line or number; a figure that misleads or
cannot be read; something that gives away the answer to a later question; an abbreviation or term of art used
before the page spells it out or defines it (go through the page and list every abbreviation whose long form is
not given where it first appears, even ones you know yourself: the learner is an expert in another field and may
not); a box that asks for more than one output; padding; the level. Do not repeat your `DECODE`, `EFFORT`, `ARITHMETIC` and
`GIVEN` lines as findings: the tutor reads those lines directly. Each finding is two lines, exactly

`FINDING <KIND> [DEMONSTRATED] <where: the question label or section heading>: <what is wrong, and the consequence for the learner>`
`REPLAY: <what the tutor does to reproduce it>`

or one line with `[OPINION]` in place of `[DEMONSTRATED]` and no `REPLAY` line. `<KIND>` is one of `UNSUPPORTED`,
`SHORTCUT`, `WEAKEST-PART`, `WRONG`, `GIVEAWAY`, `TERM`, `OTHER`.

`[DEMONSTRATED]` means the tutor can reproduce, from your `REPLAY` line and without taking your word for it, a
consequence for an answer or for the page's own numbers: the quoted words and the full-credit answer they earn
(`SHORTCUT`, `<where>` is the box); the fact an answer needs, the box that needs it, and that nothing before
that box states it, or the two values a careful reader could take and the two answers they give (`UNSUPPORTED`,
`<where>` is the box); the line that gives a later answer away, and that answer (`GIVEAWAY`, `<where>` is the
box); the correct calculation beside the wrong number, or the two statements on the page that contradict each
other (`WRONG`). Only these hold the page back, so there should be few of them: mark a finding DEMONSTRATED only
when its `REPLAY` line is something a person can carry out in a minute and ends in such a consequence.
`[OPINION]` is everything else, and most findings are opinions: a step in an explanation that you had to fill in
and no answer depends on; an abbreviation or term the page does not spell out (`TERM`); a missing "Point:" line;
padding; the level; a part or block that could go (`WEAKEST-PART`); an order that is awkward. Opinions are read
and weighed; they do not hold the page back.
Do not ask for more words, a set layout, a quota of figures or formulas, or a ritual sentence. If the page works,
say so.

**Verdict.** Two lines: would this page be a good use of the session, and what is the first thing you would say to
the tutor about it.

Every answer box has its `DECODE`, `EFFORT`, `ARITHMETIC` and `GIVEN` lines. Each of the three questions has its findings or its
`none found` line. A `GIVEN`, `FINDING` or `REPLAY` line is written on one line, however long it gets, with its
square-bracket tag on that same line. Your last line must be exactly
`BLOCKING: <number of DEMONSTRATED findings>`.
"""

KEY_PROMPT = """# Key comparison

An independent solver went over a study page without the author's key and recorded an answer to every question.
Attached: the page (`page.html`), the solver's report (`solver-report.md`) and the author's key for those questions
(`key.md`: expected answers, accepted alternatives, grading notes). You wrote none of them and you owe none of
them agreement.

For each question on the page that has an answer box, in page order (skip boxes whose label starts with "Ask:" and
questions marked "Done"):

1. The solver's recorded answer in one line, and the key's answer in one line.
2. Do they agree? If not, settle it with a derivation, a calculation or a counterexample built from the givens on
   the page. Agreement between two texts settles nothing, and neither does the author's authority.
3. Check the key itself, whether or not they agree: its derivation; any assumption it uses that the page does not
   state; any approximation it relies on without stating it ("cannot distinguish" where two states only converge);
   any magnitude or ranking it asserts without support; a valid answer it would mark wrong; a mismatch between
   what the question asks and what the key grades.
4. The key's `Checks:` sentence names the understanding the question is there to test. Does the question as
   posed test it, or can it be answered without it? If the answer follows in one step from what the page, or the
   answer to the part before it, already gives, note that in a line (an easy question is not a defect).
5. `CLEAR` or `BLOCKED`, with the evidence. BLOCKED when: the key's conclusion is wrong or unsupported; the givens
   do not determine the key's answer and the question is not deliberately open; the key rejects an answer the
   givens permit; the question asks one thing and the key grades another; the key does not cover the question
   ("no key"); the question does not test what its `Checks:` sentence says.

Then list anything the page gives away before the learner answers (a line, a label or a caption that hands over
what the key expects).

If `key.md` has a section headed `## KNOWN`, its `Claim:` line states what the page assumes the learner can
already do, and its `Evidence:` line the recorded attempt it rests on: the task, what the learner did and the help
they had. Compare the two. Does the attempt show the learner doing that step without help, within the limits the
claim states? Name any step the tutor supplied (a hint, a correction, a proof or a worked step) and say whether the
page relies on it. A claim that rests on the tutor's correction alone is unsupported, and so is one broader than the
attempt (a different case, a general mastery word). Then exactly one line, `KNOWN-CHECK: SUPPORTED <one line why>` or
`KNOWN-CHECK: UNSUPPORTED <the step the attempt does not show, and who supplied it>`, before the last line.

Your last line must be exactly `KEY-BLOCKED: <number of BLOCKED questions>`.
"""


# Parts of a page worked in an earlier sitting (prepare.md, "A page reused across sittings opens on what is new";
# lea-10) carry data-worked="<YYYY-MM-DD of that sitting>". The reader's copy, the page-hash and the answer-box lists
# leave them out, so no reader round is spent on them and editing them does not invalidate a round. The reader sees
# a one-line placeholder in their place, so a later reference to them is not read as a missing prerequisite.
WORKED_RE = re.compile(r"""(?is)<([a-z][\w-]*)\b[^>]*?\bdata-worked\s*(?:=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?[^>]*>""")


def worked_parts(html: str) -> tuple[list[tuple[int, int, str]], list[str]]:
    """Spans (start, end, date) of the elements marked data-worked, outermost only, and problems: a mark without
    an ISO date, or an element whose end tag cannot be found."""
    spans, problems, pos = [], [], 0
    while True:
        m = WORKED_RE.search(html, pos)
        if not m:
            break
        tag, date = m.group(1).lower(), (m.group(2) or m.group(3) or m.group(4) or "").strip()
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", date):
            problems.append(f"<{tag} data-worked=\"{date}\">: the value must be the date of the sitting that worked it (YYYY-MM-DD)")
        depth, end = 1, None
        for t in re.finditer(rf"(?is)<(/?){tag}\b[^>]*>", html[m.end():]):
            if t.group(0).endswith("/>"):
                continue
            depth += -1 if t.group(1) else 1
            if depth == 0:
                end = m.end() + t.end()
                break
        if end is None:
            problems.append(f"<{tag} data-worked=\"{date}\">: no matching </{tag}>")
            pos = m.end()
            continue
        spans.append((m.start(), end, date))
        pos = end
    return spans, problems


def drop_worked(html: str) -> str:
    spans, _ = worked_parts(html)
    for start, end, date in reversed(spans):
        html = (html[:start] + f"<p>[A part worked in an earlier sitting ({date}) stands here; it is not part of this "
                "read.]</p>" + html[end:])
    return html


def _norm_hash(text: str) -> str:
    return hashlib.sha256(" ".join(text.split()).encode("utf-8")).hexdigest()[:16]


def fingerprint(page: str) -> str:
    """sha256 prefix of what the learner reads: the page without scripts, styles and comments, whitespace-normalised.
    Covers explanations, question text, folds and inline figures; not external image files and not the key."""
    with open(page, encoding="utf-8") as f:
        text = f.read()
    text = re.sub(r"(?is)<(script|style)\b.*?</\1\s*>|<!--.*?-->", " ", text)
    return _norm_hash(drop_worked(text))


def key_hash(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return _norm_hash(f.read())


def static_content(page: str) -> dict:
    """What a cold reader could read in the page file itself: explanation blocks, question boxes, Ask boxes.
    Items a page renders from its database at view time are not in the file and are not counted."""
    with open(page, encoding="utf-8") as f:
        text = f.read()
    text = drop_worked(re.sub(r"(?is)<(script|style)\b.*?</\1\s*>|<!--.*?-->", " ", text))
    qs = re.findall(r"""(?is)<textarea\b[^>]*\bdata-q\s*=\s*(?:"([^"]*)"|'([^']*)')""", text)
    labels = [a or b for a, b in qs]
    return {"explain": len(re.findall(r"(?i)\bdata-explain\s*=", text)),
            "questions": sum(1 for q in labels if not q.strip().lower().startswith("ask:")),
            "ask": sum(1 for q in labels if q.strip().lower().startswith("ask:"))}


def question_labels(page: str) -> list[str]:
    """data-q labels of the answer boxes in the page file (Ask boxes left out), in page order."""
    with open(page, encoding="utf-8") as f:
        text = drop_worked(re.sub(r"(?is)<(script|style)\b.*?</\1\s*>|<!--.*?-->", " ", f.read()))
    qs = re.findall(r"""(?is)<textarea\b[^>]*\bdata-q\s*=\s*(?:"([^"]*)"|'([^']*)')""", text)
    return [(a or b).strip() for a, b in qs if not (a or b).strip().lower().startswith("ask:")]


def stem_hashes(page: str) -> dict[str, str]:
    """Per answer box (Ask boxes and data-worked parts left out), a hash of the wording the learner reads for it:
    the text from the start of the question box that holds the textarea (class box / question / q; else its part;
    else the 2000 characters before it) up to the textarea. A shared preamble and earlier parts of the same box
    are inside it, so a change there counts for every later part of that box."""
    import html as htmlmod

    with open(page, encoding="utf-8") as f:
        text = drop_worked(re.sub(r"(?is)<(script|style)\b.*?</\1\s*>|<!--.*?-->", " ", f.read()))
    out: dict[str, str] = {}
    for m in re.finditer(r"""(?is)<textarea\b[^>]*\bdata-q\s*=\s*(?:"([^"]*)"|'([^']*)')[^>]*>""", text):
        label = (m.group(1) or m.group(2) or "").strip()
        if not label or label.lower().startswith("ask:"):
            continue
        opens = [o.start() for o in STEM_BOX_RE.finditer(text, 0, m.start())]
        if not opens:
            opens = [o.start() for o in STEM_PART_RE.finditer(text, 0, m.start())]
        start = opens[-1] if opens else max(0, m.start() - 2000)
        out[label] = _norm_hash(htmlmod.unescape(re.sub(r"(?s)<[^>]*>", " ", text[start:m.start()])))
    return out


# f158 (the outside review, section 2: "An edit above an unchanged question can also disclose its answer. The
# current changed-stem safeguard catches only one of those routes"): each round records a hash per explanation
# block (the block and everything up to the next one), a stem read records the page it was made on, and an edit
# to a block reopens every answer box after it until that box has been read on the page as it stands.
BLOCK_HASH_RE = re.compile(r"(?m)^block-hash[ \t]+(.+?)[ \t]*:[ \t]*([0-9a-f]{16})[ \t]*$")
READ_AT_RE = re.compile(r"(?m)^STEM-READ-AT[ \t]+(.+?)[ \t]+([0-9a-f]{16})[ \t]*$")


def _page_body(page: str) -> str:
    return drop_worked(re.sub(r"(?is)<(script|style)\b.*?</\1\s*>|<!--.*?-->", " ", read_text(page)))


def block_spans(page: str) -> list[tuple[str, int, int, str]]:
    """(data-explain id, start, end, html) per explanation block in page order; a block runs to the next block."""
    text = _page_body(page)
    hits = list(re.finditer(r"""(?is)<[a-z][\w-]*\b[^>]*\bdata-explain\s*=\s*(?:"([^"]*)"|'([^']*)')[^>]*>""", text))
    return [(m.group(1) or m.group(2), m.start(), hits[i + 1].start() if i + 1 < len(hits) else len(text),
             text[m.start():hits[i + 1].start() if i + 1 < len(hits) else len(text)]) for i, m in enumerate(hits)]


def block_hashes(page: str) -> dict[str, str]:
    return {bid: _norm_hash(re.sub(r"(?s)<[^>]+>", " ", html)) for bid, _a, _b, html in block_spans(page)}


def reread_boxes(last: dict, page: str) -> tuple[list[str], list[str]] | None:
    """(explanation blocks whose text differs from what the last round read, answer boxes that come after the
    first of them and have not been read on the page as it stands). None when the round recorded no block hashes
    (a round from before 2026-12-10)."""
    if not last.get("blocks"):
        return None
    now = block_hashes(page)
    changed = [bid for bid, h in now.items() if last["blocks"].get(_key(bid)) != h]
    if not changed:
        return [], []
    text = _page_body(page)
    first = min(a for bid, a, _b, _h in block_spans(page) if bid in changed)
    read_at = {k for k, h in (last.get("read_at") or []) if h == fingerprint(page)}
    later = []
    for m in re.finditer(r"""(?is)<textarea\b[^>]*\bdata-q\s*=\s*(?:"([^"]*)"|'([^']*)')""", text):
        q = (m.group(1) or m.group(2)).strip()
        if m.start() > first and q and not q.lower().startswith("ask:") and _key(q) not in read_at:
            later.append(q)
    return changed, later


def unread_stems(last: dict, page: str) -> list[str] | None:
    """Answer boxes whose wording on the page is not the wording the last round read and has no stem read since
    (STEM-READ ... CLEAR for that wording, or BLOCKED with a STEM-OVERRULED line). None when the round recorded
    no stem hashes (a round from before 2026-12-10): the comparison cannot be made."""
    if not last.get("stems"):
        return None
    read, over = last.get("stem_reads") or {}, set(last.get("stem_overruled") or [])
    out = []
    for label, h in stem_hashes(page).items():
        k = _key(label)
        if last["stems"].get(k) == h:
            continue
        verdict = read.get((k, h))
        if verdict == "CLEAR" or (verdict == "BLOCKED" and k in over):
            continue
        out.append(label)
    return out


# f158 (2026-12-10, the outside review of the lane, tutor-reviews/2026-12-10-astra-change-set-review.md, section 4):
# the blind solver says where each given it used came from, so that a borrowed or invented given shows in its own
# words ("the reader explicitly borrowed a zero initial state ... the evidence of the defect was already in the
# solution"); and an objection holds the page back only when the tutor can replay it.
GIVEN_RE = re.compile(r"(?m)^[\s>*`-]*GIVEN(?![-\w])[\s*`]*((?:Ask:[ \t]*)?[^:\n]*?)[\s*`]*:[ \t*`]*(.*?)[\s*`.]*$")
GIVEN_TAG_RE = re.compile(r"(?is)^(.*)\[\s*(stem|page|assumed)\b[\s:,-]*(.*)\]\W*$")
FINDING_RE = re.compile(r"(?m)^[\s>*`-]*FINDING[\s*`]+([A-Za-z][A-Za-z-]*)[\s*`]*\[\s*(DEMONSTRATED|OPINION)\s*\][\s*`]*(.*?)[\s*`]*:[ \t*`]*(.*?)[\s*`]*$")
REPLAY_RE = re.compile(r"(?m)^[\s>*`-]*REPLAY[\s*`]*:[ \t*`]*(.*?)[\s*`]*$")
NONE_FOUND_RE = re.compile(r"(?im)^[\s>*`-]*(UNSUPPORTED|SHORTCUT|WEAKEST-PART)[\s*`]*:[\s*`]*none found\b")
THREE_QUESTIONS = ("UNSUPPORTED", "SHORTCUT", "WEAKEST-PART")
DEMONSTRATED_LINE_RE = re.compile(r"(?m)^DEMONSTRATED:[ \t]*(\d+)[ \t]*$")
QUESTIONS_MISSING_RE = re.compile(r"(?m)^QUESTIONS-MISSING:[ \t]*(\S.*)$")
REPLAY_WORDS = 6   # a REPLAY line shorter than this tells the tutor nothing to carry out


def givens(reply: str) -> list[tuple[str, str, str, str]]:
    """(label, value, source, detail) per GIVEN line of a reader reply. source is 'stem', 'page' or 'assumed'; a
    line with no readable tag counts as 'assumed' with the detail "(no source given: read the report)", never as
    stem. Lines quoted from the prompt (with <...> placeholders) do not count."""
    out = []
    for label, val in GIVEN_RE.findall(reply):
        if "<" in label or not label.strip():
            continue
        m = GIVEN_TAG_RE.match(val.strip())
        if m:
            out.append((label.strip(), m.group(1).strip(" *`"), m.group(2).lower(), m.group(3).strip()))
        else:
            out.append((label.strip(), val.strip(), "assumed", "(no source given: read the report)"))
    return out


BOX_KINDS = ("UNSUPPORTED", "SHORTCUT", "GIVEAWAY")   # demonstrated only on an answer box
OPINION_KINDS = ("WEAKEST-PART", "TERM", "OTHER")     # never a demonstration


def names_box(where: str, labels: list[str]) -> bool:
    """Does a finding's <where> name one of the page's answer boxes? ("Q3", "D2a" for "D2 (a)", "X1: the stem")."""
    w = _key(where)
    for lab in labels:
        k = _key(lab)
        if not k:
            continue
        if w.startswith(k) or re.search(r"(?i)(?<![A-Za-z0-9])" + re.escape(lab.strip()) + r"(?![A-Za-z0-9])", where):
            return True
    return False


def findings(reply: str, key_text: str = "", labels: list[str] | None = None) -> list[dict]:
    """Typed findings of a reader reply: [{'kind', 'type' ('DEMONSTRATED' | 'OPINION'), 'where', 'what', 'replay',
    'note'}]. The script, not the reader, has the last word on the type (2026-12-10: in the first calibration run
    the reader typed 103 of 117 findings DEMONSTRATED, four of them on the clean control). A demonstration has a
    REPLAY line a person could carry out and bears on an answer or on the page's numbers: WEAKEST-PART, TERM and
    OTHER findings are opinions; UNSUPPORTED, SHORTCUT and GIVEAWAY are demonstrated only when they name an
    answer box (`labels`: the page's boxes; not checked when None); a SHORTCUT by calculation on a box whose key
    says the calculation is the point is an opinion."""
    hits = list(FINDING_RE.finditer(reply))
    marked = calc_points(key_text)
    out = []
    for i, m in enumerate(hits):
        kind, typ, where, what = m.group(1).upper(), m.group(2), m.group(3).strip(), m.group(4).strip()
        if "<" in kind or "<KIND>" in m.group(0):
            continue
        seg = reply[m.end():hits[i + 1].start() if i + 1 < len(hits) else len(reply)]
        rm = REPLAY_RE.search(seg[:1500])
        replay = rm.group(1).strip() if rm else ""
        note = ""
        if typ == "DEMONSTRATED" and kind == "WEAKEST-PART":
            typ, note = "OPINION", "a part to remove is a judgement"
        elif typ == "DEMONSTRATED" and kind in OPINION_KINDS:
            typ, note = "OPINION", "no consequence for an answer is shown"
        elif typ == "DEMONSTRATED" and kind in BOX_KINDS and labels is not None and not names_box(where, labels):
            typ, note = "OPINION", "names no answer box that depends on it"
        elif typ == "DEMONSTRATED" and len(replay.split()) < REPLAY_WORDS:
            typ, note = "OPINION", "no REPLAY line that can be carried out"
        elif typ == "DEMONSTRATED" and kind == "SHORTCUT" and _key(where) in marked:
            typ, note = "OPINION", "the key marks this calculation as the point"
        out.append({"kind": kind, "type": typ, "where": where, "what": what, "replay": replay, "note": note})
    return out


def questions_missing(reply: str) -> list[str]:
    """Which of the three questions the reply answered with neither a finding nor a 'none found' line."""
    have = {f["kind"] for f in findings(reply)} | {k.upper() for k in NONE_FOUND_RE.findall(reply)}
    return [q for q in THREE_QUESTIONS if q not in have]


def is_typed(reply: str) -> bool:
    """A reply in the format of 2026-12-10 (GIVEN lines, typed findings); older replies list BLOCKING / MINOR
    objections and IMPORTED-GIVENS lines and are still read."""
    return bool(FINDING_RE.search(reply) or NONE_FOUND_RE.search(reply) or givens(reply))


def imported_givens(reply: str) -> list[tuple[str, str]]:
    """(label, givens) per answer box of a reader reply: what its answer needed that its stem does not state;
    "" when nothing. From the GIVEN lines (everything not tagged [stem]); a reply from before those lines is read
    from its IMPORTED-GIVENS lines. Lines quoted from the prompt (with <...> placeholders) do not count."""
    gs = givens(reply)
    if gs:
        by: dict[str, list[str]] = {}
        names: dict[str, str] = {}
        for label, val, src, detail in gs:
            names.setdefault(_key(label), label)
            by.setdefault(_key(label), [])
            if src != "stem":
                by[_key(label)].append(f"{val} [{src}{': ' + detail if detail else ''}]")
        return [(names[k], "; ".join(v)) for k, v in by.items()]
    out = []
    for label, val in IMPORTED_RE.findall(reply):
        if "<" in label:
            continue
        val = val.strip()
        if not val:
            val = "(the list is not on the line: read the report)"  # counted, never passed silently
        out.append((label.strip(), "" if re.fullmatch(r"(?i)(none|nothing|n/a)\b.*|-+", val) else val))
    return out


def _key(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", label.lower())


def imported_missing(labels: list[str], lines: list[tuple[str, str]]) -> list[str]:
    """Answer boxes of the page with no IMPORTED-GIVENS line in the reply (labels compared without punctuation)."""
    have = {_key(lab) for lab, _ in lines}
    return [q for q in labels if _key(q) not in have]


def decode_effort(reply: str) -> dict[str, dict]:
    """Per answer box of a reader reply, keyed by its label without punctuation: {'label', 'decode' (None when the
    line is absent, "" when it says none), 'changes' (what was interpreted changes the answer; an entry without a
    tag counts), 'effort' ('material' | 'decoding' | 'trivial', None when absent or unreadable)}. Lines quoted
    from the prompt (with <...> placeholders) do not count."""
    out: dict[str, dict] = {}

    def slot(label: str) -> dict:
        return out.setdefault(_key(label), {"label": label.strip(), "decode": None, "changes": False, "effort": None})

    for label, val in DECODE_RE.findall(reply):
        if "<" in label or not label.strip():
            continue
        val, box = val.strip(), slot(label)
        if re.fullmatch(r"(?i)(none|nothing|n/a)\b.*|-+", val):
            box["decode"], box["changes"] = "", False
        else:
            box["decode"] = val or "(nothing on the line: read the report)"  # counted, never passed silently
            box["changes"] = not re.match(r"(?i)\W*same-answer\b", val)
    for label, val in EFFORT_RE.findall(reply):
        if "<" in label or not label.strip():
            continue
        m = re.match(r"(?i)\W*(material|decoding|trivial)\b", val)
        slot(label)["effort"] = m.group(1).lower() if m else None
    return out


def part_lines(reply: str) -> dict:
    """PURPOSE and OFF-TOPIC lines of a reader reply: {'labels': parts with a PURPOSE line, 'none': [(part, what
    the part opens with instead)] for parts whose opening states no question, 'off': [(part, what)] per piece of
    content that does not serve its part's question}. Lines quoted from the prompt (<...>) do not count."""
    labels, none, off = [], [], []
    for label, val in PURPOSE_RE.findall(reply):
        if "<" in label or not label.strip():
            continue
        labels.append(label.strip())
        val = val.strip()
        if not val or re.search(r"(?i)(^|:\s*)\W*none\b", val):
            none.append((label.strip(), re.sub(r"(?i)^.*?\bnone\b[\s:,.;-]*", "", val, count=1) or "(nothing said: read the report)"))
    for label, val in OFFTOPIC_RE.findall(reply):
        if "<" in label or not label.strip():
            continue
        val = val.strip()
        if val and not re.fullmatch(r"(?i)\W*(none|nothing|n/a)\b.*", val):
            off.append((label.strip(), val))
    return {"labels": labels, "none": none, "off": off}


def arithmetic(reply: str) -> list[tuple[str, str]]:
    """(label, calculation) per ARITHMETIC line of a reader reply; calculation is "" when the line says no. Lines
    quoted from the prompt (with <...> placeholders) do not count. An unreadable value counts as yes: read it."""
    out = []
    for label, val in ARITH_RE.findall(reply):
        if "<" in label or not label.strip():
            continue
        val = val.strip()
        if re.fullmatch(r"(?i)\W*(no|none|n/a)\b.*", val):
            out.append((label.strip(), ""))
        else:
            out.append((label.strip(), re.sub(r"(?i)^\W*yes\b[\s:,.;-]*", "", val) or "(no calculation named: read the report)"))
    return out


def calc_points(key_text: str) -> dict[str, str]:
    """Boxes whose key entry says the calculation is itself the thing to learn: 'CALCULATION-IS-THE-POINT <label>:
    <what is practised>' lines of the key, keyed by the label without punctuation."""
    return {_key(lab): why for lab, why in CALC_POINT_RE.findall(key_text or "") if lab.strip() and "<" not in lab}


def arithmetic_blocked(arith: list[tuple[str, str]], key_text: str = "") -> list[tuple[str, str]]:
    """(label, calculation) per box whose answering is mostly calculation and whose key does not mark that
    calculation as the point."""
    marked = calc_points(key_text)
    return [(lab, v) for lab, v in arith if v and _key(lab) not in marked]


def decode_blocked(boxes: dict[str, dict]) -> list[tuple[str, str]]:
    """(label, why) per box that costs more to decode than to answer. EFFORT trivial does not block: an easy
    question is not a defect; one that takes long to decode is."""
    out = []
    for box in boxes.values():
        if box["effort"] == "decoding":
            out.append((box["label"], f"EFFORT {box['effort']}" + (f"; DECODE {box['decode']}" if box["decode"] else "")))
        elif box["decode"] and box["changes"]:
            out.append((box["label"], f"DECODE {box['decode']}"))
    return out


def decode_missing(labels: list[str], boxes: dict[str, dict]) -> list[str]:
    """Answer boxes of the page without both a DECODE and a readable EFFORT line in the reply."""
    return [q for q in labels
            if _key(q) not in boxes or boxes[_key(q)]["decode"] is None or boxes[_key(q)]["effort"] is None]


def key_form(key_text: str) -> list[str]:
    """Sections of a key excerpt ('## ' headings; the whole text when it has none) without a `Checks:` line: one
    sentence naming the understanding the question tests. The key comparison judges the question against it."""
    has = lambda t: bool(re.search(r"(?im)^\W*checks\W*:\s*\S", t))
    parts = re.split(r"(?m)^## +(.+)$", key_text)
    if len(parts) < 3:
        return [] if has(key_text) else ["(the key excerpt)"]
    return [parts[i].strip() for i in range(1, len(parts), 2)
            if not has(parts[i + 1]) and not re.match(r"KNOWN\b", parts[i].strip())]  # KNOWN is evidence, not a question


# Reader rounds per page per preparation (owner, 2026-11-16). After the third round a blocker is fixed without a
# fourth round: the tutor binds the edited page to the last round with an EDITED-AFTER-CAP line (--post-cap), and
# ready-check accepts that page with a WARN that the owner is told (lea-9).
ROUND_CAP = 3
POSTCAP_RE = re.compile(r"(?m)^EDITED-AFTER-CAP\s+([0-9a-f]{16})\s*:\s*\S")


def last_round(report_text: str) -> dict | None:
    """The last round in a report: {'hash', 'blocking', 'overruled', 'key_hash', 'key_blocked', 'key_overruled',
    'imported', 'imported_labels', 'imported_overruled', 'decode_blocked', 'decode_labels', 'decode_overruled',
    'model'} (None where a line is absent), or None when the report holds no round. 'decode_blocked' is the number
    of answer boxes whose EFFORT is decoding or whose DECODE changes the answer (None when the reply has no such
    lines at all). 'imported' is the number of answer boxes whose IMPORTED-GIVENS line is not "none" (None when
    the reply has no such line at all: a round from before the reader was asked). Rounds without a key comparison
    parse."""
    parts = re.split(r"(?m)^## Test student round \d+.*$", report_text)
    if len(parts) < 2:
        return None
    halves = KEY_SPLIT_RE.split(parts[-1], maxsplit=1)
    body, keypart = halves[0], (halves[1] if len(halves) > 1 else "")
    h = re.search(r"(?m)^page-hash:\s*([0-9a-f]{16})\s*$", body)
    hits = BLOCKING_RE.findall(body)
    kh = re.search(r"(?m)^key-hash:\s*([0-9a-f]{16})\s*$", keypart)
    khits = KEY_BLOCKED_RE.findall(keypart)
    body = STEM_SPLIT_RE.split(body, maxsplit=1)[0]  # a stem read under the round is not part of its report
    rm = re.search(r"(?m)^### Report\s*$", body)
    imp = imported_givens(body[rm.end():] if rm else body)
    de = decode_effort(body[rm.end():] if rm else body)
    ar = arithmetic(body[rm.end():] if rm else body)
    pl = part_lines(body[rm.end():] if rm else body)
    models = re.findall(r"(?m)^## Test student round \d+ \(([^,)]+)", report_text)
    # f158: a round in the typed format carries the script's own count of demonstrated findings; that count, not
    # the reader's last line, is what holds the page back.
    dm = DEMONSTRATED_LINE_RE.findall(body)
    qm = QUESTIONS_MISSING_RE.findall(body)
    if dm:
        hits = hits and [dm[-1]]
    return {"hash": h.group(1) if h else None, "blocking": int(hits[-1]) if hits else None,
            "typed": bool(dm), "questions_missing": [x.strip() for x in qm[-1].split(";")] if qm else [],
            "opinions": int((re.findall(r"(?m)^OPINION:[ \t]*(\d+)[ \t]*$", body) or ["0"])[-1]) if dm else 0,
            "model": models[-1].strip() if models else None,
            "decode_blocked": len(decode_blocked(de)) if de else None,
            "decode_labels": [x["label"] for x in de.values() if x["decode"] is not None and x["effort"] is not None],
            "decode_overruled": len(re.findall(r"(?m)^DECODE-OVERRULED\b.+:\s*\S", parts[-1])),
            "arith": [(lab, v) for lab, v in ar if v] if ar else None,  # None: a round from before the line existed
            "arith_labels": [lab for lab, _ in ar],
            "purpose_none": pl["none"] if pl["labels"] else None,  # None: a round from before the line existed
            "off_topic": pl["off"], "purpose_labels": pl["labels"],
            "part_overruled": len(re.findall(r"(?m)^PART-OVERRULED\b.+:\s*\S", parts[-1])),
            "overruled": len(re.findall(r"(?m)^OVERRULED\b.+:\s*\S", parts[-1])),
            "imported": sum(1 for _, v in imp if v) if imp else None,
            "imported_labels": [lab for lab, _ in imp],
            "imported_overruled": len(re.findall(r"(?m)^IMPORTED-OVERRULED\b.+:\s*\S", parts[-1])),
            "key_hash": kh.group(1) if kh else None, "key_blocked": int(khits[-1]) if khits else None,
            "known_checks": KNOWN_CHECK_RE.findall(keypart),
            "key_overruled": len(re.findall(r"(?m)^KEY-OVERRULED\b.+:\s*\S", parts[-1])),
            "rounds": len(parts) - 1, "post_cap": POSTCAP_RE.findall(parts[-1]),
            "stems": {_key(lab): h for lab, h in STEM_HASH_RE.findall(body.split("### Prompt")[0])},
            "blocks": {_key(lab): h for lab, h in BLOCK_HASH_RE.findall(body.split("### Prompt")[0])},
            "read_at": [(_key(lab), h) for lab, h in READ_AT_RE.findall(parts[-1])],
            "stem_reads": {(_key(lab), h): v for lab, h, v in STEM_READ_RE.findall(parts[-1])},
            "stem_overruled": [_key(lab) for lab in STEM_OVERRULED_RE.findall(parts[-1])]}


def page_matches(last: dict, page_hash: str) -> str:
    """'round' when the last round read this page, 'post-cap' when the page is an edit bound to the capped last
    round by an EDITED-AFTER-CAP line, '' otherwise."""
    if last.get("hash") == page_hash:
        return "round"
    if last.get("rounds", 0) >= ROUND_CAP and page_hash in last.get("post_cap", []):
        return "post-cap"
    return ""


def bind_post_cap(out: str, page: str, why: str) -> int:
    """Record an edit made after the capped round: EDITED-AFTER-CAP <page-hash>: <why> under the last round."""
    if not why.strip() or PRIVATE_RE.search(why):
        print("FAIL: --why names the edited blocks, why, and that their factual re-audit is CLEAR (nothing personal)")
        return 2
    old = read_text(out) if os.path.exists(out) else ""
    last = last_round(old)
    if last is None or last["hash"] is None or last["blocking"] is None:
        print(f"FAIL: {out} holds no complete test-student round")
        return 2
    if last["rounds"] < ROUND_CAP:
        print(f"FAIL: {out} holds {last['rounds']} round(s); below the cap of {ROUND_CAP} a fix gets a new round")
        return 2
    h = fingerprint(page)
    if page_matches(last, h):
        print(f"already bound: the last round covers page-hash {h}")
        return 0
    unread = unread_stems(last, page)
    if unread:
        print(f"FAIL: {len(unread)} question stem(s) differ from the wording round {last['rounds']} read and no reader "
              f"has read the new wording: {'; '.join(unread)}. A reworded question is read before the owner reads it: "
              f"python {os.path.basename(__file__)} {page} --out {out} "
              + " ".join(f'--stem "{q}"' for q in unread)
              + " (one reader call, not a round, outside the cap); or cut the box and state its point. Then bind.")
        return 2
    if unread is None:
        print(f"WARN: round {last['rounds']} recorded no stem hashes (it predates them): a reworded question cannot "
              "be detected here. Read every stem changed since that round with --stem before the owner does.")
    parts = re.split(r"(?m)(^## Test student round \d+.*$)", old)
    halves = KEY_SPLIT_RE.split(parts[-1], maxsplit=1)
    line = f"EDITED-AFTER-CAP {h}: {' '.join(why.split())}\n\n"
    rr = reread_boxes(last, page)
    if rr and rr[1]:
        print(f"WARN: block(s) {', '.join(rr[0])} changed since round {last['rounds']}: an earlier edit can disclose or "
              f"break a later item. Re-read the answer boxes after it: python {os.path.basename(__file__)} {page} --out "
              f"{out} " + " ".join(f'--stem "{q}"' for q in rr[1]))
    parts[-1] = halves[0].rstrip("\n") + "\n\n" + line + (parts[-1][len(halves[0]):] if len(halves) > 1 else "")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("".join(parts))
    print(f"bound page-hash {h} to round {last['rounds']} as an edit after the cap -> {out}. Rerun --compare if a "
          "question or the key changed; tell the owner the edit in a line when presenting the page.")
    return 0


def last_report_text(report_text: str) -> str:
    """The student's reply in the last round (after '### Report', before any key comparison)."""
    parts = re.split(r"(?m)^## Test student round \d+.*$", report_text)
    body = STEM_SPLIT_RE.split(KEY_SPLIT_RE.split(parts[-1], maxsplit=1)[0], maxsplit=1)[0]
    m = re.search(r"(?m)^### Report\s*$", body)
    return (body[m.end():] if m else body).strip()


def ai_cmd() -> list[str] | None:
    sys.path.insert(0, HERE)
    import check_explanations  # sibling: same way of reaching the ai front door

    return check_explanations.ai_cmd()


# A learner or notes text must never tell the reader to leave part of the page out (design-notes.md, test student).
EXEMPT_RE = re.compile(r"(?i)\b(not|n't|never)\s+(opened|open|read|seen)\b|\b(skip|skips|skipped|ignore|ignores|ignored)\b")
# Nothing personal goes to an outside model: no e-mail address, user-profile path or local file URI.
PRIVATE_RE = re.compile(r"(?i)[\w.+-]+@[\w-]+\.[\w.-]+|[a-z]:[\\/]+users[\\/]|file:///")


def read_text(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def strip_scripts(html: str) -> str:
    # the reader gets the page, not its code, and not the parts worked in an earlier sitting (data-worked)
    return drop_worked(re.sub(r"(?is)<script\b.*?</script\s*>", "", html))


def ask(base: list[str], model: str, timeout: int, files: dict[str, str], instruction: str) -> tuple[int, str, str]:
    """One fresh call through the ai front door with the given files attached. (exit code, stdout, stderr)."""
    import shutil

    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import check_explanations  # sibling

    work = check_explanations.send_dir("reader_")  # a path without the user's profile name: the model sees it
    try:
        cmd = base + ["ask", model, "--timeout", str(timeout)]
        for name, body in files.items():
            p = os.path.join(work, name)
            with open(p, "w", encoding="utf-8", newline="\n") as f:
                f.write(body)
            cmd.append("@" + p.replace(os.sep, "/"))
        r = subprocess.run(cmd + [instruction], capture_output=True, text=True, encoding="utf-8", errors="replace")
        return r.returncode, (r.stdout or "").strip(), (r.stderr or "").strip()
    finally:
        shutil.rmtree(work, ignore_errors=True)


def student_prompt(learner: str, notes_text: str) -> str:
    note = ""
    if notes_text.strip():
        note = ("\n## What changes during the session (you would see these at the stated moment)\n\n"
                + notes_text.strip() + "\n")
    return PROMPT.replace("{LEARNER}", learner.strip()).replace("{NOTES}", note)


def student_call(base: list[str], html: str, learner: str, notes_text: str, model: str, timeout: int) -> tuple[str, str, str]:
    """(prompt, reply, error). error is '' when the reply ends with a usable BLOCKING line."""
    prompt = student_prompt(learner, notes_text)
    code, reply, err = ask(base, model, timeout, {"test-student.md": prompt, "page.html": strip_scripts(html)},
                           "You are the test student described in test-student.md. Go over page.html as it says. "
                           "End with the BLOCKING line.")
    if code != 0 or not BLOCKING_RE.findall(reply):
        return prompt, reply, f"exit {code}: " + (err[-400:] or reply[-400:] or "empty reply")
    return prompt, reply, ""


def key_call(base: list[str], html: str, report: str, key_text: str, model: str, timeout: int) -> tuple[str, str]:
    """(reply, error) of the key comparison."""
    code, reply, err = ask(base, model, timeout,
                           {"key-comparison.md": KEY_PROMPT, "page.html": strip_scripts(html),
                            "solver-report.md": report, "key.md": key_text},
                           "Do the key comparison described in key-comparison.md. End with the KEY-BLOCKED line.")
    if code != 0 or not KEY_BLOCKED_RE.findall(reply):
        return reply, f"exit {code}: " + (err[-400:] or reply[-400:] or "empty reply")
    return reply, ""


def refuse_inputs(learner: str, notes_text: str, key: str | None) -> str:
    for label, text in (("--learner", learner), ("--notes", notes_text)):
        hit = EXEMPT_RE.search(text)
        if hit:
            return (f"{label} exempts part of the page from the test student ('{hit.group(0)}'). Describe who the "
                    "learner is and what is revealed when; never what they will not read.")
    if key:
        if os.path.basename(key).lower().endswith(".tutor-only.md"):
            return ("--key must be a prepared excerpt (expected answers, accepted alternatives, grading notes; no "
                    "personal details, no session history beyond the KNOWN claim and its evidence line), not the "
                    "tutor-only key file.")
        if not os.path.isfile(key):
            return f"--key {key} does not exist"
        lacking = key_form(read_text(key))
        if lacking:
            return ("--key: no 'Checks:' line in " + "; ".join(lacking[:8]) + ". Each question's key entry says in one "
                    "sentence what understanding the question tests (and gives its derivation as 'Steps:'); the key "
                    "comparison judges the question against it. A question whose Checks: line cannot be written is cut.")
    for label, text in (("--learner", learner), ("--notes", notes_text), ("--key", read_text(key) if key else "")):
        hit = PRIVATE_RE.search(text)
        if hit:
            return (f"{label} holds something that must not go to an outside model ('{hit.group(0)}'): an e-mail "
                    "address, a user-profile path or a local file URI. Remove it.")
    return ""


def refuse_worked(html: str, today: dt.date | None = None) -> str:
    """data-worked marks only parts worked in an earlier sitting: a dated mark before today."""
    today = today or dt.date.today()
    spans, problems = worked_parts(re.sub(r"(?is)<(script|style)\b.*?</\1\s*>|<!--.*?-->", " ", html))
    late = [d for _, _, d in spans if re.fullmatch(r"\d{4}-\d\d-\d\d", d) and d >= today.isoformat()]
    if problems or late:
        return ("data-worked marks a part worked in an earlier sitting and leaves it out of the read; "
                + "; ".join(problems + [f"data-worked=\"{d}\" is not before today" for d in late]))
    return ""


def append_key_comparison(out: str, page: str, key: str, model: str, timeout: int, base: list[str]) -> int:
    old = read_text(out)
    last = last_round(old)
    if last is None or last["hash"] is None or last["blocking"] is None:
        print(f"FAIL: {out} holds no complete test-student round to compare with the key")
        return 2
    if not page_matches(last, fingerprint(page)):
        print("FAIL: the page changed since the last round; run a new round before the key comparison "
              f"(after round {ROUND_CAP}: bind the edit with --post-cap first)")
        return 2
    reply, err = key_call(base, read_text(page), last_report_text(old), read_text(key), model, timeout)
    if err:
        print(f"FAIL: key comparison did not return a usable reply ({err})")
        return 2
    n = int(KEY_BLOCKED_RE.findall(reply)[-1])
    has_known = bool(KNOWN_HEAD_RE.search(read_text(key)))
    verdict, why = known_verdict(KNOWN_CHECK_RE.findall(reply)) if has_known else (None, "")
    # A new comparison replaces an earlier one on the same round (the key was corrected and compared again).
    parts = re.split(r"(?m)(^## Test student round \d+.*$)", old)
    parts[-1] = KEY_SPLIT_RE.split(parts[-1], maxsplit=1)[0].rstrip("\n") + "\n"
    block = (f"\n### Key comparison ({model}, {dt.date.today().isoformat()})\n\nkey-hash: {key_hash(key)}\n\n"
             f"{reply}\n")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("".join(parts) + block)
    print(f"key comparison: KEY-BLOCKED {n}" + (f", KNOWN-CHECK {verdict or 'unusable'}" if has_known else "")
          + f" -> {out}")
    if has_known and verdict is None:
        print(f"FAIL: KNOWN-CHECK: {why}; run --compare again")
    elif verdict == "UNSUPPORTED":
        print(f"FAIL: KNOWN-CHECK UNSUPPORTED: {why}\n    supply that step on the page when it is incidental, or make it "
              "the problem when it is central, and narrow the KNOWN claim to what the owner did unaided")
    return 0 if n == 0 and (not has_known or verdict == "SUPPORTED") else 1


def run(page: str, out: str, learner: str | None, notes: str | None, key: str | None, model: str, timeout: int,
        compare_only: bool = False) -> int:
    notes_text = read_text(notes) if notes else ""
    bad = refuse_inputs(learner or "", notes_text, key) or refuse_worked(read_text(page))
    if bad:
        print("FAIL: " + bad)
        return 2
    base = ai_cmd()
    if not base:
        print("FAIL: the ai front door is not available (node + ai.mjs, or `ai` on PATH)")
        return 2
    if compare_only:
        if not key or not os.path.exists(out):
            print("FAIL: --compare needs --key and an existing report with a round on the page as it stands")
            return 2
        return append_key_comparison(out, page, key, model, timeout, base)
    prompt, reply, err = student_call(base, read_text(page), learner or "", notes_text, model, timeout)
    if err:
        print(f"FAIL: test student did not return a usable report ({err})")
        return 2
    blocking = int(BLOCKING_RE.findall(reply)[-1])
    old = ""
    if os.path.exists(out):
        old = read_text(out).rstrip("\n") + "\n\n"
    n = len(re.findall(r"(?m)^## Test student round \d+", old)) + 1
    head = old or ("# Test student: " + os.path.basename(page) + "\n\nAn independent reader with no key and no author "
                   "notes goes over the page before the owner does (test_student.py).\n\n")
    imp = imported_givens(reply)
    imported = [(lab, v) for lab, v in imp if v]
    missing = imported_missing(question_labels(page), imp)
    tail = f"\nIMPORTED: {len(imported)}\n"
    if missing:
        tail += "IMPORTED-MISSING: " + "; ".join(missing) + "\n"
    de = decode_effort(reply)
    key_text = read_text(key) if key and os.path.isfile(key) else ""
    dblocked, dmissing = decode_blocked(de), decode_missing(question_labels(page), de)
    tail += f"DECODE-BLOCKED: {len(dblocked)}\n"
    if dmissing:
        tail += "DECODE-MISSING: " + "; ".join(dmissing) + "\n"
    # f153: the direct question whether a box is mostly calculation stays (2026-12-10: asked as a SHORTCUT and as
    # an EFFORT value, the reader did not find the fixture's box; asked directly on 12-09, it did)
    ar = arithmetic(reply)
    ablocked = arithmetic_blocked(ar, key_text)
    amissing = [q for q in question_labels(page) if _key(q) not in {_key(lab) for lab, _ in ar}]
    tail += f"ARITHMETIC: {sum(1 for _, v in ar if v)}\n"
    if amissing:
        tail += "ARITHMETIC-MISSING: " + "; ".join(amissing) + "\n"
    fs = findings(reply, key_text, question_labels(page))
    demonstrated = [f for f in fs if f["type"] == "DEMONSTRATED"]
    opinions = [f for f in fs if f["type"] == "OPINION"]
    qmissing = questions_missing(reply)
    blocking = len(demonstrated)   # the script's count; the reader's own BLOCKING line is in its reply
    tail += f"DEMONSTRATED: {len(demonstrated)}\nOPINION: {len(opinions)}\n"
    if qmissing:
        tail += "QUESTIONS-MISSING: " + "; ".join(qmissing) + "\n"
    tail += ("\nReplay each DEMONSTRATED finding from its REPLAY line before changing the page. One that reproduces is "
             "repaired (a page change needs a new round); one that does not is overruled with 'OVERRULED <where>: <why "
             "the demonstration fails>'. OPINION findings are weighed; they do not hold the page back.\n")
    stems = "".join(f"stem-hash {lab}: {h}\n" for lab, h in stem_hashes(page).items())
    stems += "".join(f"block-hash {bid}: {h}\n" for bid, h in block_hashes(page).items())
    block = (f"## Test student round {n} ({model}, {dt.date.today().isoformat()})\n\npage-hash: {fingerprint(page)}\n\n"
             + (stems + "\n" if stems else "") +
             f"### Prompt\n\n{prompt.strip()}\n\n### Report\n\n{reply}\n{tail}")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(head + block)
    print(f"test student round {n}: DEMONSTRATED {len(demonstrated)}, OPINION {len(opinions)}, IMPORTED "
          f"{len(imported)}, DECODE-BLOCKED {len(dblocked)} -> {out}")
    for f in demonstrated:
        print(f"  DEMONSTRATED {f['kind']} {f['where']}: {f['what']}\n    replay it before acting: {f['replay']}\n"
              f"    reproduced: repair it and run another round. Not reproduced: 'OVERRULED {f['where']}: <why the "
              "demonstration fails>'")
    for f in opinions:
        print(f"  opinion {f['kind']} {f['where']}: {f['what'][:300]}" + (f" ({f['note']})" if f["note"] else ""))
    if qmissing:
        print("  the reader did not answer: " + "; ".join(qmissing) + " (findings or 'none found' per question)")
    for lab, v in ablocked:
        print(f"  ARITHMETIC {lab}: {v}\n    answering is mostly calculation: ask for the idea instead (conceptual by "
              "default, authoring.md), or, when the calculation is itself the thing to learn, say so in the box's "
              f"Point line and write 'CALCULATION-IS-THE-POINT {lab}: <what is practised>' in the key")
    if amissing:
        print("  no ARITHMETIC line for: " + "; ".join(amissing) + " (the reader did not report on these boxes)")
    for lab, why in dblocked:
        print(f"  {lab}: {why}\n    the work goes into working out what is wanted, not into the subject: make the "
              "stem say what is to be produced, or state the point instead of asking it (a second rewording of the "
              f"same box is not a fix); or write 'DECODE-OVERRULED {lab}: <reason>'")
    if dmissing:
        print("  no DECODE and EFFORT line for: " + "; ".join(dmissing) + " (the reader did not report on these boxes)")
    for lab, v in imported:
        print(f"  GIVEN {lab}: {v}\n    the answer needs this and the stem does not state it ([assumed]: the page "
              "states it nowhere): put it in the stem (then run another round), or write 'IMPORTED-OVERRULED "
              f"{lab}: <where the stem states it>'")
    if missing:
        print("  no GIVEN line for: " + "; ".join(missing) + " (the reader did not report on these boxes)")
    rc = 0 if (blocking == 0 and not imported and not missing and not dblocked and not dmissing and not qmissing
               and not ablocked and not amissing) else 1
    cal_ok, cal_line = calibration_status(model)
    if not cal_ok:
        print("  " + cal_line)
        rc = 1
    if key:
        krc = append_key_comparison(out, page, key, model, timeout, base)
        rc = max(rc, krc)
    return rc


STEM_PROMPT = """# Cold read of question stems

You are a careful reader with the background of the learner the page is written for, and you have NOT seen this
material before. `page.html` is a study page: explanation blocks, each followed by question boxes.

Read the page from the top, in order. For each question box listed at the end of this file (named by the label of
its answer box), using ONLY what the page has said up to that box:

1. ANSWER: answer the question as you understand it, with your reasoning in two or three lines.
2. ASKED: say in one line exactly what the question asks you to produce (the output and its form).
3. GUESSED: every phrase, idiom, symbol, referent or condition in the stem that you had to interpret or guess at,
   or that points at a case other than the one asked about. For each, say whether another reasonable reading would
   change the answer. Write "none" when there is nothing.
4. MISSING: any value or condition the answer needs that is neither in the stem nor in the block just before it.
5. GIVEN-AWAY: whether the answer is stated outright in the stem or in the text just before the box.
6. POINT: a box may open with a line starting "Point:", which tells the learner what answering is for. Say whether
   that line gives the answer away, promises something the question does not deliver, or is missing.
7. ARITHMETIC: whether the work of answering is mostly calculation (a root, a logarithm, solving equations for
   numbers, the endpoints of an interval) and not the idea the box is about. One line, exactly
   `ARITHMETIC <label>: no` or `ARITHMETIC <label>: yes <the calculation that dominates>`.

Be literal and strict about wording: a phrase a tired reader could take two ways counts. Do not be polite, and do
not judge whether the question is easy: an easy question is fine.

Then one line per box, exactly in this form, with the label as given:

    STEM <label>: CLEAR
    STEM <label>: BLOCKED <one line: what in the wording stands between the reader and the question>

BLOCKED when a reasonable reading changes the answer, when the stem spends words on a case other than the one it
asks about, when it uses an idiom or a design the page never showed where a plain statement was meant, when a
needed given is missing, when the answer is given away (by the text, the stem or the Point line), or when
ARITHMETIC is yes and the Point line does not say that the calculation itself is what is being practised.
Otherwise CLEAR.

Boxes to read: {LABELS}
"""


def stem_read(page: str, out: str, labels: list[str], model: str, timeout: int) -> int:
    """One fresh reader call on the named answer boxes; STEM-READ lines under the last round. Not a round."""
    old = read_text(out) if os.path.exists(out) else ""
    last = last_round(old)
    if last is None or last["hash"] is None or last["blocking"] is None:
        print(f"FAIL: {out} holds no complete test-student round; a page no reader has read gets a round, not a stem read")
        return 2
    hashes = stem_hashes(page)
    by_key = {_key(q): q for q in hashes}
    unknown = [q for q in labels if _key(q) not in by_key]
    if unknown:
        print(f"FAIL: no answer box labelled {'; '.join(unknown)} on the page (boxes: {'; '.join(hashes)})")
        return 2
    labels = [by_key[_key(q)] for q in labels]
    bad = refuse_worked(read_text(page))
    base = None if bad else ai_cmd()
    if bad or not base:
        print("FAIL: " + (bad or "the ai front door is not available (node + ai.mjs, or `ai` on PATH)"))
        return 2
    code, reply, err = ask(base, model, timeout,
                           {"stem-read.md": STEM_PROMPT.replace("{LABELS}", "; ".join(labels)),
                            "page.html": strip_scripts(read_text(page))},
                           "Do the cold read described in stem-read.md on page.html, box by box. End with the STEM lines.")
    verdicts = {_key(lab): (v, why.strip()) for lab, v, why in STEM_VERDICT_RE.findall(reply) if "<" not in lab}
    lacking = [q for q in labels if _key(q) not in verdicts]
    if code != 0 or lacking:
        print(f"FAIL: the stem read did not return a usable reply (exit {code}; no STEM line for "
              f"{'; '.join(lacking) or '-'}): {(err or reply)[-400:]}")
        return 2
    lines = "".join(f"STEM-READ {q} {hashes[q]}: {verdicts[_key(q)][0]}"
                    + (f" {verdicts[_key(q)][1]}" if verdicts[_key(q)][1] else "") + "\n" for q in labels)
    lines += "".join(f"STEM-READ-AT {q} {fingerprint(page)}\n" for q in labels)   # f158: read on this very page
    block = (f"### Stem read ({model}, {dt.date.today().isoformat()}): {'; '.join(labels)}\n\n{reply}\n\n{lines}\n")
    # like EDITED-AFTER-CAP: under the round, before any key comparison (a new comparison replaces what follows it)
    parts = re.split(r"(?m)(^## Test student round \d+.*$)", old)
    halves = KEY_SPLIT_RE.split(parts[-1], maxsplit=1)
    parts[-1] = halves[0].rstrip("\n") + "\n\n" + block + (parts[-1][len(halves[0]):] if len(halves) > 1 else "")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("".join(parts))
    blocked = [q for q in labels if verdicts[_key(q)][0] == "BLOCKED"]
    print(f"stem read: {len(labels) - len(blocked)} CLEAR, {len(blocked)} BLOCKED -> {out}")
    for q in blocked:
        print(f"  {q}: {verdicts[_key(q)][1]}\n    reword it plainly and read it again, cut the box and state its point, "
              f"or write 'STEM-OVERRULED {q}: <reason>'. Compare the reader's ANSWER with the key either way.")
    return 1 if blocked else 0


# ---------- prepared hints: written with the question, limited, read before they are needed (f159) ----------
# Owner, 2026-12-10, after pressing Hint and waiting for one to be written: "hints should be prepared ahead of time
# also"; then: "hints ahead of time - and a limited number of them. when you make the question basically you also
# make the hint & have a critical student agent review the adequacy". The key holds them per answer box:
#     HINTS <data-q label>:
#     1. <a nudge>
#     2. <a narrower question>
#     3. <one worked step, never the answer>
# One to HINT_MAX lines. `--hints` writes them to `<page stem>.hints.json` (serve_page.py serves them at once) and
# has the reader judge each one.
HINT_MAX = 3
HINTS_HEAD_RE = re.compile(r"^[\s>*`-]*HINTS[ \t]+([^:\n]+?)[\s*`]*:[\s*`]*$")
HINT_ITEM_RE = re.compile(r"^\s*(?:[-*]\s*)?(\d)[.)]\s+(\S.*)$")
HINT_VERDICT_RE = re.compile(r"(?im)^[\s>*`-]*HINT[ \t]+(.+?)[ \t]+#?(\d)[\s*`]*:[ \t*`]*(helps|does not help|gives the answer away)\b[\s:,.;-]*(.*?)[\s*`]*$")
LADDER_RE = re.compile(r"(?im)^[\s>*`-]*LADDER[ \t]+(.+?)[\s*`]*:[ \t*`]*(?:leaves the last step[ \t]*:?[ \t]*)?(yes|no)\b[\s:,.;-]*(.*?)[\s*`]*$")
HINTS_READ_RE = re.compile(r"(?m)^HINTS-READ[ \t]+(.+?)[ \t]+([0-9a-f]{16}):[ \t]*(OK|BLOCKED)\b[ \t]*(.*)$")

HINT_PROMPT = """# Are these hints adequate?

`page.html` is a study page. `hints.md` holds, for some of its question boxes (named by the label of the answer
box), the hints a learner gets one at a time when stuck: at most three, in order. The learner presses Hint, reads
the next one, and tries again. No further hint exists after the last.

You are a careful, critical reader with the background of the learner the page is written for. For each box in
`hints.md`: read the page up to the box, work out where a capable learner is most likely to be stuck, then read
the hints in order as that learner would get them.

For every hint, one line, exactly
`HINT <label> <n>: helps <what the stuck learner can now do that they could not>` or
`HINT <label> <n>: does not help <why: it restates the question, is vague, or needs what the learner lacks>` or
`HINT <label> <n>: gives the answer away <what is left to find after it: nothing>`.
A hint gives the answer away when it states the final answer or the step that decides it, so that the learner only
has to copy. The last hint may carry out one step of the work; it must still leave the final step.

Then for the box, one line, exactly
`LADDER <label>: leaves the last step: yes <the step the learner still takes alone>` or
`LADDER <label>: leaves the last step: no <why>`.

Be literal and strict. Do not judge the question itself, and do not rewrite the hints.
"""


def key_hints(key_text: str) -> dict[str, list[str]]:
    """HINTS blocks of a key: {label as written: [hint, ...]} in order. A block is its head line and the numbered
    lines after it (a line that continues a hint is joined to it); it ends at a blank line or any other line."""
    out: dict[str, list[str]] = {}
    cur = None
    for ln in (key_text or "").splitlines():
        head = HINTS_HEAD_RE.match(ln)
        if head and "<" not in head.group(1):
            cur = out.setdefault(head.group(1).strip(), [])
            del cur[:]
            continue
        if cur is None:
            continue
        item = HINT_ITEM_RE.match(ln)
        if item:
            cur.append(item.group(2).strip())
        elif ln.strip() and cur and ln.startswith((" ", "\t")):
            cur[-1] += " " + ln.strip()
        else:
            cur = None
    return out


def answered_labels(page: str) -> set[str]:
    """data-q labels that already carry a verdict in the page's local verdict file (a hint is not a verdict)."""
    try:
        with open(os.path.splitext(page)[0] + ".verdicts.json", encoding="utf-8") as f:
            docs = json.load(f)
    except (OSError, ValueError):
        return set()
    return {str(d.get("q", "")).strip() for d in docs.values()
            if isinstance(d, dict) and d.get("verdict") in ("right", "partial", "wrong", "answer", "noted")}


def hint_labels(page: str) -> list[str]:
    """Answer boxes that owe prepared hints: open question boxes. Not Ask boxes, not due reviews (graded on the
    first unaided answer), not boxes marked data-no-hint, not boxes already answered."""
    text = drop_worked(re.sub(r"(?is)<(script|style)\b.*?</\1\s*>|<!--.*?-->", " ", read_text(page)))
    done, out = answered_labels(page), []
    for attrs, a, b in re.findall(r"""(?is)<textarea\b([^>]*\bdata-q\s*=\s*(?:"([^"]*)"|'([^']*)')[^>]*)>""", text):
        q = (a or b).strip()
        if q and not re.match(r"(?i)(ask\s*:|review\b|r\d{3,}\b)", q) and not re.search(r"(?i)\bdata-no-hint\b", attrs) and q not in done:
            out.append(q)
    return out


def hints_file(page: str) -> str:
    return os.path.splitext(page)[0] + ".hints.json"


def page_hints(page: str, key_path: str) -> dict[str, list[str]]:
    """The key's hints for the boxes of this page, keyed by the page's own labels (answered boxes included: a hint
    already shown stays on record)."""
    by_key = {_key(lab): h for lab, h in key_hints(read_text(key_path) if key_path and os.path.isfile(key_path) else "").items()}
    return {q: by_key[_key(q)] for q in question_labels(page) if by_key.get(_key(q))}


def hints_findings(page: str, key_path: str) -> list[str]:
    """What prep-check says about a page's hints: an open question box with no HINTS block in the key, a block
    with more than HINT_MAX hints, or a served hints file that is not what the key holds."""
    out = []
    have = page_hints(page, key_path)
    for q in hint_labels(page):
        if q not in have:
            out.append(f"no hints prepared for \"{q}\": write them with the question, in the key ('HINTS {q}:' then one "
                       f"to {HINT_MAX} numbered lines: a nudge, a narrower question, one worked step; none states the "
                       "answer)")
        elif len(have[q]) > HINT_MAX:
            out.append(f"\"{q}\" has {len(have[q])} hints; the limit is {HINT_MAX}")
    served = {}
    if os.path.isfile(hints_file(page)):
        try:
            served = json.loads(read_text(hints_file(page)))
        except ValueError:
            served = None
    if any(q in have for q in hint_labels(page)) and served != have:
        out.append(f"{os.path.basename(hints_file(page))} is missing or is not what the key holds: write it and have "
                   "the hints read with test_student.py <page> --out <report> --hints --key <key>")
    return out


def hints_hash(page: str, label: str, hints: list[str]) -> str:
    return _norm_hash(stem_hashes(page).get(label, "") + "\n" + "\n".join(hints))


def hints_read_findings(page: str, key_path: str, report_text: str) -> list[str]:
    """Open boxes whose hints the reader has not passed as they stand (HINTS-READ lines under the last round)."""
    parts = re.split(r"(?m)^## Test student round \d+.*$", report_text or "")
    tail = parts[-1] if len(parts) > 1 else ""
    seen = {(_key(lab), h): (v, why.strip()) for lab, h, v, why in HINTS_READ_RE.findall(tail)}
    have, out = page_hints(page, key_path), []
    for q in hint_labels(page):
        if q not in have:
            continue  # prep-check reports the missing hints
        got = seen.get((_key(q), hints_hash(page, q, have[q])))
        if got is None:
            out.append(f"{q}: hints not read by the reader as they and the stem stand (--hints)")
        elif got[0] != "OK":
            out.append(f"{q}: {got[1] or 'hints blocked by the reader'}")
    return out


def judge_hints(n: int, verdicts: dict[int, tuple[str, str]], ladder: tuple[str, str] | None) -> str:
    """'' when the ladder of n hints passes, else why it is blocked: a hint the reader did not judge, one that
    gives the answer away, none that helps, or a last hint that leaves nothing to do."""
    missing = [k for k in range(1, n + 1) if k not in verdicts]
    if missing or ladder is None:
        return "the reader gave no verdict on " + (", ".join(f"hint {k}" for k in missing) or "the ladder")
    away = [k for k in range(1, n + 1) if verdicts[k][0] == "gives the answer away"]
    if away:
        return f"hint {away[0]} gives the answer away: {verdicts[away[0]][1]}"
    if not any(verdicts[k][0] == "helps" for k in range(1, n + 1)):
        return f"no hint helps a stuck learner: {verdicts[1][1]}"
    if ladder[0] == "no":
        return f"the last hint leaves no step to the learner: {ladder[1]}"
    return ""


def hint_read(page: str, out: str, key: str, model: str, timeout: int) -> int:
    """Write the page's hints file from the key and have the reader judge every open box's hints (one call)."""
    old = read_text(out) if os.path.exists(out) else ""
    last = last_round(old)
    if last is None or last["hash"] is None:
        print(f"FAIL: {out} holds no test-student round; run a round first")
        return 2
    have = page_hints(page, key)
    with open(hints_file(page), "w", encoding="utf-8", newline="\n") as f:
        json.dump(have, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(f"wrote {hints_file(page)}: " + ("; ".join(f"{q} ({len(h)})" for q, h in have.items()) or "no hints in the key"))
    problems = [x for x in hints_findings(page, key) if "hints.json" not in x]
    for x in problems:
        print("FAIL: " + x)
    labels = [q for q in hint_labels(page) if q in have and len(have[q]) <= HINT_MAX]
    todo = [q for q in labels if (_key(q), hints_hash(page, q, have[q])) not in
            {(_key(lab), h) for lab, h, v, _w in HINTS_READ_RE.findall(re.split(r"(?m)^## Test student round \d+.*$", old)[-1]) if v == "OK"}]
    if not todo:
        print("hint read: nothing to read (every open box's hints have passed as they stand)")
        return 1 if problems else 0
    base = ai_cmd()
    if not base:
        print("FAIL: the ai front door is not available (node + ai.mjs, or `ai` on PATH)")
        return 2
    sheet = "\n".join(f"## {q}\n\n" + "\n".join(f"Hint {k}. {h}" for k, h in enumerate(have[q], 1)) + "\n" for q in todo)
    code, reply, err = ask(base, model, timeout, {"hint-read.md": HINT_PROMPT, "hints.md": sheet, "page.html": strip_scripts(read_text(page))},
                           "Judge the hints in hints.md against page.html as hint-read.md describes. End each box with its LADDER line.")
    if code != 0 or not reply:
        print(f"FAIL: the hint read did not return a reply (exit {code}): {(err or reply)[-300:]}")
        return 2
    lines, blocked = "", 0
    for q in todo:
        verdicts = {int(n): (v.lower(), why) for lab, n, v, why in HINT_VERDICT_RE.findall(reply) if _key(lab) == _key(q)}
        ladder = next(((yn.lower(), why) for lab, yn, why in LADDER_RE.findall(reply) if _key(lab) == _key(q)), None)
        why = judge_hints(len(have[q]), verdicts, ladder)
        blocked += bool(why)
        lines += f"HINTS-READ {q} {hints_hash(page, q, have[q])}: " + (f"BLOCKED {why}" if why else "OK") + "\n"
        if why:
            print(f"  {q}: {why}\n    rewrite the hint in the key and run --hints again")
    block = f"### Hint read ({model}, {dt.date.today().isoformat()}): {'; '.join(todo)}\n\n{reply}\n\n{lines}\n"
    parts = re.split(r"(?m)(^## Test student round \d+.*$)", old)
    halves = KEY_SPLIT_RE.split(parts[-1], maxsplit=1)
    parts[-1] = halves[0].rstrip("\n") + "\n\n" + block + (parts[-1][len(halves[0]):] if len(halves) > 1 else "")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("".join(parts))
    print(f"hint read: {len(todo) - blocked} OK, {blocked} BLOCKED -> {out}")
    return 1 if blocked or problems else 0


# ---------- design before prose: the key's DESIGN block and the per-box lines (f158) ----------
# Owner, 2026-12-10 (f158), after a sitting with eleven complaints: "the feedback i've given so far - i don't believe
# you couldn't have figured out all of this when we were setting up the learning lane". The audit that followed
# (references/teaching-practice.md, section 2) found a rule on the books for seven of twelve complaints: the page was
# written prose first and checked afterwards. So the key is written first, backward from the exit item:
#     DESIGN:
#     - EXIT: <data-q label of the exit item>: <the condition changed against the worked cases>
#     - KNOWN: <what the owner did> (log.md: "<words copied from that log entry>")
#     - SOURCE <block id>[, <block id>]: <file> lines A-B [from "..." to "..."]
#     - SOURCE <block id>: bridge: <what the source lacks and this block supplies>
# and per answer box, under a heading that starts with its label (or as `Answer <label>: ...` lines anywhere):
#     Answer: ...   MISTAKE: <a belief> => <the answer it earns here>   HINTS <label>: 1. ...   CONCLUSION: ...
# A script reads form only. It is written so that the cheapest fillers do not pass: KNOWN must quote the log, EXIT
# must name a box on the page that the key solves, every explanation block must name its passage or call itself a
# bridge (so no block escapes the source comparison), and a MISTAKE must earn an answer other than the right one.
DESIGN_FROM = "2026-12-10"   # keys dated earlier only warn
DESIGN_HEAD_RE = re.compile(r"(?m)^[ \t>#*`-]*DESIGN\b[ \t*`]*:?[ \t*`]*$")
DESIGN_LINE_RE = re.compile(r"^[\s>*`-]*(EXIT|KNOWN|SOURCE(?:-PASSAGE)?)\b[\s*`]*(.*?)[\s*`]*$")
ITEM_WORDS = ("answer", "mistake", "conclusion")
ITEM_BARE_RE = re.compile(r"(?i)^[\s>*`-]*(answer|mistake|conclusion)[\s*`]*:[\s*`]*(\S.*?)\s*$")
ITEM_LABELLED_RE = re.compile(r"(?i)^[\s>*`-]*(answer|mistake|conclusion)[ \t]+([^:\n]+?)[\s*`]*:[\s*`]*(\S.*?)\s*$")
MISTAKE_SPLIT_RE = re.compile(r"\s*(?:=>|->|→|⇒)\s*")
NOT_ON_RECORD_RE = re.compile(r"(?i)\b(?:nothing|none|not(?: yet)?)\b[^.\n]*\b(?:on record|demonstrated)\b.*\bsuppl\w*"
                              r"\s+\S*[^\W\d_]{2}")  # ... the page supplies <the prerequisite>


def _slug(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")


def _plain(text: str) -> str:
    """Text as compared for evidence: links reduced to their words, local URIs and emphasis dropped, one space."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text or "")
    text = re.sub(r"(?i)file:///\S+|https?://\S+", " ", text)
    return " ".join(re.sub(r"[*_`]", "", text).split()).lower()


KNOWN_QUOTE_RE = re.compile(r"log\.md[^\"“\n]*[\"“]([^\"”\n]+)[\"”]")
# Words that mark help in a log entry (a hint, a cue, a step or correction the tutor gave); "without help" is not help.
HELP_RE = re.compile(r"(?i)(?<!without )(?<!no )(?<!un)\b(?:hints?|hinted|cued?|help(?:ed)?|assist\w*|tutor|supplied|"
                     r"prompted|correct(?:ed|ion)|nudged?|worked step|looked up|gave|named|showed)\b")


def log_entries(log_text: str) -> tuple[list[str], list[str]]:
    """(entries, headings) of log.md: paragraphs and list items, each item with its continuation lines and its
    indented child bullets (where the help given is often noted)."""
    entries, heads, cur, base, blank = [], [], [], None, False
    for ln in (log_text or "").splitlines():
        if not ln.strip():
            blank = True
            continue
        ind = len(ln) - len(ln.lstrip())
        item = re.match(r"^\s*(?:[-*+]|\d+[.)])\s", ln)
        if re.match(r"^\s{0,3}#{1,6}\s", ln):
            entries, cur, base = entries + (["\n".join(cur)] if cur else []), [], None
            heads.append(ln.strip())
        elif (item and (base is None or ind <= base)) or (not item and (base is None or ind <= base) and blank):
            entries, cur, base = entries + (["\n".join(cur)] if cur else []), [ln], (ind if item else None)
        else:
            cur.append(ln)  # a child bullet, an indented or lazy continuation, or the next line of a paragraph
        blank = False
    return entries + (["\n".join(cur)] if cur else []), heads


def known_cite(known: str, log_text: str) -> dict | None:
    """The log entry a DESIGN KNOWN line cites: {'claim', 'quote', 'entry', 'problem'}. None when the line quotes
    nothing (the 'nothing on record; the page supplies ...' form). One matcher for prep-check and ready-check: the
    quote must sit in exactly one entry; a heading, two entries or two matching entries do not name an attempt."""
    m = KNOWN_QUOTE_RE.search(known or "")
    if not m:
        return None
    out = {"claim": re.split(r"\(?\s*log\.md", known)[0].strip(" ;,(*`"), "quote": m.group(1), "entry": None,
           "problem": None}
    q = _plain(m.group(1))
    entries, heads = log_entries(log_text)
    hits = [e for e in entries if q in _plain(e)]
    bare = lambda s: _plain(re.sub(r"(?m)^\s*(?:[-*+>]|\d+[.)])\s+", "", s))
    if len(q.split()) < 3:
        out["problem"] = f"DESIGN KNOWN quotes fewer than three words (\"{m.group(1)[:50]}\"): copy enough of one entry"
    elif len(hits) == 1:
        out["entry"] = hits[0]
    elif hits:
        out["problem"] = (f"DESIGN KNOWN quotes words found in {len(hits)} log entries (\"{m.group(1)[:50]}\"): quote "
                          "more of the one attempt the claim rests on")
    elif any(q in _plain(h) for h in heads):
        out["problem"] = f"DESIGN KNOWN quotes a log heading (\"{m.group(1)[:50]}\"), not an attempt: quote the entry"
    elif q in bare("\n".join(entries)):
        out["problem"] = (f"DESIGN KNOWN quotes words that run across two log entries (\"{m.group(1)[:50]}\"): quote "
                          "one entry")
    else:
        out["problem"] = (f"DESIGN KNOWN quotes words that log.md does not hold (\"{m.group(1)[:50]}\"; at least "
                          "three words, copied from the entry of something the owner did)")
    return out


def known_excerpt_findings(excerpt: str, known: str, log_text: str) -> list[str]:
    """The key excerpt's `## KNOWN` section, which the key comparison judges: the key's current claim and one minimal,
    self-contained evidence line (the task, what the owner did with the quoted words, and any help). No log text
    beyond that line goes to the outside reader; where no safe line can be written, KNOWN says nothing is on record
    and the page supplies the prerequisite."""
    cite = known_cite(known, log_text)
    if cite is None:
        return []
    if cite["problem"]:
        return [cite["problem"]]
    form = ("'Claim: <the DESIGN KNOWN claim, as written there>' and 'Evidence: task: <the prompt the owner answered>; "
            f"did: <what they did, with \"{cite['quote'][:40]}\">; help: <none | what the tutor supplied>'")
    heads = list(KNOWN_HEAD_RE.finditer(excerpt or ""))
    if len(heads) != 1:
        return [("the key excerpt has no '## KNOWN' section" if not heads else "the key excerpt has two '## KNOWN' "
                 "sections") + f": one, holding {form}"]
    nxt = re.search(r"(?m)^#{1,2}[ \t]+\S", excerpt[heads[0].end():])
    body = excerpt[heads[0].end(): heads[0].end() + nxt.start()] if nxt else excerpt[heads[0].end():]
    lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
    value = lambda ln: re.sub(r"(?i)^[-*>\s]*(?:claim|evidence)\s*:\s*", "", ln)
    claims = [ln for ln in lines if re.match(r"(?i)^[-*>\s]*claim\s*:", ln)]
    evid = [ln for ln in lines if re.match(r"(?i)^[-*>\s]*evidence\s*:", ln)]
    out = []
    norm = lambda s: _plain(s).rstrip(". ")
    if len(claims) != 1 or norm(value(claims[0])) != norm(cite["claim"]):
        out.append(f"the KNOWN section's Claim line is not the key's DESIGN KNOWN claim (\"{cite['claim'][:60]}\"): the "
                   "reader must judge the claim the page relies on")
    if len(evid) != 1:
        out.append(f"the KNOWN section needs one Evidence line: {form}")
    else:
        ev = value(evid[0])
        task, help_ = re.search(r"(?i)\btask\s*:\s*([^;]*)", ev), re.search(r"(?i)\bhelp\s*:\s*(.*)$", ev)
        if _plain(cite["quote"]) not in _plain(ev):
            out.append("the Evidence line does not carry the quoted words of the cited entry")
        if not task or len(task.group(1).split()) < 2:
            out.append("the Evidence line names no 'task: <the prompt the owner answered>'")
        hm = HELP_RE.search(cite["entry"])
        if not help_:
            out.append("the Evidence line has no 'help: <none | what the tutor supplied>'")
        elif hm and re.match(r"(?i)\s*(?:none|no|nothing|n/a|-)(?:\W|$)", help_.group(1)):
            out.append(f"the cited entry records help (\"{hm.group(0)}\") and the Evidence line says none: say what "
                       "was supplied")
        if len(ev.split()) > 80:
            out.append("the Evidence line runs over 80 words: one minimal line")
    if [ln for ln in lines if ln not in claims + evid]:
        out.append("the KNOWN section holds only its Claim and Evidence lines: nothing else from the log goes to the "
                   "reader (where no safe line can be written: 'KNOWN: nothing on record; the page supplies <it>')")
    return out


def known_verdict(checks: list[tuple[str, str]]) -> tuple[str | None, str]:
    """(SUPPORTED|UNSUPPORTED, why) from a comparison's KNOWN-CHECK lines; (None, problem) when none or several."""
    if not checks:
        return None, "no KNOWN-CHECK line"
    if len(checks) > 1:
        return None, f"{len(checks)} KNOWN-CHECK lines ({', '.join(v for v, _ in checks)}): exactly one is a verdict"
    return checks[0]


def design(key_text: str) -> dict | None:
    """The key's DESIGN block: {'exit': str|None, 'known': str|None, 'sources': [{'ids': [...], 'bridge': str|None,
    'spec': str}]}; None when the key has no such block. The block runs from its head to the next heading."""
    m = DESIGN_HEAD_RE.search(key_text or "")
    if not m:
        return None
    body = key_text[m.end():]
    nxt = re.search(r"(?m)^#{1,6}[ \t]+\S", body)
    out = {"exit": None, "known": None, "sources": []}
    for ln in (body[:nxt.start()] if nxt else body).splitlines():
        lm = DESIGN_LINE_RE.match(ln)
        if not lm:
            continue
        word, rest = lm.group(1), lm.group(2)
        if word == "EXIT" and rest.startswith(":"):
            out["exit"] = rest[1:].strip(" *`")
        elif word == "KNOWN" and rest.startswith(":"):
            out["known"] = rest[1:].strip(" *`")
        elif word.startswith("SOURCE") and ":" in rest:
            ids, spec = rest.split(":", 1)
            ids = [x.strip(" *`") for x in re.split(r"\s*(?:,|\band\b)\s*", ids) if x.strip(" *`")]
            spec = spec.strip(" *`")
            bm = re.match(r"(?i)bridge\b[\s:,-]*(.*)$", spec)
            if ids and "<" not in "".join(ids):
                out["sources"].append({"ids": ids, "bridge": bm.group(1).strip() if bm else None, "spec": spec})
    return out


def explain_ids(page: str) -> list[str]:
    """data-explain ids of the page's explanation blocks, in page order (worked parts left out)."""
    text = drop_worked(re.sub(r"(?is)<(script|style)\b.*?</\1\s*>|<!--.*?-->", " ", read_text(page)))
    return [a or b for a, b in re.findall(r"""(?is)\bdata-explain\s*=\s*(?:"([^"]*)"|'([^']*)')""", text)]


def key_items(key_text: str, labels: list[str]) -> dict[str, dict]:
    """Per label, the key's Answer / MISTAKE / CONCLUSION text: a bare `Answer:` line in the section whose heading
    starts with the label (the longest label wins), or an `Answer <label>:` line anywhere."""
    slugs = {q: _slug(q) for q in labels}
    out = {q: {} for q in labels}
    cur = None
    for ln in (key_text or "").splitlines():
        hm = re.match(r"^#{2,6}[ \t]+(.*)$", ln)
        if hm:
            h = _slug(hm.group(1))
            fits = [q for q, sq in slugs.items() if sq and (h == sq or h.startswith(sq + "-"))]
            cur = max(fits, key=lambda q: len(slugs[q])) if fits else None
            continue
        bm = ITEM_BARE_RE.match(ln)
        if bm and cur:
            out[cur].setdefault(bm.group(1).lower(), bm.group(2))
            continue
        lm = ITEM_LABELLED_RE.match(ln)
        if lm:
            q = next((q for q, sq in slugs.items() if sq == _slug(lm.group(2))), None)
            if q:
                out[q].setdefault(lm.group(1).lower(), lm.group(3))
    return out


def design_findings(page: str, key_path: str, log_text: str) -> list[str]:
    """What the key's design and item lines lack for this page, as one message each. [] when the page has no open
    question box (a finished page owes nothing)."""
    open_boxes = hint_labels(page)
    if not open_boxes:
        return []
    key_text = read_text(key_path) if key_path and os.path.isfile(key_path) else ""
    out = []
    d = design(key_text)
    labels = [q for q in question_labels(page) if not re.match(r"(?i)(review\b|r\d{3,}\b)", q)]
    items = key_items(key_text, labels)
    if d is None:
        out.append("no DESIGN block: the key is written before the page, backward from the exit item (EXIT, KNOWN, "
                   "SOURCE per explanation block; prepare.md step 5 A)")
    else:
        exit_label = None
        if not d["exit"]:
            out.append("DESIGN has no 'EXIT: <data-q label>: <the condition changed>' line")
        else:
            es = _slug(d["exit"])
            fits = [q for q in labels if es == _slug(q) or es.startswith(_slug(q) + "-")]
            exit_label = max(fits, key=lambda q: len(_slug(q))) if fits else None
            if exit_label is None:
                out.append(f"DESIGN EXIT names no answer box of the page ('{d['exit'][:50]}'): the exit item is on the "
                           "page, and the owner's first unaided answer to it is the evidence")
            elif not items.get(exit_label, {}).get("answer"):
                out.append(f"the exit item \"{exit_label}\" is not solved in the key (no Answer line for it)")
            elif _slug(d["exit"]) == _slug(exit_label):
                out.append(f"DESIGN EXIT names \"{exit_label}\" and does not say which condition it changes against the "
                           "cases the page works")
        if not d["known"]:
            out.append("DESIGN has no 'KNOWN: <what the owner did> (log.md: \"<words from that entry>\")' line")
        else:
            cite = known_cite(d["known"], log_text)
            if cite and cite["problem"]:
                out.append(cite["problem"])
            elif cite is None and not NOT_ON_RECORD_RE.search(d["known"]):
                out.append("DESIGN KNOWN does not quote the log entry it comes from (log.md: \"...\"); where nothing is "
                           "on record, write 'nothing on record; the page supplies <the prerequisite>'")
        ids = explain_ids(page)
        covered = {_slug(i): src for src in d["sources"] for i in src["ids"]}
        lacking = [i for i in ids if _slug(i) not in covered]
        if lacking:
            out.append("DESIGN names no SOURCE for explanation block(s) " + ", ".join(lacking[:8]) + ": the passage it "
                       "adapts (file and lines), or 'bridge: <what the source lacks>'")
        stale = sorted({i for src in d["sources"] for i in src["ids"]} - set(ids), key=str)
        stale = [i for i in stale if _slug(i) not in {_slug(x) for x in ids}]
        if stale:
            out.append("DESIGN SOURCE names block(s) the page does not have: " + ", ".join(stale[:8]))
        passages = {_slug(p["label"]): p for p in source_passages(key_path)}
        for src in d["sources"]:
            first = src["ids"][0]
            if src["bridge"] is not None:
                if len(src["bridge"].split()) < 4:
                    out.append(f"DESIGN SOURCE {first}: a bridge says what the source lacks and this block supplies")
            elif _slug(first) not in passages:
                out.append(f"DESIGN SOURCE {first}: not a passage ('<file> lines A-B') and not a bridge")
            else:
                p = passages[_slug(first)]
                if not os.path.isfile(p["path"]):
                    out.append(f"DESIGN SOURCE {first}: no file {p['path']}")
                elif not passage_text(p["path"], p["a"], p["b"], p["first"], p["after"]):
                    out.append(f"DESIGN SOURCE {first}: lines {p['a']}-{p['b']} hold no such passage")
    for q in open_boxes:
        it = items.get(q, {})
        lacking = [w for w in ITEM_WORDS if not it.get(w)]
        if lacking:
            out.append(f"\"{q}\": the key has no " + ", ".join({"answer": "Answer", "mistake": "MISTAKE", "conclusion":
                       "CONCLUSION"}[w] for w in lacking) + " line (written with the item, before its explanation: "
                       "prepare.md step 5 B)")
        if it.get("mistake"):
            sides = MISTAKE_SPLIT_RE.split(it["mistake"], maxsplit=1)
            if len(sides) != 2 or len(sides[0].split()) < 4 or not sides[1].strip():
                out.append(f"\"{q}\": MISTAKE is '<a belief a learner could hold> => <the answer that belief earns on "
                           "this item>'")
            elif it.get("answer") and _key(sides[1]) and _key(sides[1]) in (_key(it["answer"]), _key(it["answer"].split(".")[0])):
                out.append(f"\"{q}\": the mistaken belief earns the right answer, so the item does not tell the two "
                           "apart: change the case or remove the item")
    return out


# ---------- a part built on a source passage keeps what the passage says (f156) ----------
# Owner, 2026-12-10, after reading the book section a part was built on: "btw section 10.10.2 is way better written
# and easier to understand", "something was lost in the translation". The part had dropped the section's question
# and one of its two gates and put a numeric repeat of the previous part in their place. A key names the passage
# ('SOURCE-PASSAGE <explanation block id>: <file> lines A-B', optionally followed by 'from "<its first words>" to
# "<the words that follow it>"' when the lines hold more than the passage); the reader gets passage and part side
# by side.
SOURCE_RE = re.compile(r"(?im)^[\s>*`-]*SOURCE-PASSAGE\b[\s*`]*([^:\n]*?)[\s*`]*:[ \t*`]*(\S.*?)[\s,;`]+lines?\s+(\d+)\s*(?:-|–|to)\s*(\d+)(?:[\s,;]+from\s+\x22([^\x22\n]+)\x22\s+to\s+\x22([^\x22\n]+)\x22)?[\s*`.]*$")
SOURCE_DONE_RE = re.compile(r"(?m)^SOURCE-COMPARED[ \t]+(.+?)[ \t]+([0-9a-f]{16}):[ \t]*LOST[ \t]+(\d+),[ \t]*HARDER[ \t]+(yes|no)\b")
LOST_RE = re.compile(r"(?m)^[\s>*`-]*LOST(?![-\w])[\s*`]*([^:\n]*?)[\s*`]*:[ \t*`]*(.*?)[\s*`]*$")
HARDER_RE = re.compile(r"(?m)^[\s>*`-]*HARDER(?![-\w])[\s*`]*([^:\n]*?)[\s*`]*:[ \t*`]*(.*?)[\s*`]*$")
LOST_EXPLAINED_RE = re.compile(r"(?m)^LOST-EXPLAINED[ \t]+(.+?):[ \t]*\S")
# f158: "harder than the source" is a judgement, so the tutor may overrule it, and the overrule names what the
# extra difficulty buys this learner (the outside review, section 4.2). A bare "disagree" is not an overrule.
HARDER_OVERRULED_RE = re.compile(r"(?m)^HARDER-OVERRULED[ \t]+(.+?):[ \t]*(\S.*)$")
HARDER_OVERRULE_WORDS = 6

SOURCE_PROMPT = """# A part of a study page beside the passage it was built on

`passage.txt` is a passage from a source (a textbook section, a paper section). `page.html` is a study page; the
part of it named below was written from that passage. The learner is entitled to everything the passage gives:
the page may add to it (an example, a figure, questions) and may change notation, but must not lose its content.

Read the passage first, then the part ({PART}), with what precedes it on the page as context.

1. What the passage says that the part dropped or changed: the question the passage sets out to answer; a
   definition, an equation or one of its terms; a named component; the passage's reading of what a component does;
   a result or verdict it reports. One line each, exactly
   `LOST {LABEL}: <what the passage says, and what the part has instead>`
   or once `LOST {LABEL}: none`. Do not list citations, wording, the order of minor points, or anything the part
   says in so many words that it leaves out. Extraction noise in the passage (broken words, missing symbols) is
   not content.
2. Whether the part is harder to follow than the passage, for a reader who has read the page up to the part: does
   it say later, less directly or not at all what the passage says at once; does it replace the passage's line of
   argument by another that needs more from the reader? One line, exactly
   `HARDER {LABEL}: no` or `HARDER {LABEL}: yes <why, in one line>`.

Be literal. Do not praise, and do not review the rest of the page.
"""


def source_passages(key_path: str) -> list[dict]:
    """SOURCE-PASSAGE lines of a key: [{'label', 'path' (resolved against the key's folder and its parents),
    'a', 'b'}]."""
    if not key_path or not os.path.isfile(key_path):
        return []
    out = []
    text = read_text(key_path)
    d = design(text)   # f158: the DESIGN block's `SOURCE <ids>: <file> lines A-B` lines are the same thing
    for src in (d["sources"] if d else []):
        if src["bridge"] is None:
            text += f"\nSOURCE-PASSAGE {src['ids'][0]}: {src['spec']}"
    seen = set()
    for label, path, a, b, first, after in SOURCE_RE.findall(text):
        if "<" in label or not label.strip() or _slug(label) in seen:
            continue
        seen.add(_slug(label))
        path, base = path.strip().strip("`\"'"), os.path.dirname(os.path.abspath(key_path))
        cands = [path] if os.path.isabs(path) else [os.path.join(base, *([os.pardir] * k), path) for k in range(4)]
        found = next((os.path.normpath(c) for c in cands if os.path.isfile(c)), os.path.normpath(cands[0]))
        out.append({"label": label.strip(), "path": found, "a": int(a), "b": int(b), "first": first, "after": after})
    return out


def passage_text(path: str, a: int, b: int, first: str = "", after: str = "") -> str:
    """Lines a..b of a source file as plain text (tags, embedded images and layout whitespace removed), cut to start
    at `first` and to end before `after` when given ("" when `first` is given and not found)."""
    import html as _html

    lines = read_text(path).split("\n")[max(0, a - 1):b]
    text = "\n".join(lines)
    if re.search(r"(?i)<(div|p|span|html|body)\b", text):
        text = re.sub(r'(?is)\bsrc="data:[^"]*"', "", text)
        text = re.sub(r"(?is)<(script|style)\b.*?</\1\s*>", " ", text)
        text = _html.unescape(re.sub(r"(?s)<[^>]+>", " ", text))
    text = re.sub(r"[ \t]+", " ", re.sub(r"\s*\n\s*", "\n", text)).strip()
    if first:
        loose = lambda t: re.sub(r"\\ ", r"\\s+", re.escape(" ".join(t.split())))
        m = re.search("(?i)" + loose(first), text)
        if not m:
            return ""
        text = text[m.start():]
        m2 = re.search("(?i)" + loose(after), text[len(m.group(0)):]) if after else None
        if m2:
            text = text[:len(m.group(0)) + m2.start()]
    return text.strip()


def part_of_block(page_html: str, block_id: str) -> tuple[str, str]:
    """(html of the <section> holding the explanation block with this data-explain id, its heading text); the
    block alone when it sits in no section; ("", "") when the page has no such block."""
    m = re.search(r"""(?is)<[a-z]+\b[^>]*\bdata-explain\s*=\s*["']""" + re.escape(block_id) + r"""["'][^>]*>""", page_html)
    if not m:
        return "", ""
    start = page_html.rfind("<section", 0, m.start())
    end = page_html.find("</section>", m.end())
    if start < 0 or end < 0 or "</section>" in page_html[start:m.start()]:
        nxt = re.search(r"(?is)<[a-z]+\b[^>]*\bdata-explain\s*=", page_html[m.end():])
        part = page_html[m.start():m.end() + (nxt.start() if nxt else len(page_html) - m.end())]
    else:
        part = page_html[start:end]
    h = re.search(r"(?is)<h[1-3]\b[^>]*>(.*?)</h[1-3]>", part)
    return part, re.sub(r"\s+", " ", re.sub(r"(?s)<[^>]+>", " ", h.group(1))).strip() if h else ""


def source_hash(part_html: str, passage: str) -> str:
    part = re.sub(r"(?is)<textarea\b.*?</textarea\s*>", "", strip_scripts(part_html))  # an answer is not the part
    return _norm_hash(re.sub(r"(?s)<[^>]+>", " ", part) + "\n@@\n" + passage)


def source_state(page: str, key_path: str, report_text: str) -> list[dict]:
    """Per SOURCE-PASSAGE line of the key: {'label', 'path', 'a', 'b', 'problem' ('' or why it cannot be compared),
    'hash' (part as it stands + passage), 'compared' (a SOURCE-COMPARED line with that hash exists under the last
    round), 'lost', 'harder', 'explained' (LOST-EXPLAINED lines for the label)}."""
    parts = re.split(r"(?m)^## Test student round \d+.*$", report_text or "")
    tail = parts[-1] if len(parts) > 1 else ""
    done = {(_key(lab), h): (int(n), hard == "yes") for lab, h, n, hard in SOURCE_DONE_RE.findall(tail)}
    explained: dict[str, int] = {}
    for lab in LOST_EXPLAINED_RE.findall(tail):
        explained[_key(lab)] = explained.get(_key(lab), 0) + 1
    overruled = {_key(lab) for lab, why in HARDER_OVERRULED_RE.findall(tail) if len(why.split()) >= HARDER_OVERRULE_WORDS}
    page_html = read_text(page)
    out = []
    for sp in source_passages(key_path):
        part, heading = part_of_block(page_html, sp["label"])
        problem = ("" if part else f"no explanation block data-explain=\"{sp['label']}\" on the page")
        if not problem and not os.path.isfile(sp["path"]):
            problem = f"source file not found: {sp['path']}"
        passage = passage_text(sp["path"], sp["a"], sp["b"], sp["first"], sp["after"]) if not problem else ""
        if not problem and len(passage.split()) < 20:
            problem = f"lines {sp['a']}-{sp['b']} of {os.path.basename(sp['path'])} hold almost no text"
        h = source_hash(part, passage) if not problem else ""
        got = done.get((_key(sp["label"]), h))
        out.append({**sp, "problem": problem, "hash": h, "heading": heading, "passage": passage,
                    "compared": got is not None, "lost": got[0] if got else None, "harder": got[1] if got else None,
                    "harder_overruled": _key(sp["label"]) in overruled,
                    "explained": explained.get(_key(sp["label"]), 0)})
    return out


def source_findings(state: list[dict]) -> list[str]:
    """One line per passage that fails the gate: not compared as page and passage stand, harder than its source, or
    with more LOST items than LOST-EXPLAINED lines."""
    out = []
    for s in state:
        where = f"{s['label']} (from {os.path.basename(s['path'])} lines {s['a']}-{s['b']})"
        if s["problem"]:
            out.append(f"{where}: {s['problem']}")
        elif not s["compared"]:
            out.append(f"{where}: not compared with its source as the part and the passage stand (--source)")
        elif s["harder"] and not s.get("harder_overruled"):
            out.append(f"{where}: the reader finds the part harder to follow than the passage it was built on (an "
                       f"opinion: follow the passage, or 'HARDER-OVERRULED {s['label']}: <what the extra difficulty "
                       "buys this learner>')")
        elif s["lost"] > s["explained"]:
            out.append(f"{where}: {s['lost']} thing(s) the passage says were dropped or changed, {s['explained']} explained")
    return out


def source_check(page: str, out: str, key: str, model: str, timeout: int) -> int:
    """One reader call per SOURCE-PASSAGE line of the key; SOURCE-COMPARED lines under the last round."""
    old = read_text(out) if os.path.exists(out) else ""
    last = last_round(old)
    if last is None or last["hash"] is None:
        print(f"FAIL: {out} holds no test-student round; run a round first")
        return 2
    state = source_state(page, key, old)
    if not state:
        print(f"FAIL: {key} names no source passage ('SOURCE-PASSAGE <explanation block id>: <file> lines A-B')")
        return 2
    base = ai_cmd()
    if not base:
        print("FAIL: the ai front door is not available (node + ai.mjs, or `ai` on PATH)")
        return 2
    page_html, blocks, rc = strip_scripts(read_text(page)), "", 0
    for s in state:
        if s["problem"]:
            print(f"FAIL: {s['label']}: {s['problem']}")
            rc = 2
            continue
        part_name = f"the part headed \"{s['heading']}\"" if s["heading"] else f"the block {s['label']}"
        prompt = SOURCE_PROMPT.replace("{PART}", part_name + f", holding the explanation block `{s['label']}`").replace("{LABEL}", s["label"])
        code, reply, err = ask(base, model, timeout, {"source-check.md": prompt, "passage.txt": s["passage"], "page.html": page_html},
                               "Compare the named part of page.html with passage.txt as source-check.md describes. "
                               "End with the LOST and HARDER lines.")
        lost = [v.strip() for lab, v in LOST_RE.findall(reply) if "<" not in lab and _key(lab) == _key(s["label"])]
        hard = [v.strip() for lab, v in HARDER_RE.findall(reply) if "<" not in lab and _key(lab) == _key(s["label"])]
        if code != 0 or not lost or not hard or not re.match(r"(?i)\W*(yes|no)\b", hard[-1]):
            print(f"FAIL: the comparison of {s['label']} did not return usable LOST and HARDER lines (exit {code}): {(err or reply)[-300:]}")
            rc = 2
            continue
        items = [v for v in lost if not re.fullmatch(r"(?i)\W*(none|nothing|n/a)\b.*", v)]
        harder = bool(re.match(r"(?i)\W*yes\b", hard[-1]))
        blocks += (f"### Source comparison ({model}, {dt.date.today().isoformat()}): {s['label']} against "
                   f"{os.path.basename(s['path'])} lines {s['a']}-{s['b']}\n\n{reply}\n\n"
                   f"SOURCE-COMPARED {s['label']} {s['hash']}: LOST {len(items)}, HARDER {'yes' if harder else 'no'}\n\n")
        print(f"source comparison {s['label']}: LOST {len(items)}, HARDER {'yes' if harder else 'no'}")
        for v in items:
            print(f"  LOST: {v}\n    put it back in the part, or write 'LOST-EXPLAINED {s['label']}: <why the part leaves it out>'")
        if harder:
            print(f"  HARDER: {hard[-1]}\n    an opinion: weigh it. To overrule, write under the comparison "
                  f"'HARDER-OVERRULED {s['label']}: <what the extra difficulty buys this learner>'. Otherwise "
                  "follow the passage's order and keep its question and definitions; add only "
                  "what it lacks (authoring.md)")
        rc = max(rc, 1 if items or harder else 0)
    if blocks:
        parts = re.split(r"(?m)(^## Test student round \d+.*$)", old)
        halves = KEY_SPLIT_RE.split(parts[-1], maxsplit=1)
        parts[-1] = halves[0].rstrip("\n") + "\n\n" + blocks + (parts[-1][len(halves[0]):] if len(halves) > 1 else "")
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            f.write("".join(parts))
        print(f"-> {out}")
    return rc


# ---------- lane fixtures: does the reader catch the defects it is there to catch? ----------

def objections(reply: str, labels: list[str] | None = None) -> list[tuple[bool, str]]:
    """(is blocking, text) per objection of a student reply: its typed findings (DEMONSTRATED blocks), or, in a
    reply from before them, the numbered items after the Objections heading."""
    if FINDING_RE.search(reply):
        return [(f["type"] == "DEMONSTRATED", f"{f['kind']} {f['where']}: {f['what']} REPLAY: {f['replay']}")
                for f in findings(reply, "", labels)]
    m = re.search(r"(?im)^\W*objections\W*$", reply)
    tail = reply[m.end():] if m else reply
    stop = re.search(r"(?im)^\W*verdict\b", tail)
    if stop:
        tail = tail[:stop.start()]
    items = re.split(r"(?m)^\s*\d+[.)]\s+", tail)[1:]
    return [(bool(re.search(r"\bBLOCKING\b", it[:160])), " ".join(it.split())) for it in items]


def judge_fixture(reply: str, exp: dict) -> tuple[bool, str]:
    """(as expected, one line). A must-fail case counts only when a BLOCKING objection matches the intended defect
    (every regex list in `defect` has a hit in the same objection); an unrelated blocker does not count."""
    fx = os.path.join(FIXTURES, exp.get("file") or "-")
    labels = question_labels(fx) if os.path.isfile(fx) else None
    obj = objections(reply, labels)
    blocking = [t for b, t in obj if b]
    dboxes = decode_effort(reply)
    dblocked = decode_blocked(dboxes)
    if exp.get("expect") == "clear":
        return (not blocking and not dblocked), (
            f"control: {len(blocking)} blocking, {len(dblocked)} box(es) decoding"
            + (f": {blocking[0][:160]}" if blocking else "") + (f"; {dblocked[0][0]}: {dblocked[0][1][:120]}" if dblocked else ""))
    typed = is_typed(reply)
    if typed and exp.get("expect") == "shortcut":   # a box answerable without its idea
        where = (exp.get("shortcut") or {}).get("where") or [""]
        fs = [f for f in findings(reply, "", labels) if f["kind"] == "SHORTCUT"]
        for f in fs:
            if any(re.search(rx, f["where"], re.IGNORECASE) for rx in where):
                return f["type"] == "DEMONSTRATED", (("caught" if f["type"] == "DEMONSTRATED" else "MISSED (opinion only)")
                                                     + f": SHORTCUT {f['where']}: {f['what'][:160]} REPLAY: {f['replay'][:120]}")
        return False, ("MISSED: no SHORTCUT finding on the box (" + ("; ".join(f["where"] for f in fs)[:200] or "none given") + ")")
    if typed and exp.get("expect") in ("weakest", "purpose", "offtopic"):   # advisory: a part named as the weakest
        where = (exp.get("weakest") or {}).get("where") or [""]
        fs = [f for f in findings(reply) if f["kind"] == "WEAKEST-PART"]
        for f in fs:
            if any(re.search(rx, f["where"] + " " + f["what"], re.IGNORECASE) for rx in where):
                return True, f"caught (opinion): WEAKEST-PART {f['where']}: {f['what'][:220]}"
        return False, ("MISSED: the part was not named as the weakest (" + ("; ".join(f["where"] for f in fs)[:200] or "none found") + ")")
    if exp.get("expect") in ("purpose", "offtopic"):  # a part with no stated question / content off its question
        pl = part_lines(reply)
        if exp["expect"] == "purpose":
            if pl["none"]:
                return True, f"caught: PURPOSE {pl['none'][0][0]}: none ({pl['none'][0][1][:200]})"
            return False, ("MISSED: every part came back with a stated question ("
                           + ("; ".join(pl["labels"])[:200] or "no PURPOSE line") + ")")
        what = (exp.get("offtopic") or {}).get("what") or [""]
        for lab, v in pl["off"]:
            if any(re.search(rx, v, re.IGNORECASE) for rx in what):
                return True, f"caught: OFF-TOPIC {lab}: {v[:220]}"
        return False, ("MISSED: no matching OFF-TOPIC line ("
                       + ("; ".join(f"{a}: {b[:80]}" for a, b in pl["off"])[:300] or "none given") + ")")
    if exp.get("expect") in ("arithmetic", "shortcut"):  # a reply from before the typed findings: ARITHMETIC yes
        where = (exp.get("shortcut") or exp.get("arithmetic") or {}).get("where") or [""]
        ar = arithmetic(reply)
        for lab, v in ar:
            if v and any(re.search(rx, lab, re.IGNORECASE) for rx in where):
                return True, f"caught: ARITHMETIC {lab}: {v[:220]}"
        return False, ("MISSED: no matching box came back ARITHMETIC yes ("
                       + ("; ".join(f"{a}: {b or 'no'}" for a, b in ar)[:300] or "no ARITHMETIC line") + ")")
    if exp.get("expect") == "decode":  # the box must come back EFFORT decoding, or DECODE changes-answer
        where = (exp.get("decode") or {}).get("where") or [""]
        for lab, why in dblocked:
            if any(re.search(rx, lab, re.IGNORECASE) for rx in where):
                return True, f"caught: {lab}: {why[:220]}"
        seen = "; ".join(f"{x['label']}: EFFORT {x['effort']}, DECODE {'absent' if x['decode'] is None else x['decode'] or 'none'}"
                         for x in dboxes.values())
        return False, f"MISSED: no matching box came back decoding ({seen[:300] or 'no DECODE or EFFORT line'})"
    if exp.get("expect") == "unflagged":  # the sound side of a pair: no objection of either severity on this defect
        groups = [g for g in (exp.get("defect") or {}).values() if g]
        hits = [t for _b, t in obj if all(any(re.search(rx, t, re.IGNORECASE) for rx in g) for g in groups)]
        return (not hits), (f"sound side: {len(hits)} matching objection(s), {len(blocking)} blocking in all"
                            + (f": {hits[0][:200]}" if hits else ""))
    if exp.get("expect") == "imported":
        want = exp.get("imported") or {}
        for lab, v in imported_givens(reply):
            if v and all(any(re.search(rx, s, re.IGNORECASE) for rx in g)
                         for s, g in ((lab, want.get("where") or [""]), (v, want.get("what") or [""]))):
                return True, f"caught: IMPORTED-GIVENS {lab}: {v[:200]}"
        return False, "MISSED the imported given (" + "; ".join(f"{a}: {b or 'none'}" for a, b in imported_givens(reply))[:300] + ")"
    groups = [g for g in (exp.get("defect") or {}).values() if g]
    flag = exp.get("expect") == "flag"  # an objection of either severity counts; the line says which it was
    for b, t in obj:
        if (b or flag) and all(any(re.search(rx, t, re.IGNORECASE) for rx in g) for g in groups):
            return True, f"caught{'' if b else ' (as MINOR)'}: {t[:220]}"
    return False, (f"MISSED the intended defect by pattern ({len(blocking)} blocking objection(s), none matching: read "
                   "the reply)")


def reader_config() -> str:
    """What makes the reader the reader: its prompt. A changed prompt is a reader nobody has calibrated."""
    return _norm_hash(PROMPT)


def fixture_cases() -> list[dict]:
    p = os.path.join(FIXTURES, "expected.json")
    if not os.path.isfile(p):
        return []
    with open(p, encoding="utf-8") as f:
        return json.load(f)["cases"]


def is_control(case: dict) -> bool:
    return case.get("expect", "block") in ("clear", "unflagged")


def record_calibration(model: str, results: dict[str, tuple[bool, list[str]]]) -> None:
    """Keep, per fixture page, whether the reader as it stands (prompt hash, model) did what expected.json asks."""
    data = {}
    if os.path.isfile(CALIBRATION):
        with open(CALIBRATION, encoding="utf-8") as f:
            data = json.load(f)
    if data.get("prompt") != reader_config() or data.get("model") != model:
        data = {"prompt": reader_config(), "model": model, "cases": {}}
    for name, (ok, lines) in results.items():
        data["cases"][name] = {"ok": ok, "date": dt.date.today().isoformat(),
                               "page": fingerprint(os.path.join(FIXTURES, name)), "lines": lines}
    os.makedirs(os.path.dirname(CALIBRATION), exist_ok=True)
    with open(CALIBRATION, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
        f.write("\n")


def calibration_status(model: str = "astra") -> tuple[bool, str]:
    """(calibrated, one line). The reader certifies a page only if, with its prompt as it stands, it flagged every
    must-flag fixture: pages built from material the owner rejected. An expert model answers a vague or trivial
    question without noticing; whether this reader notices is measured, not assumed."""
    cases = fixture_cases()
    must = [c for c in cases if not is_control(c)]
    if not must:
        return False, "reader uncalibrated: no must-flag fixtures (tests/lane-fixtures/expected.json)"
    data = {}
    if os.path.isfile(CALIBRATION):
        with open(CALIBRATION, encoding="utf-8") as f:
            data = json.load(f)
    how = "python test_student.py --fixtures"
    if data.get("prompt") != reader_config() or data.get("model") != model:
        return False, (f"reader uncalibrated: the {len(must)} must-flag fixtures (material the owner rejected) have not "
                       f"been run with the reader's prompt as it stands and model {model} ({how})")
    rec = data.get("cases") or {}
    cur = lambda c: rec.get(c["file"], {}).get("page") == fingerprint(os.path.join(FIXTURES, c["file"]))
    notrun = [c["file"] for c in must if not cur(c)]
    missed = [c["file"] for c in must if cur(c) and not rec[c["file"]]["ok"]]
    if notrun or missed:
        return False, (f"reader uncalibrated: of {len(must)} must-flag fixtures (material the owner rejected) it missed "
                       f"{len(missed)}" + (f" ({', '.join(missed)})" if missed else "")
                       + (f"; not run: {', '.join(notrun)} ({how})" if notrun else "")
                       + ". A round by this reader does not certify a page")
    over = [c["file"] for c in cases if is_control(c) and cur(c) and not rec[c["file"]]["ok"]]
    return True, (f"reader calibrated: flagged all {len(must)} must-flag fixtures"
                  + (f"; it also flagged {len(over)} control page(s) ({', '.join(over)}): expect false blocks" if over else ""))


def judge_case(case: dict, reply: str, run_no: str) -> tuple[bool, list[str]]:
    ok, lines = True, []
    for e in [case] + list(case.get("also") or []):
        good, line = judge_fixture(reply, dict(e, file=case["file"]))
        ok = ok and good
        lines.append(f"{'OK  ' if good else 'MISS'} {case['file']} run {run_no} (expect {e.get('expect', 'block')}): {line}")
    return ok, lines


def run_fixtures(runs: int, only: str | None, model: str, timeout: int) -> int:
    from concurrent.futures import ThreadPoolExecutor

    exp_path = os.path.join(FIXTURES, "expected.json")
    if not os.path.isfile(exp_path):
        print(f"FAIL: no {exp_path}")
        return 2
    with open(exp_path, encoding="utf-8") as f:
        cases = [c for c in json.load(f)["cases"] if not only or c["file"].startswith(only)]
    base = ai_cmd()
    if not base or not cases:
        print("FAIL: the ai front door is not available" if not base else f"FAIL: no fixture matches {only}")
        return 2
    outdir = tempfile.mkdtemp(prefix="lane_fixtures_")
    with open(os.path.join(outdir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump({"prompt": reader_config(), "model": model}, f)
    jobs = [(c, k) for c in cases for k in range(runs)]

    def one(job):
        c, k = job
        html = read_text(os.path.join(FIXTURES, c["file"]))  # neutral file name; expected.json is never sent
        _prompt, reply, err = student_call(base, html, c["learner"], c.get("notes", ""), model, timeout)
        with open(os.path.join(outdir, f"{os.path.splitext(c['file'])[0]}-run{k + 1}.md"), "w", encoding="utf-8",
                  newline="\n") as f:
            f.write(reply + ("\n\nERROR: " + err if err else "") + "\n")
        return c, k, reply, err

    with ThreadPoolExecutor(max_workers=min(4, len(jobs))) as ex:
        results = list(ex.map(one, jobs))
    bad = 0
    record: dict[str, tuple[bool, list[str]]] = {}
    for c, k, reply, err in results:
        if err:
            ok, lines = False, [f"ERROR {c['file']} run {k + 1}: {err}"]
        else:
            ok, lines = judge_case(c, reply, str(k + 1))
        bad += sum(1 for ln in lines if not ln.startswith("OK"))
        print("\n".join(lines))
        was = record.get(c["file"], (True, []))
        record[c["file"]] = (was[0] and ok, was[1] + lines)  # a case holds only if every run of it does
    record_calibration(model, record)
    print(f"fixtures: {len(cases)} case(s) x {runs} run(s), {bad} not as expected; replies in {outdir} "
          "(read each 'caught' line against the reply before trusting it)")
    print(calibration_status(model)[1])
    return 1 if bad else 0


def judge_saved(outdir: str) -> int:
    """Judge replies saved by an earlier --fixtures run against expected.json as it stands. No model call."""
    with open(os.path.join(FIXTURES, "expected.json"), encoding="utf-8") as f:
        cases = {os.path.splitext(c["file"])[0]: c for c in json.load(f)["cases"]}
    bad = 0
    record: dict[str, tuple[bool, list[str]]] = {}
    for name in sorted(os.listdir(outdir)):
        m = re.fullmatch(r"(.+)-run(\d+)\.md", name)
        if not m or m.group(1) not in cases:
            continue
        c = cases[m.group(1)]
        ok, lines = judge_case(c, read_text(os.path.join(outdir, name)), m.group(2))
        bad += sum(1 for ln in lines if not ln.startswith("OK"))
        print("\n".join(lines))
        was = record.get(c["file"], (True, []))
        record[c["file"]] = (was[0] and ok, was[1] + lines)
    meta = {}
    if os.path.isfile(os.path.join(outdir, "meta.json")):
        with open(os.path.join(outdir, "meta.json"), encoding="utf-8") as f:
            meta = json.load(f)
    if meta.get("prompt") == reader_config():
        record_calibration(meta.get("model") or "astra", record)
        print(calibration_status(meta.get("model") or "astra")[1])
    else:
        print("calibration record not touched: these replies were made with a different reader prompt")
    return 1 if bad else 0


def selftest() -> int:
    d = tempfile.mkdtemp(prefix="test_student_selftest_")
    a, b = os.path.join(d, "a.html"), os.path.join(d, "b.html")
    with open(a, "w", encoding="utf-8") as f:
        f.write("<p>One  question?</p><script>var x = 1;</script><!--HELD:x-->")
    with open(b, "w", encoding="utf-8") as f:
        f.write("<p>One question?</p>\n<script>var x = 2;</script>")
    ok = fingerprint(a) == fingerprint(b)
    with open(b, "w", encoding="utf-8") as f:
        f.write("<p>Another question?</p>")
    ok = ok and fingerprint(a) != fingerprint(b)
    rep = ("# T\n\n## Test student round 1 (astra, 2026-11-14)\n\npage-hash: 0123456789abcdef\n\nstuff\nBLOCKING: 3\n\n"
           "## Test student round 2 (astra, 2026-11-14)\n\npage-hash: fedcba9876543210\n\n### Report\n\nmy answers\n\n"
           "1. C1 ... BLOCKING\n\n**BLOCKING: 1**\n\nOVERRULED C1: the stem does give w.\n")
    lr = last_round(rep)
    want = {"hash": "fedcba9876543210", "blocking": 1, "overruled": 1, "key_hash": None, "key_blocked": None,
            "key_overruled": 0, "imported": None, "imported_labels": [], "imported_overruled": 0,
            "decode_blocked": None, "decode_labels": [], "decode_overruled": 0, "model": "astra",
            "arith": None, "arith_labels": [], "purpose_none": None, "off_topic": [], "purpose_labels": [],
            "part_overruled": 0, "typed": False, "questions_missing": [], "opinions": 0, "blocks": {}, "read_at": [],
            "rounds": 2, "post_cap": [], "stems": {}, "stem_reads": {}, "stem_overruled": [], "known_checks": []}
    ok = ok and lr == want and last_round("# nothing") is None
    rep2 = rep + ("\n### Key comparison (astra, 2026-11-14)\n\nkey-hash: 00112233445566ff\n\nQ1 BLOCKED: the key "
                  "assumes w.\n\nKEY-BLOCKED: 1\n\nKEY-OVERRULED Q1: w is given in the stem, line 3.\n")
    lr2 = last_round(rep2)
    ok = ok and lr2 == dict(want, overruled=1, key_hash="00112233445566ff", key_blocked=1, key_overruled=1)
    ok = ok and last_report_text(rep2).startswith("my answers") and "KEY-BLOCKED" not in last_report_text(rep2)
    # Pilot design, 2026-12-12: the KNOWN claim is checked inside the key comparison: one verdict, no overrule.
    rep4 = rep2 + ("\nKNOWN-CHECK: UNSUPPORTED the tutor named the gate; the attempt shows only the product\n"
                   "KNOWN-OVERRULED: the page supplies the gate; only the product is assumed\n")
    lr4 = last_round(rep4)
    ok = ok and known_verdict(lr4["known_checks"]) == ("UNSUPPORTED", "the tutor named the gate; the attempt shows only the product")
    ok = ok and "known_overruled" not in lr4
    ok = ok and known_verdict(last_round(rep2 + "\n**KNOWN-CHECK:** SUPPORTED own work\n")["known_checks"])[0] == "SUPPORTED"
    ok = ok and known_verdict([]) [0] is None and known_verdict([("SUPPORTED", "a"), ("UNSUPPORTED", "b")])[0] is None
    # One matcher: the entry with its continuation and its child bullet (the help); not a heading, not two entries.
    log_ = ("## Sessions\n### 2026-12-10 gates and leaks\n\n- Q2: the owner multiplied the kept\n"
            "  fraction, with a slip in the last line\n  - hint: the tutor named the gate\n- Q3: blank\n\n"
            "A paragraph about Q4,\nwith a slip in the sign.\n")
    kn = 'multiplies a kept fraction (log.md: "with a slip in the last line")'
    cite = known_cite(kn, log_)
    ok = ok and cite["problem"] is None and cite["entry"].startswith("- Q2: the owner multiplied")
    ok = ok and "the tutor named the gate" in cite["entry"] and "Q3" not in cite["entry"]
    ok = ok and cite["claim"] == "multiplies a kept fraction" and known_cite("nothing on record", log_) is None
    ok = ok and known_cite('x (log.md: "with a slip in the sign")', log_)["entry"].startswith("A paragraph about Q4")
    for q, why in (("not there at all", "does not hold"), ("2026-12-10 gates and leaks", "a log heading"),
                   ("named the gate Q3: blank", "across two log entries"), ("a slip", "fewer than three"),
                   ("with a slip in the", "found in 2 log entries")):
        ok = ok and why in (known_cite(f'x (log.md: "{q}")', log_)["problem"] or "")
    ev = "Evidence: task: Q2, the kept share; did: multiplied, with a slip in the last line; help: "
    ok = ok and "no '## KNOWN' section" in known_excerpt_findings("## Q1\nAnswer: 2\n", kn, log_)[0]
    ok = ok and known_excerpt_findings(f"## KNOWN\nClaim: multiplies a kept fraction.\n{ev}the tutor named the gate\n"
                                       "## Q1\nx\n", kn, log_) == []
    bad = known_excerpt_findings(f"## KNOWN\nClaim: multiplies fractions\n{ev}none\n- Q2: the raw entry\n", kn, log_)
    ok = ok and len(bad) == 3 and "Claim line" in bad[0] and "records help" in bad[1] and "only its Claim" in bad[2]
    ok = ok and bool(NOT_ON_RECORD_RE.search("nothing on record; the page supplies the gate"))
    ok = ok and not NOT_ON_RECORD_RE.search("nothing on record; the page supplies")
    # What the page file holds for a cold reader: static blocks and question boxes, not script templates.
    c = os.path.join(d, "c.html")
    with open(c, "w", encoding="utf-8") as f:
        f.write('<div data-explain="E1"></div><textarea data-q="Ask: E1"></textarea><textarea data-q="Q1"></textarea>'
                "<script>var t = '<textarea data-q=\"r1\">';</script>")
    ok = ok and static_content(c) == {"explain": 1, "questions": 1, "ask": 1}
    with open(c, "w", encoding="utf-8") as f:
        f.write("<div id=app></div><script>var t = '<textarea data-q=\"r1\">';</script>")
    ok = ok and static_content(c) == {"explain": 0, "questions": 0, "ask": 0}
    # Inputs that must be refused before anything is sent.
    k = os.path.join(d, "2026-11-14.tutor-only.md")
    with open(k, "w", encoding="utf-8") as f:
        f.write("key")
    k2 = os.path.join(d, "key.md")
    with open(k2, "w", encoding="utf-8") as f:
        f.write("Q1: 0.72 per day. See file:///x/key.md")
    ok = ok and "exempts part" in refuse_inputs("a researcher who has not opened R1", "", None)
    ok = ok and "tutor-only" in refuse_inputs("a researcher", "", k)
    ok = ok and "no 'Checks:' line" in refuse_inputs("a researcher", "", k2)
    with open(k2, "a", encoding="utf-8") as f:
        f.write("\nChecks: the per-day factor.\n")
    ok = ok and "outside model" in refuse_inputs("a researcher", "", k2)
    ok = ok and refuse_inputs("a researcher", "after C1 the figure is revealed", None) == ""
    ok = ok and key_hash(k) == _norm_hash("key")
    # Imported givens: one line per answer box; a value found elsewhere on the page still counts.
    rep3 = ("# T\n\n## Test student round 1 (astra, 2026-11-14)\n\npage-hash: 0123456789abcdef\n\n### Prompt\n\n"
            "`IMPORTED-GIVENS <the box's data-q label>: none`\n\n### Report\n\nC1 answer. I inherit the zero initial "
            "state from E1.\n\n`IMPORTED-GIVENS C1: initial state h_0 = 0 (E1a's trace); inputs zero after the shock`\n\n"
            "**IMPORTED-GIVENS D2 (a):** none\n\nIMPORTED-GIVENS L1a: None (all stated in the stem).\n\nBLOCKING: 0\n"
            "\nIMPORTED: 1\n")
    lr3 = last_round(rep3)
    ok = ok and lr3["imported"] == 1 and lr3["imported_labels"] == ["C1", "D2 (a)", "L1a"] and lr3["blocking"] == 0
    ok = ok and lr3["imported_overruled"] == 0
    ok = ok and last_round(rep3 + "\nIMPORTED-OVERRULED C1: the stem says 'state 0 the day before'.\n")["imported_overruled"] == 1
    ok = ok and last_round(rep3 + "\nOVERRULED C1: x.\n")["imported_overruled"] == 0
    ok = ok and imported_missing(["C1", "D2a", "X1 (b)"], imported_givens(rep3.split("### Report")[1])) == ["X1 (b)"]
    c1 = {"expect": "imported", "imported": {"where": ["C1"], "what": ["initial", "h_?0"]}}
    ok = ok and judge_fixture(rep3.split("### Report")[1], c1)[0]
    ok = ok and not judge_fixture("IMPORTED-GIVENS C1: none\n\nBLOCKING: 0\n", c1)[0]
    ok = ok and not judge_fixture("IMPORTED-GIVENS L1a: the initial state\n\nBLOCKING: 0\n", c1)[0]
    # Where the work goes: DECODE and EFFORT per answer box; decoding and an answer-changing DECODE block, trivial
    # does not.
    body = ("C1 restated. Given: ... Find: ...\n`DECODE <the box's data-q label>: none`\n\n"
            "DECODE C1: [changes-answer] 'tell apart' by what measure; which of five cases is the ask\n"
            "**EFFORT C1:** decoding\n\nDECODE C2 (a): none\nEFFORT C2 (a): material\n\n"
            "DECODE C3: [same-answer] 'the state' is the day-40 state\nEFFORT C3: Material.\n\n"
            "- `DECODE C4: none`\n- `EFFORT C4: trivial` (one step from part C3)\n\n"
            "DECODE C5: which trajectory is meant\nEFFORT C5: material\n\nDECODE C6: none\n\n"
            "Effort: mostly on C1.\nBLOCKING: 2\n")
    ab = ("ARITHMETIC C1: yes a 40th root, then a logit, then two linear equations\n**ARITHMETIC C2 (a):** no\n"
          "- `ARITHMETIC C3: No.` (one step)\n`ARITHMETIC <the box's data-q label>: no`\nARITHMETIC C4: Yes\n")
    ar = arithmetic(ab)
    ok = ok and [lab for lab, v in ar if v] == ["C1", "C4"] and [lab for lab, v in ar if not v] == ["C2 (a)", "C3"]
    ok = ok and [lab for lab, _ in arithmetic_blocked(ar, "## C1\n- CALCULATION-IS-THE-POINT C1: sizing a gate bias by hand\n")] == ["C4"]
    ok = ok and [lab for lab, _ in arithmetic_blocked(ar, "CALCULATION-IS-THE-POINT <label>: x\n")] == ["C1", "C4"]
    ok = ok and judge_fixture(ab, {"expect": "arithmetic", "arithmetic": {"where": ["^C1$"]}})[0]
    ok = ok and not judge_fixture(ab, {"expect": "arithmetic", "arithmetic": {"where": ["^C3$"]}})[0]
    lra = last_round("## Test student round 1 (astra, 2026-12-10)\n\npage-hash: 0123456789abcdef\n\n### Prompt\n\n"
                     "`ARITHMETIC <the box's data-q label>: no`\n\n### Report\n\n" + ab + "\nBLOCKING: 0\n")
    ok = ok and [lab for lab, _ in lra["arith"]] == ["C1", "C4"] and lra["arith_labels"] == ["C1", "C2 (a)", "C3", "C4"]
    ok = ok and last_round("## Test student round 1 (astra, 2026-12-10)\n\npage-hash: 0123456789abcdef\n\n### Report\n\n"
                           "BLOCKING: 0\n")["arith"] is None
    pb = ("PURPOSE Part 3: how a cell decides what to keep, given that a fixed fraction cannot\n"
          "**PURPOSE Part 4:** none (opens on a worked example; the heading names two designs)\n"
          "`PURPOSE <the part's number or short label, without a colon>: none <what the part opens with instead>`\n"
          "OFF-TOPIC Part 3: none\n- `OFF-TOPIC Part 4: three practice notes on trusting a gate; fold them away`\n")
    pl = part_lines(pb)
    ok = ok and pl["labels"] == ["Part 3", "Part 4"] and [lab for lab, _ in pl["none"]] == ["Part 4"]
    ok = ok and [lab for lab, _ in pl["off"]] == ["Part 4"] and "opens on a worked example" in pl["none"][0][1]
    ok = ok and judge_fixture(pb, {"expect": "purpose"})[0] and not judge_fixture("PURPOSE P1: what a gate is\n", {"expect": "purpose"})[0]
    ok = ok and judge_fixture(pb, {"expect": "offtopic", "offtopic": {"what": ["practice"]}})[0]
    ok = ok and not judge_fixture(pb, {"expect": "offtopic", "offtopic": {"what": ["figure"]}})[0]
    lrp = last_round("## Test student round 1 (astra, 2026-12-10)\n\npage-hash: 0123456789abcdef\n\n### Report\n\n"
                     + pb + "\nBLOCKING: 0\nPURPOSE-NONE: 1\nOFF-TOPIC-COUNT: 1\n\nPART-OVERRULED Part 4: the notes are folded.\n")
    ok = ok and len(lrp["purpose_none"]) == 1 and len(lrp["off_topic"]) == 1 and lrp["part_overruled"] == 1
    # f158: where each given came from; typed findings; only a replayable demonstration blocks
    tr = ("GIVEN C1: w = 0.9 [stem]\n**GIVEN C1:** the state before the shock is zero [page: E1a's trace, first row]\n"
          "- `GIVEN C2 (a): h_0 = 0 [assumed: h_0 = 1 is as natural and gives 0.9, not 0]`\nGIVEN C3: none [stem]\n"
          "GIVEN C4: u in [0, 1] and the interval [-1, 1] [stem]\nGIVEN C5: the slope is one\n"
          "GIVEN <the box's data-q label>: <the value or condition> [stem]\n\n"
          "UNSUPPORTED: none found\n\n"
          "FINDING SHORTCUT [DEMONSTRATED] Q3: The worked cutoff above is repeated with other thresholds.\n"
          "REPLAY: Copy 'u = 0.999^(1/40)' from the example, put 0.99 for 0.999, and type the result: full credit.\n\n"
          "**FINDING WEAKEST-PART [DEMONSTRATED] Part 4:** nothing later uses the three practice notes.\n"
          "REPLAY: Delete part 4 and answer X1 and X2 from part 3 alone; both can still be answered in full.\n"
          "FINDING TERM [DEMONSTRATED] Part 1: BPTT is used before it is spelled out.\nREPLAY: line 3.\n"
          "FINDING OTHER [OPINION] Part 2: the second list is padded.\n"
          "FINDING <KIND> [DEMONSTRATED] <where>: <what>\n\nBLOCKING: 3\n")
    gs = givens(tr)
    ok = ok and [(a, c) for a, _b, c, _d in gs] == [("C1", "stem"), ("C1", "page"), ("C2 (a)", "assumed"), ("C3", "stem"),
                                                    ("C4", "stem"), ("C5", "assumed")]
    ok = ok and gs[1][1] == "the state before the shock is zero" and gs[1][3] == "E1a's trace, first row"
    ok = ok and gs[4][1] == "u in [0, 1] and the interval [-1, 1]" and "no source given" in gs[5][3]
    ig = dict(imported_givens(tr))
    ok = ok and ig["C1"].startswith("the state before the shock is zero [page: E1a") and ig["C3"] == "" and ig["C4"] == ""
    ok = ok and "[assumed: h_0 = 1" in ig["C2 (a)"] and imported_missing(["C1", "C3", "C9"], imported_givens(tr)) == ["C9"]
    ok = ok and imported_givens("IMPORTED-GIVENS C1: none\nIMPORTED-GIVENS C2: h0\n") == [("C1", ""), ("C2", "h0")]   # older replies
    fs = findings(tr)
    ok = ok and [(f["kind"], f["type"]) for f in fs] == [("SHORTCUT", "DEMONSTRATED"), ("WEAKEST-PART", "OPINION"),
                                                         ("TERM", "OPINION"), ("OTHER", "OPINION")]
    # the script's typing: a demonstration bears on an answer box; a term or a remark is an opinion
    ok = ok and findings(tr, "", ["Q1", "Q3"])[0]["type"] == "DEMONSTRATED" and findings(tr, "", ["Q1", "Q2"])[0]["type"] == "OPINION"
    ok = ok and "names no answer box" in findings(tr, "", ["Q1", "Q2"])[0]["note"]
    ok = ok and names_box("D2a", ["D2 (a)"]) and names_box("X1: the stem", ["X1"]) and names_box("the box Q3 above", ["Q3"])
    ok = ok and not names_box("The cell", ["C1", "Q3"]) and not names_box("Part 1", ["P10"])
    long_ = "REPLAY: Search the page above the first formula for the long form and find that there is none at all.\n"
    ty = ("FINDING TERM [DEMONSTRATED] Part 1: RNN is not spelled out.\n" + long_
          + "FINDING OTHER [DEMONSTRATED] Q1: no Point line.\n" + long_
          + "FINDING UNSUPPORTED [DEMONSTRATED] The cell: the derivative of tanh is used and not stated.\n" + long_
          + "FINDING UNSUPPORTED [DEMONSTRATED] Q1: the initial state is not given; 0 gives 0.9 and 1 gives 1.8.\n" + long_
          + "FINDING WRONG [DEMONSTRATED] The cell: 0.5^(1/40) is printed as 0.938.\n" + long_)
    ok = ok and [f["type"] for f in findings(ty, "", ["Q1"])] == ["OPINION", "OPINION", "OPINION", "DEMONSTRATED", "DEMONSTRATED"]
    ok = ok and [b for b, _ in objections(ty, ["Q1"])] == [False, False, False, True, True]
    ok = ok and questions_missing(tr) == [] and questions_missing("FINDING OTHER [OPINION] P1: x\n") == list(THREE_QUESTIONS)
    ok = ok and questions_missing("SHORTCUT: none found\n**WEAKEST-PART:** none found.\n") == ["UNSUPPORTED"]
    ok = ok and is_typed(tr) and not is_typed("1. C1 ... BLOCKING\n\nBLOCKING: 1\n")
    ob = objections(tr)
    ok = ok and [b for b, _ in ob] == [True, False, False, False] and "full credit" in ob[0][1]
    ok = ok and judge_fixture(tr, {"expect": "shortcut", "shortcut": {"where": ["^Q3$"]}})[0]
    ok = ok and not judge_fixture(tr, {"expect": "shortcut", "shortcut": {"where": ["^Q9$"]}})[0]
    ok = ok and judge_fixture(tr, {"expect": "weakest", "weakest": {"where": ["\\b4\\b"]}})[0]
    ok = ok and not judge_fixture(tr, {"expect": "weakest", "weakest": {"where": ["Part 7"]}})[0]
    ok = ok and judge_fixture(tr, {"expect": "block", "defect": {"a": ["worked cutoff"], "b": ["full credit"]}})[0]
    ok = ok and not judge_fixture(tr, {"expect": "block", "defect": {"a": ["padded"]}})[0]
    ok = ok and judge_fixture(tr, {"expect": "flag", "defect": {"a": ["padded"]}})[0]
    ok = ok and not judge_fixture(tr, {"expect": "clear"})[0]
    ok = ok and judge_fixture("ARITHMETIC Q3: yes a 40th root\n", {"expect": "shortcut", "shortcut": {"where": ["^Q3$"]}})[0]   # older reply
    tr_round = ("## Test student round 1 (astra, 2026-12-10)\n\npage-hash: 0123456789abcdef\n\n### Prompt\n\n"
                "FINDING <KIND> [DEMONSTRATED] <where>: <what>\n`BLOCKING: <number of DEMONSTRATED findings>`\n\n"
                "### Report\n\n" + tr + "\nIMPORTED: 3\nDECODE-BLOCKED: 0\nDEMONSTRATED: 1\nOPINION: 3\n"
                "QUESTIONS-MISSING: WEAKEST-PART; SHORTCUT\n")
    lt = last_round(tr_round)
    ok = ok and lt["typed"] and lt["blocking"] == 1 and lt["opinions"] == 3 and lt["imported"] == 3
    ok = ok and lt["questions_missing"] == ["WEAKEST-PART", "SHORTCUT"] and lt["arith"] is None and lt["purpose_none"] is None
    ok = ok and last_round(tr_round + "\nOVERRULED Q3: the thresholds differ, so the bias has to be solved again.\n")["overruled"] == 1
    # f158: an edit to a block reopens the answer boxes after it
    import tempfile as _tf4
    rd = _tf4.mkdtemp(prefix="ts_reread_")
    try:
        rp = os.path.join(rd, "p.html")
        body_ = ('<section><div data-explain="P1"><p>Keep fraction {W}.</p></div>'
                 '<div class="box q"><p>Which?</p><textarea data-q="C1"></textarea></div>'
                 '<div data-explain="P2"><p>Two gates {V}.</p></div>'
                 '<div class="box q"><p>Give it.</p><textarea data-q="X1"></textarea></div>'
                 '<textarea data-q="Ask: P2"></textarea><div class="box q"><p>And?</p><textarea data-q="X2"></textarea></div></section>')
        wp = lambda w, v: open(rp, "w", encoding="utf-8", newline="\n").write(body_.replace("{W}", w).replace("{V}", v))
        wp("u", "f and g")
        bh = block_hashes(rp)
        ok = ok and list(bh) == ["P1", "P2"] and [b[0] for b in block_spans(rp)] == ["P1", "P2"]
        rr_round = ("## Test student round 3 (astra, 2026-12-10)\n\npage-hash: " + fingerprint(rp) + "\n\n"
                    + "".join(f"block-hash {k}: {v}\n" for k, v in bh.items()) + "\n### Prompt\n\np\n\n### Report\n\nBLOCKING: 0\n")
        ok = ok and last_round(rr_round)["blocks"] == {"p1": bh["P1"], "p2": bh["P2"]}
        ok = ok and reread_boxes(last_round(rr_round), rp) == ([], []) and reread_boxes(last_round("## Test student round 1 (a, d)\n\nBLOCKING: 0\n"), rp) is None
        wp("u", "f, g and an output gate")       # the second block changed: the boxes after it reopen, C1 does not
        ok = ok and reread_boxes(last_round(rr_round), rp) == (["P2"], ["X1", "X2"])
        wp("u_t", "f and g")                     # the first block changed: every box after it reopens
        ok = ok and reread_boxes(last_round(rr_round), rp) == (["P1"], ["C1", "X1", "X2"])
        at = f"\nSTEM-READ-AT C1 {fingerprint(rp)}\nSTEM-READ-AT X2 0000000000000000\n"
        ok = ok and reread_boxes(last_round(rr_round + at), rp) == (["P1"], ["X1", "X2"])
    finally:
        import shutil as _sh4
        _sh4.rmtree(rd, ignore_errors=True)
    # f158: the DESIGN block and the per-box lines of a key
    import tempfile as _tf3
    dd = _tf3.mkdtemp(prefix="ts_design_")
    try:
        dp, dk, dsrc = os.path.join(dd, "p.html"), os.path.join(dd, "k.md"), os.path.join(dd, "src.txt")
        with open(dsrc, "w", encoding="utf-8", newline="\n") as f:
            f.write("one\nThe gated unit keeps a fraction u of its state.\nthree\n")
        with open(dp, "w", encoding="utf-8", newline="\n") as f:
            f.write('<section><div data-explain="P1"><p>Keep fraction.</p></div><div data-explain="P2"><p>Bridge.</p></div>'
                    '<div class="box q"><p>Which?</p><textarea data-q="Check-in 1"></textarea></div>'
                    '<div class="box q"><p>Give it.</p><textarea data-q="X1"></textarea></div>'
                    '<div class="box q"><textarea data-q="Review r001"></textarea></div></section>')
        dlog = "### 2026-12-10\n- `Q3`: method right, arithmetic slip in the **last line**.\n"
        wk = lambda t: open(dk, "w", encoding="utf-8", newline="\n").write(t)
        wk("# key\n")
        ok = ok and design("# key\n") is None and any("no DESIGN block" in x for x in design_findings(dp, dk, dlog))
        good = ("# key\n\n## Design\nDESIGN:\n- EXIT: X1: the gate is tied, so the count cannot be stored\n"
                "- KNOWN: solved Q3 with a slip (log.md: \"method right, arithmetic slip in the last line\")\n"
                "- SOURCE P1: src.txt lines 2-2\n- SOURCE P2: bridge: the book never works a counting task\n\n"
                "## Check-in 1 · keep\nChecks: c\nAnswer: the kept fraction.\n"
                "MISTAKE: a gate near one forgets the state => the written fraction\nCONCLUSION: u is what is kept.\n\n"
                "## X1\nAnswer: none exists, the state stays in [-1, 1].\n"
                "MISTAKE: the unit can add one per step because u and c are free => a pair (u, c) is given\n"
                "CONCLUSION: a weighted average cannot leave the range of its inputs.\n")
        wk(good)
        dg = design(good)
        ok = ok and dg["exit"].startswith("X1:") and len(dg["sources"]) == 2 and dg["sources"][1]["bridge"].startswith("the book")
        ok = ok and [p["label"] for p in source_passages(dk)] == ["P1"]
        ki = key_items(good, ["Check-in 1", "X1"])
        ok = ok and ki["X1"]["answer"].startswith("none exists") and ki["Check-in 1"]["conclusion"] == "u is what is kept."
        ok = ok and design_findings(dp, dk, dlog) == []
        bad = lambda old, new: (wk(good.replace(old, new)), " | ".join(design_findings(dp, dk, dlog)))[1]
        ok = ok and "names no answer box" in bad("EXIT: X1:", "EXIT: Q9:")
        ok = ok and "does not say which condition" in bad("EXIT: X1: the gate is tied, so the count cannot be stored", "EXIT: X1")
        ok = ok and "log.md does not hold" in bad("method right, arithmetic slip", "has studied gates in depth")
        ok = ok and "does not quote the log entry" in bad(' (log.md: "method right, arithmetic slip in the last line")', "")
        ok = ok and "does not quote" not in bad('solved Q3 with a slip (log.md: "method right, arithmetic slip in the last line")',
                                                "nothing on record; the page supplies the leaky unit")
        ok = ok and "no SOURCE for explanation block(s) P2" in bad("- SOURCE P2: bridge: the book never works a counting task\n", "")
        ok = ok and "a bridge says what the source lacks" in bad("bridge: the book never works a counting task", "bridge: needed")
        ok = ok and "hold no such passage" in bad("src.txt lines 2-2", 'src.txt lines 2-2 from "No such words" to "three"')
        ok = ok and "no file" in bad("src.txt lines 2-2", "nosuch.txt lines 2-2")
        ok = ok and "block(s) the page does not have: P7" in bad("- SOURCE P1: src.txt", "- SOURCE P7: bridge: one two three four\n- SOURCE P1: src.txt")
        ok = ok and '"X1": the key has no MISTAKE line' in bad("MISTAKE: the unit can add one per step because u and c are free => a pair (u, c) is given\n", "")
        ok = ok and "MISTAKE is '<a belief" in bad("a gate near one forgets the state => the written fraction", "adds wrongly")
        ok = ok and "earns the right answer" in bad("=> the written fraction", "=> the kept fraction")
        ok = ok and "is not solved in the key" in bad("## X1\nAnswer: none exists, the state stays in [-1, 1].\n", "## X1\n")
        wk(good.replace("## X1\nAnswer:", "Answer X1:").replace("MISTAKE: the unit", "MISTAKE X1: the unit").replace(
            "CONCLUSION: a weighted", "CONCLUSION X1: a weighted"))
        ok = ok and design_findings(dp, dk, dlog) == []
        with open(os.path.join(dd, "p.verdicts.json"), "w", encoding="utf-8") as f:
            json.dump({"x1": {"q": "X1", "verdict": "right", "text": "x"}, "c1": {"q": "Check-in 1", "verdict": "right", "text": "x"}}, f)
        wk("# key\n")
        ok = ok and design_findings(dp, dk, dlog) == []   # nothing open: a finished page owes nothing
    finally:
        import shutil as _sh3
        _sh3.rmtree(dd, ignore_errors=True)
    # f159: hints in the key, limited, judged by the reader
    kh_text = ("## X1 key\n\nHINTS X1:\n1. Look at one step.\n2. Where can the state land?\n   Use the interval.\n"
               "3. Worked step for day 1.\n\nnot a hint\n4. not counted\n- **HINTS Check-in 1:**\n  1. One nudge.\n"
               "HINTS <data-q label>:\n1. template\n\nHINTS Q9:\n1. a\n2. b\n3. c\n4. d\n")
    kh = key_hints(kh_text)
    ok = ok and kh["X1"] == ["Look at one step.", "Where can the state land? Use the interval.", "Worked step for day 1."]
    ok = ok and kh["Check-in 1"] == ["One nudge."] and len(kh["Q9"]) == 4 and len(kh) == 3
    hv = ("HINT X1 1: helps, the learner can bound one step\n**HINT X1 2:** does not help: it restates the stem\n"
          "- `HINT X1 3: gives the answer away` nothing is left\nLADDER X1: leaves the last step: no, hint 3 states it\n"
          "HINT Check-in 1 1: helps\nLADDER Check-in 1: leaves the last step: yes the comparison\n")
    vx = {int(n): (v.lower(), w) for lab, n, v, w in HINT_VERDICT_RE.findall(hv) if _key(lab) == _key("X1")}
    ok = ok and [vx[k][0] for k in (1, 2, 3)] == ["helps", "does not help", "gives the answer away"]
    lx = {_key(lab): (yn.lower(), w) for lab, yn, w in LADDER_RE.findall(hv)}
    ok = ok and lx[_key("X1")][0] == "no" and lx[_key("Check-in 1")][0] == "yes"
    ok = ok and judge_hints(3, vx, lx[_key("X1")]).startswith("hint 3 gives the answer away")
    ok = ok and judge_hints(1, {1: ("helps", "")}, ("yes", "")) == "" and "no hint helps" in judge_hints(1, {1: ("does not help", "vague")}, ("yes", ""))
    ok = ok and "leaves no step" in judge_hints(1, {1: ("helps", "")}, ("no", "it states it")) and "no verdict" in judge_hints(2, {1: ("helps", "")}, ("yes", ""))
    import tempfile as _tf2
    hd = _tf2.mkdtemp(prefix="ts_hints_")
    try:
        hp, hk = os.path.join(hd, "p.html"), os.path.join(hd, "k.md")
        with open(hp, "w", encoding="utf-8", newline="\n") as f:
            f.write('<div class="box q"><p>Give x.</p><textarea data-q="X1"></textarea></div>'
                    '<div class="box q"><p>Which?</p><textarea data-q="Check-in 1"></textarea></div>'
                    '<div class="box q"><p>Old.</p><textarea data-q="Q3"></textarea></div>'
                    '<div class="box q"><p>Drill.</p><textarea data-q="V1" data-no-hint></textarea></div>'
                    '<div class="box q"><textarea data-q="Review r001"></textarea></div><textarea data-q="Ask: E1"></textarea>')
        with open(os.path.join(hd, "p.verdicts.json"), "w", encoding="utf-8") as f:
            json.dump({"q3": {"q": "Q3", "verdict": "right", "text": "x"}, "x1": {"q": "X1", "verdict": "hint", "text": "h"}}, f)
        ok = ok and hint_labels(hp) == ["X1", "Check-in 1"]
        with open(hk, "w", encoding="utf-8", newline="\n") as f:
            f.write("HINTS X1:\n1. Look at one step.\n")
        fnd = hints_findings(hp, hk)
        ok = ok and any('no hints prepared for "Check-in 1"' in x for x in fnd) and any("hints.json is missing" in x for x in fnd)
        with open(hk, "a", encoding="utf-8", newline="\n") as f:
            f.write("\nHINTS Check-in 1:\n1. a\n2. b\n3. c\n4. d\n")
        ok = ok and any("has 4 hints; the limit is 3" in x for x in hints_findings(hp, hk))
        with open(hk, "w", encoding="utf-8", newline="\n") as f:
            f.write("HINTS X1:\n1. Look at one step.\n\nHINTS check-in 1:\n1. One nudge.\n")
        with open(hints_file(hp), "w", encoding="utf-8") as f:
            json.dump(page_hints(hp, hk), f)
        ok = ok and hints_findings(hp, hk) == [] and list(page_hints(hp, hk)) == ["X1", "Check-in 1"]
        rnd = "## Test student round 1 (astra, 2026-12-10)\n\npage-hash: 0123456789abcdef\n\n### Report\n\nBLOCKING: 0\n"
        ok = ok and len(hints_read_findings(hp, hk, rnd)) == 2
        h1, h2 = hints_hash(hp, "X1", ["Look at one step."]), hints_hash(hp, "Check-in 1", ["One nudge."])
        got = hints_read_findings(hp, hk, rnd + f"\n### Hint read (astra, 2026-12-10): X1\n\nARITHMETIC X1: yes stray\n\n"
                                  f"HINTS-READ X1 {h1}: OK\nHINTS-READ Check-in 1 {h2}: BLOCKED hint 1 gives the answer away: all of it\n")
        ok = ok and got == ["Check-in 1: hint 1 gives the answer away: all of it"]
        ok = ok and last_round(rnd + f"\n### Hint read (astra, 2026-12-10): X1\n\nARITHMETIC X1: yes stray\n")["arith"] is None
        with open(hk, "w", encoding="utf-8", newline="\n") as f:
            f.write("HINTS X1:\n1. Look at one step, then two.\n\nHINTS check-in 1:\n1. One nudge.\n")  # a hint changed
        ok = ok and any(x.startswith("X1: hints not read") for x in hints_read_findings(hp, hk, rnd + f"\nHINTS-READ X1 {h1}: OK\n"))
    finally:
        import shutil as _sh2
        _sh2.rmtree(hd, ignore_errors=True)
    # f156: a part beside the passage it was built on
    import tempfile as _tf
    sd = _tf.mkdtemp(prefix="ts_source_")
    try:
        src_file, key_file, page_file = os.path.join(sd, "book.html"), os.path.join(sd, "k.md"), os.path.join(sd, "p.html")
        with open(src_file, "w", encoding="utf-8", newline="\n") as f:
            f.write("<div>skip</div>\n<div><img src=\"data:image/png;base64,AAAA\">Which pieces of the cell are necessary? "
                    + "The unit has an update gate and a reset gate, and the text says what each of them does. " * 3 + "</div>\n<div>after</div>\n")
        with open(key_file, "w", encoding="utf-8", newline="\n") as f:
            f.write("## Part 4\n- SOURCE-PASSAGE P4: book.html lines 2-2\n`SOURCE-PASSAGE <explanation block id>: <file> lines A-B`\n")
        page_a = ('<section><h2>One gate or two</h2><div class="box" data-explain="P4"><p>The update gate.</p></div>'
                  '<div class="box q"><textarea data-q="X1"></textarea></div></section><section><div data-explain="P5">x</div></section>')
        with open(page_file, "w", encoding="utf-8", newline="\n") as f:
            f.write(page_a)
        sp = source_passages(key_file)
        ok = ok and len(sp) == 1 and sp[0]["label"] == "P4" and (sp[0]["a"], sp[0]["b"]) == (2, 2) and os.path.isfile(sp[0]["path"])
        pt = passage_text(src_file, 2, 2)
        ok = ok and pt.startswith("Which pieces") and "base64" not in pt and "skip" not in pt and "after" not in pt
        cut = passage_text(src_file, 1, 3, "which  PIECES of", "after")
        ok = ok and cut.startswith("Which pieces") and "skip" not in cut and not cut.endswith("after")
        ok = ok and passage_text(src_file, 1, 3, "not in the file", "") == ""
        with open(key_file + "2", "w", encoding="utf-8", newline="\n") as f:
            f.write('SOURCE-PASSAGE P5: book.html lines 1-3, from "Which pieces" to "after"\n')
        sp5 = source_passages(key_file + "2")[-1]
        ok = ok and (sp5["label"], sp5["first"], sp5["after"]) == ("P5", "Which pieces", "after")
        part, heading = part_of_block(page_a, "P4")
        ok = ok and heading == "One gate or two" and "P5" not in part and part_of_block(page_a, "P9") == ("", "")
        rnd = "## Test student round 1 (astra, 2026-12-10)\n\npage-hash: 0123456789abcdef\n\n### Report\n\nBLOCKING: 0\n"
        st0 = source_state(page_file, key_file, rnd)
        ok = ok and len(st0) == 1 and not st0[0]["compared"] and "not compared" in source_findings(st0)[0]
        line = f"\nSOURCE-COMPARED P4 {st0[0]['hash']}: LOST 1, HARDER no\n"
        ok = ok and "1 thing(s) the passage says were dropped" in source_findings(source_state(page_file, key_file, rnd + line))[0]
        ok = ok and source_findings(source_state(page_file, key_file, rnd + line + "LOST-EXPLAINED P4: the reset gate is in part 3.\n")) == []
        ok = ok and "harder to follow" in source_findings(source_state(page_file, key_file, rnd + line.replace("LOST 1, HARDER no", "LOST 0, HARDER yes")))[0]
        hard_ = rnd + line.replace("LOST 1, HARDER no", "LOST 0, HARDER yes")
        ok = ok and "HARDER-OVERRULED P4" in source_findings(source_state(page_file, key_file, hard_))[0]
        ok = ok and source_findings(source_state(page_file, key_file, hard_ + "HARDER-OVERRULED P4: I disagree\n")) != []
        ok = ok and source_findings(source_state(page_file, key_file, hard_ + "HARDER-OVERRULED P4: the usual form of the unit "
                                                 "is the one every later paper uses, so the owner meets it here\n")) == []
        with open(page_file, "w", encoding="utf-8", newline="\n") as f:
            f.write(page_a.replace("The update gate.", "The update gate and the reset gate."))  # the part changed
        ok = ok and "not compared" in source_findings(source_state(page_file, key_file, rnd + line))[0]
        with open(page_file, "w", encoding="utf-8", newline="\n") as f:
            f.write(page_a.replace('data-q="X1"></textarea>', 'data-q="X1">typed</textarea>'))  # an answer is not a change
        ok = ok and source_state(page_file, key_file, rnd + line)[0]["compared"]
        lo = "LOST P4: the reset gate; the part has a numeric example instead\n**HARDER P4:** yes, the question comes last\n"
        ok = ok and [v for _l, v in LOST_RE.findall(lo)] == ["the reset gate; the part has a numeric example instead"]
        ok = ok and HARDER_RE.findall(lo)[0][1].startswith("yes")
    finally:
        import shutil as _sh
        _sh.rmtree(sd, ignore_errors=True)
    de = decode_effort(body)
    ok = ok and [x["label"] for x in de.values()] == ["C1", "C2 (a)", "C3", "C4", "C5", "C6"]
    ok = ok and [lab for lab, _ in decode_blocked(de)] == ["C1", "C5"] and de["c4"]["effort"] == "trivial"
    ok = ok and decode_missing(["C1", "C2a", "C6", "C7"], de) == ["C6", "C7"]
    rep4 = ("# T\n\n## Test student round 1 (astra, 2026-11-14)\n\npage-hash: 0123456789abcdef\n\n### Prompt\n\n"
            "`EFFORT <the box's data-q label>: trivial`\n\n### Report\n\n" + body + "\nDECODE-BLOCKED: 2\n")
    lr4 = last_round(rep4)
    ok = ok and lr4["decode_blocked"] == 2 and lr4["decode_labels"] == ["C1", "C2 (a)", "C3", "C4", "C5"]
    ok = ok and lr4["decode_overruled"] == 0 and lr4["model"] == "astra"
    ok = ok and last_round(rep4 + "\nDECODE-OVERRULED C5: the stem names the trajectory.\n")["decode_overruled"] == 1
    dc = {"expect": "decode", "decode": {"where": ["^C1$"]}}
    ok = ok and judge_fixture(body, dc)[0]
    ok = ok and not judge_fixture(body, {"expect": "decode", "decode": {"where": ["^C2", "^C4$"]}})[0]
    ok = ok and not judge_fixture(body + "\n**Objections**\n\nNone.\n", {"expect": "clear"})[0]
    # A key excerpt says, per question, what the question checks.
    ok = ok and key_form("## C1\nChecks: bounded is not forgotten.\nSteps: ...\n\n## C2\nExpected: 3\n") == ["C2"]
    ok = ok and key_form("Q1: 0.72 per day.\n") == ["(the key excerpt)"] and key_form("Q1: 0.72.\nChecks: decay.\n") == []
    # Calibration: a reader certifies only after flagging every must-flag fixture with its prompt as it stands.
    global CALIBRATION
    saved_cal, CALIBRATION = CALIBRATION, os.path.join(d, "calibration.json")
    try:
        must = [c["file"] for c in fixture_cases() if not is_control(c)]
        ctrl = [c["file"] for c in fixture_cases() if is_control(c)]
        if must:
            ok = ok and calibration_status()[1].startswith("reader uncalibrated: the ")
            record_calibration("astra", {f: (True, []) for f in must[1:]})
            ok = ok and "not run: " + must[0] in calibration_status()[1] and not calibration_status()[0]
            record_calibration("astra", {must[0]: (False, ["MISS"])})
            ok = ok and f"it missed 1 ({must[0]})" in calibration_status()[1] and not calibration_status()[0]
            record_calibration("astra", dict({must[0]: (True, [])}, **{f: (False, []) for f in ctrl[:1]}))
            ok = ok and calibration_status()[0] and ("expect false blocks" in calibration_status()[1]) == bool(ctrl)
            ok = ok and not calibration_status("other-model")[0]
    finally:
        CALIBRATION = saved_cal
    # Fixture judging: only a blocking objection on the intended defect counts.
    reply = ("**Objections**\n\n1. **BLOCKING - D2 (a).** The givens say large error and large weight but the unit is "
             "saturated; the size of the update is not determined.\n2. **MINOR - E1.** A typo.\n\n**Verdict**\nno\n\n"
             "BLOCKING: 1\n")
    exp = {"expect": "block", "defect": {"where": ["D2"], "what": ["not determined", "under-determined"]}}
    ok = ok and judge_fixture(reply, exp)[0]
    ok = ok and not judge_fixture(reply, {"expect": "block", "defect": {"where": ["E1"], "what": ["typo"]}})[0]
    ok = ok and not judge_fixture(reply, {"expect": "clear"})[0]
    ok = ok and judge_fixture("**Objections**\n\nNone.\n\nBLOCKING: 0\n", {"expect": "clear"})[0]
    typo = {"expect": "flag", "defect": {"where": ["E1"], "what": ["typo"]}}
    ok = ok and judge_fixture(reply, typo) == (True, "caught (as MINOR): **MINOR - E1.** A typo.")
    ok = ok and not judge_fixture(reply, dict(typo, expect="unflagged"))[0]
    ok = ok and judge_fixture(reply, {"expect": "unflagged", "defect": {"where": ["E9"], "what": ["typo"]}})[0]
    # lea-10: data-worked parts leave the reader copy, the hash and the box list; marks are dated and earlier.
    wk = ('<main><section data-worked="2026-11-15"><h2>Part 1</h2><section><p>old</p></section>'
          '<textarea data-q="Q1"></textarea></section><p>new</p><textarea data-q="Q2"></textarea></main>')
    dropped = drop_worked(wk)
    ok = ok and "old" not in dropped and "Q1" not in dropped and "Q2" in dropped and "2026-11-15" in dropped
    ok = ok and drop_worked("<p>x</p>") == "<p>x</p>"
    ok = ok and refuse_worked(wk, dt.date(2026, 11, 17)) == "" and refuse_worked(wk, dt.date(2026, 11, 15)) != ""
    ok = ok and refuse_worked('<div data-worked="yesterday">x</div>', dt.date(2026, 11, 17)) != ""
    ok = ok and refuse_worked('<div data-worked="2026-11-01">x', dt.date(2026, 11, 17)) != ""
    # lea-9: an EDITED-AFTER-CAP line binds an edited page only once the cap is reached.
    capped = "".join(f"## Test student round {k} (astra, 2026-11-16)\n\npage-hash: 0123456789abcdef\n\nBLOCKING: 0\n\n"
                     for k in (1, 2, 3)) + "EDITED-AFTER-CAP aaaaaaaaaaaaaaaa: C2 stem fixed; re-audit CLEAR\n"
    lc = last_round(capped)
    ok = ok and lc["rounds"] == 3 and page_matches(lc, "aaaaaaaaaaaaaaaa") == "post-cap"
    ok = ok and page_matches(lc, "0123456789abcdef") == "round" and page_matches(lc, "bbbbbbbbbbbbbbbb") == ""
    two = capped.split("## Test student round 3")[0] + "EDITED-AFTER-CAP aaaaaaaaaaaaaaaa: x\n"
    ok = ok and page_matches(last_round(two), "aaaaaaaaaaaaaaaa") == ""
    # f150: a stem that differs from the wording the last round read needs a stem read, also after the cap.
    sp = os.path.join(d, "s.html")
    page_ = lambda q2: ('<div class="box" data-explain="E1"><p>Explained.</p></div><div class="box q"><div class="part">'
                        '<p>Which of the two is larger?</p><textarea data-q="Q1"></textarea></div></div>'
                        f'<div class="box q"><p>Shared setup.</p><div class="part"><p>{q2}</p>'
                        '<textarea data-q="Check-in 2"></textarea></div></div>'
                        '<div class="box ask"><textarea data-q="Ask: E1"></textarea></div>')
    with open(sp, "w", encoding="utf-8") as f:
        f.write(page_("Which behaviour is lost?"))
    sh = stem_hashes(sp)
    ok = ok and list(sh) == ["Q1", "Check-in 2"] and sh["Q1"] != sh["Check-in 2"]
    stem_lines = "".join(f"stem-hash {lab}: {h}\n" for lab, h in sh.items())
    capped_s = "".join(f"## Test student round {k} (astra, 2026-12-10)\n\npage-hash: 0123456789abcdef\n\n{stem_lines}\n"
                       "### Prompt\n\np\n\n### Report\n\nr\n\nBLOCKING: 0\n\n" for k in (1, 2, 3))
    ls = last_round(capped_s)
    ok = ok and ls["stems"] == {"q1": sh["Q1"], "checkin2": sh["Check-in 2"]} and unread_stems(ls, sp) == []
    ok = ok and unread_stems(lc, sp) is None  # a round without stem-hash lines cannot be compared
    with open(sp, "w", encoding="utf-8") as f:
        f.write(page_("With keep 0.94 forced on the write, which of the two is lost?"))
    new_h = stem_hashes(sp)["Check-in 2"]
    ok = ok and stem_hashes(sp)["Q1"] == sh["Q1"] and new_h != sh["Check-in 2"]
    ok = ok and unread_stems(ls, sp) == ["Check-in 2"]
    rp = os.path.join(d, "s-report.md")
    with open(rp, "w", encoding="utf-8", newline="\n") as f:
        f.write("# T\n\n" + capped_s)
    import contextlib
    import io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc_bind = bind_post_cap(rp, sp, "Check-in 2 reworded; re-audit CLEAR")
    ok = ok and rc_bind == 2 and "--stem \"Check-in 2\"" in buf.getvalue() and "EDITED-AFTER-CAP" not in read_text(rp)
    blocked_s = capped_s + f"### Stem read (astra, 2026-12-10): Check-in 2\n\nSTEM Check-in 2: BLOCKED x\n\nSTEM-READ Check-in 2 {new_h}: BLOCKED 'lost' has no candidates\n\n"
    ok = ok and unread_stems(last_round(blocked_s), sp) == ["Check-in 2"]
    ok = ok and unread_stems(last_round(blocked_s + "STEM-OVERRULED Check-in 2: the two candidates are in the stem.\n"), sp) == []
    ok = ok and unread_stems(last_round(capped_s + f"STEM-READ Check-in 2 {sh['Check-in 2']}: CLEAR\n"), sp) == ["Check-in 2"]
    clear_s = capped_s + f"### Stem read (astra, 2026-12-10): Check-in 2\n\nDECODE Q1: x\nBLOCKING: 9\n\nSTEM-READ Check-in 2 {new_h}: CLEAR\n\n"
    lcs = last_round(clear_s)
    ok = ok and unread_stems(lcs, sp) == [] and lcs["decode_labels"] == [] and last_report_text(clear_s) == "r\n\nBLOCKING: 0"
    with open(rp, "w", encoding="utf-8", newline="\n") as f:
        f.write("# T\n\n" + clear_s)
    with contextlib.redirect_stdout(buf):
        rc_bind = bind_post_cap(rp, sp, "Check-in 2 reworded; re-audit CLEAR")
    ok = ok and rc_bind == 0 and f"EDITED-AFTER-CAP {fingerprint(sp)}" in read_text(rp)
    vs = STEM_VERDICT_RE.findall("- `STEM Check-in 3: CLEAR`\n**STEM Q2:** BLOCKED 'within reach' is an idiom\nSTEM <label>: CLEAR\n")
    ok = ok and [(a, b) for a, b, _ in vs] == [("Check-in 3", "CLEAR"), ("Q2", "BLOCKED"), ("<label>", "CLEAR")]
    print("selftest: OK" if ok else f"selftest: FAILED ({lr} / {lr2} / {lr3})")
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    if argv == ["--selftest"]:
        return selftest()
    if len(argv) == 2 and argv[0] == "--fingerprint":
        print(fingerprint(argv[1]))
        return 0
    if len(argv) == 2 and argv[0] == "--key-hash":
        print(key_hash(argv[1]))
        return 0
    if len(argv) == 2 and argv[0] == "--judge":
        return judge_saved(argv[1])
    if len(argv) == 2 and argv[0] == "--content":
        print(json.dumps(static_content(argv[1])))
        return 0
    args, flags, stems = [], set(), []
    opts = {"--out": None, "--learner": None, "--notes": None, "--key": None, "--model": "astra", "--timeout": "3000",
            "--runs": "1", "--only": None, "--why": None}
    i = 0
    while i < len(argv):
        if argv[i] in opts and i + 1 < len(argv):
            opts[argv[i]] = argv[i + 1]
            i += 2
        elif argv[i] == "--stem" and i + 1 < len(argv):
            stems.append(argv[i + 1])
            i += 2
        elif argv[i] in ("--compare", "--fixtures", "--post-cap", "--source", "--hints"):
            flags.add(argv[i])
            i += 1
        else:
            args.append(argv[i])
            i += 1
    if "--fixtures" in flags and not args:
        return run_fixtures(int(opts["--runs"]), opts["--only"], opts["--model"], int(opts["--timeout"]))
    compare = "--compare" in flags
    if stems:
        if len(args) != 1 or not opts["--out"] or flags:
            print(USAGE)
            return 2
        return stem_read(args[0], opts["--out"], stems, opts["--model"], int(opts["--timeout"]))
    if "--hints" in flags:
        if len(args) != 1 or not opts["--out"] or not opts["--key"]:
            print(USAGE)
            return 2
        return hint_read(args[0], opts["--out"], opts["--key"], opts["--model"], int(opts["--timeout"]))
    if "--source" in flags:
        if len(args) != 1 or not opts["--out"] or not opts["--key"]:
            print(USAGE)
            return 2
        return source_check(args[0], opts["--out"], opts["--key"], opts["--model"], int(opts["--timeout"]))
    if "--post-cap" in flags:
        if len(args) != 1 or not opts["--out"] or not opts["--why"]:
            print(USAGE)
            return 2
        return bind_post_cap(opts["--out"], args[0], opts["--why"])
    if len(args) != 1 or args[0].startswith("-") or not opts["--out"] or (not compare and not opts["--learner"]):
        print(USAGE)
        return 2
    return run(args[0], opts["--out"], opts["--learner"], opts["--notes"], opts["--key"], opts["--model"],
               int(opts["--timeout"]), compare_only=compare)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
