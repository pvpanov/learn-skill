#!/usr/bin/env python3
"""Explanation checks for a learn study page (stdlib only). check_page.py runs the mechanical part on every page.

    python check_explanations.py <page.html>                       # mechanical checks; exit 1 on any FAIL
    python check_explanations.py --review <page.html> [--evidence FILE] [--only ID,ID]
                                                                   # then a factual audit per block (ai ask ds)
    python check_explanations.py --audit <file> [--evidence FILE]  # the same audit on any text: a verdict or a
                                                                   # done-note written in session, before it is posted
    python check_explanations.py --calibrate [--runs N]            # the audit on labelled fixtures (DS calls)
    python check_explanations.py --selftest

Markup: every explanation block (a box that teaches: definitions, mechanism, formulas) carries
`data-explain="<id>"`, e.g. <div class="box" data-explain="S2">. For every topic type.

What FAILs (functional only):
  - a block that is not directly followed by a .box.ask holding <textarea data-q="Ask: ...">, unless the page
    has margin comments (data-comments="on" on its submit-to-tutor.js script tag: a Comment button beside every
    block, which replaces the Ask boxes);
  - a block with no check question after it: no question box (.box.q, or a <textarea data-q> that is not an Ask
    box) between the block and the next explanation block or the end of its <section>. "Anything unclear?" only
    helps a learner who already knows what they missed; a check question shows it (owner, 2026-11-14). A check
    that has been answered and closed still counts (its .box.q stays on the page);
  - an empty block, a block nested in another, a <figure> with nothing drawn or tabulated in it;
  - a display formula outside every data-explain block, .box.q and script/style (an unmarked explanation would
    have no Ask box and would not be audited);
  - page level, concept and paper topics only: explanation blocks on the page and not one drawn figure
    (<figure> with an <svg>, <img> or <canvas>) anywhere on it.
What is printed and never fails: one INFO line per block with its counts (words, display and inline formulas,
figures, longest paragraph). They are facts for the author and the reviewer, not limits. Whether a block is too
long, needs a figure, shows its steps or wastes the learner's time is judged by the independent reader
(test_student.py), not counted here.

--review is a factual audit by a cheap model: per block it reports claims and numbers that conflict with each
other, with the block's own arithmetic, or with the evidence file (--evidence: source excerpts with locations,
calculation inputs and outputs). It lists what it could not check as UNVERIFIED. It does not judge teaching,
style, order or length and does not ask for additions. A block FAILs only on a concrete discrepancy, and only
when it is confirmed: a flagged block is audited twice more and the majority of the three runs decides (one run
flipped on unedited text). An outvoted finding is printed as UNCONFIRMED and does not fail the block. To re-audit
only the blocks you edited, pass --only.

History (why the word limits, formula quotas, per-block figure rule and style checklist were removed on
2026-11-14): references/design-notes.md, "Lane rework after the outside lane review".
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from html.parser import HTMLParser

BSL = chr(92)  # backslash; spelled out so no escape sequence passes through an editor or write tool
DISPLAY = BSL + "["
INLINE_RE = re.compile(re.escape(BSL + "(") + r".*?" + re.escape(BSL + ")"), re.DOTALL)
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
INLINE_TAGS = {"span", "strong", "em", "b", "i", "a", "code", "sub", "sup", "abbr", "mark", "small"}
HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
LABEL_CLASSES = {"kind", "eyebrow"}
DISPLAY_END = BSL + "]"
ARITH = ("=", BSL + "approx", BSL + "times")  # an inline formula holding one of these is a computation
GRAPHIC_TAGS = {"svg", "img", "canvas"}
AI_MJS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..",
                                       "plugins", "ai-hub", "bin", "ai.mjs"))
USAGE = ("usage: check_explanations.py [--review [--evidence FILE] [--only ID,ID]] <page.html> | "
         "--audit <file> [--evidence FILE] | --calibrate [--runs N] | --selftest")
FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests", "explain-fixtures", "topics", "demo")


class Block:
    def __init__(self, bid: str, line: int, start: int) -> None:
        self.id, self.line, self.start, self.end = bid, line, start, start
        self.first: tuple[str, int] | None = None  # (what, line) of the first content element
        self.first_p_open = False                  # inside the first <p> right now
        self.first_p_text: list[str] = []
        self.first_p_why = ""                      # text inside a why hook within the first <p>
        self.example: tuple[int, int] | None = None  # (seq, chars of block text before it)
        self.display: tuple[int, int] | None = None  # (seq, line) of the first display formula
        self.inline = 0
        self.chars = 0
        self.units: list[dict] = []    # one per <p>/<li> outside figures and tables: kind, line, words, arith
        self.words = 0                 # prose words: <p>, <li> and loose text; not figures, tables or formulas
        self.displays = 0              # display formulas
        self.in_display = False        # between a display opener and its closer (may span text chunks)
        self.run = 0                   # paragraph words since the last anchor
        self.run_line = line
        self.max_run = (0, line)       # (words, line where that run started)
        self.figures: list[dict] = []  # line, graphic, table, cap (caption words), at (prose words before it)
        self.loose: list[tuple[str, int]] = []  # (tag, line) of a graphic outside any <figure>
        self.exempt: str | None = None  # data-figure-exempt reason, when the attribute is present
        self.ask = ""  # "" not seen yet, "missing", "box" (.box.ask without an Ask textarea), "ok"
        self.check = False  # a question box follows before the next block or the end of the section

    def anchor(self) -> None:
        """A figure, display formula, table or list: the run of paragraph text ends here."""
        self.run = 0

    def prose(self, s: str, unit: dict | None, line: int) -> None:
        if not s.strip():
            return
        self.chars += len(s.strip())
        self.inline += len(INLINE_RE.findall(s))
        w = words(s)
        self.words += w
        if unit is not None:
            unit["words"] += w
            unit["arith"] += sum(1 for m in INLINE_RE.findall(s) if any(a in m for a in ARITH))
        if unit is None or unit["kind"] == "p":  # list items are their own anchor; loose text counts as paragraph
            if self.run == 0:
                self.run_line = unit["line"] if unit else line
            self.run += w
            if self.run > self.max_run[0]:
                self.max_run = (self.run, self.run_line)


def words(s: str) -> int:
    return len(INLINE_RE.sub(" M ", s).split())


def topic_meta(path: str) -> tuple[str, dict]:
    """(slug, meta.json contents) of the topic a page sits in (topics/<slug>/...), or ("", {})."""
    parts = os.path.abspath(path).replace(os.sep, "/").split("/")
    if "topics" in parts:
        i = len(parts) - 1 - parts[::-1].index("topics")
        if i + 1 < len(parts) - 1:
            try:
                with open("/".join(parts[:i + 2]) + "/meta.json", encoding="utf-8") as f:
                    m = json.load(f)
                if isinstance(m, dict):
                    return parts[i + 1], m
            except (OSError, ValueError):
                pass
    return "", {}


class Explain(HTMLParser):
    def __init__(self, text: str) -> None:
        super().__init__(convert_charrefs=True)
        self.text = text
        self.line_starts = [0] + [m.end() for m in re.finditer("\n", text)]
        self.stack: list[dict] = []  # open elements
        self.blocks: list[Block] = []
        self.cur: Block | None = None
        self.seq = 0
        self.fails: list[str] = []
        self.unmarked: dict[int, int] = {}  # enclosing element line -> display formulas in it
        self.pending: Block | None = None  # block just closed, waiting for its .box.ask
        self.unchecked: list[Block] = []   # closed blocks still waiting for a check question

    def char_pos(self) -> int:
        line, col = self.getpos()
        return self.line_starts[line - 1] + col

    def flag(self, key: str) -> bool:
        return any(e[key] for e in self.stack)

    def inner(self, key: str):
        """The innermost open element's value for `key` (the enclosing figure or <p>/<li> unit), or None."""
        return next((e[key] for e in reversed(self.stack) if e[key] is not None), None)

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        cls = set(a.get("class", "").split())
        role = a.get("data-role", "").strip().lower()
        line = self.getpos()[0]
        self.seq += 1
        e = {"tag": tag, "explain": None, "q": "box" in cls and "q" in cls, "skip": tag in ("script", "style"),
             "label": tag in HEADINGS or bool(cls & LABEL_CLASSES), "firstp": False, "why": False,
             "unit": None, "fig": None, "cap": False, "table": False, "ask": None, "line": line}
        if self.pending is not None:  # the element right after a data-explain block must be its .box.ask
            b0, self.pending = self.pending, None
            if "box" in cls and "ask" in cls:
                e["ask"], b0.ask = b0, "box"
            else:
                b0.ask = "missing"
        if tag == "textarea" and a.get("data-q", "").startswith("Ask:"):
            ab = next((x["ask"] for x in reversed(self.stack) if x["ask"]), None)
            if ab:
                ab.ask = "ok"
        if tag == "textarea" and "data-q" in a and not a["data-q"].strip().lower().startswith("ask:"):
            if not self.cur and not self.flag("skip"):
                for b0 in self.unchecked:
                    b0.check = True
                self.unchecked = []
        if "data-explain" in a:
            if not self.cur:
                self.unchecked = []  # the next block starts: a check after it does not count for the ones before
            if self.cur:
                self.fails.append(f"FAIL line {line}: data-explain block nested inside \"{self.cur.id}\" "
                                  f"(line {self.cur.line}); mark only the outer box")
            else:
                b = Block(a["data-explain"].strip() or f"line {line}", line, self.char_pos())
                self.blocks.append(b)
                self.cur = b
                e["explain"] = b
                if "data-figure-exempt" in a:
                    b.exempt = a["data-figure-exempt"].strip()
        b = self.cur
        if b and not e["explain"]:
            fig = self.inner("fig")
            if tag == "figure" and fig is None:
                fig = {"line": line, "graphic": False, "table": False, "cap": 0, "at": b.words}
                b.figures.append(fig)
                e["fig"] = fig
                b.anchor()
            elif tag in GRAPHIC_TAGS:
                if fig is not None:
                    fig["graphic"] = True
                elif not self.flag("label"):
                    b.loose.append((tag, line))
            elif tag == "table":
                e["table"] = True
                if fig is not None:
                    fig["table"] = True
                b.anchor()
            elif tag in ("ul", "ol") and fig is None and not self.flag("table"):
                b.anchor()
            elif tag == "figcaption" and fig is not None:
                e["cap"] = True
            inside = fig is not None and e["fig"] is None  # inside a figure: labels and captions, not block prose
            if not e["label"] and not self.flag("label") and not inside:
                if b.first is None and tag not in VOID and tag not in INLINE_TAGS:
                    b.first = ("example" if role == "example" else "<" + tag + ">", line)
                    if tag == "p":
                        b.first_p_open, e["firstp"] = True, True
                if role == "example" and b.example is None:
                    b.example = (self.seq, b.chars)
                if role == "why" and b.first_p_open:
                    e["why"] = True
                if tag in ("p", "li") and not self.flag("table"):
                    e["unit"] = {"kind": tag, "line": line, "words": 0, "arith": 0, "first": e["firstp"]}
                    b.units.append(e["unit"])
        if tag not in VOID:
            self.stack.append(e)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID and self.stack and self.stack[-1]["tag"] == tag:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        idx = next((i for i in range(len(self.stack) - 1, -1, -1) if self.stack[i]["tag"] == tag), None)
        if idx is None:
            return
        while len(self.stack) > idx:
            e = self.stack.pop()
            if e["firstp"] and self.cur:
                self.cur.first_p_open = False
            b = e["explain"]
            if b:
                gt = self.text.find(">", self.char_pos())
                b.end = len(self.text) if gt < 0 else gt + 1
                self.cur = None
                self.pending = b
                self.unchecked.append(b)
            elif e["tag"] == "section" and not self.cur:
                self.unchecked = []  # a check in a later section is not this block's check

    def handle_data(self, data):
        if self.flag("skip"):
            return
        b = self.cur
        if not b and self.flag("q") and data.strip() and self.unchecked:
            # A closed check (.box.q whose textarea was replaced by the worked answer prose) counts; an empty .box.q does not.
            for b0 in self.unchecked:
                b0.check = True
            self.unchecked = []
        pos = data.find(DISPLAY)
        if pos >= 0 and not b and not self.flag("q"):
            box = next((e["line"] for e in reversed(self.stack) if e["tag"] in ("div", "section")),
                       self.getpos()[0] + data.count("\n", 0, pos))
            self.unmarked[box] = self.unmarked.get(box, 0) + data.count(DISPLAY)
        if not b or self.flag("label"):
            return
        fig = self.inner("fig")
        if fig is not None:  # svg labels and the caption: not prose, not formulas
            if self.flag("cap"):
                fig["cap"] += words(data)
            return
        if self.flag("table"):
            return
        line = self.getpos()[0]
        if pos >= 0:
            self.seq += 1
            if b.display is None:
                b.display = (self.seq, line + data.count("\n", 0, pos))
            if b.first is None:
                b.first = ("a display formula", b.display[1])
        if b.first is None and data.strip():
            b.first = ("loose text", line)
        if b.first_p_open:
            b.first_p_text.append(data)
            if self.flag("why"):
                b.first_p_why += data
        unit = self.inner("unit")
        i = 0
        while True:  # prose between the display formulas; a formula may run on into the next text chunk
            if b.in_display:
                j = data.find(DISPLAY_END, i)
                if j < 0:
                    break
                b.in_display, i = False, j + len(DISPLAY_END)
            else:
                j = data.find(DISPLAY, i)
                b.prose(data[i:] if j < 0 else data[i:j], unit, line + data.count("\n", 0, i))
                if j < 0:
                    break
                b.displays += 1
                b.anchor()
                b.in_display, i = True, j + len(DISPLAY)


