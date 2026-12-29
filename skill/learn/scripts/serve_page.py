#!/usr/bin/env python3
"""Local HTTP study-page server, submission watcher and verdict writer for non-Claude harnesses (agy, Codex, pi).

When a learn study page is served from `127.0.0.1` outside a hosted Claude artifact, the shared `assets/submit-to-tutor.js`
automatically detects `/__tutor/state`, posts answers to `/__tutor/submit`, and listens to `/__tutor/events` (SSE + poll)
so inline verdicts appear directly under each answer box just as with `ArtifactData` on `claude.ai`.

Margin comments (pages with `data-comments="on"` on the script tag) arrive as submissions of kind `comment` with
q = "Comment: <block id> #<n>" (a follow-up: "<that q> /<k>"); the answer carries the quoted selection as
`[on: "..."]`. Reply with `verdict <page> --q "<that q>" --verdict answer --text "..."`: it shows under the note.

Prepared hints (owner, 2026-12-10, f159, after pressing Hint and waiting for one to be written: "hints should be
prepared ahead of time also"): `<page stem>.hints.json` beside the page maps a box's data-q label to its hints in
order (`{"X1": ["nudge", "narrower question", "one worked step"]}`). A Hint press is answered at once with the
next one, as the box's `hint` verdict, and its submission row records `prepared_hint: <n>` so the later verdict
can say what the owner found alone. The number is fixed (owner, same day: "hints ahead of time - and a limited
number of them"): `/__tutor/state` tells the page how many a box has and how many were used, so its button reads
"Hint 2 of 3" and is disabled after the last; a press that arrives anyway is answered with the last hint again and
a line saying there are no more. Nobody writes a further hint by hand. A box with no entry in the file keeps the
old behaviour: the request waits for the tutor. The file is read on every request: it can be written or changed
while the server runs.

Commands:
    python serve_page.py serve <page.html> [--port 8765] [--host 127.0.0.1]
    python serve_page.py verdict <page.html> --q "<data-q>" --verdict right|partial|wrong|answer|noted (--text "..." | --text-file F)
    python serve_page.py inbox <page.html> [--unanswered] [--json]
    python serve_page.py wait <page.html> [--since N] [--timeout 1800]
    python serve_page.py --selftest
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import mimetypes
import os
import re
import sys
import tempfile
import threading
import time
import urllib.request
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
VALID_VERDICTS = ("right", "partial", "wrong", "answer", "noted", "hint")
_LOCK = threading.Lock()


def doc_id(q: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", str(q).lower()).strip("-")
    return s or "q"


def page_hash(page: Path) -> str:
    if not page.exists():
        return ""
    return hashlib.sha256(page.read_bytes()).hexdigest()[:16]


def page_boxes(page: Path) -> list[str]:
    """Static textarea[data-q] labels on the page; empty when a script renders data-q dynamically."""
    if not page.exists():
        return []
    html = page.read_text(encoding="utf-8", errors="replace")
    if re.search(r"(?is)<script\b[^>]*>(?:(?!</script>).)*\bdata-q\b", html):
        return []
    no_script = re.sub(r"(?is)<script\b.*?</script>", "", html)
    out: list[str] = []
    for m in re.finditer(r"""(?is)<textarea\b[^>]*?\bdata-q\s*=\s*(?:"([^"]+)"|'([^']+)')""", no_script):
        val = (m.group(1) or m.group(2) or "").strip()
        if val and val not in out:
            out.append(val)
    return out


def state_paths(page: Path) -> tuple[Path, Path]:
    page = page.resolve()
    sub = page.parent / f"{page.stem}.submissions.jsonl"
    ver = page.parent / f"{page.stem}.verdicts.json"
    return sub, ver


def hints_path(page: Path) -> Path:
    page = page.resolve()
    return page.parent / f"{page.stem}.hints.json"


