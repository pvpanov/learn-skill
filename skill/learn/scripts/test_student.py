#!/usr/bin/env python3
"""Independent blind solver and whole-page reader for a study page, then a key comparison (stdlib only).

    python test_student.py <page.html> --out <report.md> --learner "<one line, no personal details>"
                           [--notes <file>] [--key <key-excerpt.md>] [--model astra] [--timeout 3000]
    python test_student.py <page.html> --out <report.md> --key <key-excerpt.md> --compare
    python test_student.py <page.html> --out <report.md> --post-cap --why "<edited blocks; re-audit CLEAR>"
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
   (expected answers, accepted alternatives, grading notes; no personal details). The script never reads the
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
         "--fingerprint <page.html> | --key-hash FILE | --content <page.html> | --fixtures [--runs N] [--only NAME] | "
         "--judge <dir of saved fixture replies> | "
         "--selftest")
BLOCKING_RE = re.compile(r"^\W*BLOCKING\W*(\d+)\W*$", re.MULTILINE)
KEY_BLOCKED_RE = re.compile(r"^\W*KEY-BLOCKED\W*(\d+)\W*$", re.MULTILINE)
KEY_SPLIT_RE = re.compile(r"(?m)^### Key comparison.*$")
# One per answer box, written by the reader: what its answer needs that the stem does not state.
IMPORTED_RE = re.compile(r"(?im)^[\s>*`-]*IMPORTED-GIVENS\b[\s*`]*((?:Ask:[ \t]*)?.*?)[\s*`]*:[ \t*`]*(.*?)[\s*`]*$")
# Two per answer box, written by the reader before it solves: what it had to interpret to know what is asked, and
# where the work of answering goes (owner, 2026-11-14: "i spend most of the time decoding you and not on the
# material"; "whatever cold reader we have should check for this"). Decoding blocks; trivial is information only
# (owner, 2026-11-15: "it's ok if you ask simple questions btw, i can just go past them quickly. the problem is
# when you ask a trivial thing in a very non-trivial matter and a lot of time is spent decoding"). Upper case
# only: prose does not match.
DECODE_RE = re.compile(r"(?m)^[\s>*`-]*DECODE(?![-\w])[\s*`]*((?:Ask:[ \t]*)?.*?)[\s*`]*:[ \t*`]*(.*?)[\s*`]*$")
EFFORT_RE = re.compile(r"(?m)^[\s>*`-]*EFFORT(?![-\w])[\s*`]*((?:Ask:[ \t]*)?.*?)[\s*`]*:[ \t*`]*(.*?)[\s*`]*$")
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
Each one is an objection, BLOCKING when a learner who cannot fill it would have to stop and ask.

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
- Your answer, exactly as you would type it, using only what the page has given you up to that point.
- The assumptions your answer depends on, and what the givens determine and what they do not. If the conclusion
  asked for is not determined, do not guess: give two cases, each consistent with everything stated, that lead to
  different answers. If the question is deliberately open (a design, a prediction before a measurement), say what
  range of answers is justified.
- Imported givens: every value or condition your answer depends on that the question's own stem neither states
  nor points to explicitly (naming the quantity and where it is fixed: "the initial state of E1a's trace"). An
  initial state, a parameter value, what is held fixed, which trajectory or data set: each one counts. Finding it
  elsewhere on the page does not make it stated: the learner answering this box should not have to search the
  page, or guess which earlier setting carries over. "I inherit X from an earlier section" is never a neutral
  remark; it goes on this list. Close the question with one line, exactly
  `IMPORTED-GIVENS <the box's data-q label>: none` or
  `IMPORTED-GIVENS <the box's data-q label>: <the values or conditions, separated by ";">`.
- Whether it can be answered from its own wording, from a cue in the stem, or by copying a line above it, without
  the reasoning it appears to be after.

**First rejection.** The first concrete reason this learner might reject the page: where it is and what it is. If
you find none, write "none found". Do not invent one.

**Objections.** A numbered list. Each one: where (question label or section heading); what is wrong; the
consequence for the learner; the change needed, described by what the page must do differently, not as a phrase to
insert. Tag each BLOCKING or MINOR. BLOCKING means you would stop and complain to the tutor: wrong content; a
question whose answer is not determined by what is given; a section you would not read because it is padded;
reasoning with a step
missing; a missing prerequisite; an abbreviation or term of art used before the page spells it out or defines it
(go through the page and list every abbreviation whose long form is not given where it first appears, even ones
you know yourself: the learner is an expert in another field and may not); a mechanism described only in words where a figure or a formula is needed to
follow it; a figure that misleads or cannot be read; something that gives away the answer to a later question;
a box whose EFFORT line says decoding; a DECODE entry that changes the answer; a box that asks for more than one
output. An easy question is at most MINOR: say it is easy and move on.
Every imported given you listed is an objection too, even when the value can be found elsewhere on the page:
BLOCKING if the answer changes with it, MINOR if it does not.
Do not ask for more words, a set layout, a quota of figures or formulas, or a ritual sentence. If the page works,
say so and list nothing.

**Verdict.** Two lines: would this page be a good use of the session, and what is the first thing you would say to
the tutor about it.

Every answer box has its `DECODE`, `EFFORT` and `IMPORTED-GIVENS` lines. Your last line must be exactly
`BLOCKING: <number of blocking objections>`.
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


def imported_givens(reply: str) -> list[tuple[str, str]]:
    """(label, givens) per IMPORTED-GIVENS line of a reader reply; givens is "" when the line says none.
    Lines quoted from the prompt (with <...> placeholders) do not count."""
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
    return [parts[i].strip() for i in range(1, len(parts), 2) if not has(parts[i + 1])]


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
    rm = re.search(r"(?m)^### Report\s*$", body)
    imp = imported_givens(body[rm.end():] if rm else body)
    de = decode_effort(body[rm.end():] if rm else body)
    models = re.findall(r"(?m)^## Test student round \d+ \(([^,)]+)", report_text)
    return {"hash": h.group(1) if h else None, "blocking": int(hits[-1]) if hits else None,
            "model": models[-1].strip() if models else None,
            "decode_blocked": len(decode_blocked(de)) if de else None,
            "decode_labels": [x["label"] for x in de.values() if x["decode"] is not None and x["effort"] is not None],
            "decode_overruled": len(re.findall(r"(?m)^DECODE-OVERRULED\b.+:\s*\S", parts[-1])),
            "overruled": len(re.findall(r"(?m)^OVERRULED\b.+:\s*\S", parts[-1])),
            "imported": sum(1 for _, v in imp if v) if imp else None,
            "imported_labels": [lab for lab, _ in imp],
            "imported_overruled": len(re.findall(r"(?m)^IMPORTED-OVERRULED\b.+:\s*\S", parts[-1])),
            "key_hash": kh.group(1) if kh else None, "key_blocked": int(khits[-1]) if khits else None,
            "key_overruled": len(re.findall(r"(?m)^KEY-OVERRULED\b.+:\s*\S", parts[-1])),
            "rounds": len(parts) - 1, "post_cap": POSTCAP_RE.findall(parts[-1])}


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
    parts = re.split(r"(?m)(^## Test student round \d+.*$)", old)
    halves = KEY_SPLIT_RE.split(parts[-1], maxsplit=1)
    line = f"EDITED-AFTER-CAP {h}: {' '.join(why.split())}\n\n"
    parts[-1] = halves[0].rstrip("\n") + "\n\n" + line + (parts[-1][len(halves[0]):] if len(halves) > 1 else "")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("".join(parts))
    print(f"bound page-hash {h} to round {last['rounds']} as an edit after the cap -> {out}. Rerun --compare if a "
          "question or the key changed; tell the owner the edit in a line when presenting the page.")
    return 0


def last_report_text(report_text: str) -> str:
    """The student's reply in the last round (after '### Report', before any key comparison)."""
    parts = re.split(r"(?m)^## Test student round \d+.*$", report_text)
    body = KEY_SPLIT_RE.split(parts[-1], maxsplit=1)[0]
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
                    "personal details, no session history), not the tutor-only key file.")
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
    # A new comparison replaces an earlier one on the same round (the key was corrected and compared again).
    parts = re.split(r"(?m)(^## Test student round \d+.*$)", old)
    parts[-1] = KEY_SPLIT_RE.split(parts[-1], maxsplit=1)[0].rstrip("\n") + "\n"
    block = (f"\n### Key comparison ({model}, {dt.date.today().isoformat()})\n\nkey-hash: {key_hash(key)}\n\n"
             f"{reply}\n")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("".join(parts) + block)
    print(f"key comparison: KEY-BLOCKED {n} -> {out}")
    return 0 if n == 0 else 1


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
    dblocked, dmissing = decode_blocked(de), decode_missing(question_labels(page), de)
    tail += f"DECODE-BLOCKED: {len(dblocked)}\n"
    if dmissing:
        tail += "DECODE-MISSING: " + "; ".join(dmissing) + "\n"
    block = (f"## Test student round {n} ({model}, {dt.date.today().isoformat()})\n\npage-hash: {fingerprint(page)}\n\n"
             f"### Prompt\n\n{prompt.strip()}\n\n### Report\n\n{reply}\n{tail}")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(head + block)
    print(f"test student round {n}: BLOCKING {blocking}, IMPORTED {len(imported)}, DECODE-BLOCKED {len(dblocked)} -> {out}")
    for lab, why in dblocked:
        print(f"  {lab}: {why}\n    the work goes into working out what is wanted, not into the subject: make the "
              "stem say what is to be produced, or state the point instead of asking it (a second rewording of the "
              f"same box is not a fix); or write 'DECODE-OVERRULED {lab}: <reason>'")
    if dmissing:
        print("  no DECODE and EFFORT line for: " + "; ".join(dmissing) + " (the reader did not report on these boxes)")
    for lab, v in imported:
        print(f"  IMPORTED-GIVENS {lab}: {v}\n    the answer needs this and the stem does not state it: put it in the "
              f"stem (then run another round), or write 'IMPORTED-OVERRULED {lab}: <where the stem states it>'")
    if missing:
        print("  no IMPORTED-GIVENS line for: " + "; ".join(missing) + " (the reader did not report on these boxes)")
    rc = 0 if blocking == 0 and not imported and not missing and not dblocked and not dmissing else 1
    cal_ok, cal_line = calibration_status(model)
    if not cal_ok:
        print("  " + cal_line)
        rc = 1
    if key:
        krc = append_key_comparison(out, page, key, model, timeout, base)
        rc = max(rc, krc)
    return rc