FIGURE_RE = re.compile(r"(?is)<figure\b.*?</figure\s*>")
DRAWN_RE = re.compile(r"(?i)<(?:svg|img|canvas)\b")
PAGE_FIGURE_TYPES = ("concept", "paper")


def drawn_figures(text: str) -> int:
    """<figure> elements on the page (outside scripts, styles and comments) that hold an svg, img or canvas."""
    visible = re.sub(r"(?is)<(script|style)\b.*?</\1\s*>|<!--.*?-->", " ", text)
    return sum(1 for m in FIGURE_RE.finditer(visible) if DRAWN_RE.search(m.group(0)))


def info_lines(blocks: list[Block]) -> list[str]:
    """Counts per block. Facts for the author and the reviewer; nothing here is a limit."""
    out = []
    for b in blocks:
        longest = max((u["words"] for u in b.units if u["kind"] == "p"), default=0)
        out.append(f"INFO line {b.line}: data-explain=\"{b.id}\": {b.words} words, {b.displays} display formula(s), "
                   f"{b.inline} inline, {len([f for f in b.figures if f['graphic']])} drawn figure(s), "
                   f"longest paragraph {longest} words")
    return out


MATH_RE = re.compile(re.escape(BSL + "(") + r".*?" + re.escape(BSL + ")") + "|"
                     + re.escape(BSL + "[") + r".*?" + re.escape(BSL + "]"), re.DOTALL)
