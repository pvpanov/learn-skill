#!/usr/bin/env python3
"""Headless render check for a learn study page (stdlib + a local Chrome or Edge).

    python render_check.py <page.html>      # exit 0 ok, 1 FAIL, 2 cannot run (no browser): the gate fails then too
    python render_check.py --selftest

Loads the page in headless Chrome with a fake `window.claude` (comments + an empty db), its local
`<script src>` files copied beside it (from the page folder, else the skill's assets/), and reports:
  - every rendered textarea[data-q] was wired by submit-to-tutor.js and has one "Submit to tutor" button;
  - no uncaught script error or unhandled rejection;
  - every <figure> inside a data-explain block draws something: its svg/img/canvas renders at least 120x40 px
    (folds are opened first), an svg has marks, an img loaded (f074: explanations need figures that show);
  - a page whose static HTML has answer boxes renders at least one.
A db-driven page (items come from the artifact db) renders no items under the empty stub; that is not a FAIL.

Why: 2026-11-09 a raw U+2028 in the tabpfn page's regex killed its script, so no Submit button rendered, and
nobody noticed for a day; the owner's slot went on fixing it (f052, f056). `learn.py ready-check` runs this.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
BROWSERS = [os.environ.get("LEARN_CHROME", ""), "C:/Program Files/Google/Chrome/Application/chrome.exe",
            "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
            "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", shutil.which("chrome") or "",
            shutil.which("google-chrome") or "", shutil.which("chromium") or ""]

STUB = """<script>
window.__errors = [];
window.addEventListener('error', function (e) { window.__errors.push(String(e.message || e)); });
window.addEventListener('unhandledrejection', function (e) { window.__errors.push('rejection: ' + String(e.reason)); });
(function () {
  function snap() { return { metadata: { fromCache: false }, docs: [], size: 0, empty: true, forEach: function () {} }; }
  var coll = { onSnapshot: function (cb) { setTimeout(function () { cb(snap()); }, 5); return function () {}; },
               get: function () { return Promise.resolve(snap()); }, where: function () { return coll; },
               orderBy: function () { return coll; }, limit: function () { return coll; } };
  // The "verdicts" collection holds one verdict, for the page's first answer box: the shared script must show it
  // under that box (f081: a verdict that lives only in a comment thread is invisible to the owner).
  function vsnap() {
    var t = document.querySelector('textarea[data-q]');
    var docs = t ? [{ id: 'v', exists: true, data: function () {
      return { q: t.getAttribute('data-q'), text: 'RENDER_CHECK verdict', at: '2026-01-01T00:00:00Z' }; } }] : [];
    return { metadata: { fromCache: false }, docs: docs, size: docs.length, empty: !docs.length, forEach: function (f) { docs.forEach(f); } };
  }
  var vcoll = { onSnapshot: function (cb) { setTimeout(function () { cb(vsnap()); }, 400); return function () {}; },
                get: function () { return Promise.resolve(vsnap()); } };
  var db = { collection: function (name) { return name === 'verdicts' ? vcoll : coll; },
             doc: function () { return { update: function () { return Promise.resolve(); }, set: function () { return Promise.resolve(); },
                                         get: function () { return Promise.resolve({ exists: false, data: function () { return null; } }); },
                                         onSnapshot: function (cb) { return function () {}; } }; } };
  var comments = { anchorFor: function (el) { return Promise.resolve({ path: el.id || el.tagName, x: 1, y: 1 }); },
                   sendToClaude: function () { return Promise.resolve({ threadId: 't', commentId: 'c' }); },
                   list: function () { return Promise.resolve([]); } };
  window.claude = { use: function (name) { return Promise.resolve(name === 'comments' ? comments : name === 'db' ? db : {}); } };
})();
</script>"""

DRIVER = """<script>
setTimeout(function () {
  var boxes = Array.prototype.slice.call(document.querySelectorAll('textarea[data-q]'));
  // Figures in explanation blocks must actually draw something (f074): open folds, then measure.
  Array.prototype.forEach.call(document.querySelectorAll('details'), function (d) { d.open = true; });
  var figs = Array.prototype.slice.call(document.querySelectorAll('[data-explain] figure'));
  var blank = [];
  figs.forEach(function (f, i) {
    var blk = f.closest('[data-explain]').getAttribute('data-explain') + ' figure ' + (i + 1);
    var g = f.querySelector('svg, img, canvas');
    if (!g) { if (!f.querySelector('table')) blank.push(blk + ': nothing drawn'); return; }
    var r = g.getBoundingClientRect();
    if (r.width < 120 || r.height < 40) blank.push(blk + ': renders ' + Math.round(r.width) + 'x' + Math.round(r.height) + ' px');
    else if (g.tagName.toLowerCase() === 'img' && (!g.complete || !g.naturalWidth)) blank.push(blk + ': image did not load (' + g.getAttribute('src') + ')');
    else if (g.tagName.toLowerCase() === 'svg' && g.querySelectorAll('path, line, polyline, polygon, rect, circle, ellipse, text, image, use').length < 2) blank.push(blk + ': svg has no marks');
  });
  var wantHints = boxes.filter(function (t) {
    var q = t.getAttribute('data-q') || '';
    return !(t.closest && t.closest('.ask')) && !/^Ask[ ]*:/i.test(q) && !t.hasAttribute('data-no-hint');
  }).length;
  var out = { boxes: boxes.length, buttons: document.querySelectorAll('button.tutor-submit').length,
              hints: document.querySelectorAll('button.tutor-hint').length, wantHints: wantHints,
              figs: figs.length, blank: blank,
              verdicts: Array.prototype.filter.call(document.querySelectorAll('.tutor-verdict'), function (v) {
                return !v.hidden && /RENDER_CHECK verdict/.test(v.textContent); }).length,
              unwired: boxes.filter(function (t) { return !t.__tutorWired; }).map(function (t) { return t.getAttribute('data-q'); }),
              other: Array.prototype.filter.call(document.querySelectorAll('button'), function (b) {
                return !b.classList.contains('tutor-submit') && /submit/i.test(b.textContent); }).length,
              errors: window.__errors };
  var pre = document.createElement('pre'); pre.id = 'RENDER_RESULT'; pre.textContent = JSON.stringify(out);
  document.body.appendChild(pre);
}, 2500);
</script>"""


def browser() -> str | None:
    return next((b for b in BROWSERS if b and Path(b).exists()), None)


def static_boxes(html: str) -> int:
    no_script = re.sub(r"(?is)<script\b.*?</script>", "", html)
    return len(re.findall(r"(?is)<textarea\b[^>]*\bdata-q=", no_script))


def render(page: Path) -> tuple[int, str]:
    exe = browser()
    if not exe:
        return 2, "no Chrome/Edge found (set LEARN_CHROME): the render check cannot run, so the gate fails"
    html = page.read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        t = Path(tmp)
        for src in re.findall(r'(?is)<script\b[^>]*\bsrc="([^"]+)"', html):
            if re.match(r"(?i)^(https?:)?//|^data:", src):
                continue
            found = next((c for c in (page.parent / src, ASSETS / src) if c.exists()), None)
            if found is None:
                return 1, f"FAIL local script {src} not found beside the page or in assets/"
            (t / src).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(found, t / src)
        # <head> or <head attr=...>, never <header> (lea-3: the stub landed mid-body on the Dutch page)
        if re.search(r"(?i)<head(?=[\s>])[^>]*>", html):
            doc = re.sub(r"(?i)(<head(?=[\s>])[^>]*>)", lambda m: m.group(1) + STUB, html, count=1)
        else:
            doc = '<!doctype html><html><head><meta charset="utf-8">' + STUB + "</head><body>" + html + "</body></html>"
        doc = re.sub(r"(?i)</body>", DRIVER + "</body>", doc, count=1) if re.search(r"(?i)</body>", doc) else doc + DRIVER
        out = t / "page.html"
        out.write_text(doc, encoding="utf-8")
        try:
            r = subprocess.run([exe, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                                f"--user-data-dir={t / 'profile'}", "--allow-file-access-from-files",
                                "--virtual-time-budget=6000", "--dump-dom", out.as_uri()],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
        except subprocess.TimeoutExpired:
            return 2, "browser timed out"
    m = re.search(r'<pre id="RENDER_RESULT">(.*?)</pre>', r.stdout, re.S)
    if not m:
        return 1, "FAIL page did not finish rendering (no result); stderr: " + (r.stderr or "")[-400:]
    raw = m.group(1).replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
    res = json.loads(raw)
    fails = []
    if res["errors"]:
        fails.append("script errors: " + "; ".join(res["errors"][:3]))
    if res["unwired"]:
        fails.append("boxes not wired by the shared submit-to-tutor.js: " + ", ".join(map(str, res["unwired"][:8]))
                     + (f" (the page has {res['other']} Submit buttons of its own: a per-page copy, which SKILL.md bans)"
                        if res.get("other") else ""))
    if res["buttons"] != res["boxes"]:
        fails.append(f"{res['boxes']} answer boxes but {res['buttons']} Submit buttons")
    if res.get("hints") != res.get("wantHints"):
        fails.append(f"{res.get('wantHints')} question/review boxes need a Hint button but {res.get('hints')} rendered")
    if static_boxes(html) and not res["boxes"]:
        fails.append("the HTML has answer boxes but none rendered")
    if res.get("blank"):
        fails.append("figures that draw nothing: " + "; ".join(map(str, res["blank"][:6])))
    if static_boxes(html) and res["boxes"] and not res.get("verdicts"):
        fails.append("a verdict in the page db (collection 'verdicts') is not shown under its answer box: the page "
                     "needs the current shared submit-to-tutor.js, so the owner sees verdicts on the page itself")
    summary = (f"{res['boxes']} answer boxes, {res['buttons']} Submit buttons, {len(res['errors'])} script errors, "
               f"{res.get('figs', 0)} explanation figure(s) drawn")
    return (1, "FAIL " + " | ".join(fails) + f" ({summary})") if fails else (0, f"ok: {summary}")


def selftest() -> int:
    if not browser():
        print("selftest skipped: no browser")
        return 0
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        t = Path(tmp)
        shutil.copy(ASSETS / "submit-to-tutor.js", t / "submit-to-tutor.js")
        good = t / "good.html"
        good.write_text('<div class="box q"><p>Q</p><div class="part"><textarea data-q="a"></textarea></div>'
                        '<div class="part"><textarea data-q="b"></textarea></div></div>'
                        '<script src="submit-to-tutor.js"></script>', encoding="utf-8")
        code, msg = render(good)
        assert code == 0 and "2 answer boxes, 2 Submit" in msg, msg
        bad = t / "bad.html"  # the 2026-11-09 failure: the page's script dies, so the shared one never loads
        bad.write_text('<textarea data-q="a"></textarea><script>var x = ;</script>', encoding="utf-8")
        code, msg = render(bad)
        assert code == 1 and "FAIL" in msg, msg
        # Explanation figures: one drawn inside a closed fold passes; an empty svg and a missing image fail (f074).
        fig = ('<details><summary>fold</summary><div data-explain="S1"><figure><svg viewBox="0 0 400 120" '
               'style="width:100%"><rect width="200" height="60"/><text x="5" y="100">label</text></svg>'
               "<figcaption>c</figcaption></figure></div></details>")
        figs = t / "figs.html"
        figs.write_text(fig + '<div data-explain="S2"><figure><svg viewBox="0 0 400 120" style="width:100%"></svg>'
                        '</figure><figure><img src="missing.png" width="300" height="100"></figure></div>'
                        '<textarea data-q="a"></textarea><script src="submit-to-tutor.js"></script>', encoding="utf-8")
        code, msg = render(figs)
        assert code == 1 and "S2 figure 2: svg has no marks" in msg and "S2 figure 3: image did not load" in msg, msg
        assert "S1 figure" not in msg and "3 explanation figure(s)" in msg, msg
        figs.write_text(fig + '<textarea data-q="a"></textarea><script src="submit-to-tutor.js"></script>',
                        encoding="utf-8")
        code, msg = render(figs)
        assert code == 0 and "1 explanation figure(s) drawn" in msg, msg
    print("selftest ok")
    return 0


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if argv[:1] == ["--selftest"]:
        return selftest()
    if len(argv) != 1:
        print(__doc__)
        return 2
    code, msg = render(Path(argv[0]))
    print(f"render_check {argv[0]}: {msg}")
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
