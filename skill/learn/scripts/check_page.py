#!/usr/bin/env python3
"""Pre-publish check for a learn study page (stdlib only).

    python check_page.py <page.html> [--assets DIR] [--review [--evidence FILE]]
                                                    # one line per finding; exit 1 on any FAIL
    python check_page.py --selftest

Checks:
  (a) every inline <script> without src parses: written to a temp file, `node --check`;
  (b) no raw U+2028, U+2029, U+FEFF, U+200B-U+200F or NUL inside any script
      (U+2028/2029 are JS line terminators: inside a regex or string literal they kill the whole script);
  (c) every local <script src> (not http(s)/data/protocol-relative) resolves next to the page or in the
      assets dir (default: this skill's assets/, which holds submit-to-tutor.js) and passes (a) and (b);
      a missing one FAILs, since it would also be missing from the publish `files` map;
  (d) counts textarea[data-q] and requires the data-q values to be unique;
  (e) a page with textarea[data-q] (static, or `data-q=` in its script templates) must load a submit
      mechanism: <script src=".../submit-to-tutor.js"> or an inline script calling sendToClaude;
  (f) WARN when one .box.q holds more than one textarea outside <div class="part"> (several sub-questions
      sharing one box; give each part its own <div class="part">);
  (g) the page must not tell the owner the reply is in a comment thread (verdicts appear under the box);
  (h) check_explanations.py, mechanical part (always): every data-explain block is followed by its Ask box,
      no block is empty or nested, no <figure> is empty, no display formula sits outside a marked block, and a
      concept or paper page with explanation blocks has at least one drawn figure. --review adds its factual
      audit per block (ai ask ds; --evidence FILE passes the sources and calculations the claims rest on).

Functional checks only. Whether a question tests understanding, whether its givens determine the answer and
whether an explanation is worth reading are judged by the independent reader and the key comparison
(test_student.py); the earlier question lint (ask count, yes/no wording) was removed on 2026-11-14 because it
counted form and passed the defective questions (references/design-notes.md).

Why: 2026-11-09 the tabpfn page's script had raw U+2028/2029 in a regex literal, so it never parsed, no
"Submit to tutor" button rendered, and nobody noticed for a day. The same day, writing the shared
submit-to-tutor.js through an agent's file-write tool turned its backslash-u escapes into raw characters.
"""
from __future__ import annotations

import json
from html import unescape as html_unescape
import os
import re
import shutil
import subprocess
import sys
import tempfile
from html.parser import HTMLParser

BSL = chr(92)  # backslash; spelled out so no escape sequence passes through an editor or write tool
BAD_CHARS = {0x0000: "NUL", 0x2028: "LINE SEPARATOR", 0x2029: "PARAGRAPH SEPARATOR", 0xFEFF: "BOM/ZWNBSP"}
BAD_CHARS.update({cp: "zero-width/direction mark" for cp in range(0x200B, 0x2010)})
BAD_RE = re.compile("[" + "".join(chr(cp) for cp in sorted(BAD_CHARS)) + "]")
SCRIPT_RE = re.compile(r"<script\b([^>]*)>(.*?)</script\s*>", re.IGNORECASE | re.DOTALL)
JS_TYPES = {"", "text/javascript", "application/javascript", "module"}
REMOTE_RE = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//)", re.IGNORECASE)
SUBMIT_JS = "submit-to-tutor.js"
DEFAULT_ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
USAGE = "usage: check_page.py <page.html> [--assets DIR] [--review [--evidence FILE]] | --selftest"


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1  # count \n only: str.splitlines would split on U+2028 too


