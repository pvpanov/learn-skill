r"""Bridge between learn.py and an Anki collection, run by the Python that ships with Anki (its official `anki` package).

learn.py runs on the system Python, which has no `anki` package; this file runs under Anki's own interpreter (for
the Windows installer: %LOCALAPPDATA%/AnkiProgramFiles/.venv/Scripts/python.exe), reads one JSON request and prints
one JSON reply on stdout. Every change goes through the collection API (Collection.add_note, remove_notes, the
notetype and deck managers), never an SQL write, so Anki's own sync sees the changes as ordinary local edits.

  <anki python> -I anki_bridge.py REQUEST.json

Ops (request field `op`):
  probe   the Anki version, whether the note type and deck exist, how many notes carry the topic tag
  push    add one note per item (note type, deck and tag created when missing), close, reopen and verify each note;
          an item whose guid is already in the collection is adopted, never added twice
  pull    per item: which note it is (the note at its recorded id only when that note carries the item's guid and
          LearnId; else the one note that carries both; else none, never another note's history), its card's state
          and its review log; plus notes that carry the topic tag but were not asked for (orphans)
  remove  items name note_id, guid and LearnId key (bare note ids are refused). The whole batch is checked first and
          refused unless every note at its id carries exactly its guid and LearnId, has the note type and no copy;
          then snapshot each note's review log, remove the notes, reopen and verify they are gone
  test-create, test-answer   selftest only: create a collection, answer a card; refused outside a folder marked for the selftest

The caller (learn.py) checks that the Anki app is closed, works on a copy for dry runs and reads, and backs the
collection file up before any write. Opening a collection that does not exist is refused (Collection() would
otherwise create an empty one silently), except by test-create.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import traceback

NOTETYPE_FIELDS = ("Front", "Back", "Extra", "LearnId")
QFMT = '<div class="front">{{Front}}</div>'
AFMT = ('<div class="front">{{Front}}</div>\n<hr id="answer">\n<div class="back">{{Back}}</div>\n'
        '{{#Extra}}<div class="extra">{{Extra}}</div>{{/Extra}}')
CSS = (".card { font-family: Arial, sans-serif; font-size: 24px; text-align: center; color: black; "
       "background-color: white; }\n.back { font-weight: bold; }\n.extra { font-size: 18px; color: #555; "
       "margin-top: 12px; }\n.nightMode .extra { color: #bbb; }")


def fail(msg: str, **extra) -> None:
    print(json.dumps({"ok": False, "error": msg, **extra}, ensure_ascii=False))
    sys.exit(0)


TEST_MARKER = "LEARN-ANKI-SELFTEST"  # a selftest folder holds this file; a real profile folder never does


def test_folder(path: str) -> bool:
    return os.path.isfile(os.path.join(os.path.dirname(os.path.abspath(path)), TEST_MARKER))


def open_col(path: str, create: bool = False):
    from anki.collection import Collection
    if not create and not os.path.isfile(path):
        fail(f"no collection at {path}: refusing to create one (check the collection path in anki.json)")
    try:
        return Collection(path)
    except Exception as e:  # locked by a running Anki, or not a collection
        fail(f"cannot open {path}: {type(e).__name__}: {e} (is Anki still open?)")


def notetype(col, name: str, create: bool):
    mm = col.models
    m = mm.by_name(name)
    if m is not None:
        have = tuple(f["name"] for f in m["flds"])
        if have != NOTETYPE_FIELDS:
            fail(f"note type '{name}' exists with fields {list(have)}, not {list(NOTETYPE_FIELDS)}: rename it in Anki "
                 "or set another note_type in anki.json (it is never changed from here: a field change forces a full "
                 "sync)")
        return m
    if not create:
        return None
    m = mm.new(name)
    for f in NOTETYPE_FIELDS:
        mm.add_field(m, mm.new_field(f))
    t = mm.new_template("Recall")
    t["qfmt"], t["afmt"] = QFMT, AFMT
    mm.add_template(m, t)
    m["css"] = CSS
    mm.add(m)
    return mm.by_name(name)


def find_note(col, guid: str, key: str) -> list[int]:
    """Note ids whose guid is `guid` or whose LearnId field is `key` (read only)."""
    ids = set(col.db.list("select id from notes where guid = ?", guid))
    esc = key.replace("\\", "\\\\").replace('"', '\\"').replace("*", "\\*").replace("_", "\\_")
    ids |= set(col.find_notes(f'"LearnId:{esc}"'))
    return sorted(ids)


def get_note(col, nid):
    """The note with id `nid`, or None (read only)."""
    from anki.errors import NotFoundError
    try:
        return col.get_note(nid)
    except NotFoundError:
        return None


def learn_id(note) -> str | None:
    return note["LearnId"] if "LearnId" in note else None


def is_note_id(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool) and x > 0


def identify(col, it: dict) -> dict:
    """Which note of this collection is item `it` (its recorded `note_id`, `guid` and LearnId `key`). Read only.

    A note id alone names an unrelated note after a profile change or a full sync from another collection, so the
    note at the recorded id counts only when it carries both the guid and the LearnId:
      verified      the note at note_id carries both
      rediscovered  note_id is absent, holds no note or holds another note, and exactly one note carries the guid or
                    the LearnId, and that note carries both
      missing       no note at note_id, and no note carries the guid or the LearnId (deleted in Anki)
      stale         note_id holds another note and no note carries this item's guid or LearnId: the id was recorded
                    in another collection or profile
      conflict      anything else: several candidates, or one carrying only one of the two (never attributed)
    `others` lists further notes carrying the guid or the LearnId (a copy made in Anki)."""
    guid, key, nid = it.get("guid"), it.get("key"), it.get("note_id")
    rec = {"recorded_note_id": nid}
    if not (isinstance(guid, str) and guid.strip() and isinstance(key, str) and key.strip()):
        return {**rec, "status": "conflict", "note_id": None, "error": "the item has no guid or no LearnId key"}

    def ours(note) -> bool:
        return note is not None and note.guid == guid and learn_id(note) == key

    def who(n: int, note) -> str:
        return f"note {n} (gone)" if note is None else f"note {n} (guid {note.guid!r}, LearnId {learn_id(note)!r})"

    found = find_note(col, guid, key)
    at = get_note(col, nid) if is_note_id(nid) else None
    if ours(at):
        return {**rec, "status": "verified", "note_id": nid, "others": [n for n in found if n != nid]}
    held = None if at is None else who(nid, at)
    if not found:
        if at is None:
            return {**rec, "status": "missing", "note_id": None}
        return {**rec, "status": "stale", "note_id": None,
                "error": f"{held} is not this item's note (guid {guid!r}, LearnId {key!r}) and no note carries that "
                         "identity: the note id was recorded in another collection or profile"}
    if len(found) == 1 and ours(get_note(col, found[0])):
        return {**rec, "status": "rediscovered", "note_id": found[0], "others": [],
                **({"displaced": held} if held else {})}
    return {**rec, "status": "conflict", "note_id": None, "candidates": found,
            "error": f"no single note carries both guid {guid!r} and LearnId {key!r}: "
                     + "; ".join(who(n, get_note(col, n)) for n in found)
                     + (f"; the recorded id holds {held}" if held else "")}


def note_state(col, nid: int) -> dict | None:
    from anki.errors import NotFoundError
    try:
        note = col.get_note(nid)
    except NotFoundError:
        return None
    cids = col.card_ids_of_note(nid)
    cards = []
    for cid in cids:
        c = col.get_card(cid)
        stats = col.card_stats_data(cid)
        revlog = sorted(([int(r.time), int(r.button_chosen), int(r.review_kind), int(r.interval)] for r in stats.revlog),
                        key=lambda x: x[0])
        ms = stats.memory_state if stats.HasField("memory_state") else None
        cards.append({"card_id": cid, "deck": col.decks.name(c.did), "type": int(c.type), "queue": int(c.queue),
                      "interval": int(c.ivl), "reps": int(c.reps), "lapses": int(c.lapses),
                      "due_date": (dt.datetime.fromtimestamp(stats.due_date).date().isoformat()
                                   if stats.HasField("due_date") else None),
                      "difficulty": round(ms.difficulty, 2) if ms else None,
                      "stability": round(ms.stability, 2) if ms else None,
                      "revlog": revlog})
    return {"note_id": nid, "guid": note.guid, "fields": {k: note[k] for k in note.keys()}, "tags": list(note.tags),
            "cards": cards}


def op_probe(req: dict) -> dict:
    from anki.buildinfo import version
    col = open_col(req["collection"])
    try:
        m = notetype(col, req["note_type"], create=False)
        did = col.decks.id_for_name(req["deck"])
        tagged = col.find_notes(f'"tag:{req["tag"]}"')
        return {"ok": True, "anki_version": version, "note_type": m is not None, "deck": did is not None,
                "tagged_notes": len(tagged), "notes_total": col.note_count(), "cards_total": col.card_count()}
    finally:
        col.close()


def op_push(req: dict) -> dict:
    deck = req["deck"]
    if not deck.strip() or deck.strip().lower() == "default":
        fail("refusing the generic 'Default' deck: give the topic its own deck in anki.json")
    col = open_col(req["collection"])
    results = []
    try:
        m = notetype(col, req["note_type"], create=True)
        did = col.decks.id(deck, create=True)
        for it in req["items"]:
            found = find_note(col, it["guid"], it["key"])
            if len(found) > 1:
                results.append({"key": it["key"], "action": "conflict", "note_ids": found,
                                "error": "more than one note carries this guid or LearnId: resolve in Anki"})
                continue
            if found:
                st = note_state(col, found[0])
                diff = sorted(k for k, v in it["fields"].items() if st["fields"].get(k) != v)
                results.append({"key": it["key"], "action": "adopted", "note_id": found[0], "fields_differ": diff})
                continue
            note = col.new_note(m)
            for k, v in it["fields"].items():
                note[k] = v
            note.guid = it["guid"]
            note.tags = it["tags"]
            col.add_note(note, did)
            results.append({"key": it["key"], "action": "added", "note_id": note.id})
    finally:
        col.close()
    # Reopen: what is on disk after close is what counts as handed over.
    col = open_col(req["collection"])
    try:
        did = col.decks.id_for_name(deck)
        for r in results:
            if r["action"] not in ("added", "adopted"):
                r["verified"] = False
                continue
            st = note_state(col, r["note_id"])
            problems = []
            if st is None:
                problems.append("note not found after reopening")
            else:
                if st["guid"] != next(i["guid"] for i in req["items"] if i["key"] == r["key"]):
                    problems.append(f"guid is {st['guid']}")
                if st["fields"].get("LearnId") != r["key"]:
                    problems.append(f"LearnId is {st['fields'].get('LearnId')!r}")
                if len(st["cards"]) != 1:
                    problems.append(f"{len(st['cards'])} cards, not 1")
                elif r["action"] == "added" and st["cards"][0]["deck"] != deck:
                    problems.append(f"card in deck {st['cards'][0]['deck']}")
            r["verified"] = not problems
            if problems:
                r["error"] = "; ".join(problems)
            elif st:
                r["card_id"] = st["cards"][0]["card_id"]
                r["deck"] = st["cards"][0]["deck"]
    finally:
        col.close()
    return {"ok": True, "deck_id": did, "results": results}


def op_pull(req: dict) -> dict:
    keys = [it.get("key") for it in req["items"]]
    if len(set(keys)) != len(keys):
        fail("pull: an item key is repeated in the request")
    col = open_col(req["collection"])
    try:
        items, identity, asked = {}, {}, set()
        for it in req["items"]:
            idn = identify(col, it)
            st = note_state(col, idn["note_id"]) if idn["status"] in ("verified", "rediscovered") else None
            items[it["key"]], identity[it["key"]] = st, idn
            if st:
                asked.add(st["note_id"])
        orphans = []
        for nid in col.find_notes(f'"tag:{req["tag"]}"'):
            if nid not in asked:
                n = col.get_note(nid)
                orphans.append({"note_id": nid, "guid": n.guid, "LearnId": n["LearnId"] if "LearnId" in n else None})
        return {"ok": True, "items": items, "identity": identity, "orphans": orphans}
    finally:
        col.close()


def remove_request_problems(req: dict) -> list[str]:
    """Why a remove request is refused before the collection is opened; [] when it names every note in full."""
    if "note_ids" in req:
        return ["bare note ids are refused: name each note by note_id, guid and key (its LearnId), so that a note id "
                "recorded in another collection or profile can never remove an unrelated note"]
    items, out = req.get("items"), []
    if not isinstance(req.get("note_type"), str) or not req["note_type"].strip():
        out.append("no note_type")
    if not isinstance(items, list) or not items:
        return out + ["no items"]
    for i, it in enumerate(items):
        if not isinstance(it, dict):
            out.append(f"item {i} is not an object")
            continue
        label = it.get("key") or f"item {i}"
        if not is_note_id(it.get("note_id")):
            out.append(f"{label}: note_id {it.get('note_id')!r} is not a note id")
        for f in ("guid", "key"):
            if not (isinstance(it.get(f), str) and it[f].strip()):
                out.append(f"{label}: no {f}")
    for f in ("note_id", "guid", "key"):
        vals = [it.get(f) for it in items if isinstance(it, dict)]
        rep = sorted({str(v) for v in vals if vals.count(v) > 1})
        if rep:
            out.append(f"{f} repeated in the request: {', '.join(rep)}")
    return out


def op_remove(req: dict) -> dict:
    """Remove the named notes, all or none: every item's note must be verified (see identify) before any is removed."""
    bad = remove_request_problems(req)
    if bad:
        fail("remove refused, the collection was not opened: " + "; ".join(bad), problems=bad)
    items = req["items"]
    col = open_col(req["collection"])
    try:
        identity, plan, gone, problems = {}, [], [], []
        for it in items:
            idn = identity[it["key"]] = identify(col, it)
            if idn["status"] == "missing":
                gone.append(it)
            elif idn["status"] == "rediscovered":
                problems.append(f"{it['key']}: stale note id {it['note_id']}: its guid and LearnId are on note "
                                f"{idn['note_id']}" + (f", and {idn['displaced']} sits at the recorded id"
                                                       if idn.get("displaced") else ""))
            elif idn["status"] != "verified":
                problems.append(f"{it['key']}: {idn['status']}: {idn.get('error')}")
            elif idn["others"]:
                problems.append(f"{it['key']}: notes {idn['others']} also carry its guid or LearnId (a copy made in "
                                "Anki?): resolve that in Anki first")
            else:
                note = get_note(col, it["note_id"])
                mt = (col.models.get(note.mid) or {}).get("name")
                if mt != req["note_type"]:
                    problems.append(f"{it['key']}: note {it['note_id']} has note type {mt!r}, not {req['note_type']!r}")
                else:
                    plan.append(it)
        if problems:
            return {"ok": False, "problems": problems, "identity": identity, "removed": [], "missing_before": [],
                    "still_there": [], "snapshots": {},
                    "error": f"remove refused, nothing was removed: {len(problems)} of {len(items)} item(s) do not "
                             "name their note exactly: " + "; ".join(problems)}
        nids = [it["note_id"] for it in plan]
        snap = {str(n): note_state(col, n) for n in nids}
        before = col.note_count()
        if nids:
            col.remove_notes(nids)
    finally:
        col.close()
    col = open_col(req["collection"])
    try:
        left = [n for n in nids if get_note(col, n) is not None]
        kept = [it["key"] for it in plan + gone if find_note(col, it["guid"], it["key"])]
        dropped = before - col.note_count()
    finally:
        col.close()
    errs = ([f"notes still present: {left}"] if left else []) \
        + ([f"notes still carrying the guid or LearnId of {kept}"] if kept else []) \
        + ([f"the collection lost {dropped} note(s), not {len(nids)}"] if dropped != len(nids) else [])
    return {"ok": not errs, "removed": nids, "missing_before": [it["note_id"] for it in gone], "still_there": left,
            "snapshots": snap, "identity": identity, **({"error": "; ".join(errs)} if errs else {})}


