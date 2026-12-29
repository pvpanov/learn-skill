"""Headless check: select-anywhere margin comments in learn's submit-to-tutor.js.
Run 1: select text in a plain <p> (no data-explain), expect the Comment chip; click it, expect a composer quoting
the selection; store a note for that block id in localStorage. Run 2 (same profile): expect the note's card to
render beside that same <p> after a reload."""
import json, re, shutil, subprocess, sys, tempfile
from pathlib import Path

ASSET = Path("<this skill>/assets/submit-to-tutor.js")
EXE = "C:/Program Files/Google/Chrome/Application/chrome.exe"
PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>cmt-test</title></head><body>
<div style="max-width:40rem;margin:0 auto"><h2>Heading here</h2>
<p id="target">The quick brown fox jumps over the lazy dog near the river bank.</p>
<ul><li id="li1"><p>List item text with an inner paragraph.</p></li></ul></div>
<script src="submit-to-tutor.js" data-drafts="cmt-test"></script>
<script>
setTimeout(function(){
  var out = {};
  var mode = location.hash.slice(1);
  if (mode === 'one') {
    var p = document.getElementById('target'), t = p.firstChild, r = document.createRange();
    r.setStart(t, 4); r.setEnd(t, 19);
    var s = getSelection(); s.removeAllRanges(); s.addRange(r);
    document.dispatchEvent(new MouseEvent('mouseup', {bubbles: true}));
    setTimeout(function(){
      var chip = document.querySelector('.tutor-cmt-chip');
      out.chip = !!chip && chip.style.display !== 'none';
      if (chip) chip.click();
      var box = document.querySelector('#target .tutor-cmt-compose');
      out.composer = !!box; out.quote = box ? box.textContent.slice(0, 40) : '';
      out.id = p.getAttribute('data-comment');
      // li with an inner <p>: the block is the li
      var ip = document.querySelector('#li1 p').firstChild, r2 = document.createRange();
      r2.setStart(ip, 0); r2.setEnd(ip, 9); s.removeAllRanges(); s.addRange(r2);
      document.dispatchEvent(new MouseEvent('mouseup', {bubbles: true}));
      setTimeout(function(){
        out.liId = document.getElementById('li1').getAttribute('data-comment');
        localStorage.setItem('tutor-comments:cmt-test', JSON.stringify([{q: 'Comment: ' + out.id + ' #1', block: out.id,
          quote: 'quick brown fox', frac: 0, text: 'stored note', at: '2026-12-19T10:00:00', parent: ''}]));
        document.body.insertAdjacentHTML('beforeend', '<pre id="R">' + JSON.stringify(out) + '</pre>');
      }, 50);
    }, 50);
  } else {
    setTimeout(function(){
      var p = document.getElementById('target');
      out.id = p.getAttribute('data-comment');
      out.card = !!p.querySelector('.tutor-cmt');
      out.cardText = out.card ? p.querySelector('.tutor-cmt').textContent.slice(0, 60) : '';
      out.orphans = Array.prototype.some.call(document.querySelectorAll('.tutor-cmt'), function (c) { return c.textContent.indexOf('earlier version') >= 0; });
      document.body.insertAdjacentHTML('beforeend', '<pre id="R">' + JSON.stringify(out) + '</pre>');
    }, 300);
  }
}, 300);
</script></body></html>"""


def run(t: Path, frag: str) -> dict:
    url = (t / "page.html").as_uri() + "#" + frag
    r = subprocess.run([EXE, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                        f"--user-data-dir={t / 'profile'}", "--allow-file-access-from-files", "--window-size=1440,900",
                        "--virtual-time-budget=5000", "--dump-dom", url],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
    ms = re.findall(r"<pre id=\"R\">(\{.*?)</pre>", r.stdout, re.S); m = ms[-1] if ms else None
    if not m:
        return {"error": (r.stderr or "")[-400:]}
    return json.loads(m.replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&"))


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    t = Path(tmp)
    shutil.copy(ASSET, t / "submit-to-tutor.js")
    (t / "page.html").write_text(PAGE, encoding="utf-8")
    one = run(t, "one")
    two = run(t, "two")
print(json.dumps({"one": one, "two": two}, indent=1))
ok = (one.get("chip") and one.get("composer") and "quick brown fox" in one.get("quote", "")
      and str(one.get("id", "")).startswith("text-") and str(one.get("liId", "")).startswith("text-")
      and two.get("card") and two.get("id") == one.get("id") and "stored note" in two.get("cardText", "")
      and not two.get("orphans"))
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
