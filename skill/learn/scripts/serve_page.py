#!/usr/bin/env python3
"""Local HTTP study-page server, submission watcher and verdict writer for non-Claude harnesses (agy, Codex, pi).

When a learn study page is served from `127.0.0.1` outside a hosted Claude artifact, the shared `assets/submit-to-tutor.js`
automatically detects `/__tutor/state`, posts answers to `/__tutor/submit`, and listens to `/__tutor/events` (SSE + poll)
so inline verdicts appear directly under each answer box just as with `ArtifactData` on `claude.ai`.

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


def state_paths(page: Path) -> tuple[Path, Path]:
    page = page.resolve()
    sub = page.parent / f"{page.stem}.submissions.jsonl"
    ver = page.parent / f"{page.stem}.verdicts.json"
    return sub, ver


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


def append_submission(page: Path, payload: dict) -> dict:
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
        sub_path.parent.mkdir(parents=True, exist_ok=True)
        with open(sub_path, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def make_handler(page: Path):
    page = page.resolve()
    page_dir = page.parent
    _, ver_path = state_paths(page)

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
                self._send_json(HTTPStatus.OK, {"ok": True, "verdicts": verdicts_list(ver_path)})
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
                        mtime = ver_path.stat().st_mtime_ns if ver_path.exists() else 0
                        if mtime != last_sig:
                            last_sig = mtime
                            msg = json.dumps({"verdicts": verdicts_list(ver_path)}, ensure_ascii=False)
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
            if not q or not ans:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "code": "empty"})
                return
            rec = append_submission(page, payload)
            print(f"[SUBMIT #{rec['seq']} {rec['at']}] {rec['q']}: {rec['answer']}", flush=True)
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
    return 0


def inbox_items(page: Path, unanswered_only: bool = False) -> list[dict]:
    sub_path, ver_path = state_paths(page)
    subs = read_submissions(sub_path)
    vers = read_verdicts_map(ver_path)
    latest_by_q: dict[str, dict] = {}
    for s in subs:
        latest_by_q[s["q"]] = s
    out = []
    for s in subs:
        v = vers.get(doc_id(s["q"]))
        answered = bool(v and v.get("at", "") >= s.get("at", ""))
        item = dict(s, has_verdict=answered, current_verdict=v if answered else None,
                    is_latest=(latest_by_q.get(s["q"], {}).get("seq") == s["seq"]))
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
        flag = "ANSWERED" if it["has_verdict"] else "PENDING"
        print(f"#{it['seq']} [{flag}] {it['at']} | {it['q']} ({it['kind']}): {it['answer']}")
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
        page.write_text('<div class="box q"><p>Stem</p><div class="part"><textarea data-q="Q1"></textarea></div></div>'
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
            assert st0 == {"ok": True, "verdicts": []}
            req = urllib.request.Request(
                f"{base}/__tutor/submit",
                data=json.dumps({"q": "Q1", "answer": "42", "question": "Stem"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            res = json.loads(urllib.request.urlopen(req, timeout=5).read().decode("utf-8"))
            assert res["ok"] and res["seq"] == 1
            pend = inbox_items(page, unanswered_only=True)
            assert len(pend) == 1 and pend[0]["answer"] == "42"
            time.sleep(0.05)
            write_verdict(page, "Q1", "right", "**Right.** 42 holds.", at_iso="2099-01-01T00:00:00+00:00")
            assert inbox_items(page, unanswered_only=True) == []
            st1 = json.loads(urllib.request.urlopen(f"{base}/__tutor/state", timeout=5).read().decode("utf-8"))
            assert len(st1["verdicts"]) == 1 and st1["verdicts"][0]["verdict"] == "right"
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