SYMBOL_RE = re.compile(re.escape(BSL) + r"[A-Za-z]+|(?<![A-Za-z" + re.escape(BSL) + r"])[A-Za-z](?![A-Za-z])")
ASSIGN_RE = re.compile("(" + re.escape(BSL) + r"[A-Za-z]+|(?<![A-Za-z" + re.escape(BSL) + r"])[A-Za-z])"
                       r"(?:_\{[^{}]*\}|_[A-Za-z0-9])?\s*=\s*(\d+\.\d+)(?!\d)"  # the value ends the statement:
                       r"(?=\s*(?:$|[,;.:)]|" + re.escape(BSL) + r"(?:text|quad|qquad|\s)))")  # not `0.94 v`
DECIMAL_RE = re.compile(r"(?<![\d.])\d+\.\d+(?!\d)")


def number_before_symbol(src: str) -> list[tuple[str, str]]:
    """(symbol, number) pairs where the number stands bare in a formula and only a later formula names it
    (`v_t = 0.94 v_(t-1)`, then `alpha = 0.94`). Owner, 2026-12-09 (f145): the symbol comes first, with its value
    attached. Heuristic: decimals only, and a symbol already used earlier in the block is left alone."""
    seen_num: set[str] = set()
    seen_sym: set[str] = set()
    out = []
    for m in MATH_RE.finditer(src):
        body = m.group(0)[2:-2]
        assigned = set()
        for a in ASSIGN_RE.finditer(body):
            sym, num = a.group(1), a.group(2)
            assigned.add(num)
            if num in seen_num and sym not in seen_sym and (sym, num) not in out:
                out.append((sym, num))
        seen_num.update(n for n in DECIMAL_RE.findall(body) if n not in assigned)
        seen_sym.update(SYMBOL_RE.findall(body))
    return out


# Margin comments are on unless the tag says data-comments="off" (default on since 2026-12-19).
COMMENTS_RE = re.compile(r'''(?is)<script\b(?=[^>]*\bsrc="[^"]*submit-to-tutor\.js")(?![^>]*\bdata-comments="off")[^>]*>''')


def scan(text: str, kind: str = "", need_check: bool = True) -> tuple[list[str], list[str], list[Block]]:
    """Mechanical findings for a page's text: (failures, warnings, blocks). `kind` is the topic type (paper,
    concept, practical; "" = unknown). Only functional defects fail; see the module docstring. need_check=False
    is for single-block audit fixtures, which are not pages."""
    p = Explain(text)
    p.feed(text)
    p.close()
    fails, warns = list(p.fails), []
    comments = bool(COMMENTS_RE.search(text))  # margin comments replace the Ask box (owner, 2026-12-09)
    for ln, n in sorted(p.unmarked.items()):
        fails.append(f"FAIL line {ln}: {n} display formula(s) outside any data-explain block (and not in a .box.q): "
                     "mark the explanation box data-explain=\"<id>\" so it gets its Ask box and its audit")
    for b in p.blocks:
        tag = f"line {b.line}: data-explain=\"{b.id}\":"
        if b.ask != "ok" and not comments:
            fails.append(f"FAIL {tag} " + ("its .box.ask has no <textarea data-q=\"Ask: ...\">" if b.ask == "box"
                         else "not directly followed by a <div class=\"box ask\"> with <textarea data-q=\"Ask: "
                         f"{b.id}\">") + " (an Ask about this box after every explanation; or margin comments for the whole "
                         "page: data-comments=\"on\" on the submit-to-tutor.js script tag)")
        if need_check and not b.check:
            fails.append(f"FAIL {tag} no check question after it: put a question box (.box.q with its own "
                         "<textarea data-q>) between this block and the next explanation block or the end of its "
                         "section. An Ask box alone does not show what was misunderstood")
        if b.first is None:
            fails.append(f"FAIL {tag} empty block")
            continue
        for sym, num in number_before_symbol(text[b.start:b.end]):
            warns.append(f"WARN {tag} {num} is used bare in a formula before {sym} = {num} names it: write the "
                         f"formula with {sym} from the start and give its value after the symbolic form if a value is needed (authoring.md, \"The symbol "
                         "comes before its number\")")
        for f in b.figures:
            if not f["graphic"] and not f["table"]:
                fails.append(f"FAIL {tag} the <figure> at line {f['line']} holds nothing drawn or tabulated "
                             "(no <svg>, <img>, <canvas> or <table>)")
    if kind in PAGE_FIGURE_TYPES and p.blocks and drawn_figures(text) == 0:
        fails.append(f"FAIL: {len(p.blocks)} explanation block(s) and no drawn figure anywhere on the page "
                     f"({kind} topic): a page that explains a mechanism without a single figure is not prepared")
    return fails, warns, p.blocks