def op_test_create(req: dict) -> dict:
    if not test_folder(req["collection"]):
        fail(f"test-create works only in a folder holding {TEST_MARKER}")
    col = open_col(req["collection"], create=True)
    col.close()
    return {"ok": True}


def op_test_answer(req: dict) -> dict:
    """Answer the card of note `guid` with `rating` (1 again .. 4 easy) `times` times. Selftest only."""
    if not test_folder(req["collection"]):
        fail(f"test-answer works only in a folder holding {TEST_MARKER}")
    col = open_col(req["collection"])
    try:
        nid = col.db.scalar("select id from notes where guid = ?", req["guid"])
        cid = col.card_ids_of_note(nid)[0]
        for _ in range(req.get("times", 1)):
            c = col.get_card(cid)
            c.start_timer()
            states = col._backend.get_scheduling_states(cid)
            col.sched.answer_card(col.sched.build_answer(card=c, states=states, rating=req["rating"] - 1))
        c = col.get_card(cid)
        return {"ok": True, "lapses": c.lapses, "reps": c.reps}
    finally:
        col.close()


OPS = {"probe": op_probe, "push": op_push, "pull": op_pull, "remove": op_remove, "test-create": op_test_create,
       "test-answer": op_test_answer}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        fail("usage: anki_bridge.py REQUEST.json")
    with open(sys.argv[1], encoding="utf-8") as f:
        req = json.load(f)
    op = OPS.get(req.get("op"))
    if op is None:
        fail(f"unknown op {req.get('op')!r}")
    try:
        out = op(req)
    except SystemExit:
        raise
    except Exception as e:
        fail(f"{type(e).__name__}: {e}", trace=traceback.format_exc()[-2000:])
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