def hint_table(page: Path) -> dict[str, list[str]]:
    """The page's prepared hints: {data-q label: [hint, ...]} (boxes with a non-empty list only)."""
    hp = hints_path(page)
    if not hp.exists():
        return {}
    try:
        table = json.loads(hp.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(table, dict):
        return {}
    return {str(k): [str(x).strip() for x in v if str(x).strip()] for k, v in table.items()
            if isinstance(v, list) and any(str(x).strip() for x in v)}


def hints_asked(page: Path, q: str) -> int:
    """Hint requests already made on this box, whoever answered them."""
    sub_path, _ = state_paths(page)
    return sum(1 for r in read_submissions(sub_path) if r.get("kind") == "hint" and doc_id(r.get("q", "")) == doc_id(q))


def hints_state(page: Path) -> dict[str, dict]:
    """Per box with prepared hints: how many there are and how many were used (for the page's Hint button)."""
    return {k: {"max": len(v), "used": min(len(v), hints_asked(page, k))} for k, v in hint_table(page).items()}


def next_prepared_hint(page: Path, q: str) -> tuple[int, str, bool] | None:
    """(number, text, used up) for a Hint press on this box: the next prepared hint; after the last one, the last
    one again with a line saying so. None when the page has no prepared hints for the box."""
    hints = next((v for k, v in hint_table(page).items() if doc_id(k) == doc_id(q)), None)
    if not hints:
        return None
    asked = hints_asked(page, q)
    n = min(asked, len(hints) - 1) + 1
    text = hints[n - 1]
    if not re.match(r"(?i)\W*hint\b", text):
        text = f"**Hint {n}.** {text}"
    if asked >= len(hints):
        return n, text + f"\n\nThat was the last of the {len(hints)} hints prepared for this box.", True
    return n, text, False


def read_submissions(sub_path: Path) -> list[dict]:
    if not sub_path.exists():
        return []
    rows = []
    for ln in sub_path.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            rows.append(json.loads(ln))
    return rows


def read_verdicts_map(ver_path: Path) -> dict[str, dict]:
    if not ver_path.exists():
        return {}
    return json.loads(ver_path.read_text(encoding="utf-8"))


def verdicts_list(ver_path: Path) -> list[dict]:
    m = read_verdicts_map(ver_path)
    return [v for v in m.values() if isinstance(v, dict) and v.get("q") and v.get("text")]


def comments_list(sub_path: Path) -> list[dict]:
    """Margin comments (kind "comment") for the page to redraw after a reload or on another device."""
    return [{"q": s["q"], "at": s.get("at", ""), "answer": s.get("answer", ""), "meta": s.get("meta") or {}}
            for s in read_submissions(sub_path) if s.get("kind") == "comment"]


def write_verdict(page: Path, q: str, verdict: str, text: str, at_iso: str | None = None) -> dict:
    if verdict not in VALID_VERDICTS:
        raise ValueError(f"verdict must be one of {VALID_VERDICTS}, got {verdict!r}")
    _, ver_path = state_paths(page)
    now = at_iso or dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds")
    rec = {"q": q, "verdict": verdict, "at": now, "text": text}
    with _LOCK:
        cur = read_verdicts_map(ver_path)
        cur[doc_id(q)] = rec
        ver_path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=ver_path.parent, prefix=ver_path.name + ".", suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(cur, indent=2, ensure_ascii=False) + "\n")
        os.replace(tmp, ver_path)
    return rec