def check(path: str) -> tuple[int, list[str], list[Block], str]:
    """Print the mechanical findings. Returns (rc, failure lines, blocks, page text)."""
    with open(path, "rb") as f:
        text = f.read().decode("utf-8")
    fails, warns, blocks = scan(text, str(topic_meta(path)[1].get("type") or "").strip().lower())
    for line in fails + warns + info_lines(blocks):
        print(line)
    print(f"{'FAIL' if fails else 'OK'}: explanations: {len(blocks)} data-explain block(s), "
          f"{len(fails)} failure(s), {len(warns)} warning(s)")
    return (1 if fails else 0), fails, blocks, text


AUDIT = """You are checking factual consistency, not teaching style.

Attached: one explanation block from a study page (`block-*.html`). It is HTML; formulas are TeX between
backslash-[ ... backslash-] (display) or backslash-( ... backslash-) (inline). A <figure> holds an inline <svg>:
read its coordinates, <text> labels and <figcaption> to see what it draws and which numbers it shows.
{EVIDENCE}
Previous verdicts and the author's explanations of intent are withheld.

Find claims or quantities that conflict with the supplied evidence, with each other, or with arithmetic you can
redo from the block's own numbers (text, formulas, figure labels, caption). Recompute every cheap calculation.
A strong claim ("exactly", "always", "equivalent") that is only approximately or sometimes true is a
discrepancy. For each finding: quote the claim, give the evidence or your recomputation, and show the
discrepancy.

A claim you cannot check from what you were given is UNVERIFIED: list it, do not invent support for it, and do
not count it as a discrepancy.

Do not comment on style, order, length, tone or layout. Do not ask for additions. Do not say whether the block
teaches well: that is someone else's job.

Output, in this order:
DISCREPANCIES: a numbered list, or "none"
UNVERIFIED: a list, or "none"
and a final line that is exactly "AUDIT: CLEAR" or "AUDIT: DISCREPANCY <number of discrepancies>".
"""
NO_EVIDENCE = ("No separate evidence file was supplied: check internal consistency and arithmetic only, and list "
               "claims that would need a source as UNVERIFIED.")
WITH_EVIDENCE = ("Also attached: `evidence.md`, the source excerpts (with locations) and calculation inputs and "
                 "outputs the block's claims rest on.")
PROMPT = ("Audit the attached block as audit.md says. Follow its output format exactly and end with the AUDIT line.")
VERDICT_RE = re.compile(r"^\W*AUDIT\W*(CLEAR|DISCREPANCY)\b", re.IGNORECASE | re.MULTILINE)


def send_dir(prefix: str) -> str:
    """A fresh folder for files attached to an outside model call. The model is shown each attachment's path, and
    the system temp folder sits under the user's profile (the account name is in it), so take the first of
    $LEARN_TMP, the system temp folder and <this folder>/.send-tmp whose path has no user-profile part. The
    caller removes the folder after the call."""
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".send-tmp")
    for root in (os.environ.get("LEARN_TMP"), tempfile.gettempdir(), here):
        if root and not re.search(r"(?i)[\\/](users|home)[\\/]", os.path.abspath(root)):
            os.makedirs(root, exist_ok=True)
            return tempfile.mkdtemp(prefix=prefix, dir=root)
    return tempfile.mkdtemp(prefix=prefix)  # nowhere neutral on this machine


def ai_cmd() -> list[str] | None:
    node = shutil.which("node")
    if node and os.path.isfile(AI_MJS):
        return [node, AI_MJS]  # direct: no cmd.exe quoting of the prompt
    ai = shutil.which("ai")
    return [ai] if ai else None


