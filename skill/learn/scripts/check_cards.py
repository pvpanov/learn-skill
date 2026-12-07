#!/usr/bin/env python3
"""Does every answered card of a db-driven study page carry its verdict ON THE CARD? (stdlib)

    python check_cards.py <dump_dir> [--session ID] [--now ISO]   # exit 0 clean, 1 on any FAIL
    python check_cards.py --selftest

<dump_dir> is what `ArtifactData list` writes with `out_dir`: one JSON file per document of the page's `items`
collection (`<dump_dir>/items/<doc_id>.json`, or the files directly in <dump_dir>). The main session runs this on
every `artifact-auto-react` notice, after dumping the collection, and fixes each FAIL line before anything else.

Why (f114, f117, f124, f135; rule `page-submit`): on four Dutch sessions running the Submit fork answered in the
comment thread only, so the card kept saying "Waiting for Claude's feedback", and it broke the key (a rewrite asked
on a content card, a second try on a guess card, a third hint). Prose in the skill did not stop it. This script
does not trust the fork: it reads the cards.

Per card that is open now (`opensAt` not in the future):
  FAIL  a text answer with no verdict on the card: no `fb.corrected` and no open hint in `rounds`
  FAIL  a fix (`rounds[-1].fix`) with no verdict and no next hint
  FAIL  `fb` without a boolean `fb.ok` (the page then guesses the verdict from a text comparison)
  FAIL  `fb.ok` true on a word card whose last fix does not hold the card's word (ok judges the latest attempt)
  FAIL  more hints than the card allows (`tutor.maxHints`; `tutor.rewrite: false` allows none)
  FAIL  an Ask question (`thread[].q`) with no answer; a quick check answered with no verdict
  WARN  a text card with no `tutor` object (the fork has no per-card rules to read)
  INFO  self-graded choice cards: right or wrong (a wrong one becomes a production card or a review item)
  INFO  cards waiting for the owner (an open hint), cards not answered

Card fields: `kind` ("explain", "choice", else a text card), `answer`, `answeredAt`, `rounds[{hint, fix}]`,
`fb{corrected, ok, why[]}`, `check{q, answer, verdict}`, `thread[{q, a}]`, `options[]`, `key`, and the tutor-only
`tutor{mode, expect, accept, wrong, hints[], maxHints, rewrite, review, do}` (never rendered by the page).
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
import tempfile
from pathlib import Path

LET = "ABCDEFGH"


def _when(s):
    try:
        return dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None


def _target(t: dict) -> str:
    """The one word (or article + word) a `word` card asks for: the head of `tutor.expect`, up to its gloss.
    Empty for other modes and for cards with several gaps ("(1) …; (2) …"), which no single word decides."""
    if t.get("mode") != "word":
        return ""
    head = str(t.get("expect") or "").split("(")[0].strip(" .;:")
    return head if head and ";" not in head and len(head.split()) <= 2 else ""


def _has_word(text: str, target: str) -> bool:
    return re.search(r"(?<!\w)" + re.escape(target.lower()) + r"(?!\w)", " ".join(text.lower().split())) is not None


def load(dump: Path) -> dict[str, dict]:
    d = dump / "items" if (dump / "items").is_dir() else dump
    docs = {}
    for f in sorted(d.glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and isinstance(data.get("data"), dict) and "n" not in data:
            data = data["data"]  # tolerate a {id, version, data} wrapper
        if isinstance(data, dict):
            docs[f.stem] = data
    return docs


def findings(docs: dict[str, dict], now: dt.datetime, session: str | None = None) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    waiting, unanswered = [], []
    for doc_id, d in sorted(docs.items(), key=lambda kv: (str(kv[1].get("session")), kv[1].get("n") or 0)):
        if session and d.get("session") != session:
            continue
        opens = _when(d.get("opensAt")) if d.get("opensAt") else None
        if opens and opens.tzinfo is None:
            opens = opens.replace(tzinfo=dt.timezone.utc)
        if opens and opens > now:
            continue
        who = f"card {d.get('n')} ({d.get('review') or d.get('label') or doc_id})"
        kind = d.get("kind")
        t = d.get("tutor") if isinstance(d.get("tutor"), dict) else {}
        for x in d.get("thread") or []:
            if isinstance(x, dict) and x.get("q") and not x.get("a"):
                out.append(("FAIL", f"{who}: a question is unanswered on the card: \"{str(x['q'])[:80]}\" "
                                    "(write the answer to thread[].a, and in the comment thread in the same words)"))
        if kind == "explain":
            continue
        if kind == "choice" and isinstance(d.get("options"), list):
            if not d.get("answer"):
                unanswered.append(str(d.get("n")))
                continue
            picked = LET.find(str(d["answer"])[:1])
            ok = picked == d.get("key")
            out.append(("INFO", f"{who}: choice {'right' if ok else 'WRONG'} ({d['answer']})"
                        + ("" if ok else ": the contrast comes back as a production card or a review item")))
            if d.get("rounds"):
                out.append(("FAIL", f"{who}: a choice card has `rounds`: the page grades it, no second try"))
            continue
        if not d.get("answer"):
            unanswered.append(str(d.get("n")))
            continue
        if not t:
            out.append(("WARN", f"{who}: no `tutor` object on the doc: the Submit fork has no per-card rules"))
        rounds = [r for r in (d.get("rounds") or []) if isinstance(r, dict)]
        fb = d.get("fb") if isinstance(d.get("fb"), dict) else None
        graded = bool(fb and fb.get("corrected"))
        mins = ""
        last = _when(rounds[-1].get("fixedAt")) if rounds and rounds[-1].get("fix") else _when(d.get("answeredAt"))
        if last:
            if last.tzinfo is None:
                last = last.replace(tzinfo=dt.timezone.utc)
            mins = f", {max(0, int((now - last).total_seconds() // 60))} min ago"
        allowed = 0 if t.get("rewrite") is False else t.get("maxHints")
        if isinstance(allowed, int) and len(rounds) > allowed:
            out.append(("FAIL", f"{who}: {len(rounds)} hint(s) on a card that allows {allowed} "
                                f"(mode {t.get('mode', '?')}): settle it now with `fb`, no further rewrite"))
        if graded:
            if not isinstance(fb.get("ok"), bool):
                out.append(("FAIL", f"{who}: `fb` without a boolean `fb.ok`: set it (true = the latest attempt is right)"))
            target = _target(t)
            fix = str(rounds[-1].get("fix") or "") if rounds else ""
            if fb.get("ok") is True and fix and target and not _has_word(fix, target):
                # Owner, 2026-11-23 (f143): "why is fix correct for 34? i used op instead of bij". The first answer
                # was an accepted other word, the fix was wrong, and the tutor marked the card right.
                out.append(("FAIL", f"{who}: `fb.ok` is true, but the last fix (\"{fix[:40]}\") does not hold the "
                                    f"card's word (\"{target}\"): ok judges the LATEST attempt; an accepted first "
                                    "answer is said in fb.why, the card is marked not right"))
        elif not rounds:
            out.append(("FAIL", f"{who}: answered{mins}, NO VERDICT ON THE CARD (\"{' '.join(str(d['answer']).split())[:60]}\"): write "
                                f"`rounds` or `fb` per its tutor field (mode {t.get('mode', '?')}); a thread reply "
                                "is not a verdict"))
        elif rounds[-1].get("fix"):
            out.append(("FAIL", f"{who}: fix {len(rounds)} sent{mins}, no verdict and no next hint on the card "
                                f"(\"{str(rounds[-1]['fix'])[:60]}\")"))
        else:
            waiting.append(str(d.get("n")))
        ck = d.get("check") if isinstance(d.get("check"), dict) else None
        if ck and ck.get("q") and ck.get("answer") and not ck.get("verdict"):
            out.append(("FAIL", f"{who}: quick check answered, no verdict on the card"))
        if graded and t.get("review") and not d.get("graded"):
            out.append(("INFO", f"{who}: review {t['review']} has a verdict; confirm `learn.py review result` ran "
                                "for the first, unaided answer"))
    if waiting:
        out.append(("INFO", "waiting for the owner (open hint): cards " + ", ".join(waiting)))
    if unanswered:
        out.append(("INFO", "not answered: cards " + ", ".join(unanswered)))
    return out


def run(dump: Path, session: str | None, now: dt.datetime) -> int:
    docs = load(dump)
    if not docs:
        print(f"check_cards {dump}: FAIL no item documents found (dump the `items` collection with out_dir first)")
        return 1
    found = findings(docs, now, session)
    for level, msg in found:
        print(f"  {level} {msg}")
    fails = sum(1 for lv, _ in found if lv == "FAIL")
    print(f"check_cards {dump}: {len(docs)} docs, {fails} FAIL" + ("" if fails else " (every answered card has its verdict)"))
    return 1 if fails else 0


def selftest() -> int:
    now = dt.datetime(2026, 11, 19, 10, 0, tzinfo=dt.timezone.utc)
    base = {"session": "s", "opensAt": "2026-11-19T00:00:00+01:00"}
    tut = {"mode": "word", "maxHints": 1, "rewrite": True, "review": "r1"}
    docs = {
        "a": {**base, "n": 1, "review": "r1", "tutor": tut, "answer": "x", "answeredAt": "2026-11-19T09:50:00Z"},
        "b": {**base, "n": 2, "label": "ok", "tutor": tut, "answer": "x", "fb": {"corrected": "x", "ok": True}},
        "c": {**base, "n": 3, "label": "noflag", "tutor": tut, "answer": "x", "fb": {"corrected": "y"}},
        "d": {**base, "n": 4, "label": "guess", "tutor": {"mode": "guess", "rewrite": False}, "answer": "x",
              "rounds": [{"hint": "try again"}]},
        "e": {**base, "n": 5, "label": "hints", "tutor": tut, "answer": "x",
              "rounds": [{"hint": "h1", "fix": "f1"}, {"hint": "h2"}]},
        "f": {**base, "n": 6, "label": "fixwait", "tutor": tut, "answer": "x", "rounds": [{"hint": "h", "fix": "f"}]},
        "g": {**base, "n": 7, "label": "hintopen", "tutor": tut, "answer": "x", "rounds": [{"hint": "h"}]},
        "h": {**base, "n": 8, "kind": "choice", "label": "c1", "options": ["p", "q"], "key": 1, "answer": "A: p"},
        "i": {**base, "n": 9, "kind": "choice", "label": "c2", "options": ["p", "q"], "key": 1, "answer": "B: q"},
        "j": {**base, "n": 10, "kind": "explain", "label": "x", "thread": [{"q": "why?", "a": None}]},
        "k": {**base, "n": 11, "label": "later", "opensAt": "2099-01-01T00:00:00+01:00", "answer": "x"},
        "l": {**base, "n": 12, "label": "notutor", "answer": "x", "fb": {"corrected": "x", "ok": False}},
        "m": {**base, "n": 13, "label": "open"},
        "n": {**base, "n": 14, "label": "wrongfix", "tutor": {**tut, "expect": "bij (iets melden bij de huisbaas)"},
              "answer": "aan", "rounds": [{"hint": "h", "fix": "op?"}], "fb": {"corrected": "bij", "ok": True}},
        "o": {**base, "n": 15, "label": "rightfix", "tutor": {**tut, "expect": "aanhouden (de politie houdt aan)"},
              "answer": "hint?", "rounds": [{"hint": "h", "fix": "Aanhouden."}], "fb": {"corrected": "x", "ok": True}},
        "p": {**base, "n": 16, "label": "twogaps", "tutor": {**tut, "expect": "(1) verhuizen; (2) neerzetten"},
              "answer": "x", "rounds": [{"hint": "h", "fix": "y"}], "fb": {"corrected": "x", "ok": True}},
    }
    got = findings(docs, now)
    text = "\n".join(f"{lv} {m}" for lv, m in got)
    fails = [m for lv, m in got if lv == "FAIL"]
    assert any("card 1 (r1): answered, 10 min ago, NO VERDICT" in m for m in fails), text
    assert not any(m.startswith("card 2 ") for m in fails), text
    assert any("card 3 (noflag)" in m and "fb.ok" in m for m in fails), text
    assert any("card 4 (guess): 1 hint(s) on a card that allows 0" in m for m in fails), text
    assert any("card 5 (hints): 2 hint(s) on a card that allows 1" in m for m in fails), text
    assert any("card 6 (fixwait): fix 1 sent" in m for m in fails), text
    assert not any(m.startswith("card 7 ") for m in fails) and "open hint): cards 4, 5, 7" in text, text
    assert "INFO card 8 (c1): choice WRONG" in text and "INFO card 9 (c2): choice right" in text, text
    assert any("card 10 (x): a question is unanswered" in m for m in fails), text
    assert "card 11" not in text, text
    assert "WARN card 12 (notutor): no `tutor` object" in text and not any(m.startswith("card 12") for m in fails), text
    assert any("card 14 (wrongfix): `fb.ok` is true, but the last fix (\"op?\")" in m for m in fails), text
    assert not any(m.startswith(("card 15 ", "card 16 ")) for m in fails), text
    assert "not answered: cards 13" in text and len(fails) == 7, text
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        d = Path(tmp) / "items"
        d.mkdir()
        for k, v in docs.items():
            (d / f"{k}.json").write_text(json.dumps(v), encoding="utf-8")
        assert len(load(Path(tmp))) == len(docs) and len(load(d)) == len(docs)
        clean = Path(tmp) / "clean"
        clean.mkdir()
        (clean / "b.json").write_text(json.dumps(docs["b"]), encoding="utf-8")
        assert not [1 for lv, _ in findings(load(clean), now) if lv == "FAIL"]
    print("selftest ok")
    return 0


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if argv[:1] == ["--selftest"]:
        return selftest()
    session, now, rest = None, dt.datetime.now(dt.timezone.utc), []
    it = iter(argv)
    for a in it:
        if a == "--session":
            session = next(it, None)
        elif a == "--now":
            now = _when(next(it, "")) or now
            if now.tzinfo is None:
                now = now.replace(tzinfo=dt.timezone.utc)
        else:
            rest.append(a)
    if len(rest) != 1:
        print(__doc__)
        return 2
    return run(Path(rest[0]), session, now)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