def append_submission(page: Path, payload: dict, extra: dict | None = None) -> dict:
    sub_path, _ = state_paths(page)
    now = dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds")
    with _LOCK:
        rows = read_submissions(sub_path)
        seq = len(rows) + 1
        tid = payload.get("threadId") or f"t-{doc_id(payload.get('q', 'q'))}-{seq}"
        rec = {
            "seq": seq,
            "threadId": tid,
            "at": now,
            "q": str(payload.get("q") or ""),
            "kind": str(payload.get("kind") or "answer"),
            "answer": str(payload.get("answer") or ""),
            "question": str(payload.get("question") or ""),
            "text": str(payload.get("text") or ""),
        }
        if isinstance(payload.get("meta"), dict):  # a margin comment: block id, quoted selection, position
            rec["meta"] = payload["meta"]
        rec.update(extra or {})
        sub_path.parent.mkdir(parents=True, exist_ok=True)
        with open(sub_path, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def make_handler(page: Path):
    page = page.resolve()
    page_dir = page.parent
    sub_path, ver_path = state_paths(page)

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt: str, *args) -> None:
            return  # keep stdout clean for structured submit events

        def _send_json(self, code: int, obj: dict) -> None:
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _serve_file(self, target: Path) -> None:
            raw = target.read_bytes()
            ctype, _ = mimetypes.guess_type(str(target))
            if target.suffix.lower() in (".html", ".htm"):
                ctype = "text/html; charset=utf-8"
                # Ensure UTF-8 meta if absent on partial HTML fragments (like claude artifact files)
                txt = raw.decode("utf-8", errors="replace")
                if "charset=" not in txt[:500].lower():
                    raw = ('<!doctype html><meta charset="utf-8">\n' + txt).encode("utf-8")
            elif target.suffix.lower() == ".js":
                ctype = "application/javascript; charset=utf-8"
            elif target.suffix.lower() == ".svg":
                ctype = "image/svg+xml"
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", ctype or "application/octet-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            rel = unquote(parsed.path).lstrip("/")
            if parsed.path == "/__tutor/state":
                self._send_json(HTTPStatus.OK, {"ok": True, "pageHash": page_hash(page), "boxes": page_boxes(page),
                                                "verdicts": verdicts_list(ver_path),
                                                "comments": comments_list(sub_path), "hints": hints_state(page)})
                return
            if parsed.path == "/__tutor/events":
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.end_headers()
                last_sig = None
                try:
                    for _ in range(900):  # ~6 min per SSE stream, client auto-reconnects
                        vmtime = ver_path.stat().st_mtime_ns if ver_path.exists() else 0
                        pmtime = page.stat().st_mtime_ns if page.exists() else 0
                        sig = (vmtime, pmtime)
                        if sig != last_sig:
                            last_sig = sig
                            msg = json.dumps({"verdicts": verdicts_list(ver_path), "pageHash": page_hash(page)},
                                             ensure_ascii=False)
                            self.wfile.write(f"data: {msg}\n\n".encode("utf-8"))
                            self.wfile.flush()
                        time.sleep(0.4)
                except (BrokenPipeError, ConnectionResetError, OSError):
                    return
                return
            if rel in ("", page.name):
                self._serve_file(page)
                return
            cand_page = (page_dir / rel).resolve()
            if cand_page.is_file() and str(cand_page).startswith(str(page_dir)):
                self._serve_file(cand_page)
                return
            cand_asset = (ASSETS_DIR / Path(rel).name).resolve()
            if "/" not in rel and cand_asset.is_file() and cand_asset.parent == ASSETS_DIR:
                self._serve_file(cand_asset)
                return
            self.send_error(HTTPStatus.NOT_FOUND, "Not found")

        def do_POST(self) -> None:
            if urlparse(self.path).path != "/__tutor/submit":
                self.send_error(HTTPStatus.NOT_FOUND, "Not found")
                return
            length = int(self.headers.get("Content-Length") or "0")
            if length <= 0 or length > 65536:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "code": "bad_size"})
                return
            try:
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
            except json.JSONDecodeError:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "code": "bad_json"})
                return
            q = str(payload.get("q") or "").strip()
            ans = str(payload.get("answer") or "").strip()
            kind = str(payload.get("kind") or "answer").strip() or "answer"
            if not q or not ans:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "code": "empty"})
                return
            if kind in ("answer", "hint") and q != "wake-test":
                boxes = page_boxes(page)
                if boxes and doc_id(q) not in {doc_id(b) for b in boxes}:
                    self._send_json(HTTPStatus.OK, {
                        "ok": False,
                        "code": "stale_page",
                        "message": "This question is from an older version of the page. Reload the tab (your drafts are saved).",
                    })
                    return
            if kind == "reveal":
                rec = append_submission(page, payload, {"exposed": True})
                print(f"[REVEAL #{rec['seq']} {rec['at']}] {rec['q']}: {rec['answer']}", flush=True)
                self._send_json(HTTPStatus.OK, {"ok": True, "seq": rec["seq"], "threadId": rec["threadId"]})
                return
            hint = next_prepared_hint(page, q) if kind == "hint" else None
            rec = append_submission(page, payload, None if not hint else
                                    {"prepared_hint": hint[0], **({"hints_used_up": True} if hint[2] else {})})
            if hint:  # served at once; the row tells the tutor which hint the owner has seen
                write_verdict(page, q, "hint", hint[1], at_iso=rec["at"])
            print(f"[SUBMIT #{rec['seq']} {rec['at']}] {rec['q']}: {rec['answer']}"
                  + (f" (prepared hint {hint[0]} served)" if hint else ""), flush=True)
            self._send_json(HTTPStatus.OK, {"ok": True, "seq": rec["seq"], "threadId": rec["threadId"]})

    return Handler