# ---------- lane fixtures: does the reader catch the defects it is there to catch? ----------

def objections(reply: str) -> list[tuple[bool, str]]:
    """(is blocking, text) per numbered item after the Objections heading of a student reply."""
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
    obj = objections(reply)
    blocking = [t for b, t in obj if b]
    dboxes = decode_effort(reply)
    dblocked = decode_blocked(dboxes)
    if exp.get("expect") == "clear":
        return (not blocking and not dblocked), (
            f"control: {len(blocking)} blocking, {len(dblocked)} box(es) decoding"
            + (f": {blocking[0][:160]}" if blocking else "") + (f"; {dblocked[0][0]}: {dblocked[0][1][:120]}" if dblocked else ""))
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
        good, line = judge_fixture(reply, e)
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
            "rounds": 2, "post_cap": []}
    ok = ok and lr == want and last_round("# nothing") is None
    rep2 = rep + ("\n### Key comparison (astra, 2026-11-14)\n\nkey-hash: 00112233445566ff\n\nQ1 BLOCKED: the key "
                  "assumes w.\n\nKEY-BLOCKED: 1\n\nKEY-OVERRULED Q1: w is given in the stem, line 3.\n")
    lr2 = last_round(rep2)
    ok = ok and lr2 == dict(want, overruled=1, key_hash="00112233445566ff", key_blocked=1, key_overruled=1)
    ok = ok and last_report_text(rep2).startswith("my answers") and "KEY-BLOCKED" not in last_report_text(rep2)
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
    args, flags = [], set()
    opts = {"--out": None, "--learner": None, "--notes": None, "--key": None, "--model": "astra", "--timeout": "3000",
            "--runs": "1", "--only": None, "--why": None}
    i = 0
    while i < len(argv):
        if argv[i] in opts and i + 1 < len(argv):
            opts[argv[i]] = argv[i + 1]
            i += 2
        elif argv[i] in ("--compare", "--fixtures", "--post-cap"):
            flags.add(argv[i])
            i += 1
        else:
            args.append(argv[i])
            i += 1
    if "--fixtures" in flags and not args:
        return run_fixtures(int(opts["--runs"]), opts["--only"], opts["--model"], int(opts["--timeout"]))
    compare = "--compare" in flags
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