def review_block(base: list[str], audit: str, src: str, workdir: str, tag: str,
                 evidence: str | None = None) -> tuple[str, str, int, str]:
    """One factual audit of one block: (PASS|FAIL|ERROR, model output, exit code, stderr). PASS = AUDIT: CLEAR.
    `tag` names the temp file the model sees: keep it neutral (an index), never a fixture or verdict name."""
    bp = os.path.join(workdir, f"block-{tag}.html")
    with open(bp, "w", encoding="utf-8", newline="") as f:
        f.write(src + chr(10))
    cmd = base + ["ask", "ds", "@" + audit.replace(os.sep, "/"), "@" + bp.replace(os.sep, "/")]
    if evidence:
        cmd.append("@" + evidence.replace(os.sep, "/"))
    r = subprocess.run(cmd + [PROMPT], capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (r.stdout or "").strip()
    hits = VERDICT_RE.findall(out)
    verdict = ("PASS" if hits[-1].upper() == "CLEAR" else "FAIL") if hits and r.returncode == 0 else "ERROR"
    return verdict, out, r.returncode, (r.stderr or "").strip()


# One audit run is not a stable verdict: on 2026-11-09 a page needed five --review runs because verdicts flipped on
# unedited blocks, and on 2026-11-14 the factual audit flagged 2 of 8 clean fixture runs. So a block that is
# flagged is audited CONFIRM_RUNS more times and the majority decides. A block that is clear on its first run is
# not re-run (no missed error in 4 fixture runs), and an outvoted finding is still printed, as UNCONFIRMED.
CONFIRM_RUNS = 2


def majority(verdicts: list[str]) -> str:
    """PASS | FAIL | ERROR from several runs on the same text. ERROR runs don't vote; a tie stays FAIL (a finding
    that was not outvoted has to be settled)."""
    votes = [v for v in verdicts if v != "ERROR"]
    if not votes:
        return "ERROR"
    return "FAIL" if votes.count("FAIL") * 2 >= len(votes) else "PASS"


def audit_block(base: list[str], audit: str, src: str, workdir: str, tag: str, evidence: str | None = None,
                run=None) -> tuple[str, list[tuple[str, str, int, str]]]:
    """Audit one block with confirmation: (verdict by majority, the runs). One run when it is clear or errors; a
    flagged block gets CONFIRM_RUNS more, in parallel. `run` replaces review_block in the selftest."""
    from concurrent.futures import ThreadPoolExecutor

    run = run or review_block
    runs = [run(base, audit, src, workdir, tag, evidence)]
    if runs[0][0] == "FAIL" and CONFIRM_RUNS > 0:
        with ThreadPoolExecutor(max_workers=CONFIRM_RUNS) as ex:
            runs += list(ex.map(lambda k: run(base, audit, src, workdir, f"{tag}-{k}", evidence),
                                range(2, CONFIRM_RUNS + 2)))
    return majority([r[0] for r in runs]), runs


def audit_lines(verdict: str, runs: list[tuple[str, str, int, str]]) -> tuple[str, list[str]]:
    """What to print for an audited block: (label, detail lines). The detail is the first flagged run when one
    exists (also when it was outvoted: a real error found once must not vanish), else the first run."""
    flagged = [r for r in runs if r[0] == "FAIL"]
    label = {"PASS": "CLEAR", "FAIL": "DISCREPANCY"}.get(verdict, verdict)
    if len(runs) > 1:
        label += f" ({len(flagged)} of {len(runs)} runs flagged it)"
    lines: list[str] = []
    if verdict == "PASS" and flagged:
        lines.append("UNCONFIRMED: one run reported the finding below and the others did not. It does not fail the "
                     "block; check it once by calculation or against the source.")
    shown = flagged[0] if flagged else runs[0]
    lines += (shown[1] or shown[3]).splitlines()
    if verdict == "ERROR":
        lines.append(f"(ai ask exit {runs[0][2]}; no AUDIT line)")
    return label, lines


def write_audit(workdir: str, evidence: str | None = None) -> tuple[str, str | None]:
    """Write audit.md (and a neutral copy of the evidence file) into workdir: (audit path, evidence copy or None)."""
    ev = None
    if evidence:
        ev = os.path.join(workdir, "evidence.md")
        shutil.copyfile(evidence, ev)
    cl = os.path.join(workdir, "audit.md")
    with open(cl, "w", encoding="utf-8", newline="") as f:
        f.write(AUDIT.replace("{EVIDENCE}", WITH_EVIDENCE if ev else NO_EVIDENCE))
    return cl, ev


def review(path: str, only: set[str] | None = None, evidence: str | None = None) -> int:
    rc, _fails, blocks, text = check(path)
    base = ai_cmd()
    if not base:
        print("FAIL: audit: neither node + ai.mjs nor `ai` found; cannot run the factual audit")
        return 1
    if evidence and not os.path.isfile(evidence):
        print(f"FAIL: audit: --evidence {evidence} does not exist")
        return 2
    if not blocks:
        print("audit: no data-explain blocks")
        return rc
    if only:
        unknown = sorted(only - {b.id for b in blocks})
        if unknown:
            print(f"FAIL: audit: --only names no such block(s): {', '.join(unknown)}")
            return 2
        blocks = [b for b in blocks if b.id in only]
    worst = rc
    d = send_dir("audit_")
    try:
        cl, ev = write_audit(d, evidence)
        for i, b in enumerate(blocks, 1):
            verdict, runs = audit_block(base, cl, text[b.start:b.end], d, str(i), ev)
            if verdict != "PASS":
                worst = 1
            label, detail = audit_lines(verdict, runs)
            print(f"AUDIT {b.id} (line {b.line}): {label}")
            for ln in detail:
                print("    " + ln)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    scope = f" (only {', '.join(b.id for b in blocks)})" if only else ""
    print("audit: FAIL (resolve each discrepancy with a calculation or the source; it is a factual check, not a "
          "teaching verdict)" if worst else "audit: CLEAR" + scope + " (facts only; says nothing about teaching)")
    return worst


def audit_text(path: str, evidence: str | None = None) -> int:
    """The factual audit on one file of text (HTML or plain): a verdict or done-note the tutor wrote in session.
    Such text is new page content and no independent reader sees it before the owner does; this is the cheap
    check that exists. 0 = CLEAR, 1 = discrepancy or no usable reply, 2 = could not run."""
    base = ai_cmd()
    if not base or not os.path.isfile(path) or (evidence and not os.path.isfile(evidence)):
        print("FAIL: audit: " + ("no ai front door" if not base else "file not found"))
        return 2
    with open(path, encoding="utf-8") as f:
        src = f.read()
    if PRIVATE_RE.search(src):
        print("FAIL: audit: the text holds an e-mail address, a user-profile path or a local file URI; remove it "
              "before it goes to an outside model")
        return 2
    d = send_dir("audit_")
    try:
        cl, ev = write_audit(d, evidence)
        verdict, runs = audit_block(base, cl, src, d, "1", ev)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    label, detail = audit_lines(verdict, runs)
    print(NL.join(detail))
    print(f"audit: {label}")
    return 0 if verdict == "PASS" else 1


PRIVATE_RE = re.compile(r"(?i)[\w.+-]+@[\w-]+\.[\w.-]+|[a-z]:[\\/]+users[\\/]|file:///")


# Which fixtures hold a factual error. The audit must flag those and must stay CLEAR on the others, including the
# ones whose defect is one of teaching (a decorative figure, a factoid list): a style defect is
# not the audit's business. The labels live here; the model sees only block-<i>-<k>.html.
FACTUAL_ERROR_FIXTURES = {"bad-wrong-formula.html", "bad-asserted-step.html"}


def calibrate(runs: int) -> int:
    """Measure the audit model on labelled fixtures. Rerun after changing AUDIT or the model. Blind: fixture
    names (which carry the labels) never reach the model."""
    from concurrent.futures import ThreadPoolExecutor

    base = ai_cmd()
    if not base:
        print("FAIL: calibrate: neither node + ai.mjs nor `ai` found")
        return 1
    names = sorted(n for n in os.listdir(FIXTURES) if n.endswith(".html"))
    jobs, rc, results = [], 0, []
    d = send_dir("audit_")
    try:
        cl, _ = write_audit(d)
        for i, n in enumerate(names, 1):
            with open(os.path.join(FIXTURES, n), encoding="utf-8") as f:
                text = f.read()
            fails, _warns, blocks = scan(text, need_check=False)
            if fails or len(blocks) != 1:
                print(f"FAIL fixture {n}: must be one block that passes the mechanical checks: {fails or len(blocks)}")
                rc = 1
                continue
            src = text[blocks[0].start:blocks[0].end]
            jobs += [(n, f"{i}-{k + 1}", src) for k in range(runs)]
        with ThreadPoolExecutor(max_workers=min(6, len(jobs) or 1)) as ex:
            results = list(ex.map(lambda j: (j[0], review_block(base, cl, j[2], d, j[1])), jobs))
    finally:
        shutil.rmtree(d, ignore_errors=True)
    by: dict[str, list[tuple[str, str]]] = {}
    for n, (verdict, out, _code, err) in results:
        by.setdefault(n, []).append((verdict, out or err))
    fp = ff = errs = stable = voted_wrong = 0
    for n, rs in by.items():
        want = "FAIL" if n in FACTUAL_ERROR_FIXTURES else "PASS"
        verdicts = [v for v, _ in rs]
        wrong = [o for v, o in rs if v != want]
        voted_wrong += majority(verdicts) != want
        fp += sum(v == "PASS" for v in verdicts) if want == "FAIL" else 0
        ff += sum(v == "FAIL" for v in verdicts) if want == "PASS" else 0
        errs += verdicts.count("ERROR")
        stable += len(set(verdicts)) == 1
        shown = " ".join({"PASS": "CLEAR", "FAIL": "DISCREPANCY"}.get(v, v) for v in verdicts)
        print(f"{'OK  ' if not wrong else 'MISS'} {n}: want {'DISCREPANCY' if want == 'FAIL' else 'CLEAR'}, got {shown}")
        if wrong:
            print("    first mismatching audit:")
            for ln in wrong[0].splitlines():
                print("      " + ln)
    print(f"calibrate: {len(by)} fixture(s) x {runs} run(s): missed errors {fp}, false discrepancies {ff}, "
          f"errors {errs}, repeatable {stable}/{len(by)}"
          + (f"; by majority of {runs} runs (what --review does to a flagged block): {voted_wrong} fixture(s) wrong"
             if runs >= 3 else ""))
    return 1 if rc or fp or ff or errs or not results else 0


P_LONG = ("The point of this paragraph is to carry the reasoning in connected prose, so that each step is said "
          "and the reader is never left to fill in why one claim follows from the one before it.")  # 37 words
P_SHORT = "One short line that sets up the case and says what the number in it stands for."  # 17 words
NL = chr(10)


def tex(s: str, display: bool = False) -> str:
    """TeX from a string that spells each backslash as '~' (no escape passes through an editor or write tool)."""
    body = s.replace("~", BSL)
    return (DISPLAY + " " + body + " " + DISPLAY_END) if display else (BSL + "(" + body + BSL + ")")


FIG = ('<figure><svg viewBox="0 0 200 80" role="img" aria-label="path"><polyline points="10,60 100,40 190,20" '
       'fill="none" stroke="currentColor"/><text x="12" y="15">beta path</text></svg>'
       "<figcaption>The coefficient path in the example, day by day.</figcaption></figure>")
WHY = '<p data-role="why">Why it matters for your forecasting decision this week. ' + P_SHORT + "</p>"
EX = '<p data-role="example">Example. ' + P_SHORT + "</p>"
TAIL = "<ul>" + ("<li>" + P_SHORT + "</li>") * 3 + "</ul>"


def blk(bid: str, body: str, ask: bool = True, attrs: str = "", check: bool = True) -> str:
    return ('<div class="box" data-explain="' + bid + '"' + (" " + attrs if attrs else "") + ">" + NL + body + NL
            + "</div>" + NL
            + ('<div class="box ask"><textarea data-q="Ask: ' + bid + '"></textarea></div>' + NL if ask else "")
            + ('<div class="box q"><p>Check.</p><textarea data-q="' + bid + ' check"></textarea></div>' + NL
               if check else ""))


def page(*blocks: str) -> str:
    return "<!doctype html><html><body>" + NL + "".join(blocks) + "</body></html>" + NL


# A block with a why line, an example, a figure, a displayed formula and steps.
GOOD = page(
    blk("S1", check=False, body='  <span class="kind">Side question</span>' + NL
        + '  <p data-role="why"><strong>Your question:</strong> why would you pick a PFN over a sampler for your '
        + "forecasting model at all? Because what you can <em>do</em> with the prior decides what you may put in "
        + "it.</p>" + NL
        + '  <p data-role="example"><strong>Start with an example.</strong> A drifting coefficient with t-noise: '
        + tex("~beta_t = ~beta_{t-1} + ~eta_t") + ".</p>" + NL
        + "  " + FIG + NL
        + "  " + tex("p(D) = ~int p(D ~mid ~beta) p(~beta) d~beta", True) + NL
        + "  <ol><li>In the example this is an integral over the whole path.</li>" + NL
        + "  <li>No closed form: the t-noise breaks conjugacy.</li>" + NL
        + "  <li>Sampling paths is cheap. So: sample, don't integrate.</li></ol>" + NL
        + "  <p><strong>Takeaway for your PFN:</strong> write the prior as a sampler.</p>")
    + '<div class="box q"><p>Check</p>' + tex("x^2", True) + '<textarea data-q="Q1"></textarea></div>' + NL
    + "<script>window.MathJax = { tex: { displayMath: [['" + BSL * 2 + "[', '" + BSL * 2 + "]']] } };</script>" + NL)
# Shapes that used to fail on format alone and must now pass: a bare definition with a formula first and no
# figure, a long paragraph, a long list, narrated arithmetic, an example at the end, a two-word caption.
ARITH3 = (tex("2 / 10 = 0.2") + ", then " + tex("0.2 ~times 3 = 0.6") + ", so about " + tex("x ~approx 0.6"))
FORMAT_FREE = page(
    blk("D1", "  " + tex("~rho(W) = ~max_i |~lambda_i|", True) + NL + "<p>The spectral radius: the largest absolute "
        "eigenvalue.</p>"),
    blk("D2", "<p>" + P_LONG + " " + P_LONG + " " + P_LONG + "</p><ul>" + ("<li>" + P_LONG + "</li>") * 12 + "</ul>"
        + "<p>We get " + ARITH3 + ".</p>" + '<p data-role="example">Example at the end. ' + P_SHORT + "</p>"),
    blk("D3", WHY + '<figure><svg viewBox="0 0 10 10"><rect width="5" height="5"/></svg>'
        "<figcaption>The path.</figcaption></figure>",
        attrs='data-figure-exempt="no need"'))
# Functional defects that still fail.
BROKEN = page(
    blk("F", WHY + EX + FIG, ask=False, check=False) + '<div class="box ask"><p>Ask about this</p></div>' + NL,
    blk("N", WHY + FIG, ask=False),
    blk("G3", WHY + EX + "<figure><p>Imagine a plot here.</p><figcaption>" + P_SHORT + "</figcaption></figure>" + FIG),
    '<div class="box"><p>Unmarked theory.</p>' + tex("y = x", True) + "</div>" + NL,
    blk("O", '<div class="box" data-explain="INNER"><p>x</p></div>'),
    blk("Z", ""))
BROKEN_EXPECT = [("F", "its .box.ask has no"), ("N", "not directly followed"),
                 ("G3", "holds nothing drawn or tabulated"), ("Z", "empty block")]
# The check-question rule. C1: Ask box only. C2: its check comes after the next block. C3: its check is in the next
# <section>. C4: a closed check (a .box.q with no textarea left) counts. C5: a bare question textarea counts.
CHECKS = page(
    blk("C1", WHY, check=False),
    blk("C2", WHY, check=False),
    blk("C2b", WHY),
    "<section>" + blk("C3", WHY, check=False) + "</section>" + NL
    + '<section><div class="box q"><textarea data-q="Q9"></textarea></div></section>' + NL,
    blk("C4", WHY, check=False) + '<div class="box q"><p>Done. The answer was 0.72.</p></div>' + NL,
    blk("C5", WHY, check=False) + '<textarea data-q="C5 check"></textarea>' + NL,
    blk("C6", WHY, check=False) + '<div class="box q"></div>' + NL)
# The page-level figure rule: explanation blocks and not one drawn figure, concept and paper topics only.
NOFIG = page(blk("A", WHY + EX + tex("a = b", True)), blk("B", WHY + "<ul><li>" + P_SHORT + "</li></ul>"))


def has(out: str, bid: str, frag: str) -> bool:
    return any(('data-explain="' + bid + '":') in ln and frag in ln for ln in out.splitlines())


def selftest() -> int:
    import contextlib
    import io

    d = tempfile.mkdtemp(prefix="check_explanations_selftest_")
    ok = True
    try:
        res = {}
        for name, html in (("good", GOOD), ("free", FORMAT_FREE), ("broken", BROKEN)):
            p = os.path.join(d, name + ".html")
            with open(p, "w", encoding="utf-8", newline="") as f:
                f.write(html)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc, _fails, blocks, text = check(p)
            res[name] = (rc, buf.getvalue(), blocks, text)
        rc, out, blocks, text = res["good"]
        src = text[blocks[0].start:blocks[0].end] if blocks else ""
        if rc != 0 or "FAIL" in out or "WARN" in out or len(blocks) != 1 or "INFO line" not in out:
            ok = False
            print("selftest: a marked block with its Ask box should pass, with an INFO line:" + NL + out)
        elif not (src.startswith('<div class="box" data-explain="S1">') and src.endswith("</div>")):
            ok = False
            print("selftest: block source slice is wrong: " + repr(src[:40]) + " ... " + repr(src[-40:]))
        # Margin comments replace the Ask box: the same block with no Ask box passes when the page's script tag
        # leaves them on (owner, 2026-12-09; default on since 2026-12-19), and fails with data-comments="off".
        bare = blk("M", WHY + EX + FIG, ask=False)
        f_on, _, _ = scan(page(bare) + '<script src="submit-to-tutor.js" data-drafts="k" data-comments="on"></script>')
        f_off, _, _ = scan(page(bare) + '<script src="submit-to-tutor.js" data-drafts="k" data-comments="off"></script>')
        if any("Ask" in x for x in f_on) or not any("not directly followed" in x for x in f_off):
            ok = False
            print("selftest: margin comments should replace the Ask box, and only they:", f_on, f_off)
        rc, out, blocks, _ = res["free"]
        if rc != 0 or "FAIL" in out or "WARN" in out or len(blocks) != 3:
            ok = False
            print("selftest: format alone must not fail (formula first, no figure, long paragraph, long list, "
                  "narrated arithmetic, late example, short caption):" + NL + out)
        rc, out, _, _ = res["broken"]
        missing = [e for e in BROKEN_EXPECT if not has(out, *e)]
        if "1 display formula(s) outside any data-explain" not in out:
            missing.append(("page", "unmarked display formula"))
        if 'data-explain block nested inside "O"' not in out:
            missing.append(("O", "nested block"))
        if rc == 0 or missing:
            ok = False
            print(f"selftest: broken page rc={rc}, missing {missing}:" + NL + out)
        # Every block needs a check question before the next block or the end of its section (an empty .box.q fails).
        cfails = [f for f in scan(CHECKS)[0] if "no check question" in f]
        got = sorted(f.split('data-explain="')[1].split('"')[0] for f in cfails)
        if got != ["C1", "C2", "C3", "C6"] or len(scan(CHECKS)[0]) != 4:
            ok = False
            print(f"selftest: check-question rule: want C1, C2, C3, C6 to fail, got {got}: {scan(CHECKS)[0]}")
        # Page-level figure rule, by topic type.
        for kind, want in (("concept", True), ("paper", True), ("practical", False), ("", False)):
            fails, _w, _b = scan(NOFIG, kind)
            got = any("no drawn figure anywhere on the page" in f for f in fails)
            if got != want or (not want and fails):
                ok = False
                print(f"selftest: page-level figure rule for type '{kind}': want fail={want}, got {fails}")
        if scan(GOOD, "concept")[0]:
            ok = False
            print("selftest: a concept page with one drawn figure must pass the page-level rule")
        # The topic type is read from topics/<slug>/meta.json next to the page.
        tdir = os.path.join(d, "topics", "demo", "page")
        os.makedirs(tdir)
        with open(os.path.join(d, "topics", "demo", "meta.json"), "w", encoding="utf-8") as f:
            json.dump({"slug": "demo", "type": "concept", "goal": "g"}, f)
        tp = os.path.join(tdir, "demo.html")
        with open(tp, "w", encoding="utf-8", newline="") as f:
            f.write(NOFIG)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            trc = check(tp)[0]
        if trc != 1 or "no drawn figure anywhere on the page (concept topic)" not in buf.getvalue():
            ok = False
            print("selftest: meta.json type 'concept' was not applied:" + NL + buf.getvalue())
        # Calibration fixtures: one block each, mechanically clean, and the labelled factual-error ones exist.
        fixtures = sorted(n for n in os.listdir(FIXTURES) if n.endswith(".html"))
        for n in fixtures:
            with open(os.path.join(FIXTURES, n), encoding="utf-8") as f:
                fx_fails, fx_warns, fx_blocks = scan(f.read(), "concept", need_check=False)
            if fx_fails or fx_warns or len(fx_blocks) != 1:
                ok = False
                print(f"selftest: fixture {n} must be one mechanically clean block: {fx_fails + fx_warns}")
        if not FACTUAL_ERROR_FIXTURES <= set(fixtures) or len(fixtures) <= len(FACTUAL_ERROR_FIXTURES):
            ok = False
            print(f"selftest: calibration needs the factual-error fixtures and clean ones in {FIXTURES}")
        m = VERDICT_RE.findall("DISCREPANCIES: none" + NL + "**AUDIT: DISCREPANCY 2**" + NL)
        if [x.upper() for x in m] != ["DISCREPANCY"] or not VERDICT_RE.findall("AUDIT: CLEAR"):
            ok = False
            print(f"selftest: AUDIT parse got {m}")
        # A flagged block is re-run and the majority decides; a clear first run is not re-run; errors don't vote.
        want = {("FAIL", "PASS", "PASS"): "PASS", ("FAIL", "FAIL", "PASS"): "FAIL", ("FAIL", "ERROR", "ERROR"): "FAIL",
                ("FAIL", "PASS", "ERROR"): "FAIL", ("ERROR",): "ERROR", ("PASS",): "PASS"}
        for seq, verdict in want.items():
            if majority(list(seq)) != verdict:
                ok = False
                print(f"selftest: majority{seq} should be {verdict}, got {majority(list(seq))}")
        for script, want_verdict, want_calls, want_text in (
                (["FAIL", "PASS", "PASS"], "PASS", 3, "UNCONFIRMED"), (["FAIL", "FAIL", "PASS"], "FAIL", 3, "2 of 3"),
                (["PASS"], "PASS", 1, "CLEAR"), (["ERROR"], "ERROR", 1, "no AUDIT line")):
            calls: list[str] = []

            def fake(_base, _audit, _src, _wd, tag, _ev, script=script, calls=calls):
                calls.append(tag)
                v = script[0] if tag == "7" else script[int(tag.split("-")[1]) - 1]  # tags 7, 7-2, 7-3
                return v, f"finding from run {tag}", 0 if v != "ERROR" else 1, ""

            got, runs = audit_block([], "", "", "", "7", None, run=fake)
            label, detail = audit_lines(got, runs)
            if got != want_verdict or len(calls) != want_calls or want_text not in label + NL.join(detail):
                ok = False
                print(f"selftest: audit_block{script}: got {got} after {len(calls)} run(s): {label} {detail}")
            if "FAIL" in script and "finding from run 7" not in NL.join(detail):
                ok = False
                print(f"selftest: a flagged run's finding must be printed even when outvoted: {detail}")
        with tempfile.TemporaryDirectory() as wd:
            cl, ev = write_audit(wd)
            with open(cl, encoding="utf-8") as f:
                body = f.read()
            if ev is not None or "{EVIDENCE}" in body or "internal consistency" not in body:
                ok = False
                print("selftest: audit.md without evidence is wrong")
        late = tex("v_t = 0.94 v_{t-1} + 0.06 r_t^2", True) + " then " + tex("~alpha = 0.94")
        first = tex("v_t = ~alpha v_{t-1}, ~alpha = 0.94", True) + " then " + tex("~alpha^{10} = 0.94^{10} = 0.54")
        known = tex("u_t = ~sigma(2.75)") + " so " + tex("h_t = 0.94 h_{t-1}") + " and " + tex("u_t = 0.94")
        if number_before_symbol(late) != [(BSL + "alpha", "0.94")] or number_before_symbol(first) \
                or number_before_symbol(known):
            ok = False
            print("selftest: number_before_symbol: want the late alpha flagged and the other two clean: "
                  f"{number_before_symbol(late)} {number_before_symbol(first)} {number_before_symbol(known)}")
    finally:
        shutil.rmtree(d, ignore_errors=True)
    print("selftest: OK" if ok else "selftest: FAILED")
    return 0 if ok else 1


def main(argv: list[str]) -> int:
    if argv == ["--selftest"]:
        return selftest()
    if argv and argv[0] == "--calibrate":
        if len(argv) == 1:
            return calibrate(1)
        if len(argv) == 3 and argv[1] == "--runs" and argv[2].isdigit() and int(argv[2]) > 0:
            return calibrate(int(argv[2]))
        print(USAGE)
        return 2
    if argv and argv[0] == "--audit":
        if len(argv) == 2:
            return audit_text(argv[1])
        if len(argv) == 4 and argv[2] == "--evidence":
            return audit_text(argv[1], argv[3])
        print(USAGE)
        return 2
    args = list(argv)
    rev = "--review" in args
    if rev:
        args.remove("--review")
    only = evidence = None
    if "--only" in args:
        i = args.index("--only")
        if not rev or i + 1 >= len(args):
            print(USAGE)
            return 2
        only = {x for x in args[i + 1].split(",") if x}
        del args[i:i + 2]
    if "--evidence" in args:
        i = args.index("--evidence")
        if not rev or i + 1 >= len(args):
            print(USAGE)
            return 2
        evidence = args[i + 1]
        del args[i:i + 2]
    if len(args) != 1 or args[0].startswith("-"):
        print("Explanation checks for a learn study page.")
        print(USAGE)
        return 2
    return review(args[0], only, evidence) if rev else check(args[0])[0]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