class ExclusiveThreadingHTTPServer(ThreadingHTTPServer):
    # On Windows, SO_REUSEADDR lets a second server bind to an occupied port while the first steals requests.
    allow_reuse_address = os.name != "nt"


def cmd_serve(args) -> int:
    page = Path(args.page).resolve()
    if not page.is_file():
        sys.exit(f"page not found: {page}")
    port = args.port
    srv = None
    for candidate in ([port] if port == 0 else list(range(port, port + 20))):
        try:
            srv = ExclusiveThreadingHTTPServer((args.host, candidate), make_handler(page))
            break
        except OSError:
            if port == 0:
                raise
    if srv is None:
        sys.exit(f"no free port in {port}..{port + 19}")
    host, actual_port = srv.server_address
    url = f"http://{host}:{actual_port}/{page.name}"
    print(f"Serving {page} at {url}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


def cmd_verdict(args) -> int:
    page = Path(args.page).resolve()
    text = Path(args.text_file).read_text(encoding="utf-8") if args.text_file else (args.text or "")
    if not text.strip():
        sys.exit("verdict text cannot be empty")
    rec = write_verdict(page, args.q, args.verdict, text.strip())
    print(f"wrote verdict [{rec['verdict']}] for {rec['q']!r} ({doc_id(rec['q'])}) at {rec['at']}")
    # f154 / f158: the page shows the first substantive sentence in bold (submit-to-tutor.js), so that sentence is
    # the conclusion; a length warning asked for a ritual and is gone.
    return 0


def inbox_items(page: Path, unanswered_only: bool = False) -> list[dict]:
    sub_path, ver_path = state_paths(page)
    subs = read_submissions(sub_path)
    vers = read_verdicts_map(ver_path)
    latest_by_q: dict[str, dict] = {}
    reveal_seq_by_id: dict[str, int] = {}
    for s in subs:
        if s.get("kind") == "reveal":
            reveal_seq_by_id.setdefault(doc_id(s.get("q", "")), s["seq"])
        else:
            latest_by_q[s["q"]] = s
    out = []
    for s in subs:
        is_reveal = s.get("kind") == "reveal"
        v = vers.get(doc_id(s["q"]))
        answered = True if is_reveal else bool(v and v.get("at", "") >= s.get("at", ""))
        rev_seq = reveal_seq_by_id.get(doc_id(s["q"]))
        exposed_before = bool(not is_reveal and rev_seq is not None and rev_seq < s["seq"])
        item = dict(s, has_verdict=answered, current_verdict=v if (answered and not is_reveal) else None,
                    is_latest=(True if is_reveal else latest_by_q.get(s["q"], {}).get("seq") == s["seq"]),
                    **({"exposed_before_answer": True} if exposed_before else {}))
        if unanswered_only and (answered or not item["is_latest"]):
            continue
        out.append(item)
    return out


def cmd_inbox(args) -> int:
    page = Path(args.page).resolve()
    items = inbox_items(page, unanswered_only=args.unanswered)
    if args.json:
        print(json.dumps(items, indent=2, ensure_ascii=False))
        return 0
    if not items:
        print("inbox: empty" if not args.unanswered else "inbox: 0 unanswered submissions")
        return 0
    for it in items:
        flag = "LOGGED" if it.get("kind") == "reveal" else ("ANSWERED" if it["has_verdict"] else "PENDING")
        exp = " [EXPOSED]" if it.get("exposed_before_answer") else ""
        print(f"#{it['seq']} [{flag}]{exp} {it['at']} | {it['q']} ({it['kind']}): {it['answer']}")
    return 0


def cmd_wait(args) -> int:
    page = Path(args.page).resolve()
    sub_path, _ = state_paths(page)
    if args.since is not None:
        base_n = args.since
    else:
        # If there are already unanswered latest submissions, return them immediately so nothing is missed!
        pending = inbox_items(page, unanswered_only=True)
        if pending:
            print(json.dumps({"event": "pending_submissions", "items": pending}, ensure_ascii=False), flush=True)
            return 0
        base_n = len(read_submissions(sub_path))
    deadline = time.monotonic() + args.timeout
    while time.monotonic() < deadline:
        rows = read_submissions(sub_path)
        if len(rows) > base_n:
            new_rows = rows[base_n:]
            print(json.dumps({"event": "new_submissions", "items": new_rows}, ensure_ascii=False), flush=True)
            return 0
        time.sleep(0.25)
    print(json.dumps({"event": "timeout", "since": base_n}, ensure_ascii=False), flush=True)
    return 124


def selftest() -> int:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        t = Path(tmp)
        page = t / "demo.html"
        page.write_text('<div class="box q"><p>Stem</p><div class="part"><textarea data-q="Q1"></textarea></div>'
                        '<div class="part"><textarea data-q="Q2"></textarea></div>'
                        '<div class="part"><textarea data-q="Q3"></textarea></div>'
                        '<div class="part"><textarea data-q="Q9"></textarea></div></div>'
                        '<script src="submit-to-tutor.js"></script>', encoding="utf-8")
        srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(page))
        port = srv.server_address[1]
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        try:
            base = f"http://127.0.0.1:{port}"
            html = urllib.request.urlopen(f"{base}/demo.html", timeout=5).read().decode("utf-8")
            assert 'charset="utf-8"' in html and 'data-q="Q1"' in html
            js = urllib.request.urlopen(f"{base}/submit-to-tutor.js", timeout=5).read().decode("utf-8")
            assert "/__tutor/submit" in js
            st0 = json.loads(urllib.request.urlopen(f"{base}/__tutor/state", timeout=5).read().decode("utf-8"))
            assert st0 == {"ok": True, "pageHash": page_hash(page), "boxes": ["Q1", "Q2", "Q3", "Q9"],
                           "verdicts": [], "comments": [], "hints": {}}, st0
            # Obsolete box ID from an older open tab is rejected cleanly as stale_page (f167).
            stale_req = urllib.request.Request(
                f"{base}/__tutor/submit",
                data=json.dumps({"q": "Q_OLD", "answer": "stale", "question": "Old"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            stale_res = json.loads(urllib.request.urlopen(stale_req, timeout=5).read().decode("utf-8"))
            assert not stale_res["ok"] and stale_res["code"] == "stale_page", stale_res
            # Progressive-reveal "Show anyway" exposure log does not create an unanswered verdict wait,
            # and marks a later answer for that box with exposed_before_answer=True (f161).
            rev_req = urllib.request.Request(
                f"{base}/__tutor/submit",
                data=json.dumps({"q": "Q1", "kind": "reveal", "answer": "[revealed before answering]"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            rev_res = json.loads(urllib.request.urlopen(rev_req, timeout=5).read().decode("utf-8"))
            assert rev_res["ok"] and inbox_items(page, unanswered_only=True) == []
            req = urllib.request.Request(
                f"{base}/__tutor/submit",
                data=json.dumps({"q": "Q1", "answer": "42", "question": "Stem"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            res = json.loads(urllib.request.urlopen(req, timeout=5).read().decode("utf-8"))
            assert res["ok"] and res["seq"] == 2
            pend = inbox_items(page, unanswered_only=True)
            assert len(pend) == 1 and pend[0]["answer"] == "42" and pend[0].get("exposed_before_answer") is True
            time.sleep(0.05)
            write_verdict(page, "Q1", "right", "**Right.** 42 holds.", at_iso="2099-01-01T00:00:00+00:00")
            assert inbox_items(page, unanswered_only=True) == []
            st1 = json.loads(urllib.request.urlopen(f"{base}/__tutor/state", timeout=5).read().decode("utf-8"))
            assert len(st1["verdicts"]) == 1 and st1["verdicts"][0]["verdict"] == "right"
            # A margin comment is a submission of kind "comment" with its own q; the page gets it back in state.
            req = urllib.request.Request(
                f"{base}/__tutor/submit",
                data=json.dumps({"q": "Comment: S1 #1", "kind": "comment", "answer": "why? [on: \"x\"]",
                                 "meta": {"block": "S1", "quote": "x", "frac": 0.4, "text": "why?"}}).encode("utf-8"),
                headers={"Content-Type": "application/json"}, method="POST")
            assert json.loads(urllib.request.urlopen(req, timeout=5).read().decode("utf-8"))["ok"]
            st2 = json.loads(urllib.request.urlopen(f"{base}/__tutor/state", timeout=5).read().decode("utf-8"))
            assert [c["q"] for c in st2["comments"]] == ["Comment: S1 #1"] and st2["comments"][0]["meta"]["quote"] == "x"
            pend = inbox_items(page, unanswered_only=True)
            assert [p["q"] for p in pend] == ["Comment: S1 #1"] and pend[0]["kind"] == "comment"
            # Prepared hints: a Hint press is answered at once with the next one; used up, it waits for the tutor.
            def press(q):
                r = urllib.request.Request(f"{base}/__tutor/submit", method="POST", headers={"Content-Type": "application/json"},
                                           data=json.dumps({"q": q, "kind": "hint", "answer": "Hint (blank)"}).encode("utf-8"))
                assert json.loads(urllib.request.urlopen(r, timeout=5).read().decode("utf-8"))["ok"]
                rows = read_submissions(state_paths(page)[0])
                v = read_verdicts_map(state_paths(page)[1]).get(doc_id(q)) or {}
                return rows[-1], v
            row, v = press("Q2")  # no hints file yet: pending, as before
            assert "prepared_hint" not in row and not v
            hints_path(page).write_text(json.dumps({"Q2": ["Look at one step.", "Hint 3. The worked step."], "Q9": "x"}),
                                        encoding="utf-8")
            row, v = press("Q2")  # one hint was already asked for, so the second prepared one is next
            assert row["prepared_hint"] == 2 and v["verdict"] == "hint" and v["text"] == "Hint 3. The worked step."
            assert "Q2" not in [p["q"] for p in inbox_items(page, unanswered_only=True)]
            st3 = json.loads(urllib.request.urlopen(f"{base}/__tutor/state", timeout=5).read().decode("utf-8"))
            assert st3["hints"] == {"Q2": {"max": 2, "used": 2}}, st3["hints"]
            row, v = press("Q2")  # used up: the last hint again, no new one, nothing left pending
            assert row["prepared_hint"] == 2 and row["hints_used_up"] and v["text"].startswith("Hint 3. The worked step.")
            assert "last of the 2 hints" in v["text"] and "Q2" not in [p["q"] for p in inbox_items(page, unanswered_only=True)]
            hints_path(page).write_text(json.dumps({"q3": ["Look at one step."], "Q4": []}), encoding="utf-8")
            row, v = press("Q3")
            assert row["prepared_hint"] == 1 and v["text"] == "**Hint 1.** Look at one step."
            assert hints_state(page) == {"q3": {"max": 1, "used": 1}}
            row, v = press("Q9")  # no entry for the box
            assert "prepared_hint" not in row
        finally:
            srv.shutdown()
            srv.server_close()
    print("serve_page selftest ok")
    return 0


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["--selftest"]:
        return selftest()
    p = argparse.ArgumentParser(description="Local learn study-page server & verdict bridge.")
    sub = p.add_subparsers(dest="cmd", required=True)

    ps = sub.add_parser("serve")
    ps.add_argument("page")
    ps.add_argument("--host", default="127.0.0.1")
    ps.add_argument("--port", type=int, default=8765)

    pv = sub.add_parser("verdict")
    pv.add_argument("page")
    pv.add_argument("--q", required=True)
    pv.add_argument("--verdict", required=True, choices=VALID_VERDICTS)
    pv.add_argument("--text")
    pv.add_argument("--text-file")

    pi = sub.add_parser("inbox")
    pi.add_argument("page")
    pi.add_argument("--unanswered", action="store_true")
    pi.add_argument("--json", action="store_true")

    pw = sub.add_parser("wait")
    pw.add_argument("page")
    pw.add_argument("--since", type=int)
    pw.add_argument("--timeout", type=int, default=1800)

    args = p.parse_args(argv)
    return {"serve": cmd_serve, "verdict": cmd_verdict, "inbox": cmd_inbox, "wait": cmd_wait}[args.cmd](args)


if __name__ == "__main__":
    raise SystemExit(main())