def attr(attrs: str, name: str) -> str | None:
    m = re.search(r"\b" + name + r"""\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", attrs, re.IGNORECASE)
    if m:
        return next(g for g in m.groups() if g is not None)
    return "" if re.search(r"\b" + name + r"\b", attrs, re.IGNORECASE) else None


def check_js(body: str, stype: str, where, line0: int, fails: list[str]) -> None:
    """Raw-character scan plus `node --check` of one script body. line0 = line of the body's first line;
    where(n) renders the location prefix for line n."""
    for b in BAD_RE.finditer(body):
        cp = ord(b.group())
        fails.append(f"FAIL {where(line0 + body.count(chr(10), 0, b.start()))} raw U+{cp:04X} "
                     f"({BAD_CHARS[cp]}); use a {BSL}uXXXX escape")
    if stype not in JS_TYPES:
        return
    node = shutil.which("node") or next(
        (p for p in ("C:/Program Files/nodejs/node.exe", "C:/Program Files (x86)/nodejs/node.exe") if os.path.isfile(p)),
        None,
    )
    if not node:
        fails.append("FAIL: node not on PATH; cannot run node --check")
        return
    fd, path = tempfile.mkstemp(suffix=".mjs" if stype == "module" else ".js", prefix="check_page_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(body)
        r = subprocess.run([node, "--check", path], capture_output=True, text=True, encoding="utf-8",
                           errors="replace")
        if r.returncode != 0:
            err = next((ln.strip() for ln in (r.stderr or "").splitlines() if "Error" in ln), "syntax error")
            hit = re.search(re.escape(os.path.basename(path)) + r":(\d+)", r.stderr or "")
            at = line0 + int(hit.group(1)) - 1 if hit else line0
            fails.append(f"FAIL {where(at)} does not parse (node --check): {err}")
    finally:
        os.unlink(path)


def resolve_src(src: str, page_dir: str, assets: str) -> str | None:
    rel = src.split("?", 1)[0].split("#", 1)[0]
    for base in (page_dir, assets):
        p = os.path.normpath(os.path.join(base, rel))
        if os.path.isfile(p):
            return p
    p = os.path.join(assets, os.path.basename(rel))  # "../assets/x.js" or a bare name: try the asset's own name
    return p if os.path.isfile(p) else None


def check_scripts(text: str, page: str, assets: str, fails: list[str], info: dict) -> None:
    page_dir = os.path.dirname(os.path.abspath(page))
    for m in SCRIPT_RE.finditer(text):
        attrs, body = m.group(1), m.group(2)
        stype = (attr(attrs, "type") or "").strip().lower()
        src_attr = attr(attrs, "src")
        if src_attr is None:
            info["inline"] += 1
            k = info["inline"]
            check_js(body, stype, lambda n, k=k: f"line {n}: inline <script> #{k}", line_of(text, m.start(2)), fails)
            if "sendToClaude" in body:
                info["submit"] = "inline"
            if "data-q=" in body:
                info["dynamic_q"] = True
            continue
        for b in BAD_RE.finditer(body):  # body of a src script is ignored by browsers, but flag stray chars
            fails.append(f"FAIL line {line_of(text, m.start(2) + b.start())}: raw U+{ord(b.group()):04X} in <script>")
        src = src_attr.strip()
        if not src or REMOTE_RE.match(src):
            continue
        path = resolve_src(src, page_dir, assets)
        if not path:
            fails.append(f"FAIL line {line_of(text, m.start())}: <script src=\"{src}\"> not found next to the page "
                         f"or in {assets}; it will 404 unless published in the `files` map")
            continue
        info["local"].append(path)
        if os.path.basename(path) == SUBMIT_JS:
            info["submit"] = path
            canonical = os.path.join(assets, SUBMIT_JS)
            if os.path.isfile(canonical) and os.path.abspath(path) != os.path.abspath(canonical):
                try:
                    local_b = open(path, "rb").read().replace(b"\r\n", b"\n")
                    canon_b = open(canonical, "rb").read().replace(b"\r\n", b"\n")
                    if local_b != canon_b:
                        fails.append(f"FAIL: local {path} differs from shared {canonical}: copy the shared "
                                     f"{SUBMIT_JS} or delete the stale local copy")
                except OSError:
                    pass
        try:
            with open(path, "rb") as f:
                js = f.read().decode("utf-8")
        except (OSError, UnicodeDecodeError) as e:
            fails.append(f"FAIL: cannot read {path} as UTF-8 ({e})")
            continue
        base = os.path.basename(path)
        check_js(js, stype, lambda n, base=base: f"{base} line {n}:", 1, fails)


class Boxes(HTMLParser):
    """Track textarea[data-q] and which .box.q / .part div each sits in."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[dict] = []  # open divs: {"box": bool, "part": bool, "loose": int, "line": int}
        self.qs: list[tuple[str, int]] = []
        self.warns: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "div":
            cls = (a.get("class") or "").split()
            self.stack.append({"box": "box" in cls and "q" in cls, "part": "part" in cls, "loose": 0,
                               "line": self.getpos()[0]})
        elif tag == "textarea" and "data-q" in a:
            self.qs.append((a["data-q"] or "", self.getpos()[0]))
            for d in reversed(self.stack):
                if d["part"]:
                    break
                if d["box"]:
                    d["loose"] += 1
                    break

    def handle_endtag(self, tag):
        if tag == "div" and self.stack:
            d = self.stack.pop()
            if d["box"] and d["loose"] > 1:
                self.warns.append(f"WARN line {d['line']}: .box.q holds {d['loose']} textareas outside "
                                  '<div class="part"> (one box, several sub-questions)')


# f153 (owner, 2026-12-10, after a question that was a 40th root, a logit and two linear equations: "not sure what
# i'm supposed to take out of Q3 other than do arithmetic", "or at least, make the point clear"): every question
# box says on the page what answering it is for.
BOXQ_RE = re.compile(r"""(?is)<div\b[^>]*\bclass\s*=\s*["'](?=[^"']*(?<![\w-])box(?![\w-]))(?=[^"']*(?<![\w-])q(?![\w-]))[^"']*["'][^>]*>""")
POINT_RE = re.compile(r"""(?is)<([a-z][\w-]*)\b[^>]*\bclass\s*=\s*["'][^"']*(?<![\w-])point(?![\w-])[^"']*["'][^>]*>(.*?)</\1\s*>""")
QBOX_RE = re.compile(r"""(?is)<textarea\b([^>]*\bdata-q\s*=\s*(?:"([^"]*)"|'([^']*)')[^>]*)>""")


def answered_labels(path: str) -> set[str]:
    """data-q labels that already carry a verdict in the page's local verdict file (serve_page.py): closed boxes."""
    vfile = os.path.splitext(path)[0] + ".verdicts.json"
    try:
        with open(vfile, encoding="utf-8") as f:
            docs = json.load(f)
    except (OSError, ValueError):
        return set()
    return {str(d.get("q", "")).strip() for d in docs.values()
            if isinstance(d, dict) and d.get("verdict") in ("right", "partial", "wrong", "answer", "noted")}


def _skip_point_or_order(q: str, attrs: str, answered: set[str]) -> bool:
    return bool(
        not q
        or re.match(r"(?i)(ask\s*:|review\b|r\d{3,}\b)", q)
        or re.search(r"(?i)\bdata-no-point\b", attrs)
        or re.search(r"""(?i)\bdata-kind\s*=\s*["']?(?:recollection|roleplay|retake|log)\b""", attrs)
        or q in answered
    )


def point_findings(visible: str, text: str, answered: set[str]) -> list[str]:
    """A FAIL per open question box with no point line between the start of its box and its answer box. Not asked
    of Ask boxes, due reviews (the point of a recall prompt is the recall), boxes marked data-no-point (a drill or
    vocabulary item), practical recollection/roleplay/retake/log boxes, and boxes that already have their verdict."""
    out = []
    for m in QBOX_RE.finditer(visible):
        q = (m.group(2) or m.group(3) or "").strip()
        if _skip_point_or_order(q, m.group(1), answered):
            continue
        opens = [o.start() for o in BOXQ_RE.finditer(visible, 0, m.start())]
        span = visible[opens[-1] if opens else max(0, m.start() - 3000):m.start()]
        if not any(len(re.sub(r"(?s)<[^>]*>", " ", pm.group(2)).split()) >= 3 for pm in POINT_RE.finditer(span)):
            out.append(f"FAIL line {line_of(visible, m.start())}: question box \"{q}\" does not state its point: one line "
                       "above the stem, <p class=\"point\">Point: ...</p>, saying what the learner is meant to take "
                       "from answering it, without giving the answer away (a recall-only drill item: data-no-point on "
                       "its textarea)")
    return out


# f157 (owner, 2026-12-10, on a stem that opened with the unit and "you may choose" and asked last: "X1 is
# formulated in a crappy way - the 'you may choose' etc should come after the ask"): in a stem of more than a
# sentence or two the ask comes first (what to produce and by what standard), then the target or definition, then
# the givens and the freedoms. This reads the order only; whether the question is a good one is the reader's job.
STEM_ORDER_WORDS = 40
ORDER_LEVEL = "WARN"
ASK_VERBS = ("give|state|write|describe|name|find|show|prove|derive|compute|calculate|explain|choose|pick|rank|order|"
             "decide|say|tell|sketch|draw|mark|list|predict|compare|construct|make|build|identify|estimate|determine|"
             "complete|fill in|match|classify|sort|label|translate|answer|play|sing|record|read|restate|check|test")
ASK_RE = re.compile(r"(?i)(?:^|[,:;]\s+|\bthen\s+|\band\s+)(?:" + ASK_VERBS + r")\b|\btrue or false\b|\?\s*$")
PART_DONE_RE = re.compile(r"""(?is)<div\b[^>]*\bclass\s*=\s*["'][^"']*(?<![\w-])part(?![\w-])[^"']*["'][^>]*>(?:(?!<div\b).)*?</textarea\s*>\s*</div\s*>""")


def stem_sentences(span: str) -> list[str]:
    """The stem a learner reads for one answer box, as sentences: the box from its start to the answer box, without
    the parts that came before it, its kind label, its Point line and its markup; formulas count as one word."""
    span = PART_DONE_RE.sub(" ", span)
    span = POINT_RE.sub(" ", span)
    span = re.sub(r"""(?is)<span\b[^>]*\bclass\s*=\s*["'][^"']*\bkind\b[^"']*["'][^>]*>.*?</span\s*>""", " ", span)
    span = re.sub(r"(?s)\\\(.*?\\\)|\\\[.*?\\\]", " M ", span)
    span = re.sub(r"(?is)</(p|li|div|h[1-6])\s*>", ". ", span)
    text = " ".join(html_unescape(re.sub(r"(?s)<[^>]*>", " ", span)).split())
    text = re.sub(r"\s+([.,;:?!])", r"\1", re.sub(r"([.?!:;,])(\s*\.)+", r"\1", text))
    sents = [x.strip() for x in re.split(r"(?<=[.?!])\s+", text) if re.search(r"\w", x)]
    return [re.sub(r"^\(?[a-z0-9]{1,2}\)\s*", "", x) for x in sents]


def order_findings(visible: str, text: str, answered: set[str]) -> list[str]:
    """One line per open question box whose stem runs past STEM_ORDER_WORDS words and whose first sentence holds no
    ask (an imperative, 'true or false', or a question). Ask and review boxes, data-no-point drill items and boxes
    already answered are left alone."""
    out = []
    for m in QBOX_RE.finditer(visible):
        q = (m.group(2) or m.group(3) or "").strip()
        if _skip_point_or_order(q, m.group(1), answered):
            continue
        opens = [o.start() for o in BOXQ_RE.finditer(visible, 0, m.start())]
        if not opens:
            continue
        sents = stem_sentences(visible[opens[-1]:m.start()])
        if not sents or sum(len(x.split()) for x in sents) <= STEM_ORDER_WORDS or ASK_RE.search(sents[0]):
            continue
        at = next((i for i, x in enumerate(sents) if ASK_RE.search(x)), None)
        where = f"its ask comes in sentence {at + 1} of {len(sents)}" if at is not None else "no sentence of it reads as an ask"
        out.append(f"{ORDER_LEVEL} line {line_of(visible, m.start())}: question box \"{q}\" opens with setup (\"{sents[0][:70]}\"); "
                   f"{where}. In a stem this long the ask comes first (what to produce and by what standard), then the "
                   "target or definition, then the givens and what may be chosen")
    return out


# f160 (owner, 2026-12-10, on a session page that still carried the two parts finished three weeks earlier, folded at
# the bottom with their answer boxes: "why is part 1 still on the stateful nets btw? shouldn't it be a different
# documents? this is from a while before"): a session page carries that session's material only. What a fold of
# earlier material looks like to a script: a <details> whose summary says so and which holds answer boxes.
EARLIER_FOLD_RE = re.compile(r"(?is)<details\b[^>]*>\s*<summary\b[^>]*>(.*?)</summary\s*>(.*?)</details\s*>")
EARLIER_WORDS_RE = re.compile(r"(?i)\b(reference\s*:\s*parts?\b|done (?:on|earlier|before|last)\b|(?:earlier|previous|last) "
                              r"(?:session|sitting)\b|nothing new\b|already (?:done|answered|covered)\b)")


GIVEN_P_RE = re.compile(r"(?is)<p\b[^>]*>\s*(?:<[^>]+>\s*)*Given\s*:(.*?)</p\s*>")
CHECKIN_KIND_RE = re.compile(r"(?i)\b(?:quick\s*check|check-in)\b")
GIVEN_CHECKIN_WORDS = 35


def given_bloat_findings(visible: str, answered: set[str]) -> list[str]:
    """WARN when an open quick-check / check-in box carries a bloated Given: paragraph (>35 words), which re-dumps
    formulas and worked numbers from the explanation block directly above and turns the check-in into a read-off (f161)."""
    out = []
    for m in QBOX_RE.finditer(visible):
        q = (m.group(2) or m.group(3) or "").strip()
        if not q or q in answered or re.match(r"(?i)(ask\s*:|review\b|r\d{3,}\b)", q):
            continue
        opens = [o.start() for o in BOXQ_RE.finditer(visible, 0, m.start())]
        if not opens:
            continue
        box_open_end = visible.find(">", opens[-1])
        box_tag = visible[opens[-1]:box_open_end + 1] if box_open_end > opens[-1] else ""
        span = visible[opens[-1]:m.start()]
        is_checkin = (
            bool(re.search(r"""(?i)\bdata-kind\s*=\s*["']?checkin\b""", box_tag + " " + m.group(1)))
            or bool(CHECKIN_KIND_RE.search(span[:400]))
            or bool(re.search(r"(?i)\bcheck\b", q))
        )
        if not is_checkin:
            continue
        for gm in GIVEN_P_RE.finditer(span):
            body = " ".join(html_unescape(re.sub(r"(?s)<[^>]*>", " ", gm.group(1))).split())
            wc = len(body.split())
            if wc > GIVEN_CHECKIN_WORDS:
                out.append(f"WARN line {line_of(visible, opens[-1] + gm.start())}: check-in \"{q}\" carries a {wc}-word "
                           "Given: paragraph: adjacent check-ins may rely directly on the explanation block above "
                           "([above]) without re-dumping its formulas or worked totals (f161)")
    return out


def earlier_findings(visible: str) -> list[str]:
    """A FAIL per fold that announces earlier, finished material and still holds answer boxes."""
    out = []
    for m in EARLIER_FOLD_RE.finditer(visible):
        summary = " ".join(re.sub(r"(?s)<[^>]*>", " ", m.group(1)).split())
        boxes = len(re.findall(r"(?is)<textarea\b[^>]*\bdata-q\s*=", m.group(2)))
        if boxes and EARLIER_WORDS_RE.search(summary):
            out.append(f"FAIL line {line_of(visible, m.start())}: the fold \"{summary[:70]}\" keeps {boxes} answer box(es) of "
                       "material finished earlier on this session page: move it to its own page beside this one (with "
                       "its verdicts) and leave one line saying what this page uses from it, with the link (pages.md)")
    return out


def check(path: str, assets: str = DEFAULT_ASSETS, review: bool = False, evidence: str | None = None) -> int:
    with open(path, "rb") as f:
        raw = f.read()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        print(f"FAIL: {path} is not valid UTF-8 ({e})")
        return 1
    fails: list[str] = []
    info: dict = {"inline": 0, "local": [], "submit": None, "dynamic_q": False}
    check_scripts(text, path, assets, fails, info)
    # Raw C0 control characters anywhere (2026-11-14: a Bash heredoc turned a Python "\\rho" into "\r" + "ho",
    # leaving a lone CR inside page math). Tab, LF and CRLF line ends are fine.
    for m in re.finditer(r"[\x00-\x08\x0b\x0c\x0e-\x1f]|\r(?!\n)", text):
        fails.append(f"FAIL line {line_of(text, m.start())}: raw control character U+{ord(m.group()):04X} in the page "
                     "(a mangled backslash escape such as \\r or \\b?)")
    # f081/f083 (owner, 2026-11-14): verdicts are shown on the page under the box; a page that sends the owner to a
    # comment thread for the reply sends them somewhere they do not look.
    visible = re.sub(r"(?is)<(script|style)\b.*?</\1\s*>|<!--.*?-->", lambda m: chr(10) * m.group(0).count(chr(10)), text)
    for m in re.finditer(r"(?i)\b(?:comes?|arrives?|appears?)\s+(?:back\s+)?in\s+(?:this|that|the)\s+box(?:'s|’s)?\s+(?:comment\s+)?thread",
                         visible):
        fails.append(f"FAIL line {line_of(text, m.start())}: the page tells the owner the reply is in a comment thread "
                     f"(\"{m.group(0)}\"); verdicts appear under the box (SKILL.md, Checks go on a page)")
    fails.extend(point_findings(visible, text, answered_labels(path)))
    fails.extend(earlier_findings(visible))
    order = order_findings(visible, text, answered_labels(path))
    fails.extend(x for x in order if x.startswith("FAIL"))
    p = Boxes()
    p.feed(text)
    p.close()
    seen: dict[str, int] = {}
    for q, ln in p.qs:
        if q in seen:
            fails.append(f"FAIL line {ln}: duplicate data-q=\"{q}\" (first at line {seen[q]})")
        else:
            seen[q] = ln
    if (p.qs or info["dynamic_q"]) and not info["submit"]:
        fails.append(f"FAIL: page has textarea[data-q] but loads no submit mechanism (<script src=\"{SUBMIT_JS}\"> "
                     "or an inline sendToClaude); answers would have no Submit to tutor")
    if not p.qs and not info["dynamic_q"]:
        p.warns.append("WARN: no textarea[data-q] on the page")
    p.warns.extend(x for x in order if x.startswith("WARN"))
    p.warns.extend(given_bloat_findings(visible, answered_labels(path)))
    for line in fails + p.warns:
        print(line)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import check_explanations  # sibling: explanation markup, and the factual audit with --review

    erc = check_explanations.review(path, evidence=evidence) if review else check_explanations.check(path)[0]
    if erc:
        fails.append("FAIL: explanation checks (above)")
    status = "FAIL" if fails else "OK"
    qs = f"{len(p.qs)} textarea[data-q]" + (" + script-rendered" if info["dynamic_q"] else "")
    sub = info["submit"]
    sub_s = "none" if not sub else ("inline" if sub == "inline" else os.path.basename(sub))
    print(f"{status}: {path}: {info['inline']} inline script(s), {len(info['local'])} local src script(s), {qs}, "
          f"submit: {sub_s}, {len(fails)} failure(s), {len(p.warns)} warning(s)")
    for lp in info["local"]:
        print(f"  publish with files: {{\"{os.path.basename(lp)}\": \"{lp.replace(os.sep, '/')}\"}}")
    return 1 if fails else 0


SUBMIT_STUB = "window.TutorSubmit = { send: function () { return Promise.resolve({}); } };" + chr(10)
CLEAN_JS = ("var clean = function (x) { return x.replace(/[" + BSL + "u2028" + BSL + "u2029" + BSL + "u200B-"
            + BSL + "u200F" + BSL + "uFEFF]+/g, ' '); };")
GOOD = ("<!doctype html><html><body>" + chr(10)
        + '<div class="box q"><p class="point">Point: what the weight does to the state.</p><p>Q1</p>' + chr(10)
        + '  <div class="part"><p><strong>(a)</strong> Set w to 1.5. How does the state move, and why?</p><ul>'
        + "<li>What does the cell still know? What has it lost?</li></ul>"
        + '<textarea data-q="Q1a"></textarea></div>' + chr(10)
        + '  <div class="part"><textarea data-q="Q1b"></textarea></div>' + chr(10)
        + "</div>" + chr(10)
        + '<div class="box q"><div class="part"><p class="point">Point: the recursion in one line.</p>'
        + '<textarea data-q="Q2"></textarea></div></div>' + chr(10)
        + '<div class="box q"><span class="kind">X1</span><div class="part"><p class="point">Point: what one gate can store.</p>'
        + "<p>Give a pair of gate values that makes the state equal the count on every sequence, or prove that no pair does.</p>"
        + "<p>Target: the count is zero on an event day and one more than the day before on any other day of the sequence.</p>"
        + "<p>What you may choose at every step: any keep fraction between zero and one and any new content between minus one and one.</p>"
        + '<textarea data-q="X1"></textarea></div></div>' + chr(10)
        + '<div class="box q"><div class="part"><textarea data-q="Review r001"></textarea></div><div class="part">'
        + '<textarea data-q="V1" data-no-point></textarea></div><div class="part"><textarea data-q="Done1"></textarea>'
        + '</div></div><div class="box ask"><textarea data-q="Ask: E1"></textarea></div>' + chr(10)
        + "<script src=\"https://cdn.jsdelivr.net/npm/mathjax@3.2.2/es5/tex-svg.js\"></script>" + chr(10)
        + "<script>" + CLEAN_JS + "</script>" + chr(10)
        + "<script src=\"" + SUBMIT_JS + "\" data-drafts=\"off\"></script>" + chr(10)
        + "</body></html>" + chr(10))
BAD = ("<!doctype html><html><body>" + chr(10)
       + '<div class="box q"><div class="part"><p><strong>(a)</strong> Replace tanh by the identity. Derive the slopes. '
       + "Can another linear layer make it nonlinear? What happens to the parameters? And why?</p>"
       + '<textarea data-q="Q0"></textarea></div></div>' + chr(10)
       + '<div class="box q"><div class="part"><p class="point">Point: what one gate can store.</p>'
       + "<p>One unit with a scalar state and a keep fraction between zero and one. At every step you may choose any keep "
       + "fraction and any new content between minus one and one, as functions of the event flag and the old state.</p>"
       + "<p>Target: the count is zero on an event day and one more than the day before otherwise.</p>"
       + "<p>Give a pair that makes the state equal the count, or prove that no pair does.</p>"
       + '<textarea data-q="X9"></textarea></div></div>' + chr(10)
       + '<details class="ref"><summary>Reference: parts 1 and 2 (done on 15 Nov, nothing new)</summary>'
       + '<div class="box q"><div class="part"><p class="point">Point: an old one, kept here.</p><p>Why the gap?</p>'
       + '<textarea data-q="Q7"></textarea></div></div></details>' + chr(10)
       + '<div class="box q"><p>Q1 (a) and (b). The verdict comes back in that box\'s thread.</p>' + chr(10)
       + '  <textarea data-q="Q1"></textarea>' + chr(10)
       + '  <textarea data-q="Q1"></textarea>' + chr(10)
       + "</div>" + chr(10)
       + "<script>var clean = function (x) { return x.replace(/[" + chr(0x2028) + chr(0x2029) + "]+/g, ' '); };</script>"
       + chr(10)
       + "<script>var ok = 1;" + chr(0x200B) + "</script>" + chr(10)
       + "<script src=\"missing.js\"></script>" + chr(10)
       + "<script src=\"broken.js\"></script>" + chr(10)
       + "</body></html>" + chr(10))
NOSUBMIT = ('<!doctype html><html><body><div class="box q"><textarea data-q="Q1"></textarea></div>'
            "<script>var x = `<textarea data-q=\"r1\">`;</script></body></html>" + chr(10))


def selftest() -> int:
    import contextlib
    import io

    d = tempfile.mkdtemp(prefix="check_page_selftest_")
    assets = os.path.join(d, "assets")
    os.makedirs(assets)
    try:
        with open(os.path.join(assets, SUBMIT_JS), "w", encoding="utf-8", newline="") as f:
            f.write(SUBMIT_STUB)
        with open(os.path.join(d, "broken.js"), "w", encoding="utf-8", newline="") as f:
            f.write("var y = (;" + chr(10) + "var z = '" + chr(0x2028) + "';" + chr(10))
        results = {}
        with open(os.path.join(d, "good.verdicts.json"), "w", encoding="utf-8") as f:
            json.dump({"done1": {"q": "Done1", "verdict": "right", "text": "x"}}, f)  # an answered box is closed
        for name, html in (("good", GOOD), ("bad", BAD), ("nosubmit", NOSUBMIT)):
            p = os.path.join(d, name + ".html")
            with open(p, "w", encoding="utf-8", newline="") as f:
                f.write(html)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = check(p, assets)
            results[name] = (rc, buf.getvalue())
        ok = True
        rc, out = results["good"]
        if rc != 0 or "FAIL" in out or "WARN" in out or "submit: " + SUBMIT_JS not in out:
            ok = False
            print("selftest: good page should pass cleanly with the shared submit script:" + chr(10) + out)
        rc, out = results["bad"]
        expect = ["U+2028", "U+2029", "U+200B", "does not parse", "duplicate data-q", "outside <div class=\"part\">",
                  "missing.js\"> not found", "broken.js line 1: does not parse", "broken.js line 2: raw U+2028",
                  "loads no submit mechanism", "the reply is in a comment thread",
                  'question box "Q0" does not state its point', 'question box "Q1" does not state its point',
                  'question box "X9" opens with setup', "its ask comes in sentence 4 of 4",
                  'the fold "Reference: parts 1 and 2 (done on 15 Nov, nothing new)" keeps 1 answer box(es)']
        missing = [e for e in expect if e not in out]
        if "question Q0" in out:
            missing.append("(question wording must not be linted: 'question Q0' was reported)")
        if rc == 0 or missing:
            ok = False
            print(f"selftest: bad page rc={rc}, missing findings {missing}:" + chr(10) + out)
        rc, out = results["nosubmit"]
        if rc == 0 or "loads no submit mechanism" not in out or "script-rendered" not in out:
            ok = False
            print("selftest: page without a submit script should fail:" + chr(10) + out)
        # Stale per-folder submit-to-tutor.js fails, and bloated check-in Given: warns (f167, f161).
        stale_dir = os.path.join(d, "stale")
        os.makedirs(stale_dir)
        with open(os.path.join(stale_dir, SUBMIT_JS), "w", encoding="utf-8", newline="") as f:
            f.write("// outdated copy" + chr(10))
        stale_html = (
            '<!doctype html><html><body><div class="box q" data-kind="checkin"><span class="kind">Quick check · A1</span>'
            '<div class="part"><p class="point">Point: spot the sign flip.</p><p>Which sign flips?</p>'
            '<p class="src">Given: ' + ("word " * 40) + '</p><textarea data-q="A1"></textarea></div></div>'
            '<script src="submit-to-tutor.js" data-drafts="off"></script></body></html>' + chr(10)
        )
        sp = os.path.join(stale_dir, "stale.html")
        with open(sp, "w", encoding="utf-8", newline="") as f:
            f.write(stale_html)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            src_rc = check(sp, assets)
        sout = buf.getvalue()
        if src_rc == 0 or "differs from shared" not in sout or 'check-in "A1" carries a 40-word Given:' not in sout:
            ok = False
            print("selftest: stale local submit-to-tutor.js / bloated check-in Given failed:" + chr(10) + sout)
        print("selftest: OK" if ok else "selftest: FAILED")
        return 0 if ok else 1
    finally:
        shutil.rmtree(d, ignore_errors=True)


def main(argv: list[str]) -> int:
    if argv == ["--selftest"]:
        return selftest()
    assets = DEFAULT_ASSETS
    args = list(argv)
    review = "--review" in args
    if review:
        args.remove("--review")
    evidence = None
    if "--assets" in args:
        i = args.index("--assets")
        if i + 1 >= len(args):
            print(USAGE)
            return 2
        assets = args[i + 1]
        del args[i:i + 2]
    if "--evidence" in args:
        i = args.index("--evidence")
        if not review or i + 1 >= len(args):
            print(USAGE)
            return 2
        evidence = args[i + 1]
        del args[i:i + 2]
    if len(args) != 1 or args[0].startswith("-"):
        print("Pre-publish check for a learn study page.")
        print(USAGE)
        return 2
    return check(args[0], assets, review, evidence)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
