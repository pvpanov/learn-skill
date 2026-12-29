#!/usr/bin/env python
r"""State for the `learn` skill: topics, the review queue, process feedback and the calendar plan.

Everything lives under one folder (default ~/learning, or $LEARN_HOME, or --home) as small
JSON/JSONL files an agent or the owner can read directly. This script exists so that ids, due dates,
spacing and the calendar diff are computed the same way by Claude, Codex and pi, not re-derived.

Why reviews double as the error log: a mistake worth remembering is a mistake worth re-testing, so
each record holds the error *and* the prompt that re-tests it. One record per weakness, no parallel
summaries.

Why the calendar is a diff, not a write: only Claude has the Google Calendar connector. `plan` prints
create/update/delete actions; whoever can reach the calendar executes them and calls `cal record`.
An agent without the connector leaves them pending and `status` shows the drift.

  python learn.py init
  python learn.py status [--date D] [--topic SLUG]     (also runs prep-check per booked session + the checklist)
  python learn.py topic new SLUG --type paper|concept|practical --goal "..."
  python learn.py topic next SLUG --date D --minutes N --task "..." [--slot morning|evening] [--at HH:MM]
  python learn.py topic prep SLUG --status ready|blocked --note "..." [--date D [--slot morning|evening]]
                             [--override "why"]     (ready runs ready-check and refuses on a FAIL; "ready"
                             means prepared for owner use under the current gate, never accepted by the owner)
  python learn.py topic set SLUG --status active|paused|done
  python learn.py prep-check SLUG D [--page PATH] [--run-date D]   (state checks only; never runs the page scripts;
                             includes the word-prompt check and the key's `Reviews:` selection against the queue on
                             the run date: each selected item due and with a box of its own, the rest keep their dates)
  python learn.py ready-check SLUG D [--page PATH] [--run-date D]   (prep-check + functional page checks + the
                             independent reader's last round on the page as it stands + its key comparison, which
                             also checks a KNOWN claim against the log entry it cites; any topic type)
  python learn.py coverage SLUG [--done ID ... [--evidence "..."]] [--theme ID] [--date D]   (a topic's coverage
                             ledger, coverage.md: rows owed, most overdue first; --done stamps the rows a session did
                             and the ledger's Updated date; a baseline row needs --evidence, written under the
                             ledger's "## Baseline samples", and a Baseline-blocked row is refused)
  python learn.py coverage SLUG --pick [--date D] [--repick "why"]   (draw the session's main activity by lot
                             among the outcome rows, weighted by how overdue each is; kept in picks.jsonl.
                             With Pick-from / Mix-from in the ledger head, prep-check holds the key to the draw
                             and to a `Mix:` line: grammar and words each at most 35% of the core minutes, and
                             grammar never leads two sessions running. From Baseline-from, the draw is a baseline
                             sample without replacement among the feasible missing rows)
  python learn.py review add --topic SLUG --prompt "..." --criterion "..." [--error "..."] [--evidence REF]
                             [--kind vocab|pattern|concept] [--target "word"] [--due D | --first-due-days N]
                             [--allow-soon "why"] [--supersedes ID]   (a first due date sooner than MIN_GAP_DAYS is
                             refused without it; --target: the one word a vocab item is after, which its prompt must
                             force and not contain; --supersedes: a part of a superseded combined item, scheduled fresh)
  python learn.py review result ID again|hard|good|easy [--note "..."] [--retry | --correct "why"]   (pass = good,
                             fail = again; grade the first, unaided attempt of an item due and not met in the last 2
                             days, once a day: a second grade is refused; --retry records a repair after reteaching,
                             schedule unchanged; --correct replaces today's grade from the schedule saved with it)
  python learn.py review ungraded ID --why "..." [--exposed]   (no grade: help, avoided target, broken prompt, failed
                             delivery; keeps the date and undoes a grade made today; --exposed when the owner saw the
                             answer, so the item still waits 2 days)
  python learn.py review supersede ID --why "..."   (close a combined item as a record, history kept; it is then
                             not graded, ungraded, deferred or edited)
  python learn.py review defer ID [--to D]          (default: 2 days after its last check)
  python learn.py review edit ID [--prompt "..."] [--criterion "..."] [--target "word"]
                             (rewrite the form or name the target; schedule unchanged; a graded vocab item keeps its word)
  python learn.py review list [--due [--date D] [--budget MIN]] [--topic SLUG]   (with --budget: the selection for
                             a session in the pilot's order and its `Reviews:` line; the rest keep their dates)
  python learn.py plan [--days 7] [--now ISO]
  python learn.py cal record KEY EVENT_ID   |   python learn.py cal forget KEY
  python learn.py feedback add "..." [--source owner|tutor] [--topic SLUG] [--rule SLUG] [--escaped "<gate it got past>"]
  python learn.py feedback tag ID [--rule SLUG] [--escaped "<gate>"]   |   python learn.py feedback rules
  python learn.py feedback caught ID --note "<what that row's check stopped, and where>"
  python learn.py feedback report [--out FILE]      (one local HTML page for the owner)
  python learn.py feedback list [--all]
  python learn.py feedback resolve ID --change "..." [--check "<script that enforces it>" | --no-check-possible "why"]
                                   [--escaped "<gate>"] [--replaces ID ... | --extends "<why no failed check is replaced>"]
                             (records the change; the row then AWAITS THE OWNER, it is not closed)
  python learn.py feedback accept ID --quote "<the owner's own words after using the changed thing>"
  python learn.py feedback reopen ID --quote "<the owner's words>"
  python learn.py anki enable SLUG --deck "..." --collection PATH [--python PATH]   (opt-in per topic: its word items go
                             to an Anki deck; references/anki.md. Then: anki check, anki seed [--dry-run], anki push
                             [--dry-run], anki pull, anki hard, anki list, anki unlink IDS|--all --why [--remove-notes])
  python learn.py selftest

Why the feedback commands detect repeats (owner, 2026-11-09: "repair the lane too, so we don't keep circling"):
a correction answered with a prose rule in SKILL.md came back, again and again. `feedback add` compares the
text with earlier rows (and the --rule tag) and prints REPEAT; a repeat cannot be resolved without naming the
check that now enforces it. The ledger is references/recurring-feedback.md.

Feedback states (2026-11-14): open -> awaiting-owner (a change was made) -> accepted | reopened; awaiting-owner
-> held (2026-12-10) after 2 logged sessions on a topic of the same type with no new row under the rule, back to awaiting-owner on a repeat. Only the owner's
words move a row to accepted; a tutor never records acceptance on the owner's behalf. A script passing is not
acceptance. Rows closed before this date keep the legacy status "resolved" (closed by the tutor, never confirmed).

Dates are local (the calendar connector resolves the owner's time zone). D accepts YYYY-MM-DD,
"today" or "tomorrow".

Review spacing is FSRS-6 (the scheduler Anki uses), at 90% target recall: each item carries a memory
stability S (days until recall falls to 90%) and difficulty D, updated from the grade and the days
since the last review. Kept from Anki: the four grades, interval fuzz, leeches (4 lapses: rewrite or
reteach the item rather than re-asking it). Not kept: decks, learning steps, sync, the optimizer. On
top of FSRS, a right answer always moves the item out (PASS_FLOOR): `good` at least 6 days and twice the
previous interval, `easy` at least 10 days and three times, `hard` at least 3 days and never shorter than
before; `again` comes back after 2 days. An item retires once its next interval would exceed 120 days. Rows written by the old 1/3/7/21 ladder
(`rung`, no `stability`) are converted when next graded.

Several sessions can be booked per topic (a weekend morning and evening, or tonight and Monday).
`topic next` adds one; a booking for the same date and slot replaces the old one, and every session
whose start has already passed (the one just run, or one that was missed) is dropped. Each booked
session gets its own calendar event; that day's due reviews ride with the day's first session.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

DEFAULT_HOME = Path(os.environ.get("LEARN_HOME", str(Path.home() / "learning")))
TYPES = ("paper", "concept", "practical")
LADDER = [1, 3, 7, 21]  # the pre-FSRS ladder; read only to convert old rows (`rung` k -> stability LADDER[k])

# FSRS-6 default parameters w0..w20, copied from py-fsrs v6.3.2 (open-spaced-repetition/py-fsrs, commit
# 9446cb06605c597a063aeee49f7d188d42e34dc2, fsrs/scheduler.py DEFAULT_PARAMETERS); the formulas below
# follow that file's _initial_stability/_initial_difficulty/_next_difficulty/_next_*_stability/
# _short_term_stability/_next_interval. Fuzz follows Anki rslib/src/scheduler/states/fuzz.rs (commit
# 9d447f0f73defd05fc81e79092eabb28627c5964), seeded from item id + reps as Anki seeds from card id + reps.
FSRS_W = (0.212, 1.2931, 2.3065, 8.2956, 6.4133, 0.8334, 3.0194, 0.001, 1.8722, 0.1666, 0.796,
          1.4835, 0.0614, 0.2629, 1.6483, 0.6014, 1.8729, 0.5425, 0.0912, 0.0658, 0.1542)
DESIRED_RETENTION = 0.9
MAX_INTERVAL = 365          # days
RETIRE_AFTER_DAYS = 120     # well-known items stop coming back once the next interval would exceed this
LEECH_LAPSES = 4            # lapses at which an item is flagged: rewrite or reteach it, don't re-ask
# A new item comes from material just worked in the session, so it first comes due a few days later, not
# tomorrow (owner, 2026-11-09: r011 came back the morning after S1 was answered and graded). From an error: 2.
FIRST_DUE_DAYS = 3
FIRST_DUE_DAYS_ERROR = 2
# No review falls due less than 2 days after a check on the same material (owner, 2026-11-09, f048/f049): the
# scheduler's minimum interval, and prep-check fails a due review checked less than this many days before.
MIN_GAP_DAYS = 2
# Floors on the next interval after a right answer, grade -> (fewest days, fewest multiples of the previous
# interval). Owner, 2026-11-19 (f136): r019 was `good` on 11-17 and came due again after 2 days, r015 `good` on
# 11-19 and again 2 days: "what's the point of repeating this endlessly". Cause: FSRS's young stabilities (first
# `good` 2.3 d, `again` 0.2 d, and under 1 d after a `good` at high difficulty) are meant to pass through Anki's
# same-day learning steps, which this script does not have; the MIN_GAP_DAYS floor then turned every grade of a
# young item into the same 2 days. Stability and difficulty stay pure FSRS; only the scheduled interval is lifted.
# `again` keeps MIN_GAP_DAYS. An item retires once its floored interval would pass RETIRE_AFTER_DAYS.
PASS_FLOOR = {2: (3, 1), 3: (6, 2), 4: (10, 3)}  # hard, good, easy
GRADES ={"again": 1, "hard": 2, "good": 3, "easy": 4}
GRADE_ALIASES = {"pass": "good", "fail": "again"}  # the pre-FSRS outcomes, still accepted
KINDS = ("vocab", "pattern", "concept")
# Calendar events are off (owner, 2026-11-09). `plan` and `cal` still work when called; `status` stays silent about
# the calendar while this is False (it printed "N pending change(s) - run plan and apply" every session).
CALENDAR_ON = False
LEECH_NOTE = "leech: rewrite or reteach, don't re-ask"

# Owner's cadence (2026-10-29): weekday morning brief + evening medium; weekends longer, both ends.
DEFAULT_SLOTS = {
    "weekday": [
        {"name": "morning", "start": "07:45", "end": "08:30"},
        {"name": "evening", "start": "20:30", "end": "21:15"},
    ],
    "weekend": [
        {"name": "morning", "start": "10:00", "end": "12:00"},
        {"name": "evening", "start": "19:30", "end": "21:30"},
    ],
}


# ---------- files ----------

def read_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data) -> None:
    write_text(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_jsonl(path: Path, rows: list[dict]) -> None:
    write_text(path, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


def write_text(path: Path, text: str) -> None:
    # Replace atomically so a reader never sees half a file.
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, path)


class State:
    def __init__(self, home: Path):
        self.home = home
        self.topics_dir = home / "topics"
        self.reviews_path = home / "reviews.jsonl"
        self.feedback_path = home / "feedback.jsonl"
        self.calendar_path = home / "calendar.json"
        self.slots_path = home / "slots.json"

    def topics(self) -> dict[str, dict]:
        out = {}
        if self.topics_dir.exists():
            for meta in sorted(self.topics_dir.glob("*/meta.json")):
                m = read_json(meta, {})
                out[m["slug"]] = m
        return out

    def topic(self, slug: str) -> dict:
        path = self.topics_dir / slug / "meta.json"
        if not path.exists():
            sys.exit(f"no topic '{slug}' (try: topic new {slug} --type ... --goal ...)")
        return read_json(path, {})

    def save_topic(self, meta: dict) -> None:
        write_json(self.topics_dir / meta["slug"] / "meta.json", meta)

    def topic_focus(self) -> dict[str, str]:
        """Only explicit one-line summaries from the local profile belong in topic output."""
        profile = self.home / "profile.md"
        if not profile.is_file():
            return {}
        focus = {}
        for line in profile.read_text(encoding="utf-8-sig").splitlines():
            match = re.fullmatch(r"\*\*Focus \(([a-z0-9][a-z0-9-]*)\)\*\*\s+(\S.*)", line)
            if match:
                slug, summary = match.groups()
                focus[slug] = summary
        return focus

    def slots(self) -> dict:
        return read_json(self.slots_path, DEFAULT_SLOTS)


# ---------- dates ----------

def parse_day(s: str | None, today: dt.date) -> dt.date:
    if s in (None, "today"):
        return today
    if s == "tomorrow":
        return today + dt.timedelta(days=1)
    return dt.date.fromisoformat(s)


def session_start(st: State, ns: dict) -> dt.datetime:
    day = dt.date.fromisoformat(ns["date"])
    if ns.get("at"):
        t = ns["at"]
    else:
        slots = st.slots()["weekend" if day.weekday() >= 5 else "weekday"]
        t = next((x["start"] for x in slots if x["name"] == (ns.get("slot") or "evening")), slots[-1]["start"])
    return dt.datetime.combine(day, dt.time()) + dt.timedelta(minutes=hm(t))


def booked(st: State, meta: dict) -> list[dict]:
    """Booked sessions, earliest first. State written before 2026-11-08 kept one `next_session`."""
    rows = meta.get("sessions")
    if rows is None:
        rows = [meta["next_session"]] if meta.get("next_session") else []
    return sorted(rows, key=lambda ns: session_start(st, ns))


def set_booked(st: State, meta: dict, rows: list[dict]) -> None:
    meta["sessions"] = sorted(rows, key=lambda ns: session_start(st, ns))
    meta.pop("next_session", None)


def next_id(rows: list[dict], prefix: str) -> str:
    nums = [int(r["id"][len(prefix):]) for r in rows if re.fullmatch(prefix + r"\d+", r.get("id", ""))]
    return f"{prefix}{(max(nums) + 1) if nums else 1:03d}"


# ---------- FSRS-6 ----------

_DECAY = -FSRS_W[20]
_FACTOR = 0.9 ** (1 / _DECAY) - 1


def rnd(x: float) -> int:
    return math.floor(x + 0.5)  # half away from zero for x >= 0, as Rust's round in Anki


def fsrs_init_s(g: int) -> float:
    return max(FSRS_W[g - 1], 0.001)


def fsrs_init_d(g: int, clamp: bool = True) -> float:
    d = FSRS_W[4] - math.exp(FSRS_W[5] * (g - 1)) + 1
    return min(max(d, 1.0), 10.0) if clamp else d


def fsrs_next_d(d: float, g: int) -> float:
    delta = -FSRS_W[6] * (g - 3)
    damped = d + (10.0 - d) * delta / 9.0                           # linear damping
    d2 = FSRS_W[7] * fsrs_init_d(4, clamp=False) + (1 - FSRS_W[7]) * damped  # mean reversion to D0(easy)
    return min(max(d2, 1.0), 10.0)


def fsrs_retrievability(s: float, elapsed: int) -> float:
    return (1 + _FACTOR * elapsed / s) ** _DECAY


def fsrs_next_s(s: float, d: float, g: int, elapsed: int) -> float:
    if elapsed < 1:  # same-day review: FSRS-6 short-term stability
        inc = math.exp(FSRS_W[17] * (g - 3 + FSRS_W[18])) * s ** -FSRS_W[19]
        if g > 1:
            inc = max(inc, 1.0)
        return max(s * inc, 0.001)
    r = fsrs_retrievability(s, elapsed)
    if g == 1:
        long_term = FSRS_W[11] * d ** -FSRS_W[12] * ((s + 1) ** FSRS_W[13] - 1) * math.exp((1 - r) * FSRS_W[14])
        return max(min(long_term, s / math.exp(FSRS_W[17] * FSRS_W[18])), 0.001)
    hard = FSRS_W[15] if g == 2 else 1
    easy = FSRS_W[16] if g == 4 else 1
    return max(s * (1 + math.exp(FSRS_W[8]) * (11 - d) * s ** -FSRS_W[9]
                    * (math.exp((1 - r) * FSRS_W[10]) - 1) * hard * easy), 0.001)


def fsrs_interval(s: float) -> float:
    """Days until predicted recall falls to DESIRED_RETENTION (unrounded; equals s at 0.9)."""
    return s / _FACTOR * (DESIRED_RETENTION ** (1 / _DECAY) - 1)


def fuzz_bounds(ivl: float, minimum: int) -> tuple[int, int]:
    minimum = min(minimum, MAX_INTERVAL)
    ivl = min(max(ivl, minimum), MAX_INTERVAL)
    delta = 0.0 if ivl < 2.5 else 1.0 + sum(f * max(min(ivl, end) - start, 0.0)
                                            for start, end, f in ((2.5, 7.0, 0.15), (7.0, 20.0, 0.1), (20.0, math.inf, 0.05)))
    lower = min(max(rnd(ivl - delta), minimum), MAX_INTERVAL)
    upper = min(max(rnd(ivl + delta), minimum), MAX_INTERVAL)
    if upper == lower and 2 < upper < MAX_INTERVAL:
        upper = lower + 1
    return lower, upper


def fuzzed_days(ivl: float, seed: str, minimum: int = 1) -> int:
    lower, upper = fuzz_bounds(ivl, minimum)
    frac = int(hashlib.sha256(seed.encode()).hexdigest()[:13], 16) / 16 ** 13  # deterministic, in [0, 1)
    return math.floor(lower + frac * (1 + upper - lower))


def fsrs_migrate(row: dict) -> None:
    """Give a ladder-era row (`rung`, no `stability`) FSRS state. Unreviewed rows stay `new`."""
    if "stability" in row:
        return
    graded = [(h["date"], GRADES.get(h.get("grade") or GRADE_ALIASES.get(h.get("result") or h.get("outcome"), "")))
              for h in row.get("history", []) if not h.get("retry")]
    graded = [(day, g) for day, g in graded if g]
    rung = row.pop("rung", 0) or 0
    row.setdefault("kind", "pattern")
    # A fail on an item's first grading is not a lapse (Anki counts lapses of reviewed items only).
    row.update(reps=len(graded), lapses=sum(1 for _, g in graded[1:] if g == 1), migrated_from_rung=rung)
    if not graded:
        row.update(stability=None, difficulty=None, last_review=None, interval=None, state="new")
        return
    s = float(LADDER[rung]) if rung > 0 else fsrs_init_s(graded[-1][1])
    row.update(stability=s, difficulty=fsrs_init_d(3), last_review=graded[-1][0], interval=LADDER[rung],
               state="relearning" if graded[-1][1] == 1 else "review")


def pass_floor(g: int, prev: int, elapsed: int) -> int:
    """Fewest days until the next review after grade `g`: an unaided right answer must move the item out.

    `prev` is the interval that was scheduled, `elapsed` the days the item really waited (longer when it was
    deferred or asked late); the multiple applies to the longer of the two, the gap the answer survived.
    """
    if g not in PASS_FLOOR:
        return MIN_GAP_DAYS
    days, times = PASS_FLOOR[g]
    base = prev if g == 2 else max(prev, elapsed)
    return min(max(days, base * times, MIN_GAP_DAYS), MAX_INTERVAL)


SCHEDULE_FIELDS = ("due", "status", "state", "stability", "difficulty", "last_review", "interval", "reps", "lapses",
                   "leech")


def fsrs_review(row: dict, grade: str, today: dt.date, snapshot: bool = False) -> dict:
    """Apply one graded review to `row` in place; return the history entry (with the schedule as it was before, when
    `snapshot`, so that a grade found wrong the same day can be undone: `void_today`)."""
    before = {k: row.get(k) for k in SCHEDULE_FIELDS if k in row} if "stability" in row else None
    fsrs_migrate(row)
    g = GRADES[grade]
    new = row["state"] == "new" or row["stability"] is None
    elapsed = 0 if new else max((today - dt.date.fromisoformat(row["last_review"])).days, 0)
    if new:
        s, d = fsrs_init_s(g), fsrs_init_d(g)
    else:
        s = fsrs_next_s(row["stability"], row["difficulty"], g, elapsed)
        d = fsrs_next_d(row["difficulty"], g)
        if g == 1 and (row["state"] == "review" or elapsed >= 1):  # a same-day re-fail is the same lapse
            row["lapses"] += 1
    ivl = fsrs_interval(s)
    minimum, prev = MIN_GAP_DAYS, row.get("interval")
    if g > 1 and not new and prev:  # Anki: fuzz may not shrink a passing interval below the previous one
        rounded, upper = rnd(ivl), fuzz_bounds(ivl, 1)[1]
        minimum = max(prev + 1 if rounded > prev else (prev if prev <= upper else 1), MIN_GAP_DAYS)
    floor = pass_floor(g, 0 if new else (prev or 0), elapsed)
    minimum = max(minimum, floor)
    days = fuzzed_days(ivl, f"{row['id']}:{row['reps']}", minimum)
    row.update(stability=round(s, 4), difficulty=round(d, 4), last_review=today.isoformat(), interval=days,
               reps=row["reps"] + 1, state="relearning" if g == 1 and not new else "review")
    if row["lapses"] >= LEECH_LAPSES:
        row["leech"] = True
    if g > 1 and max(ivl, floor) > RETIRE_AFTER_DAYS:
        row.update(status="retired", due=None)
    else:
        row["due"] = (today + dt.timedelta(days=days)).isoformat()
    entry = {"grade": grade, "elapsed_days": elapsed, "interval": None if row["due"] is None else days}
    if snapshot and before is not None:
        entry["before"] = before
    return entry


def reason(text: str | None, flag: str) -> str:
    """A stated reason: never blank (a `--why ""` must not withdraw a grade or close an item silently)."""
    if not re.search(r"[^\W\d_]{2}", text or ""):
        sys.exit(f"{flag} needs a reason in words")
    return " ".join(text.split())


REVIEWS_LOCK_WAIT = 20.0    # seconds a second writer (the Submit fork or the main session) waits for the first
REVIEWS_LOCK_STALE = 120.0  # a lock left by a killed process is cleared after this


class reviews_lock:
    """Exclusive lock on reviews.jsonl for one read-modify-write (a fork and the main session grading at once
    would otherwise lose one write). Released on any exit, refusals included; a stale one is cleared."""

    def __init__(self, st: State):
        self.path = st.reviews_path.with_name(st.reviews_path.name + ".lock")

    def __enter__(self):
        import time
        self.path.parent.mkdir(parents=True, exist_ok=True)
        until = time.monotonic() + REVIEWS_LOCK_WAIT
        while True:
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, f"{os.getpid()} {dt.datetime.now().isoformat(timespec='seconds')}\n".encode())
                os.close(fd)
                return self
            except FileExistsError:
                try:
                    if time.time() - self.path.stat().st_mtime > REVIEWS_LOCK_STALE:
                        self.path.unlink()
                        continue
                except FileNotFoundError:
                    continue
                if time.monotonic() > until:
                    sys.exit(f"{self.path.name}: another learn.py is writing the reviews (the Submit fork or the main "
                             f"session); run the command again. A lock older than {REVIEWS_LOCK_STALE:g} s is cleared "
                             "on its own")
                time.sleep(0.05)

    def __exit__(self, *exc):
        try:
            self.path.unlink()
        except FileNotFoundError:
            pass
        return False


def void_today(row: dict, today: dt.date, why: str) -> str | None:
    """Undo today's live first-attempt grade: restore the schedule saved with it and mark it voided (kept in the
    history). Returns the grade undone, or None when there was none."""
    for h in reversed(row["history"]):
        if h["date"] == today.isoformat() and h.get("grade") and not h.get("retry") and not h.get("voided"):
            if "before" not in h:
                sys.exit(f"{row['id']}: today's grade has no saved schedule (recorded before grades kept one); "
                         "correct it by hand in reviews.jsonl and say so in the log")
            for k in SCHEDULE_FIELDS:
                row.pop(k, None)
            row.update(h["before"])
            h["voided"] = why
            return h["grade"]
    return None


# ---------- commands ----------

def cmd_init(st: State, args) -> None:
    st.topics_dir.mkdir(parents=True, exist_ok=True)
    (st.home / "recordings").mkdir(exist_ok=True)
    if not st.slots_path.exists():
        write_json(st.slots_path, DEFAULT_SLOTS)
    for p in (st.reviews_path, st.feedback_path):
        if not p.exists():
            write_text(p, "")
    if not st.calendar_path.exists():
        write_json(st.calendar_path, {})
    print(f"ready: {st.home}")


def cmd_topic(st: State, args, now: dt.datetime) -> None:
    today = now.date()
    if args.action == "new":
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", args.slug):
            sys.exit("slug: lowercase letters, digits and hyphens")
        if (st.topics_dir / args.slug / "meta.json").exists():
            sys.exit(f"topic '{args.slug}' exists")
        meta = {"slug": args.slug, "type": args.type, "goal": args.goal or "", "status": "active",
                "created": today.isoformat(), "sessions": []}
        st.save_topic(meta)
        log = st.topics_dir / args.slug / "log.md"
        if not log.exists():
            write_text(log, f"# {args.slug}\n\nType: {args.type}\nGoal: {args.goal or '(set in first session)'}\n"
                            "Sources:\nOwner's emphasis / values for this topic:\n\n## Sessions\n")
        print(f"created topics/{args.slug}/ (meta.json, log.md)")
    elif args.action == "next":
        meta = st.topic(args.slug)
        new = {"date": parse_day(args.date, today).isoformat(), "minutes": args.minutes, "task": args.task,
               "slot": args.slot, "at": args.at, "prep": {"status": "pending", "note": ""}}
        if getattr(args, "page", None):
            new["page"] = args.page
        same = lambda ns: (ns["date"], ns.get("slot"), ns.get("at")) == (new["date"], new["slot"], new["at"])
        # A session whose start has passed was run (or missed): booking the next one closes it.
        keep = [ns for ns in booked(st, meta) if session_start(st, ns) > now and not same(ns)]
        set_booked(st, meta, keep + [new])
        st.save_topic(meta)
        print(f"{args.slug}: booked {new['date']} ({args.minutes} min): {args.task}")
        print("  booked now: " + ", ".join(f"{ns['date']} {ns.get('at') or ns.get('slot') or 'evening'}"
                                           for ns in meta["sessions"]))
    elif args.action == "prep":
        meta = st.topic(args.slug)
        rows = booked(st, meta)
        if args.date:
            day = parse_day(args.date, today).isoformat()
            rows = [ns for ns in rows if ns["date"] == day and (not args.slot or ns.get("slot") == args.slot)]
        if not rows:
            sys.exit(f"{args.slug}: no matching session booked")
        if getattr(args, "page", None):
            rows[0]["page"] = args.page
            set_booked(st, meta, booked(st, meta))
            st.save_topic(meta)
        prep = {"status": args.status, "note": args.note or ""}
        if args.status == "ready":  # ready means the slot-readiness gate passed (owner, 2026-11-09, f056)
            day = dt.date.fromisoformat(rows[0]["date"])
            out, _ = ready_findings(st, args.slug, day)
            fails = [msg for level, msg in out if level == "FAIL"]
            page_fails = [m for m in fails if not is_gate_side_fail(m)]
            if fails and not args.override:
                sys.exit(f"{args.slug}: ready-check fails for {day}; not marked ready:\n  " + "\n  ".join(fails)
                         + "\nFix them before the slot (slot time is never spent on tooling); --override \"<why>\" is "
                           "permitted only for gate-side calibration/runner blocks.")
            if page_fails and args.override:
                sys.exit(f"{args.slug}: --override refused for {day}: {len(page_fails)} page-side defect(s) remain "
                         "(--override may bypass only gate-side calibration or unavailable external runner blocks):\n  "
                         + "\n  ".join(page_fails))
            prep["gate"] = f"override: {args.override}" if fails else f"ready-check passed {today.isoformat()}"
            prep["gate_version"] = GATE_VERSION
        rows[0]["prep"] = prep
        set_booked(st, meta, booked(st, meta))  # same dicts: persists the edit, migrates old state
        st.save_topic(meta)
        print(f"{args.slug}: prep {args.status}" + (f" - {args.note}" if args.note else ""))
    elif args.action == "set":
        meta = st.topic(args.slug)
        meta["status"] = args.status
        if args.status != "active":
            set_booked(st, meta, [])
        st.save_topic(meta)
        print(f"{args.slug}: {args.status}")
    elif args.action == "list":
        focus = st.topic_focus()
        for m in st.topics().values():
            rows = booked(st, m)
            nxt = rows[0]["date"] + (f" +{len(rows) - 1}" if len(rows) > 1 else "") if rows else "-"
            print(f"{m['slug']:24} {m['type']:9} {m['status']:7} next={nxt}  {m['goal']}")
            if m["slug"] in focus:
                print(f"  Focus (profile.md) - {focus[m['slug']]}")


def first_due(args, today: dt.date) -> dt.date:
    """--due wins; else --first-due-days; else 2 days for an item made from an error, 3 otherwise.
    Never sooner than MIN_GAP_DAYS (owner, f048) unless --allow-soon gives a reason (Astra borrow review,
    2026-11-09: explicit dates silently bypassed the floor)."""
    if args.due:
        day = parse_day(args.due, today)
    else:
        day = today + dt.timedelta(days=args.first_due_days or (FIRST_DUE_DAYS_ERROR if args.error else FIRST_DUE_DAYS))
    floor = today + dt.timedelta(days=MIN_GAP_DAYS)
    if day < floor and not args.allow_soon:
        sys.exit(f"first due {day} is sooner than {floor} (MIN_GAP_DAYS {MIN_GAP_DAYS}: never the next morning, f048); "
                 "pass --allow-soon \"<why>\" if it really must")
    return day


def cmd_review(st: State, args, today: dt.date) -> None:
    rows = read_jsonl(st.reviews_path)
    if args.action == "add":
        st.topic(args.topic)
        row = {"id": next_id(rows, "r"), "topic": args.topic, "prompt": args.prompt, "criterion": args.criterion,
               "error": args.error or "", "evidence": args.evidence or "", "created": today.isoformat(),
               "due": first_due(args, today).isoformat(),
               "kind": args.kind, "history": [], "status": "active", "state": "new", "stability": None,
               "difficulty": None, "last_review": None, "interval": None, "reps": 0, "lapses": 0}
        if args.allow_soon:
            row["allow_soon"] = args.allow_soon
        anki = anki_topic(st, args.topic)
        if (args.front or args.extra) and not args.answer:
            sys.exit("--front and --extra belong to a card: give its --answer too")
        if args.answer:
            if args.kind != "vocab":
                sys.exit("--answer makes an Anki card, for vocab items only: patterns, sentences and context tasks "
                         "stay with the tutor")
            row["card"] = {"front": (args.front or args.prompt).strip(), "back": args.answer.strip(),
                           "extra": (args.extra or "").strip()}
        if args.tutor_only:
            row["tutor_only"] = reason(args.tutor_only, "--tutor-only")
        if anki and args.kind == "vocab" and not args.answer and not args.tutor_only:
            sys.exit(f"{args.topic} sends its words to Anki: give the card's learner-facing answer (--answer \"de wijk\", "
                     "with its article; --extra for a short note, --front when the card's cue differs from --prompt), "
                     "or keep the item with the tutor (--tutor-only \"<why>\")")
        if args.target is not None:
            row["target"] = clean_target(args.target)
            if args.kind == "vocab" and len(targets_of(row)) > 1:
                sys.exit("one target per item (pilot design, 2026-12-12: a hint or a miss on one word must not grade "
                         "another): add one vocab item per word")
        backlog = review_backlog(st, rows, args.topic, today)
        if backlog and not args.error and not args.supersedes and not (anki and row.get("card") and not row.get("tutor_only")):
            sys.exit(f"{backlog}: while more than one block is due, an item is added only for a new consequential "
                     "error or an unknown word (--error \"<what went wrong>\"), not for work that succeeded")
        if args.supersedes:
            old = next((r for r in rows if r["id"] == args.supersedes), None)
            if old is None or old["topic"] != args.topic or old["status"] != "superseded":
                sys.exit(f"--supersedes {args.supersedes}: not a superseded {args.topic} item; run "
                         f"`learn.py review supersede {args.supersedes} --why ...` first, so the combined item stops "
                         "being scheduled before its parts start (its interval is never copied to them)")
            row["supersedes"] = args.supersedes
        rows.append(row)
        write_jsonl(st.reviews_path, rows)
        print(f"{row['id']} due {row['due']}: {row['prompt']}{target_tag(row)}")
        for msg in vocab_prompt_problems(row):  # said now, not at the next prep; never refused (a session is running)
            print(f"  note: prep-check will fail this: {msg}")
        if anki and row.get("card") and not row.get("tutor_only"):
            bad = card_problems(row)
            for msg in bad:
                print(f"  note: not handed to Anki until fixed: {msg}")
            if not bad and not args.no_push:
                anki_push(st, args.topic, ids=[row["id"]], soft=True, today=today)
    elif args.action == "result":
        row = next((r for r in rows if r["id"] == args.id), None)
        if not row:
            sys.exit(f"no review {args.id}")
        grade = GRADE_ALIASES.get(args.outcome, args.outcome)
        refuse_handed(row, "it is graded in Anki")
        refuse_superseded(row, "grade the part items")
        if args.retry and args.correct:
            sys.exit("--retry records a repair; --correct replaces today's first-attempt grade: one or the other")
        if args.retry:
            # Repair, not retrieval (Astra borrow review, 2026-11-09): the retry after a miss and its reteaching is
            # history only; the unaided grade recorded earlier today stands and the schedule does not move.
            if not any(h["date"] == today.isoformat() and h.get("grade") and not h.get("retry") and not h.get("voided")
                       for h in row["history"]):
                sys.exit(f"{row['id']}: --retry follows today's unaided grade; record that first")
            row["history"].append({"date": today.isoformat(), "result": args.outcome, "grade": grade, "retry": True,
                                   "note": args.note or ""})
            write_jsonl(st.reviews_path, rows)
            print(f"{row['id']}: retry {args.outcome} recorded (repair; schedule unchanged, due {row['due']})")
            return
        # One first attempt per item and day (pilot design, 2026-12-12): a second Submit of the same box, a fork and
        # the main session both grading, or a grade after the item was ruled ungraded never moves the schedule twice.
        first = [h for h in row["history"] if h["date"] == today.isoformat() and not h.get("retry") and not h.get("voided")]
        if first and not args.correct:
            h = first[-1]
            sys.exit(f"{row['id']}: today's first attempt is already recorded ("
                     + (f"{h['grade']}" if h.get("grade") else f"ungraded: {h.get('ungraded')}")
                     + "); a second grade is refused (a duplicate Submit). A repair after reteaching: --retry. A grade "
                       "that was wrong (a cue gave the answer, the delivery failed): --correct \"<why>\"")
        if args.correct:
            args.correct = reason(args.correct, "--correct")
            if not first:
                sys.exit(f"{row['id']}: --correct replaces today's first-attempt record, and there is none")
            void_today(row, today, args.correct)  # restores the schedule, a retirement by that grade included
            for h in first:
                h.setdefault("voided", args.correct)
        else:
            # A new grade only for an item in the queue, due on the day and not met in the last MIN_GAP_DAYS (a
            # retired item, a box answered early or a next-day duplicate is not a first attempt to schedule from).
            seen = last_seen(row)
            if row["status"] != "active" or not row.get("due"):
                sys.exit(f"{row['id']} is {row['status']}: not graded (a grade found wrong today: --correct \"<why>\")")
            if row["due"] > today.isoformat():
                sys.exit(f"{row['id']} is not due until {row['due']}: not graded, it keeps its date")
            if seen and (today - seen).days < MIN_GAP_DAYS:
                sys.exit(f"{row['id']} was met on {seen}, {(today - seen).days} day(s) ago: a next-day check is not "
                         "graded (`review ungraded --why`), it keeps its date")
        entry = fsrs_review(row, grade, today, snapshot=True)
        row["history"].append({"date": today.isoformat(), "result": args.outcome, **entry, "note": args.note or ""}
                              | ({"corrects": args.correct} if args.correct else {}))
        write_jsonl(st.reviews_path, rows)
        print(f"{row['id']}: {args.outcome} -> " + (f"due {row['due']}" if row["due"] else "retired")
              + f" (stability {row['stability']:.1f}d, difficulty {row['difficulty']:.1f}, lapses {row['lapses']})"
              + (f"  [{LEECH_NOTE}]" if row.get("leech") else ""))
    elif args.action == "ungraded":
        # Pilot design, 2026-12-12: no grade where the page or earlier feedback gave the answer, the target was
        # avoided in acceptable free production, the prompt was broken or invalid, the delivery failed, or the
        # assistance is unknown. The item keeps its date; a grade already made today is undone (its record stays).
        # --exposed: the owner saw the answer (the page or earlier feedback gave it), so the item still waits
        # MIN_GAP_DAYS; without it (no opportunity, broken prompt, failed delivery) nothing delays the item.
        row = next((r for r in rows if r["id"] == args.id), None)
        if not row:
            sys.exit(f"no review {args.id}")
        refuse_handed(row, "its Anki log is the record")
        refuse_superseded(row, "its history stays as it was")
        why = reason(args.why, "--why")
        if any(h["date"] == today.isoformat() and h.get("ungraded") and not h.get("voided") for h in row["history"]):
            print(f"{row['id']}: already ungraded today (due {row['due']})")
            return
        undone = void_today(row, today, why)
        row["history"].append({"date": today.isoformat(), "ungraded": why} | ({"exposed": True} if args.exposed else {}))
        write_jsonl(st.reviews_path, rows)
        print(f"{row['id']}: ungraded ({why}); " + (f"today's {undone} undone; " if undone else "")
              + f"schedule unchanged, due {row['due']}"
              + (f"; seen today, so not selected before {today + dt.timedelta(days=MIN_GAP_DAYS)}" if args.exposed else ""))
    elif args.action == "supersede":
        # Pilot design, 2026-12-12: a combined item (two words in one card) is closed as a record, history and
        # schedule kept as they were; its parts are new items (`review add --supersedes ID`) scheduled from their own
        # fresh attempts. Never copy the combined interval to both words. In the pilot itself a combined item that
        # comes due is left alone and its parts are practised for diagnosis only.
        row = next((r for r in rows if r["id"] == args.id), None)
        if not row:
            sys.exit(f"no review {args.id}")
        refuse_handed(row, "bring it back first")
        if row["status"] == "superseded":
            sys.exit(f"{row['id']} is already superseded ({row['superseded']['date']})")
        row["superseded"] = {"date": today.isoformat(), "why": reason(args.why, "--why"), "status": row["status"],
                             "due": row.get("due")}
        row.update(status="superseded", due=None)
        write_jsonl(st.reviews_path, rows)
        print(f"{row['id']} superseded: history and last schedule kept on the record ({row['superseded']['due']}); add "
              f"its parts with `learn.py review add --topic {row['topic']} --supersedes {row['id']} ...`")
    elif args.action == "defer":
        row = next((r for r in rows if r["id"] == args.id), None)
        if not row:
            sys.exit(f"no review {args.id}")
        refuse_handed(row, "Anki sets its date")
        refuse_superseded(row, "its history stays as it was")
        floor = last_check(row) + dt.timedelta(days=MIN_GAP_DAYS)
        to = parse_day(args.to, today) if args.to else max(floor, today + dt.timedelta(days=1))
        if to < floor:
            sys.exit(f"{row['id']} was last checked {last_check(row)}: not before {floor} (MIN_GAP_DAYS {MIN_GAP_DAYS})")
        row.setdefault("deferrals", []).append({"date": today.isoformat(), "from": row.get("due"), "to": to.isoformat()})
        row["due"] = to.isoformat()
        write_jsonl(st.reviews_path, rows)
        print(f"{row['id']} deferred to {row['due']}")
    elif args.action == "edit":
        # Rewrite an item's form (f065: every Dutch prompt was "Translate:"); the schedule and history stay.
        row = next((r for r in rows if r["id"] == args.id), None)
        if not row:
            sys.exit(f"no review {args.id}")
        refuse_handed(row, "its card is edited in Anki")
        refuse_superseded(row, "its history stays as it was")
        if not (args.prompt or args.criterion or args.target is not None or args.answer or args.front or args.extra
                or args.tutor_only):
            sys.exit("review edit needs --prompt, --criterion, --target, --answer, --front, --extra and/or --tutor-only")
        if (args.answer or args.front or args.extra) and row.get("kind") != "vocab":
            sys.exit("a card (--answer, --front, --extra) is for vocab items only")
        if (args.front or args.extra) and not (args.answer or row.get("card")):
            sys.exit("--front and --extra belong to a card: give its --answer too")
        target = clean_target(args.target) if args.target is not None else None
        if target is not None and row.get("kind") == "vocab":
            if len(targets_of({"target": target})) > 1:
                sys.exit("one target per item: a vocab item names one word (add one item per word)")
            graded = [h for h in row["history"] if exposed(h) and "ungraded" not in h]
            if graded and row.get("target") not in (None, target):
                sys.exit(f"{row['id']} was practised as '{row['target']}': its schedule belongs to that word. A new "
                         "word is a new item (`review add`); a combined item is closed with `review supersede`")
        if args.prompt or args.criterion or (target is not None and row.get("target") not in (None, target)):
            old = {"date": today.isoformat(), "prompt": row["prompt"], "criterion": row["criterion"]}
            if target is not None and row.get("target") not in (None, target):
                old["target"] = row["target"]  # a first target on an old row is not a rewrite: nothing to keep
            row.setdefault("edits", []).append(old)
        row["prompt"] = args.prompt or row["prompt"]
        row["criterion"] = args.criterion or row["criterion"]
        if target is not None:
            row["target"] = target
        if args.answer or args.front or args.extra:
            old_card = row.get("card")
            c = dict(old_card or {"front": "", "back": "", "extra": ""})
            c.update({k: v.strip() for k, v in (("back", args.answer), ("front", args.front), ("extra", args.extra)) if v})
            c["front"] = c.get("front") or row["prompt"]
            if old_card and old_card != c:
                row.setdefault("edits", []).append({"date": today.isoformat(), "card": old_card})
            row["card"] = c
        if args.tutor_only:
            row["tutor_only"] = reason(args.tutor_only, "--tutor-only")
        write_jsonl(st.reviews_path, rows)
        print(f"{row['id']} edited (due {row['due']}): {row['prompt']}{target_tag(row)}"
              + (f"  [card: {card_of(row)['front']} -> {card_of(row)['back']}]" if row.get("card") else ""))
        for msg in vocab_prompt_problems(row):
            print(f"  note: prep-check will fail this: {msg}")
        if row.get("card") and anki_topic(st, row["topic"]) and not row.get("tutor_only"):
            for msg in card_problems(row):
                print(f"  note: not handed to Anki until fixed: {msg}")
    elif args.action == "list":
        day = parse_day(args.date, today)
        live = [r for r in rows if r["status"] == "active" and r.get("due") and (not args.topic or r["topic"] == args.topic)]
        line = lambda r: (f"{r['id']} {r['topic']:20} {r.get('kind', 'pattern'):7} due {r['due']}  {r['prompt']}"
                          + target_tag(r) + (f"  [{LEECH_NOTE}]" if r.get("leech") else ""))
        if not args.due:
            for r in rows:
                if r["status"] == "active" and (not args.topic or r["topic"] == args.topic):
                    print(line(r))
            return
        # Due on the run date, in the pilot's order; with --budget, the selection that fits and the rest of the queue.
        due = [r for r in live if r["due"] <= day.isoformat()]
        eligible = [r for r in due if (day - last_check(r)).days >= MIN_GAP_DAYS]
        chosen, kept = select_reviews(eligible, args.budget)
        for r in chosen:
            print(("select " if args.budget is not None else "") + line(r)
                  + ("  [missed last time]" if last_grade(r) == "again" else ""))
        for r in kept:
            print("queue  " + line(r) + "  (keeps its date)")
        for r in due:
            if r not in eligible:
                print(f"wait   {line(r)}  (checked {last_check(r)}: under {MIN_GAP_DAYS} days)")
        if args.budget is not None:
            spent = sum(review_minutes(r) for r in chosen)
            print(f"Reviews: {', '.join(r['id'] for r in chosen) or 'none'}   ({spent:g} of {args.budget:g} min; "
                  f"{len(kept)} keep their dates)")


# ---------- feedback and the repeat detector ----------

# Owner, 2026-11-09: the same corrections came back after being "resolved" with prose in SKILL.md (example-first
# 3x, per-answer page submit 3x+). A repeat is detected here and cannot be resolved without naming its check.
SKILL_DIR = Path(__file__).resolve().parent.parent
LEDGER = "references/recurring-feedback.md"
# Set-cosine of stemmed content words. Calibrated on f001-f058: wording overlap is a weak signal (true repeats
# f041/f042 score 0.20, unrelated f052/f043 0.29), so the --rule tag is the reliable one; at 0.34 only near-verbatim
# repeats auto-flag, and from 0.20 the closest row is shown as a hint to tag.
REPEAT_THRESHOLD = 0.34
SIMILAR_HINT = 0.20
_STOP = set("""the a an and or but to of in on for with at by from as is are was were be been being it its this that
these those i me my you your we our they them their he she his her not no do does did done don so if then than there
here what which who when where why how all any each every just only also too very can could should would will must may
might need needs into out up about after before over under again more most some such own same other one two get got
has have had like make made keep kept still even now yet way one's owner tutor""".split())


def _tokens(text: str) -> set[str]:
    # Crude stem: the first 6 letters, so submit/submitted and review/reviews meet.
    return {w[:6] for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) >= 3 and w not in _STOP}


def similarity(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    return len(ta & tb) / math.sqrt(len(ta) * len(tb)) if ta and tb else 0.0


def find_repeat(rows: list[dict], text: str, rule: str | None) -> tuple[dict | None, str, dict | None, float]:
    """(repeated row, rule, closest row, its score): the first row with the same rule tag, else the closest text."""
    best = max(rows, key=lambda r: similarity(text, r["text"]), default=None)
    score = similarity(text, best["text"]) if best else 0.0
    if rule:
        same = [r for r in rows if r.get("rule") == rule]
        if same:
            return same[0], rule, best, score
    if best and score >= REPEAT_THRESHOLD and not rule:
        return best, best.get("rule") or "", best, score
    return None, rule or "", best, score


def rule_count(rows: list[dict], rule: str) -> int:
    return sum(1 for r in rows if rule and r.get("rule") == rule)


def check_refs_ok(check: str) -> str | None:
    """A --check must name the script, page template or file that enforces the rule, and it must exist."""
    refs = re.findall(r"[\w./\\:-]+\.(?:py|js|mjs|html|ps1)\b", check)
    if not refs:
        return "name the script or template that enforces it (e.g. 'learn.py ready-check ...')"
    for ref in refs:
        p = Path(ref)
        cands = [p] if p.is_absolute() else [SKILL_DIR / p, SKILL_DIR / "scripts" / p, SKILL_DIR / "assets" / p]
        if not any(c.exists() for c in cands):
            return f"{ref} does not exist (looked in {SKILL_DIR}/, scripts/, assets/)"
    return None


OPEN_STATES = ("open", "reopened")  # awaiting-owner = changed, not yet confirmed; accepted = the owner said so
# handed-off = another lane owns the fix (handed_to names it); it leaves the open count but stays on triage.
# Drain (owner, 2026-11-15: "do you have a mechanism to drain the feedback?" / "should be a recurring mechanism"):
# an open row older than OPEN_DUE_DAYS is overdue and worked during prep (prep-check warns); a change awaiting the
# owner longer than ASK_AFTER_DAYS is put to them as one batch (`feedback confirm`), at a session close or in the
# weekly ai-hub check-in, which reads `feedback queue --json`.
OPEN_DUE_DAYS = 3
ASK_AFTER_DAYS = 7


def fb_age(r: dict, today: dt.date) -> int:
    """Days the row has waited in its current state."""
    if r["status"] == "reopened" and r.get("reopenings"):
        since = r["reopenings"][-1]["date"]
    elif r["status"] == "awaiting-owner":
        since = r.get("changed") or r["date"]
    elif r["status"] == "handed-off":
        since = r.get("handed_off") or r["date"]
    else:
        since = r["date"]
    return (today - dt.date.fromisoformat(since)).days


def fb_queue(rows: list[dict], today: dt.date) -> dict:
    opened = [r for r in rows if r["status"] in OPEN_STATES]
    waiting = [r for r in rows if r["status"] == "awaiting-owner"]
    return {"open": len(opened), "overdue": [r["id"] for r in opened if fb_age(r, today) > OPEN_DUE_DAYS],
            "handedOff": [r["id"] for r in rows if r["status"] == "handed-off"],
            "awaiting": len(waiting), "awaitingStale": [r["id"] for r in waiting if fb_age(r, today) > ASK_AFTER_DAYS],
            "held": sum(1 for r in rows if r["status"] == "held"),
            "oldestOpenDays": max((fb_age(r, today) for r in opened), default=0),
            "openDueDays": OPEN_DUE_DAYS, "askAfterDays": ASK_AFTER_DAYS}


def fb_line(r: dict, today: dt.date, width: int = 160) -> str:
    topic = f"/{r['topic']}" if r.get("topic") else ""
    return f"{r['id']} [{r['source']}{topic}] {fb_age(r, today)} d: {r['text'][:width]}"


def apply_owner_verdict(row: dict, action: str, quote: str, today: dt.date) -> None:
    """accept / reopen one row on the owner's quoted words (callers check the state first)."""
    if action == "accept":
        row.update(status="accepted", accepted=today.isoformat(), accept_quote=quote)
        print(f"{row['id']} accepted by the owner ({today.isoformat()}): \"{quote}\"")
    else:
        row.setdefault("reopenings", []).append({"date": today.isoformat(), "quote": quote,
                                                  "was": row["status"], "change": row.get("change", "")})
        row["status"] = "reopened"
        print(f"{row['id']} reopened ({today.isoformat()}): the change did not hold. A prose fix has failed; "
              "amend the owner of the defect and add a regression case")


# f151 (owner, 2026-12-10: "overall need a system for filing this kind of general teaching failures to improve the
# learning lane overall"). The queue existed; what was missing: which gate a failure got past (escaped), whether a
# check ever caught anything or was only ever got past (catches / misses), and a page the owner can read (report).
# held (owner, 2026-12-10, asked whether a row should close on its own after sessions without a repeat: "do your
# recommendation"): a changed row with HOLD_AFTER_SESSIONS logged sessions after its change and no later row under
# its rule leaves the owner's confirm list. It is not accepted: accepted is only ever the owner's quoted words.
# f158 (2026-12-10, the outside review of the lane, section 5: a change is exercised only by a session of the kind
# it was made for; three sessions of Dutch drill say nothing about a rule for concept pages): the sessions counted
# are those on a topic of the row's own type (concept, paper, practical), and two of them are enough.
HOLD_AFTER_SESSIONS = 2
HOLD_RULE = f"{HOLD_AFTER_SESSIONS} sessions on a topic of the same type (concept, paper, practical) without a repeat"
CHECKED_STATES = ("awaiting-owner", "held", "accepted", "resolved")


def fb_num(r: dict) -> int:
    return int(re.sub(r"\D", "", r["id"]) or 0)


def fb_changed(r: dict) -> str:
    """The day the row's change was made (rows closed before 2026-11-14 carry `resolved`)."""
    return r.get("changed") or r.get("resolved") or r["date"]


def fb_after_change(later: dict, r: dict) -> bool:
    """Was `later` filed after `r`'s change existed? Exact when both carry a time (rows from 2026-12-10 on). Else
    by day; a row filed on the day of the change counts as after it (a hold or a check is not credited with a
    doubtful case) unless it was itself repaired that day: rows filed and repaired in one batch are one repair."""
    if fb_num(later) <= fb_num(r):
        return False
    if later.get("at") and r.get("changed_at"):
        return later["at"] > r["changed_at"]
    if later["date"] == fb_changed(r):
        return (later.get("changed") or later.get("resolved")) != later["date"]
    return later["date"] > fb_changed(r)


def fb_later_same_rule(rows: list[dict], r: dict) -> list[dict]:
    return [x for x in rows if r.get("rule") and x.get("rule") == r["rule"] and x is not r and fb_after_change(x, r)]


class SessionDates(list):
    """Every logged session date, with the dates per topic type (`by_type`; "" for a topic with no meta.json) and
    each topic's type (`topic_type`)."""
    by_type: dict[str, list[dt.date]]
    topic_type: dict[str, str]


def all_session_dates(st: State) -> SessionDates:
    """Every `### <date>` session heading in every topic log (sittings are not such headings)."""
    out = SessionDates()
    out.by_type, out.topic_type = {}, {}
    if st.topics_dir.exists():
        for log in sorted(st.topics_dir.glob("*/log.md")):
            typ = str(read_json(log.parent / "meta.json", {}).get("type") or "")
            out.topic_type[log.parent.name] = typ
            for d in _SESSION_HEAD.findall(log.read_text(encoding="utf-8")):
                try:
                    out.append(dt.date.fromisoformat(d))
                    out.by_type.setdefault(typ, []).append(out[-1])
                except ValueError:
                    pass
    return out


def fb_row_type(r: dict, sessions: list[dt.date]) -> str:
    """The type of the row's topic ("" when the row names no topic, or one with no known type)."""
    return (getattr(sessions, "topic_type", None) or {}).get(r.get("topic") or "", "")


def fb_sessions_since(r: dict, sessions: list[dt.date]) -> int:
    """Sessions logged after the row's change on a topic of the row's own type. A row with no topic (or a topic
    of no known type) is counted on the single type with the most sessions since: two sessions of one kind, not
    one of each. A plain list of dates (no types known) counts them all."""
    since = dt.date.fromisoformat(fb_changed(r))
    by = getattr(sessions, "by_type", None)
    if by is None:
        return sum(1 for d in sessions if d > since)
    typ = fb_row_type(r, sessions)
    if typ:
        return sum(1 for d in by.get(typ, []) if d > since)
    return max((sum(1 for d in ds if d > since) for ds in by.values()), default=0)


class Swept(tuple):
    """(ids newly held, ids no longer held because the rule came back), plus `.unheld`: ids held under an earlier
    form of the hold rule that the rule as it stands does not hold."""
    unheld: list[str]


def fb_sweep_held(rows: list[dict], sessions: list[dt.date], today: dt.date) -> tuple[list[str], list[str]]:
    """awaiting-owner -> held once the change has stood for HOLD_AFTER_SESSIONS sessions on a topic of the row's
    type with no later row under its rule; held -> awaiting-owner when such a row has since been filed, or when
    the row does not meet the rule as it stands (it was held under an earlier form of it)."""
    held, broken, unheld = [], [], []
    for r in rows:
        if r["status"] not in ("awaiting-owner", "held"):
            continue
        later = fb_later_same_rule(rows, r)
        n = fb_sessions_since(r, sessions)
        if r["status"] == "awaiting-owner" and n >= HOLD_AFTER_SESSIONS and not later:
            r.update(status="held", held=today.isoformat(), held_sessions=n, held_type=fb_row_type(r, sessions))
            held.append(r["id"])
        elif r["status"] == "held" and later:
            r["status"] = "awaiting-owner"
            r.setdefault("hold_broken", []).append({"date": today.isoformat(), "by": [x["id"] for x in later]})
            broken.append(r["id"])
        elif r["status"] == "held" and n < HOLD_AFTER_SESSIONS:
            r["status"] = "awaiting-owner"
            r.setdefault("hold_reviewed", []).append({
                "date": today.isoformat(), "was_held": r.pop("held", None), "was_sessions": r.pop("held_sessions", None),
                "why": f"{n} of {HOLD_AFTER_SESSIONS} sessions on a {fb_row_type(r, sessions) or 'same-type'} topic since the change"})
            unheld.append(r["id"])
        elif r["status"] == "held" and (r.get("held_sessions") != n or "held_type" not in r):
            r.update(held_sessions=n, held_type=fb_row_type(r, sessions))   # counted the way the rule now counts
    out = Swept((held, broken))
    out.unheld = unheld
    return out


def fb_checks(rows: list[dict]) -> dict[str, list[dict]]:
    """Per rule, each check entry still in force (a row with `check`, not replaced, whose change stands) with the
    evidence on it: `caught` (recorded with `feedback caught`) and `missed` (rows filed under the rule after the
    check existed). `replace` marks an entry that has been got past and has never been recorded catching anything."""
    out: dict[str, list[dict]] = {}
    for r in rows:
        if not r.get("check") or r.get("replaced_by") or r["status"] not in CHECKED_STATES:
            continue
        missed = [x["id"] for x in fb_later_same_rule(rows, r)]
        caught = r.get("catches") or []
        out.setdefault(r.get("rule") or "(untagged)", []).append(
            {"id": r["id"], "check": r["check"], "since": fb_changed(r), "caught": caught, "missed": missed,
             "replace": bool(missed) and not caught})
    return out


def fb_gate_words(text: str) -> set[str]:
    return _tokens(text) - {"check", "gate", "script", "page", "learn", "rule"}


def fb_report_html(rows: list[dict], sessions: list[dt.date], today: dt.date) -> str:
    """One plain page for the owner: no server, no script. Topics appear only as 'seen on'."""
    import html as htmlmod

    e = lambda t: htmlmod.escape(str(t), quote=True)
    by_rule: dict[str, list[dict]] = {}
    for r in rows:
        by_rule.setdefault(r.get("rule") or "(untagged)", []).append(r)
    checks = fb_checks(rows)
    counts = {k: sum(1 for r in rows if r["status"] == k) for k in
              ("open", "reopened", "handed-off", "awaiting-owner", "held", "accepted", "resolved")}
    seen = lambda r: f" <span class=dim>seen on {e(r['topic'])}</span>" if r.get("topic") else ""
    row_li = lambda r, extra="": (f"<li><b>{e(r['id'])}</b> {e(r['date'])} <span class=dim>{e(r.get('rule') or 'untagged')}"
                                  f"</span>{seen(r)}: {e(r['text'][:400])}{extra}</li>")
    out = [f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Teaching failures: the feedback queue</title>
<style>
body{{font:15px/1.5 system-ui,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem;color:#1c1c1c;background:#fcfcfa}}
h1{{font-size:1.5rem}} h2{{font-size:1.15rem;margin-top:2.2rem;border-bottom:1px solid #ccc;padding-bottom:.2rem}}
table{{border-collapse:collapse;width:100%}} th,td{{text-align:left;vertical-align:top;padding:.35rem .5rem;border-bottom:1px solid #e3e3e3}}
th{{font-size:.8rem;text-transform:uppercase;letter-spacing:.04em;color:#555}}
.dim{{color:#666;font-size:.88em}} .bad{{color:#a02020;font-weight:600}} .ok{{color:#1d6b2f;font-weight:600}}
.num{{text-align:right;white-space:nowrap}} li{{margin:.3rem 0}} ul{{padding-left:1.2rem}} code{{font-size:.9em}}
</style></head><body>
<h1>Teaching failures: the feedback queue</h1>
<p class=dim>Written {e(today.isoformat())} by <code>learn.py feedback report</code> from {len(rows)} rows. Every row is
a general rule for all learning; the topic is only where it was seen.</p>
<p><b>{counts['open'] + counts['reopened']}</b> open (no change yet) &middot; <b>{counts['awaiting-owner']}</b> changed,
inside the {HOLD_AFTER_SESSIONS}-session window or repeated since &middot; <b>{counts['held']}</b> held (changed, then
{HOLD_AFTER_SESSIONS} sessions on a topic of the same type without a repeat; not confirmed by you) &middot; <b>{counts['accepted']}</b> accepted in your
words &middot; {counts['resolved']} closed before 2026-11-14 &middot; {counts['handed-off']} handed to another lane.</p>
<h2>Rules, most repeated first</h2>
<table><tr><th>Rule</th><th class=num>Times</th><th>Last</th><th>Checks: caught / got past</th></tr>"""]
    for rule, rs in sorted(by_rule.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        last = max(rs, key=fb_num)
        cl = []
        for c in checks.get(rule, []):
            cls = "bad" if c["replace"] else ("ok" if c["caught"] else "dim")
            verdict = ("got past, never caught anything: replace" if c["replace"]
                       else "has caught" if c["caught"] else "no evidence either way")
            cl.append(f"<li><span class={cls}>{len(c['caught'])} / {len(c['missed'])} &middot; {verdict}</span> "
                      f"<span class=dim>({e(c['id'])}, since {e(c['since'])})</span> {e(c['check'][:220])}"
                      + (f" <span class=dim>got past by {e(' '.join(c['missed'][:12]))}</span>" if c["missed"] else "")
                      + "</li>")
        out.append(f"<tr><td><b>{e(rule)}</b></td><td class=num>{len(rs)}</td><td>{e(last['date'])} <span class=dim>"
                   f"{e(last['id'])}</span></td><td>{'<ul>' + ''.join(cl) + '</ul>' if cl else '<span class=dim>no check</span>'}</td></tr>")
    out.append("</table>")
    gates: dict[str, list[dict]] = {}
    for r in rows:
        if r.get("escaped"):
            gates.setdefault(r["escaped"], []).append(r)
    out.append("<h2>Which gate each failure got past</h2>")
    if gates:
        out.append("<table><tr><th>Gate</th><th class=num>Failures</th><th>Rows</th></tr>")
        for g, rs in sorted(gates.items(), key=lambda kv: -len(kv[1])):
            out.append(f"<tr><td>{e(g)}</td><td class=num>{len(rs)}</td><td>{e(' '.join(r['id'] for r in rs))}</td></tr>")
        out.append("</table>")
    out.append(f"<p class=dim>Recorded from 2026-12-10 on; {sum(1 for r in rows if not r.get('escaped'))} earlier rows "
               "carry no gate.</p>")
    opened = [r for r in rows if r["status"] in OPEN_STATES]
    out.append(f"<h2>Open: no change made yet ({len(opened)})</h2><ul>"
               + "".join(row_li(r, f" <span class=dim>{fb_age(r, today)} d</span>") for r in opened) + "</ul>")
    repeats = [(r, [c for c in checks.get(r.get("rule") or "", []) if r["id"] in c["missed"]]) for r in rows]
    repeats = [(r, cs) for r, cs in repeats if cs]
    out.append(f"<h2>Repeats after a check already existed ({len(repeats)})</h2><ul>"
               + "".join(row_li(r, f" <span class=bad>got past {len(cs)} check(s)</span> <span class=dim>"
                                   f"({e(' '.join(c['id'] for c in cs[:10]))})</span>"
                                   + (f" <span class=dim>gate: {e(r['escaped'])}</span>" if r.get("escaped") else ""))
                         for r, cs in sorted(repeats, key=lambda x: -fb_num(x[0]))) + "</ul>")
    waiting = [r for r in rows if r["status"] == "awaiting-owner"]
    out.append(f"<h2>Changed, still being watched ({len(waiting)})</h2><ul>")
    for r in sorted(waiting, key=lambda r: -fb_num(r)):
        later = fb_later_same_rule(rows, r)
        note = (f" <span class=bad>the rule came back: {e(' '.join(x['id'] for x in later[:8]))}</span>" if later else
                f" <span class=dim>{fb_sessions_since(r, sessions)} of {HOLD_AFTER_SESSIONS} same-type sessions since the change</span>")
        out.append(row_li(r, f"<br><span class=dim>changed {e(fb_changed(r))}: {e(r.get('change', '')[:300])}</span>{note}"))
    out.append("</ul>")
    held = [r for r in rows if r["status"] == "held"]
    out.append(f"<h2>Held: changed, then {HOLD_AFTER_SESSIONS} same-type sessions without a repeat ({len(held)})</h2>"
               "<p class=dim>Not confirmed by you. A new failure under the same rule puts the row back on watch.</p><ul>"
               + "".join(row_li(r, f"<br><span class=dim>changed {e(fb_changed(r))}: {e(r.get('change', '')[:300])}</span>")
                         for r in sorted(held, key=lambda r: -fb_num(r))) + "</ul>")
    acc = [r for r in rows if r["status"] == "accepted"]
    out.append(f"<h2>Accepted in your words ({len(acc)})</h2><ul>"
               + "".join(row_li(r, f" <span class=dim>&ldquo;{e(r.get('accept_quote', ''))}&rdquo;</span>") for r in acc)
               + "</ul></body></html>\n")
    return "\n".join(out)


def cmd_feedback(st: State, args, today: dt.date, now: dt.datetime | None = None) -> None:
    rows = read_jsonl(st.feedback_path)
    stamp = (now or dt.datetime.combine(today, dt.time())).isoformat(timespec="seconds")
    before_ = json.dumps(rows, sort_keys=True)
    swept = fb_sweep_held(rows, all_session_dates(st), today)
    newly_held, hold_broken = swept
    if json.dumps(rows, sort_keys=True) != before_:
        write_jsonl(st.feedback_path, rows)
        if not (args.action == "queue" and getattr(args, "json", False)):
            if newly_held:
                print(f"held ({len(newly_held)}): changed, then {HOLD_RULE} under "
                      f"the rule; off the confirm list, not accepted: {' '.join(newly_held)}")
            if hold_broken:
                print(f"no longer held ({len(hold_broken)}): the rule came back: {' '.join(hold_broken)}")
            if swept.unheld:
                print(f"no longer held ({len(swept.unheld)}): fewer than {HOLD_AFTER_SESSIONS} sessions on a topic of "
                      f"the row's type since its change; awaiting the owner again: {' '.join(swept.unheld)}")
    if args.action == "report":
        out = Path(args.out) if args.out else st.home / "feedback-report.html"
        write_text(out, fb_report_html(rows, all_session_dates(st), today))
        print(f"feedback report: {len(rows)} rows -> {out.resolve().as_uri()}")
        return
    if args.action == "caught":
        row = next((r for r in rows if r["id"] == args.id), None)
        if not row or not row.get("check"):
            sys.exit(f"{args.id}: no such row with a check (feedback rules lists the checks per rule)")
        note = " ".join(args.note.split())
        if len(note) < 8:
            sys.exit("--note: what the check stopped, and where (a page, a key, a run)")
        row.setdefault("catches", []).append({"date": today.isoformat(), "note": note})
        write_jsonl(st.feedback_path, rows)
        print(f"{row['id']}: catch recorded for its check ({len(row['catches'])} so far): {row['check'][:100]}")
        return
    if args.action == "queue":
        q = fb_queue(rows, today)
        if args.json:
            print(json.dumps(q))
        else:
            print(f"open {q['open']} (overdue {len(q['overdue'])}), handed off {len(q['handedOff'])}, "
                  f"awaiting the owner {q['awaiting']} (asked-for {len(q['awaitingStale'])}), held {q['held']}")
        return
    if args.action == "triage":
        opened = sorted((r for r in rows if r["status"] in OPEN_STATES), key=lambda r: -fb_age(r, today))
        over = [r for r in opened if fb_age(r, today) > OPEN_DUE_DAYS]
        print(f"# feedback triage {today.isoformat()}: {len(opened)} open, {len(over)} overdue (> {OPEN_DUE_DAYS} d)")
        print("Work oldest first. Each row ends as one of: a change (`feedback resolve`), a pointer to the lane that "
              "owns it (`feedback handoff ID --to <lane>`), or one question to the owner. Covered by an earlier "
              "change: resolve it naming that change.")
        for r in opened:
            print(("  OVERDUE " if r in over else "  ") + fb_line(r, today, 300) + (f"  <{r['rule']}>" if r.get("rule") else ""))
        handed = [r for r in rows if r["status"] == "handed-off"]
        if handed:
            print(f"\nhanded off ({len(handed)}): check the owning lane moved; take a row back when it stalled")
            for r in handed:
                print(f"  {fb_line(r, today, 120)}  -> {r.get('handed_to', '?')}")
        stale = [r for r in rows if r["status"] == "awaiting-owner" and fb_age(r, today) > ASK_AFTER_DAYS]
        if stale:
            print(f"\nawaiting the owner > {ASK_AFTER_DAYS} d ({len(stale)}): put them to the owner (`feedback confirm`)")
        return
    if args.action == "confirm":
        waiting = [r for r in rows if r["status"] == "awaiting-owner" and (not args.topic or r.get("topic") == args.topic)
                   and fb_age(r, today) >= args.min_age]
        if not waiting:
            print("nothing awaiting the owner" + (f" for {args.topic}" if args.topic else ""))
            return
        print(f"# Changes awaiting your confirmation ({len(waiting)}). For each: holds / didn't hold / not used yet.")
        for i, r in enumerate(waiting, 1):
            print(f"{i}. {r['id']} ({r['date']}{', ' + r['topic'] if r.get('topic') else ''})")
            print(f"   you said: {r['text'][:220]}")
            print(f"   changed:  {r.get('change', '')[:220]}")
            later = fb_later_same_rule(rows, r)
            if later:
                print(f"   the rule came back since: {' '.join(x['id'] for x in later[:8])} (the change did not stop it)")
        print(f"(A row leaves this list on its own after {HOLD_RULE} under its "
              "rule: status held, never accepted.)")
        print("Record each answer with the owner's words: feedback accept|reopen ID [ID ...] --quote \"...\"; "
              "'not used yet' stays awaiting.")
        return
    if args.action == "add":
        match, rule, best, score = find_repeat(rows, args.text, args.rule)
        row = {"id": next_id(rows, "f"), "date": today.isoformat(), "source": args.source,
               "topic": args.topic or "", "text": args.text, "status": "open", "change": "", "rule": rule,
               "at": stamp}
        if match:
            row["repeat_of"] = match["id"]
        if args.escaped:
            row["escaped"] = " ".join(args.escaped.split())
        rows.append(row)
        _, broken = fb_sweep_held(rows, all_session_dates(st), today)
        write_jsonl(st.feedback_path, rows)
        print(f"{row['id']} recorded" + (f" (rule {rule})" if rule else ""))
        if broken:
            print(f"  no longer held (the rule came back): {' '.join(broken)}")
        got_past = [c for c in fb_checks(rows).get(rule or "", []) if row["id"] in c["missed"]]
        for c in got_past:
            print(f"  check of {c['id']} did not catch {row['id']}: {c['check'][:110]}")
        flagged = [c for c in got_past if c["replace"]]
        if flagged:
            print(f"  {len(flagged)} of them have never been recorded catching anything: the fix replaces one "
                  f"(feedback resolve {row['id']} ... --replaces <id>), it does not add a {len(got_past) + 1}th beside them")
        if row["source"] == "owner" and not row.get("escaped"):
            print(f"  which gate did it get past? learn.py feedback tag {row['id']} --escaped \"<gate>\" "
                  "(resolve needs it)")
        if match:
            n = rule_count(rows, rule) if rule else 2
            print(f"REPEAT of {match['id']} (rule {rule or '?'}, given {n} times): needs a mechanical check, not prose")
            print(f"  {match['id']} {match['date']}: {match['text'][:160]}")
            print(f"  -> add a check; resolve with --check \"<script>\" or --no-check-possible \"<why>\"; update {LEDGER}")
            if not rule:
                print(f"  tag it: learn.py feedback tag {row['id']} --rule <slug> (and tag {match['id']} too)")
        else:
            if best and score >= SIMILAR_HINT:
                print(f"  similar: {best['id']} ({score:.2f}, rule {best.get('rule') or '-'}): {best['text'][:120]}")
                print(f"  if it is the same rule: learn.py feedback tag {row['id']} --rule {best.get('rule') or '<slug>'}")
            if not rule:
                known = sorted({r.get("rule") for r in rows if r.get("rule")})
                print(f"  untagged: learn.py feedback tag {row['id']} --rule <slug>"
                      + (f"  (known: {', '.join(known)})" if known else ""))
    elif args.action == "tag":
        row = next((r for r in rows if r["id"] == args.id), None)
        if not row:
            sys.exit(f"no feedback {args.id}")
        if not args.rule and not args.escaped:
            sys.exit("feedback tag: give --rule SLUG and/or --escaped \"<the gate the failure got past>\"")
        if args.escaped:
            row["escaped"] = " ".join(args.escaped.split())
            print(f"{row['id']}: got past: {row['escaped']}")
        if args.rule:
            row["rule"] = args.rule
            earlier = [r for r in rows if r.get("rule") == args.rule and r is not row and int(r["id"][1:]) < int(row["id"][1:])]
            if earlier and not row.get("repeat_of"):
                row["repeat_of"] = earlier[0]["id"]
            fb_sweep_held(rows, all_session_dates(st), today)
            print(f"{row['id']}: rule {args.rule} (given {rule_count(rows, args.rule)} times)"
                  + (f", repeat of {row['repeat_of']}" if row.get("repeat_of") else ""))
        write_jsonl(st.feedback_path, rows)
    elif args.action == "resolve":
        row = next((r for r in rows if r["id"] == args.id), None)
        if not row:
            sys.exit(f"no feedback {args.id}")
        repeat = bool(row.get("repeat_of")) or rule_count(rows, row.get("rule", "")) >= 2
        if repeat and not (args.check or args.no_check_possible):
            sys.exit(f"{row['id']} repeats {row.get('repeat_of') or 'an earlier row'} (rule {row.get('rule') or '?'}, "
                     f"given {max(rule_count(rows, row.get('rule', '')), 2)} times): a prose fix has already failed once. "
                     "Resolve with --check \"<script/check that now enforces it>\" or --no-check-possible \"<why>\".")
        if args.check:
            err = check_refs_ok(args.check)
            if err:
                sys.exit(f"--check: {err}")
        if args.escaped:
            row["escaped"] = " ".join(args.escaped.split())
        if row["source"] == "owner":
            gate = row.get("escaped", "")
            if not gate:
                sys.exit(f"{row['id']} reached the owner: say which gate it got past, --escaped \"<gate>\" (a script, "
                         "the reader, the key, a rule applied by hand), or \"none: <why nothing looks at this>\". The "
                         "fix belongs at that gate.")
            if not gate.lower().startswith("none") and not (
                    fb_gate_words(gate) & fb_gate_words(args.change + " " + (args.check or ""))):
                sys.exit(f"{row['id']} got past: {gate}. The change does not mention that gate: say what now stops "
                         "this there (or what new gate stands in its place), in --change.")
        replaced = []
        if args.check:
            flagged = [c for c in fb_checks(rows).get(row.get("rule") or "", []) if c["replace"] and c["id"] != row["id"]]
            for rid in args.replaces or []:
                old = next((r for r in rows if r["id"] == rid and r.get("check")), None)
                if not old or old.get("rule") != row.get("rule"):
                    sys.exit(f"--replaces {rid}: not a row with a check under rule {row.get('rule') or '?'}")
                replaced.append(old)
            if flagged and not replaced and not args.extends:
                sys.exit(f"rule {row.get('rule')}: {len(flagged)} check(s) have been got past and never recorded catching "
                         f"anything ({' '.join(c['id'] for c in flagged[:14])}). Another entry beside them is how the "
                         "list grew. Say which this one replaces (--replaces ID [ID ...]), or why none of them is the "
                         "one that failed here (--extends \"<why>\"). A check that did stop something: feedback caught "
                         "ID --note \"...\".")
        row.update(status="awaiting-owner", change=args.change, changed=today.isoformat(), changed_at=stamp)
        for old in replaced:
            old["replaced_by"] = row["id"]
        if replaced:
            row["replaces"] = [r["id"] for r in replaced]
        if args.extends:
            row["extends"] = " ".join(args.extends.split())
        if args.check:
            row["check"] = args.check
        if args.no_check_possible:
            row["no_check_possible"] = args.no_check_possible
        write_jsonl(st.feedback_path, rows)
        print(f"{row['id']} changed; awaiting the owner" + (f"; check: {args.check}" if args.check else "")
              + (f"; replaces the check of {' '.join(row['replaces'])}" if replaced else ""))
        print(f"  accepted only on the owner's words after they used it: learn.py feedback accept {row['id']} "
              f"--quote \"...\" (or feedback reopen); held on its own after {HOLD_AFTER_SESSIONS} same-type sessions without a "
              "repeat under the rule")
        if repeat or args.check:
            print(f"  update the row for rule {row.get('rule') or '?'} in {LEDGER}")
    elif args.action == "handoff":
        row = next((r for r in rows if r["id"] == args.id), None)
        if not row:
            sys.exit(f"no feedback {args.id}")
        if row["status"] not in OPEN_STATES:
            sys.exit(f"{row['id']} is {row['status']}: only an open row is handed off")
        row.update(status="handed-off", handed_to=args.to, handed_off=today.isoformat())
        write_jsonl(st.feedback_path, rows)
        print(f"{row['id']} handed off to {args.to}; triage lists it until that lane resolves it "
              f"(take it back: feedback resolve {row['id']} ... once the change exists)")
    elif args.action in ("accept", "reopen"):
        quote = " ".join(args.quote.split())
        if len(quote) < 2:
            sys.exit("--quote: the owner's own words, verbatim")
        targets = []
        for rid in args.ids:
            row = next((r for r in rows if r["id"] == rid), None)
            if not row:
                sys.exit(f"no feedback {rid}")
            if args.action == "accept" and row["status"] not in ("awaiting-owner", "held", "resolved"):
                sys.exit(f"{row['id']} is {row['status']}: only a row with a recorded change (awaiting-owner) can be "
                         "accepted, and only by the owner's words")
            if args.action == "reopen" and row["status"] in ("open", "reopened"):
                sys.exit(f"{row['id']} is already {row['status']}")
            targets.append(row)
        for row in targets:
            apply_owner_verdict(row, args.action, quote, today)
        write_jsonl(st.feedback_path, rows)
    elif args.action == "rules":
        rules: dict[str, list[dict]] = {}
        for r in rows:
            rules.setdefault(r.get("rule") or "(untagged)", []).append(r)
        evidence = fb_checks(rows)
        for rule, rs in sorted(rules.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            checks = sorted({r["check"] for r in rs if r.get("check")})
            print(f"{rule:28} {len(rs):2}x  {' '.join(r['id'] for r in rs)}" + (f"  check: {'; '.join(checks)}" if checks else ""))
            if args.brief:
                continue
            for c in evidence.get(rule, []):
                print(f"    {c['id']} caught {len(c['caught'])} / got past {len(c['missed'])}"
                      + ("  REPLACE (got past, never caught anything)" if c["replace"] else "")
                      + f": {c['check'][:90]}" + (f"  <- {' '.join(c['missed'][:10])}" if c["missed"] else ""))
    elif args.action == "list":
        for r in rows:
            if args.all or r["status"] in OPEN_STATES + ("awaiting-owner",):
                tag = ((f" <{r['rule']}>" if r.get("rule") else "") + (f" repeat of {r['repeat_of']}" if r.get("repeat_of") else "")
                       + (f" got past: {r['escaped']}" if r.get("escaped") else ""))
                print(f"{r['id']} {r['date']} [{r['source']}{'/' + r['topic'] if r['topic'] else ''}] "
                      f"{r['status']}{tag}: {r['text']}" + (f"  -> {r['change']}" if r.get("change") else ""))


# ---------- prep-check and ready-check (the slot-readiness gate) ----------

# Owner, 2026-11-09 (f056): "i basically didn't get anything done in this session ... was just fighting you": the
# slot went on tooling and page defects. `topic prep --status ready` now runs ready-check and refuses on a FAIL.
RUN_PAGE_SCRIPTS = True  # selftest turns the external page scripts off (they need node and Chrome)
_RID = re.compile(r"\br(\d{3,})\b")  # r001 ... r999, r1000 ...
_DASHES = chr(0x2013) + chr(0x2014)  # en and em dash, spelled out so no editor or write tool alters them
_RRANGE = re.compile(r"\br(\d{3,})\s*(?:-|[" + _DASHES + r"]|\.\.|to)\s*r?(\d{3,})\b")
_CHAT = re.compile(r"\b(?:in|into|via|to|through|over|on)\s+(?:the\s+)?chat\b|:\s*chat\b|\bchat\s+only\b", re.I)
_NOT_CHAT = re.compile(r"\b(?:no|not|never|instead\s+of|rather\s+than)\s+(?:in\s+|via\s+|on\s+)?(?:the\s+)?chat\b", re.I)
_SETTLED = re.compile(r"\b(?:defer|deferred|moved|retired|dropped|done|answered|graded|invalid)\b", re.I)
KEY_PARTS = [  # (what, pattern, topic types, level): SKILL.md Prepare step 4
    ("plan", r"(?im)^\s*(?:#{1,6}[^\n]*\bplan\b|\*\*[^*\n]*\bplan\b|[-*]?\s*plan\s*[:(])", TYPES, "FAIL"),
    ("glossary (terms the owner likely hasn't met, handed over before reading; f007, f008)", r"(?i)\bglossary\b",
     ("paper", "concept"), "FAIL"),
    ("likely mistakes", r"(?im)\bmistakes?\b|\bmisconceptions?\b|^\s*[-*]?\s*likely\s*:", TYPES, "FAIL"),
    ("10-minute version", r"(?i)\b10[- ]?min(?:ute)?s?\b[^\n]{0,20}\bversion\b", TYPES, "FAIL"),
    ("exit or transfer question", r"(?i)\bexit\b|\btransfer\b", TYPES, "WARN"),
    ("bare file:/// URI of the paper, to paste in chat (f004, f039)", r"(?i)file:///\S+\.pdf", ("paper",), "FAIL"),
]


def ids_in(text: str) -> set[str]:
    ids = {"r" + n for n in _RID.findall(text)}
    for a, b in _RRANGE.findall(text):
        lo, hi = int(a), int(b)
        if 0 < hi - lo <= 30:
            ids |= {f"r{i:03d}" for i in range(lo, hi + 1)}
    return ids


def find_key(st: State, slug: str, day: dt.date) -> Path | None:
    d = st.topics_dir / slug / "prep"
    exact = d / f"{day.isoformat()}.tutor-only.md"
    if exact.exists():
        return exact
    found = sorted(d.glob(f"{day.isoformat()}*.tutor-only.md"), key=lambda p: p.stat().st_mtime) if d.exists() else []
    return found[-1] if found else None


def find_page(st: State, slug: str, meta: dict, given: str | None = None,
              session: dict | None = None) -> Path | None:
    """--page, else session "page" (relative to the topic folder, or a bare filename under page/), else meta.json
    "page", else the newest .html in the topic folder. A page of parts finished earlier (`<page stem>-parts-<n>.html`,
    f160) and files under prep/ or held/ are never picked by the fallback."""
    if given:
        return Path(given)
    d = st.topics_dir / slug
    for spec in (session.get("page") if session else None, meta.get("page")):
        if spec:
            p = Path(spec)
            if p.is_absolute():
                return p
            if len(p.parts) == 1 and not (d / p).exists():
                return d / "page" / p
            return d / p
    skip = {"sources", "lab", "later", "sessions", "recordings", "prep", "held"}
    found = [p for p in d.rglob("*.html") if not skip & set(p.relative_to(d).parts[:-1]) and "pre-" not in p.name
             and "-parts-" not in p.name]
    return max(found, key=lambda p: p.stat().st_mtime) if found else None


def exposed(h: dict) -> bool:
    """Did this history entry show the owner the item? A first attempt (graded, or a legacy result) did; a voided
    grade, a retry (its first attempt carries the date, and a withdrawn one takes the retry with it) and an
    `ungraded` record without `exposed` (no opportunity, broken prompt, failed delivery) did not."""
    if h.get("voided") or h.get("retry"):
        return False
    return bool(h.get("exposed")) if "ungraded" in h else True


def last_check(r: dict) -> dt.date:
    """The last day the owner met the item: its creation, its last graded review, or an exposure in its history.
    An ungraded record of no opportunity or a failed delivery does not delay it (pilot fixes, 2026-12-12)."""
    days = [r.get("created"), r.get("last_review")] + [h.get("date") for h in r.get("history", []) if exposed(h)]
    return max((dt.date.fromisoformat(d) for d in days if d), default=dt.date.min)


def last_seen(r: dict) -> dt.date | None:
    """last_check without the creation date: the guard on a new grade (an `--allow-soon` item was due early on
    purpose when it was made)."""
    days = [r.get("last_review")] + [h.get("date") for h in r.get("history", []) if exposed(h)]
    return max((dt.date.fromisoformat(d) for d in days if d), default=None)


# Owner, 2026-11-11 (f068, repeat of the scheduling rule f022/f038): the tutor called a Dutch session "tonight's"
# in the morning. Calendar slots are off; a prepared session runs whenever the owner starts it, so a key (whose
# opening lines are read out) must not frame it by time of day.
_SLOT_WORDING = re.compile(r"(?i)\b(?:tonight'?s?|this (?:evening|morning|afternoon)|vanavond|vanochtend|vanmiddag)\b")


# Owner, 2026-11-11 (f069): "wow that's a ton of stuff for 30min" (11 page items). A key's page-item table rows
# (`| <date>-b<n>-<nn> | ...`) not marked EXTRA/(held) are the core load; each costs about MIN_PER_ITEM minutes
# with reading, hints and rewrites, so the core must fit the key's "(NN min)".
_ITEM_ROW = re.compile(r"^\|\s*\d{4}-\d{2}-\d{2}\w*-b\d+-\d+\b[^|]*\|")
MIN_PER_ITEM = 5
MIN_PER_CHECKIN = 1.5
MIN_PER_REVIEW_BOX = 2.0
# 2026-11-10: a stateful-nets key with no item table passed this rule vacuously with 14-15 answer boxes for 45
# minutes (Fable and Astra both found the plan overloaded). A key without item rows is measured on its page:
# every answer box (<textarea data-q>, Ask boxes excluded) outside a held <details> is counted by activity weight
# (1.5 min quick check-in, 2 min cold review, 5 min full exercise/exit; f169).
_HELD_SUMMARY = re.compile(r"(?i)\bif\s+time\b|\bEXTRA\b|\(held\)")


def core_box_budget(html: str) -> tuple[int, float, dict[str, int]]:
    """(count, estimated_minutes, {'exercise': n, 'checkin': n, 'review': n}) for core answer boxes on a study page."""
    from html.parser import HTMLParser

    class BudgetBoxes(HTMLParser):
        def __init__(self) -> None:
            super().__init__(convert_charrefs=True)
            self.details: list[dict] = []
            self.divs: list[dict] = []
            self.in_summary = False
            self.in_kind_span = False
            self.counts = {"exercise": 0, "checkin": 0, "review": 0}

        def handle_starttag(self, tag, attrs):
            ad = dict(attrs)
            if tag == "details":
                self.details.append({"summary": "", "held": False})
            elif tag == "summary" and self.details:
                self.in_summary = True
            elif tag == "div":
                cls = (ad.get("class") or "").split()
                self.divs.append({"box_q": "box" in cls and "q" in cls, "data_kind": (ad.get("data-kind") or "").lower(),
                                  "kind_text": ""})
            elif tag == "span" and "kind" in (ad.get("class") or "").split():
                self.in_kind_span = True
            elif tag == "textarea":
                q = (ad.get("data-q") or "").strip()
                if not q or q.lower().startswith("ask") or any(d["held"] for d in self.details):
                    return
                tkind = (ad.get("data-kind") or "").strip().lower()
                outer = next((dv for dv in reversed(self.divs) if dv["box_q"]), None)
                okind = outer["data_kind"] if outer else ""
                ktext = outer["kind_text"] if outer else ""
                if re.match(r"(?i)(review\b|r\d{3,}\b)", q):
                    self.counts["review"] += 1
                elif (tkind == "checkin" or okind == "checkin"
                      or re.search(r"(?i)\b(?:quick\s*check|check-in)\b", ktext)
                      or re.search(r"(?i)\bcheck(?:-?in)?\b", q)):
                    self.counts["checkin"] += 1
                else:
                    self.counts["exercise"] += 1

        def handle_endtag(self, tag):
            if tag == "summary" and self.in_summary:
                self.in_summary = False
                self.details[-1]["held"] = bool(_HELD_SUMMARY.search(self.details[-1]["summary"]))
            elif tag == "details" and self.details:
                self.details.pop()
                self.in_summary = False
            elif tag == "div" and self.divs:
                self.divs.pop()
            elif tag == "span" and self.in_kind_span:
                self.in_kind_span = False

        def handle_data(self, data):
            if self.in_summary and self.details:
                self.details[-1]["summary"] += data
            if self.in_kind_span:
                outer = next((dv for dv in reversed(self.divs) if dv["box_q"]), None)
                if outer is not None:
                    outer["kind_text"] += data

    p = BudgetBoxes()
    p.feed(html)
    p.close()
    c = p.counts
    total = c["exercise"] + c["checkin"] + c["review"]
    mins = c["exercise"] * MIN_PER_ITEM + c["checkin"] * MIN_PER_CHECKIN + c["review"] * MIN_PER_REVIEW_BOX
    return total, mins, c


def core_boxes(html: str) -> int:
    """Answer boxes on a study page that count as core load: <textarea data-q> that is not an Ask box and is not
    inside a <details> whose <summary> says "If time", "EXTRA" or "(held)"."""
    return core_box_budget(html)[0]


def unknowns_findings(st: State, slug: str) -> list[tuple[str, str]]:
    """Every row of topics/<slug>/unknowns.md names the review item that brings it back (owner, 2026-11-15, f100:
    "on the next session i'm not prompted to remember the words that give me trouble": the file was write-only and
    7 of 10 words never got an item). Rows are table lines `| item | ... | review |`; the ids are read from the
    `review` column only (other cells cite where a word came up, e.g. 's:2026-11-10 r005')."""
    path = st.topics_dir / slug / "unknowns.md"
    if not path.exists():
        return []
    reviews = {r["id"]: r for r in read_jsonl(st.reviews_path) if r.get("topic") == slug}
    out: list[tuple[str, str]] = []
    col = None
    for ln in path.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in ln.strip().strip("|").split("|")] if ln.lstrip().startswith("|") else []
        if not cells or not cells[0] or set(cells[0]) <= set("-: "):
            continue
        if cells[0].lower() == "item":
            low = [c.lower() for c in cells]
            col = low.index("review") if "review" in low else None
            if col is None:
                return [("FAIL", "unknowns.md table has no 'review' column naming each row's review item (f100)")]
            continue
        ids = sorted(ids_in(cells[col])) if col is not None and col < len(cells) else []
        if not ids:
            out.append(("FAIL", f"unknowns.md row '{cells[0][:40]}' has no review item: add one (review add --kind vocab) "
                                "and put its id on the row (f100)"))
        elif not any(i in reviews for i in ids):
            out.append(("FAIL", f"unknowns.md row '{cells[0][:40]}' names {', '.join(ids)}, not a {slug} review item"))
    return out


# Owner, 2026-11-15 (f111, a REPEAT of f100, rule vocab-recall): "for the words where you want me to do a particular
# one - you need to push me to do it". r009's two cards were situations whose Dutch task sentence could be copied
# ("ga je in een ander huis wonen" for verhuizen, "naar een andere plek brengen" for neerzetten) and r019's task
# sentence held its own target (sturen); the gap-with-English-cue cards did force the word. The rule was prose in
# practical.md ("A word prompt forces its word"); a repeat is enforced here. A vocab item names its target word(s)
# and its prompt has one of these forms. Each form is (name, patterns that must ALL match); add new forms here.
_CUE = r"\([^()]*[^\W\d_]{2}[^()]*\)"  # bracketed text with a word in it; "(1)" and "(a)" are numbering, not a cue
VOCAB_FORCING_FORMS = [
    ("a gap ___ with a cue in brackets", (r"_{2,}", _CUE)),
    ("a definition question (Hoe zeg je / Hoe heet / Wat is het woord voor / How do you say)",
     (r"(?i)\b(?:hoe\s+zeg\s+je|hoe\s+heet|wat\s+is\s+het\s+woord\s+voor|how\s+do\s+you\s+say)\b",)),
    ("a bracketed 'x = y' cue", (r"\([^()=]*\w[^()=]*=[^()=]*\w[^()=]*\)",)),
]
# Dutch separable-verb prefixes, longest first, for the split-form leak ("gooi ze weg" shows weggooien).
SEPARABLE_PREFIXES = ("achter", "binnen", "buiten", "terug", "samen", "dicht", "klaar", "thuis", "neer", "door",
                      "voor", "open", "vast", "over", "weg", "mee", "aan", "uit", "toe", "bij", "los", "op", "af",
                      "in", "na", "om")
STEM_EXCEPTIONS = {"komen": "kom"}  # present-tense stems the spelling rules get wrong (rule: koom)


def clean_target(text: str) -> str:
    """'verhuizen,neerzetten ' -> 'verhuizen, neerzetten'; an empty target is refused."""
    words = [w.strip() for w in text.split(",") if w.strip()]
    if not words:
        sys.exit("--target needs the word(s) the item is after, comma-separated")
    return ", ".join(words)


def targets_of(row: dict) -> list[str]:
    return [w.strip() for w in (row.get("target") or "").split(",") if w.strip()]


def target_tag(row: dict) -> str:
    """Suffix for the review lines (after the prompt, so the columns before it keep their layout)."""
    if targets_of(row):
        return f"  [target: {row['target']}]"
    return "  [no target]" if row.get("kind") == "vocab" else ""


def split_form(target: str) -> re.Pattern | None:
    """A separable verb's split forms, None for any other target: 'gooi(t|de) ... weg' in one sentence, 'weg te
    gooien', 'weggegooid'. Present-tense stems by the spelling rules (zetten -> zet, halen -> haal, geven -> geef)
    plus STEM_EXCEPTIONS; strong past forms (nam ... mee, meegenomen) and -n verbs (gaan, staan, doen) are missed."""
    t = target.lower()
    if not t.isalpha():
        return None
    for pre in SEPARABLE_PREFIXES:
        verb = t[len(pre):]
        if not (t.startswith(pre) and len(verb) >= 5 and verb.endswith("en")):
            continue
        stem = verb[:-2]
        if verb in STEM_EXCEPTIONS:
            stem = STEM_EXCEPTIONS[verb]
        elif stem[-1] == stem[-2]:                              # zett -> zet, bell -> bel
            stem = stem[:-1]
        elif re.fullmatch(r"[^aeiou]*[aeou][^aeiou]", stem):    # hal -> haal, lop -> loop; one syllable only,
            stem = stem[:-2] + stem[-2] * 2 + stem[-1]          # so luister and wandel keep their short e
        stem = stem[:-1] + {"v": "f", "z": "s"}.get(stem[-1], stem[-1])  # geev -> geef, leez -> lees
        finite = rf"(?:{stem}(?:t|de|den|te|ten)?|{verb})"
        return re.compile(rf"(?<!\w)(?:{finite}(?!\w)[^.!?:;]*?(?<!\w){pre}(?!\w)|{pre}\s+te\s+{verb}(?!\w)"
                          rf"|{pre}ge(?:{stem}[dt]?|{verb})(?!\w))", re.I)
    return None


def vocab_prompt_problems(row: dict) -> list[str]:
    """Why this item's prompt does not force its word; [] when it does, and for every kind but `vocab`."""
    if row.get("kind") != "vocab":
        return []
    rid, prompt = row["id"], row.get("prompt") or ""
    fix = f"learn.py review edit {rid} --prompt \"...\" --target \"...\""
    out = []
    targets = targets_of(row)
    if not targets:
        out.append(f"{rid} (vocab) names no target word: run learn.py review edit {rid} --target \"<word[, word]>\" (f111)")
    for word in targets:
        split = split_form(word)
        m = re.search(rf"(?<!\w){re.escape(word)}(?!\w)", prompt, re.I)
        if m or (split and split.search(prompt)):
            shown = m.group(0) if m else " ".join(split.search(prompt).group(0).split())
            out.append(f"{rid} prompt contains its target '{word}'" + ("" if m else f" in split form ('{shown}')")
                       + f": it can be copied; rewrite the prompt without it: {fix} (f111)")
    if not any(all(re.search(pat, prompt) for pat in pats) for _, pats in VOCAB_FORCING_FORMS):
        out.append(f"{rid} prompt has no forcing form ({'; '.join(name for name, _ in VOCAB_FORCING_FORMS)}): "
                   f"other correct words can answer it; rewrite it: {fix} (f111)")
    return out


def vocab_findings(st: State, slug: str) -> list[tuple[str, str]]:
    """Every active `vocab` item of the topic names its target and has a prompt that forces it (f111). All of them,
    not only the due ones: a prompt is fixed in prep, before the day it is asked. A retired item (no due date) is
    never asked again and is not checked."""
    return [("FAIL", msg) for r in read_jsonl(st.reviews_path)
            if r.get("topic") == slug and r.get("status") == "active" and r.get("due")
            for msg in vocab_prompt_problems(r)]


# Owner, 2026-11-15 (f112, second time after f069): "you're also packing way too much into 20 minutes". A 45-min key
# was rerun as a 20-min cut written as a "## Run" section: 12 cards, none of them item rows, so the load rule counted
# the old table against the old minutes and passed. Measured that day: 9 word cards took 11.5 min, not the 6 planned.
_RUN_HEAD = re.compile(r"(?m)^## Run (\d{4}-\d{2}-\d{2})\b[^\n]*$")
MIN_PER_VOCAB = 1.5
MIN_PER_PATTERN = 3


def load_findings(st: State, slug: str, text: str) -> list[tuple[str, str]]:
    """Core page items must fit the session's minutes (f069, f112). Minutes and rows come from the key's last
    "## Run <date> (... NN min)" section when it has one (a rerun or a cut of the key), else from the key's first
    "(NN min)" and all its item rows. A row that carries only review items costs less than a task row; a first cell
    "<id> + b1-02" is two cards."""
    scope, where = text, "session"
    mins = re.search(r"\((\d+) min\)", text)
    heads = list(_RUN_HEAD.finditer(text))
    if heads:
        h = heads[-1]
        nxt = re.search(r"(?m)^## ", text[h.end():])
        scope = text[h.end(): h.end() + nxt.start()] if nxt else text[h.end():]
        where = f"run of {h.group(1)}"
        mins = re.search(r"(\d+)\s*min\b", h.group(0))
        if not mins:
            return [("FAIL", f"key heading '{h.group(0).strip()}' names no minutes: write '## Run {h.group(1)} "
                             "(NN min)' so the run's load can be counted (f112)")]
        if not any(_ITEM_ROW.match(ln) for ln in scope.splitlines()):
            return [("FAIL", f"the {where} lists no item rows: put every card of this run in a '| <doc id> | ... |' "
                             "table inside its Run section, held ones marked 'EXTRA (held)' (f112)")]
    if not mins:
        return []
    kinds = {r["id"]: r.get("kind") or "pattern" for r in read_jsonl(st.reviews_path) if r.get("topic") == slug}
    cards, total = 0, 0.0
    for ln in scope.splitlines():
        if not _ITEM_ROW.match(ln) or re.search(r"(?i)\bEXTRA\b|\(held\)", ln):
            continue
        n = 1 + len(re.findall(r"\+\s*b\d+-\d+", ln.split("|")[1]))
        ks = {kinds.get(i) for i in ids_in(ln)}
        per = MIN_PER_VOCAB if ks == {"vocab"} else MIN_PER_PATTERN if ks and ks <= {"vocab", "pattern"} else MIN_PER_ITEM
        cards += n
        total += n * per
    if total > int(mins.group(1)):
        return [("FAIL", f"{cards} core page items for a {mins.group(1)}-min {where} (they need about {total:g} min: "
                         f"{MIN_PER_ITEM} min a task, {MIN_PER_PATTERN} a pattern review, {MIN_PER_VOCAB} a word "
                         "review): mark the rest 'EXTRA (held)' and hold them on the page (f069, f112)")]
    return []


# Owner-approved pilot design, 2026-12-12 ("What can the learner do without help?", Codex and Fable): the page shows
# the reviews selected for the sitting, the rest of the queue keeps its dates, and the selection is checked against
# the queue on the day the session actually runs. Until then every due item had to be named on the page (19 words
# and 9 patterns were due on 12-12: 55.5 planned minutes at the rates below), and a name in the page text or in a
# key line counted as "on the page" whether or not it had a box. The key carries `Reviews: r004, r017` (or
# `Reviews: none`); each selected item needs an answer box of its own; a box for an item that is not selected or not
# due fails; unselected due items are listed and keep their dates. A ledger may cap the minutes (`Review-minutes:`
# per 30 minutes of session).
_REVIEWS_KEY = re.compile(r"(?im)^[\s>*_-]*Reviews\s*\**\s*:\s*\**\s*(.*)$")
_REVIEW_CAP_SKIP = re.compile(r"(?im)^[\s>*_-]*Review-cap-skip\s*\**\s*:\s*\**\s*\w")
_REVIEW_TOKEN = re.compile(r"^r(\d{3,})(?:\s*(?:-|[" + _DASHES + r"]|\.\.|to)\s*r?(\d{3,}))?$")
_PRINTED_BUDGET = re.compile(r"\s*\(\s*\d+(?:\.\d+)?\s+of\s+\d+(?:\.\d+)?\s+min\b[^()]*\)\s*$")  # as review list prints it
_TEXTAREA = re.compile(r"(?is)<textarea\b([^>]*)>")
_ATTR_Q = re.compile(r"""(?is)\bdata-q\s*=\s*(?:"([^"]*)"|'([^']*)')""")
_ATTR_OFF = re.compile(r"(?i)(?<![\w-])(?:disabled|readonly)(?![\w-])")


def active_scope(text: str) -> tuple[str, str]:
    """(the part of a key the session runs from, its name): the last "## Run <date>" section when there is one (an
    earlier run's selection, card rows and skips do not count), else the whole key."""
    heads = list(_RUN_HEAD.finditer(text))
    if not heads:
        return text, "the key"
    h = heads[-1]
    nxt = re.search(r"(?m)^## ", text[h.end():])
    return (text[h.start(): h.end() + nxt.start()] if nxt else text[h.start():]), f"its run of {h.group(1)}"


def key_reviews(text: str) -> tuple[list[str] | None, str | None]:
    """The active scope's selection: (ids in order, None), ([], None) for an explicit `Reviews: none`, (None, None)
    when there is no Reviews line, (None, why) when it cannot be read. One line per run; every token an id
    (r001, r1000) or a short range; an optional printed budget "(7.5 of 9 min; ...)" after it."""
    scope, where = active_scope(text)
    found = _REVIEWS_KEY.findall(scope)
    if not found:
        return None, None
    if len(found) > 1:
        return None, f"{where} has {len(found)} Reviews lines: one selection per run"
    value = _PRINTED_BUDGET.sub("", re.sub(r"[*_`]", "", found[0])).strip().rstrip(".").strip()
    if re.fullmatch(r"(?i)none", value):
        return [], None
    ids: list[str] = []
    for tok in re.split(r"\s*,\s*", value) if value else [""]:
        m = _REVIEW_TOKEN.match(tok)
        if not m:
            return None, f"'Reviews: {found[0].strip()}' is not a list of review ids: '{tok}' is not an id like r004"
        lo, hi = int(m.group(1)), int(m.group(2) or m.group(1))
        if not 0 <= hi - lo <= 30:
            return None, f"'{tok}' is not a range of review ids"
        ids += [f"r{i:03d}" for i in range(lo, hi + 1)] if m.group(2) else ["r" + m.group(1)]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        return None, f"the Reviews line names {', '.join(dup)} twice"
    return ids, None


def review_boxes(page_text: str) -> tuple[dict[str, int], list[str]]:
    """(per review id, how many enabled answer boxes are its own; labels of boxes shared by several ids). A box is a
    `<textarea data-q>` whose label names the id: not an Ask box, not disabled or readonly, not inside a comment,
    script, style or template, and not in a part worked in an earlier sitting (data-worked). A mention is no box."""
    html = re.sub(r"(?is)<!--.*?-->|<(script|style|template)\b.*?</\1\s*>", " ", page_text or "")
    html = test_student_module().drop_worked(html)
    count: dict[str, int] = {}
    shared: list[str] = []
    for m in _TEXTAREA.finditer(html):
        q = _ATTR_Q.search(m.group(1))
        label = (q.group(1) if q.group(1) is not None else q.group(2)) if q else ""
        if not label.strip() or label.strip().lower().startswith("ask") or _ATTR_OFF.search(m.group(1)):
            continue
        ids = ids_in(label)
        if len(ids) > 1:
            shared.append(label)
        for i in ids if len(ids) == 1 else ():
            count[i] = count.get(i, 0) + 1
    return count, shared


def card_rows(scope: str) -> dict[str, list[str]]:
    """Per review id, the db card ids (`| <date>-b<n>-<nn> | ... |` rows) that name it in the active scope."""
    out: dict[str, list[str]] = {}
    for ln in scope.splitlines():
        ln = re.sub(r"~~.*?~~", "", ln)
        if _ITEM_ROW.match(ln):
            doc = ln.split("|")[1].strip().split()[0]
            for i in ids_in(ln):
                out.setdefault(i, []).append(doc)
    return out


def card_reviews(dump: Path) -> dict[str, str]:
    """Per exported card (a dump of the page's `items` collection, as check_cards.py reads it), the review it
    grades (`tutor.review` or `review`)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("check_cards", SKILL_DIR / "scripts" / "check_cards.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    docs = mod.load(dump) if dump.is_dir() else {}
    return {k: str((d.get("tutor") or {}).get("review") or d.get("review") or "") for k, d in docs.items()}

def review_minutes(r: dict) -> float:
    return MIN_PER_VOCAB if r.get("kind") == "vocab" else MIN_PER_PATTERN


def refuse_superseded(row: dict, what: str) -> None:
    if row["status"] == "superseded":
        sys.exit(f"{row['id']} is superseded by its parts ({row['superseded']['why']}): {what}")


def review_backlog(st: State, rows: list[dict], slug: str, day: dt.date) -> str:
    """'' unless the topic's ledger caps review minutes (`Review-minutes:`) and more than one such block is due."""
    cov = read_coverage(st, slug)
    cap = cov.get("review_minutes") if cov else None
    due = [r for r in rows if r["topic"] == slug and r["status"] == "active" and r.get("due") and r["due"] <= day.isoformat()]
    mins = sum(review_minutes(r) for r in due)
    return f"{len(due)} {slug} reviews are due ({mins:g} planned min, over one {cap}-min block)" if cap and mins > cap else ""


def last_grade(r: dict) -> str | None:
    graded = [h for h in r.get("history", []) if not h.get("retry") and not h.get("voided") and h.get("grade")]
    return graded[-1]["grade"] if graded else None


def select_reviews(due: list[dict], budget: float | None) -> tuple[list[dict], list[dict]]:
    """(selected, kept in the queue) for a review budget in minutes, by the pilot's order: due words first; space
    kept for the oldest pattern when both kinds wait; oldest due first within a kind, a prior miss first on a tie.
    With no budget everything is listed in that order. Items that would expose one another are the tutor's call."""
    order = lambda r: (r["due"], last_grade(r) != "again", r["id"])
    words = sorted((r for r in due if r.get("kind") == "vocab"), key=order)
    rest = sorted((r for r in due if r.get("kind") != "vocab"), key=order)
    if budget is None:
        return words + rest, []
    chosen: list[dict] = []
    left = budget - (MIN_PER_PATTERN if rest and words else 0)
    for r in words:
        if review_minutes(r) <= left + 1e-9:
            chosen.append(r)
            left -= review_minutes(r)
    left += MIN_PER_PATTERN if rest and words else 0
    for r in rest:
        if review_minutes(r) <= left + 1e-9:
            chosen.append(r)
            left -= review_minutes(r)
    for r in words:  # a pattern that did not fit leaves room for one more word
        if r not in chosen and review_minutes(r) <= left + 1e-9:
            chosen.append(r)
            left -= review_minutes(r)
    return chosen, [r for r in words + rest if r not in chosen]


def review_cap(st: State, slug: str, text: str) -> float | None:
    """The review minutes a session may spend: the ledger's `Review-minutes` per 30 minutes of the key's length."""
    cov = read_coverage(st, slug)
    if cov is None or cov.get("review_minutes") is None:
        return None
    heads = list(_RUN_HEAD.finditer(text))
    mins = re.search(r"(\d+)\s*min\b", heads[-1].group(0)) if heads else re.search(r"\((\d+) min\)", text)
    return cov["review_minutes"] * (int(mins.group(1)) if mins else 30) / 30


def review_findings(st: State, slug: str, run: dt.date, day: dt.date, lines: list[str],
                    page_text: str) -> tuple[list[tuple[str, str]], list[dict], set[str]]:
    """The key's review selection against the queue on the run date (see _REVIEWS_KEY). Returns the findings, the
    selected rows that are due, and the ids the selection names."""
    out: list[tuple[str, str]] = []
    rows = {r["id"]: r for r in read_jsonl(st.reviews_path)}
    due = [r for r in rows.values() if r["topic"] == slug and r["status"] == "active" and r.get("due")
           and r["due"] <= run.isoformat()]
    due_ids = {r["id"] for r in due}
    eligible = [r for r in due if (run - last_check(r)).days >= MIN_GAP_DAYS]
    text = "\n".join(lines)
    scope, where = active_scope(text)
    sel_list, why = key_reviews(text)
    sel = set(sel_list or [])
    boxes, shared = review_boxes(page_text)
    cards = card_rows(scope)
    dump = st.topics_dir / slug / "prep" / f"{day.isoformat()}.cards"
    exported = card_reviews(dump) if any(i in cards for i in sel - set(boxes)) else {}
    chat_line: dict[str, int] = {}
    for n, ln in enumerate(lines, 1):
        ids = ids_in(ln)
        if ids and _CHAT.search(_NOT_CHAT.sub("", ln)) and ln in scope:
            for i in ids:
                chat_line.setdefault(i, n)
    how = f"`learn.py review list --due --topic {slug} --date {run} --budget <min>`"
    if why:
        out.append(("FAIL", f"key's Reviews line: {why}. Write 'Reviews: <ids>' as {how} prints it, or 'Reviews: none'"))
    elif sel_list is None and due:
        first = ", ".join(r["id"] for r in select_reviews(eligible, None)[0][:8]) or "none of them selectable today"
        out.append(("FAIL", f"{where} selects no reviews: add 'Reviews: <ids>' (or 'Reviews: none'), chosen from the "
                            f"{len(due)} due on {run} ({how} orders the selectable ones: {first}); the rest keep their "
                            "dates"))
    picked = []
    for rid in sorted(sel):
        r = rows.get(rid)
        if r is None or r["topic"] != slug:
            out.append(("FAIL", f"{rid} is in the Reviews line but is not a {slug} review item"))
        elif handed(r):
            out.append(("FAIL", f"{rid} is in the Reviews line but is scheduled in Anki (since {r['anki'].get('handed')}): "
                                "word checks run there, not on the page; take it out"))
        elif r["status"] != "active" or not r.get("due"):
            out.append(("FAIL", f"{rid} is in the Reviews line but is {r['status']}: it is not in the queue"))
        elif rid not in due_ids:
            out.append(("FAIL", f"{rid} is in the Reviews line but is not due until {r['due']} (run date {run}): "
                                "take it out; a box for it would be graded early"))
        else:
            picked.append(r)
            if rid in chat_line:
                out.append(("FAIL", f"{rid} is routed to chat (key line {chat_line[rid]}): selected reviews are page "
                                    "boxes, each with its own Submit (f047)"))
            elif boxes.get(rid, 0) > 1:
                out.append(("FAIL", f"{rid} has {boxes[rid]} answer boxes on the page: one box per selected item"))
            elif rid not in boxes and rid in cards:
                docs = cards[rid]
                got = [c for c in docs if exported.get(c) == rid]
                if not got:
                    out.append(("FAIL", f"{rid} is a db card row ({', '.join(docs)}) in {where} and no exported card "
                                        f"grades it: write the card with tutor.review \"{rid}\", dump the page's items "
                                        f"collection (ArtifactData list, collection items, out_dir topics/{slug}/prep/"
                                        f"{day.isoformat()}.cards), then check again. A key row alone is no box"))
                elif len(docs) > 1:
                    out.append(("FAIL", f"{rid} has {len(docs)} card rows in {where}: one card per selected item"))
            elif rid not in boxes:
                out.append(("FAIL", f"{rid} is selected but has no answer box of its own: an enabled <textarea data-q> "
                                    "whose label names it alone, or an exported db card (a mention in the text is not "
                                    "a box)"))
            gap = (run - last_check(r)).days
            if gap < MIN_GAP_DAYS:
                out.append(("FAIL", f"{rid} was last checked {last_check(r)}, {gap} day(s) before {run}: a next-day "
                                    f"duplicate; take it out of the Reviews line, it keeps its date (f048, f049)"))
    for label in shared:
        out.append(("FAIL", f"the answer box '{label}' names several review items: one box per item, so a hint or a "
                            "miss on one does not grade the other"))
    for rid in sorted(set(boxes) - sel):
        r = rows.get(rid)
        if r is None or r["topic"] != slug:
            out.append(('FAIL', f'box {rid}: unknown box or belongs to a different topic'))
            continue
        why_ = (f"is due but not in the Reviews line" if rid in due_ids else
                "is scheduled in Anki, not by the tutor" if handed(r) else
                f"is not due on {run} ({'due ' + r['due'] if r.get('due') else r['status']})")
        out.append(("FAIL", f"{rid} has an answer box but {why_}: select it, or take the box off (an unselected "
                            "answer would be graded without a decision)"))
    kept = [r for r in select_reviews(due, None)[0] if r["id"] not in sel]
    if kept:
        out.append(("INFO", f"{len(kept)} due item(s) not selected keep their due dates (oldest {kept[0]['due']}): "
                            + ", ".join(r["id"] for r in kept[:12]) + (" ..." if len(kept) > 12 else "")))
    cap = review_cap(st, slug, text)
    spent = sum(review_minutes(r) for r in picked)
    if cap is not None and spent > cap + 1e-9 and not _REVIEW_CAP_SKIP.search(scope):
        out.append(("FAIL", f"the selected reviews need {spent:g} min ({MIN_PER_VOCAB} a word, {MIN_PER_PATTERN} a "
                            f"pattern), over the {cap:g} min the ledger allows this session: select fewer (the rest "
                            f"keep their dates), or 'Review-cap-skip: <reason>' in {where} when the owner asked for "
                            "reviews"))
    return out, picked, sel



def prep_findings(st: State, slug: str, day: dt.date, page: str | None = None,
                  run_day: dt.date | None = None) -> tuple[list[tuple[str, str]], Path | None, Path | None]:
    """The prep key's own checks: its parts, its review selection against the queue on the day the session runs
    (`run_day`, default the key's date), none too soon, ids reconciled."""
    meta = st.topic(slug)
    run = run_day or day
    out: list[tuple[str, str]] = unknowns_findings(st, slug) + vocab_findings(st, slug) + anki_findings(st, slug, run)
    ns = next((s for s in booked(st, meta) if s["date"] == day.isoformat()), None)
    if ns and ns.get("mode") == "source":
        out.append(("FAIL", "this session was booked as a reading brief with no page (--mode source), retired "
                            "2026-12-12: a concept lesson is a module on a page; book it again with topic next"))
    key = find_key(st, slug, day)
    text = ""
    mins = None
    if key is None:
        out.append(("FAIL", f"no prep key topics/{slug}/prep/{day.isoformat()}.tutor-only.md (Prepare step 4)"))
    else:
        text = key.read_text(encoding="utf-8")
        for what, pat, types, level in KEY_PARTS:
            if meta["type"] in types and not re.search(pat, text):
                out.append((level, f"key has no {what}"))
        for n, ln in enumerate(text.splitlines(), 1):
            m = _SLOT_WORDING.search(re.sub(r"~~.*?~~", "", ln))
            if m:
                out.append(("FAIL", f"key line {n} says '{m.group(0)}': sessions aren't tied to a time of day; "
                                    "write 'this session' / 'last session' (f068)"))
                break
        mins = re.search(r"\((\d+) min\)", text)
        out += load_findings(st, slug, text)
        log = st.topics_dir / slug / "log.md"
        if log.exists() and log.stat().st_mtime > key.stat().st_mtime + 60:
            out.append(("FAIL", f"log.md changed after the key was written: reconcile the key and page with it, "
                                "drop answered items, then save the key (f049)"))
    page_path = find_page(st, slug, meta, page, ns)
    page_text = ""
    if page_path is None or not page_path.exists():
        out.append(("FAIL", f"no study page for {slug}" + (f" at {page_path}" if page_path else "")
                    + ": every topic's checks go on a page, built in prep (f024)"))
    else:
        page_text = page_path.read_text(encoding="utf-8")
        # f159 (owner, 2026-12-10: "hints should be prepared ahead of time also", "a limited number of them", "when
        # you make the question basically you also make the hint"): every open question box has its hints in the key.
        if key is not None:
            for x in test_student_module().hints_findings(str(page_path), str(key)):
                out.append(("FAIL", f"hints: {x}"))
        # f158 (owner, 2026-12-10: "i don't believe you couldn't have figured out all of this when we were setting up
        # the learning lane"): the key is written before the page, backward from the exit item, and each item with
        # its response. A key dated before the step only warns.
        if key is not None and meta["type"] in ("paper", "concept"):
            ts_ = test_student_module()
            log_p = st.topics_dir / slug / "log.md"
            found = ts_.design_findings(str(page_path), str(key), log_p.read_text(encoding="utf-8") if log_p.exists() else "")
            dated = re.match(r"\d{4}-\d{2}-\d{2}", key.name)
            strict = ts_.design(text) is not None or bool(dated and dated.group(0) >= ts_.DESIGN_FROM)
            if found and strict:
                out += [("FAIL", f"design: {x}") for x in found[:10]]
            elif found:
                out.append(("WARN", f"design: the key predates the design step ({ts_.DESIGN_FROM}); a key written now "
                                    f"would fail on {len(found)} point(s), the first: {found[0]}"))
        if mins and not any(_ITEM_ROW.match(ln) for ln in text.splitlines()):
            boxes, est_min, kinds = core_box_budget(page_text)  # no item table in the key: activity-weighted page load
            if est_min > int(mins.group(1)) + 1e-9:
                out.append(("FAIL", f"{boxes} answer boxes on the page for a {mins.group(1)}-min session "
                                    f"(estimated {est_min:g} min: {kinds['exercise']} exercise x {MIN_PER_ITEM}m, "
                                    f"{kinds['checkin']} check-in x {MIN_PER_CHECKIN:g}m, "
                                    f"{kinds['review']} review x {MIN_PER_REVIEW_BOX:g}m; the key has no item table, "
                                    "so the page was counted): move the rest into an 'If time' <details> or drop them (f069)"))
    lines = [re.sub(r"~~.*?~~", "", ln) for ln in text.splitlines()]
    found, selected, named = review_findings(st, slug, run, day, lines, page_text)
    out += found
    if run != day:
        out.append(("INFO", f"booked for {day}, checked against the queue on the run date {run}"))
    reviews = [r for r in read_jsonl(st.reviews_path) if r["topic"] == slug]
    due_ids = {r["id"] for r in reviews if r["status"] == "active" and r.get("due") and r["due"] <= run.isoformat()}
    others = {r["id"]: r for r in reviews if r["id"] not in due_ids and r["id"] not in named}
    seen: set[str] = set()
    for n, ln in enumerate(lines, 1):
        for rid in sorted((ids_in(ln) & others.keys()) - seen):
            seen.add(rid)
            if not _SETTLED.search(ln) and not _REVIEWS_KEY.match(ln):
                out.append(("WARN", f"key line {n} names {rid}, not due on {run} ("
                                    + ("scheduled in Anki" if handed(others[rid]) else f"due {others[rid].get('due') or others[rid]['status']}") + "): "
                                    "reconcile the key with log.md (f049)"))
    if slug in FORMAT_TOPICS and key is not None:
        out += format_findings(st, slug, day, key, "\n".join(lines), selected)
    if key is not None:
        out += coverage_findings(st, slug, day, "\n".join(lines))
        out += mix_findings(st, slug, day, key, "\n".join(lines))
    return out, key, page_path


# Owner, 2026-11-10 (f065): "so far the learning is a bunch of english to dutch translations, no images, no regular
# textbook material, why?" plan.md set a weekly format rotation and capped translation at 10-15 min a week, but
# three sessions ran as translation plus written situations, every review prompt began "Translate:", and the
# fallback "if no image is ready, use a written situation" became the default. Prose had not held, so the key
# declares its format and these checks fail a repeat, an image format with no image, and a translation-heavy queue.
FORMAT_TOPICS = {"dutch": ("image", "video", "news", "situation", "roleplay", "nt2-writing", "picture-sequence",
                           "song", "reading",
                           "dialogue", "writing", "speaking", "exam-form", "table", "grammar")}
IMAGE_FORMATS = ("image", "picture-sequence")
_FORMAT = re.compile(r"(?im)^[\s>*_-]*Format\s*\**\s*:\s*\**\s*([A-Za-z0-9-]+)")
_FORMAT_REPEAT = re.compile(r"(?im)^[\s>*_-]*Format-repeat\s*\**\s*:\s*\**\s*\w")
_TRANSLATE_OVERRIDE = re.compile(r"(?im)^[\s>*_-]*Translate-override\s*\**\s*:\s*\**\s*\w")
_IMAGE_REF = re.compile(r"(?i)(?:file:///)?[^\s\"'()<>\[\]`|]+\.(?:png|jpe?g|webp|gif)\b")


def key_format(text: str) -> str | None:
    m = _FORMAT.search(text)
    return m.group(1).lower() if m else None


def previous_key(slug_prep: Path, key: Path, day: dt.date) -> Path | None:
    """The prepared key before this one: by the date in its name, then by write time (weekend morning/evening)."""
    here = (day.isoformat(), key.stat().st_mtime)
    older = []
    for k in slug_prep.glob("*.tutor-only.md"):
        if k.resolve() == key.resolve():
            continue
        try:
            dt.date.fromisoformat(k.name[:10])
        except ValueError:
            continue
        order = (k.name[:10], k.stat().st_mtime)
        if order < here:
            older.append((order, k))
    return max(older)[1] if older else None


def image_files(st: State, slug: str, key: Path, text: str) -> list[Path]:
    """Existing image files under topics/<slug>/ that the key names (relative to the topic, the home or the key)."""
    import urllib.parse
    root = (st.topics_dir / slug).resolve()
    found = []
    for ref in _IMAGE_REF.findall(text):
        raw = urllib.parse.unquote(ref[len("file:///"):]) if ref.lower().startswith("file:///") else ref
        p = Path(raw)
        for cand in ([p] if p.is_absolute() else [st.topics_dir / slug / p, st.home / p, key.parent / p]):
            c = cand.resolve()
            if c.is_file() and (c == root or root in c.parents):
                found.append(c)
                break
    return found


def format_findings(st: State, slug: str, day: dt.date, key: Path, text: str, due: list[dict]) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    allowed = FORMAT_TOPICS[slug]
    fmt = key_format(text)
    if fmt is None or fmt not in allowed:
        out.append(("FAIL", f"key declares no main-activity format: add a line 'Format: {'|'.join(allowed)}' "
                            f"(plan.md rotation; f065)" + (f"; '{fmt}' is not one of them" if fmt else "")))
    else:
        prev = previous_key(st.topics_dir / slug / "prep", key, day)
        prev_fmt = key_format(re.sub(r"~~.*?~~", "", prev.read_text(encoding="utf-8"))) if prev else None
        if prev is not None and prev_fmt is None:
            out.append(("WARN", f"previous key {prev.name} declares no Format; the repeat check is skipped (f065)"))
        elif prev_fmt == fmt and not _FORMAT_REPEAT.search(text):
            out.append(("FAIL", f"format '{fmt}' repeats the previous key ({prev.name}): follow the plan.md rotation, "
                                "or add 'Format-repeat: <reason>' (f065)"))
        if fmt in IMAGE_FORMATS and not image_files(st, slug, key, text):
            out.append(("FAIL", f"format '{fmt}' but the key names no existing image file under topics/{slug}/: "
                                "generate and screen it in prep, never swap in a written situation (f065)"))
    translate = [r["id"] for r in due if r.get("prompt", "").lstrip().lower().startswith("translate")]
    if due and 2 * len(translate) > len(due) and not _TRANSLATE_OVERRIDE.search(text):
        out.append(("FAIL", f"{len(translate)} of {len(due)} due reviews are 'Translate' prompts ({', '.join(translate)}): "
                            "vary the form (describe a picture, transform, gap, respond to a situation) with "
                            "`learn.py review edit ID --prompt ...`, or add 'Translate-override: <reason>' (f065)"))
    return out


# Owner, 2026-11-18 (f128, f129): "see if there are any other gaps like this and close them". plan.md promised a
# weekly rotation of formats and skills; seven Dutch sessions ran as word cards, short reading and written
# situations: no listening until the seventh, no speaking, no exam-form item, no picture, no theme. Prose had not
# held, so a topic may keep a coverage ledger, topics/<slug>/coverage.md: one row per thing the course owes, with
# when it was last done and how often it is owed. A key dated from the ledger's Applies-from names the rows its
# session covers. prep-check fails a key that covers none of the most overdue `outcome` rows (what the learner
# must have done: listened, read, written, spoken, transferred), a ledger not brought up to date after the last
# session, and a key outside the current theme. Rows of any other kind (formats, card types, strands, error
# patterns) only warn: an exercise type is a means, and a gate on means would pass a poor session that happens to
# contain one (Astra, tutor-reviews/2026-11-18-astra-dutch-course-audit.md). `status` shows what is owed.
#
# Ledger format. Head lines: `Updated: D`, `Applies-from: D`, and optionally `Theme: ID`, `Theme-started: D`,
# `Theme-length: N`. Rows: | `id` | kind | every | last | n | line |, the id in backticks. every = a number of
# sessions, `by D` for a dated row, or `-` (listed, not tracked). last = a date or `never`. Sessions are the
# `### YYYY-MM-DD` headings of log.md.
COVERAGE_FILE = "coverage.md"
COVERAGE_TOP = 3
COVERAGE_GATE_KIND = "outcome"
_COV_HEAD = re.compile(r"(?im)^[\s>*_-]*(Updated|Applies-from|Mix-from|Pick-from|Baseline-from|Review-minutes|Theme-started|Theme-length|Theme)\s*\**\s*:\s*\**\s*`?([A-Za-z0-9-]+)")
_COV_BLOCKED = re.compile(r"(?im)^[\s>*_-]*Baseline-blocked\s*\**\s*:\s*\**\s*(.*)$")
_COV_KEY = re.compile(r"(?im)^[\s>*_-]*Coverage\s*\**\s*:\s*\**\s*(.+)$")
_COV_SKIP = re.compile(r"(?im)^[\s>*_-]*Coverage-skip\s*\**\s*:\s*\**\s*\w")
_THEME_KEY = re.compile(r"(?im)^[\s>*_-]*Theme\s*\**\s*:\s*\**\s*`?([A-Za-z0-9-]+)")
_THEME_SKIP = re.compile(r"(?im)^[\s>*_-]*Theme-skip\s*\**\s*:\s*\**\s*\w")
_COV_ROW_ID = re.compile(r"^`([a-z][a-z0-9-]*)`$")
_SESSION_HEAD = re.compile(r"(?m)^###\s+(\d{4}-\d{2}-\d{2})\b")


def _cov_date(s: str | None) -> dt.date | None:
    try:
        return dt.date.fromisoformat(s) if s else None
    except ValueError:
        return None


def read_coverage(st: State, slug: str) -> dict | None:
    """The topic's coverage ledger, or None when it keeps none."""
    path = st.topics_dir / slug / COVERAGE_FILE
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")
    head: dict[str, str] = {}
    for m in _COV_HEAD.finditer(text):
        head.setdefault(m.group(1).lower(), m.group(2))
    rows, bad, seen = [], [], set()
    for n, ln in enumerate(text.splitlines(), 1):
        cells = [c.strip() for c in ln.strip().split("|")]
        if len(cells) < 3 or cells[0] != "" or not _COV_ROW_ID.match(cells[1]):
            continue
        rid = _COV_ROW_ID.match(cells[1]).group(1)
        if len(cells) < 8:
            bad.append((n, f"row `{rid}` needs six cells: id, kind, every, last, n, line"))
            continue
        every, last, count = cells[3], cells[4], cells[5]
        by = _cov_date(every[3:].strip()) if every.lower().startswith("by ") else None
        if not (every == "-" or (every.isdigit() and int(every) > 0) or by):
            bad.append((n, f"row `{rid}`: every '{every}' is not a number of sessions, 'by YYYY-MM-DD' or '-'"))
            continue
        if last != "never" and _cov_date(last) is None:
            bad.append((n, f"row `{rid}`: last '{last}' is not a date or 'never'"))
            continue
        if not count.isdigit():
            bad.append((n, f"row `{rid}`: n '{count}' is not a number"))
            continue
        if rid in seen:
            bad.append((n, f"row `{rid}` appears twice"))
            continue
        seen.add(rid)
        rows.append({"id": rid, "kind": cells[2], "every": int(every) if every.isdigit() else None, "by": by,
                     "last": _cov_date(last), "n": int(count), "line": cells[6], "lineno": n})
    length, cap = head.get("theme-length", ""), head.get("review-minutes", "")
    blocked = {}  # Baseline-blocked: `baseline-speak` (why), ...: rows that cannot be sampled yet and stay outstanding
    for m in _COV_BLOCKED.finditer(text):
        for part in re.split(r",\s*(?=`?[a-z])", m.group(1)):
            bm = re.match(r"\s*`?([a-z][a-z0-9-]*)`?\s*(?:\((.*)\))?", part)
            if bm:
                blocked[bm.group(1)] = (bm.group(2) or "").strip()
    return {"path": path, "text": text, "rows": rows, "bad": bad, "updated": _cov_date(head.get("updated")),
            "applies_from": _cov_date(head.get("applies-from")), "theme": head.get("theme"),
            "mix_from": _cov_date(head.get("mix-from")), "pick_from": _cov_date(head.get("pick-from")),
            "baseline_from": _cov_date(head.get("baseline-from")), "baseline_blocked": blocked,
            "review_minutes": int(cap) if cap.isdigit() else None,
            "theme_started": _cov_date(head.get("theme-started")), "theme_length": int(length) if length.isdigit() else None}


def session_dates(st: State, slug: str) -> list[dt.date]:
    log = st.topics_dir / slug / "log.md"
    if not log.exists():
        return []
    return [d for d in map(_cov_date, _SESSION_HEAD.findall(log.read_text(encoding="utf-8"))) if d]


def coverage_state(cov: dict, sessions: list[dt.date], before: dt.date) -> tuple[list[dict], list[dict]]:
    """Rows owed on the sessions held before `before` (outcome rows first, then most overdue first), and dated
    rows past their date."""
    past = [s for s in sessions if s < before]
    owed = []
    for r in cov["rows"]:
        if r["every"]:
            since = sum(1 for s in past if r["last"] is None or s > r["last"])
            if since >= r["every"]:
                owed.append(dict(r, since=since))
    owed.sort(key=lambda r: (r["kind"] != COVERAGE_GATE_KIND, -r["since"] / r["every"], r["n"], r["lineno"]))
    late = [r for r in cov["rows"] if r["by"] and r["last"] is None and r["by"] < before]
    return owed, late


def _cov_label(r: dict) -> str:
    return f"{r['id']} ({'never' if r['last'] is None else 'last ' + r['last'].isoformat()}, owed every {r['every']})"


def coverage_findings(st: State, slug: str, day: dt.date, text: str) -> list[tuple[str, str]]:
    cov = read_coverage(st, slug)
    if cov is None:
        return []
    if cov["applies_from"] is None:
        return [("WARN", f"{COVERAGE_FILE} has no 'Applies-from: YYYY-MM-DD' line: its checks are off")]
    if day < cov["applies_from"]:
        return []
    out = [("FAIL", f"{COVERAGE_FILE} line {n}: {why}") for n, why in cov["bad"]]
    sessions = session_dates(st, slug)
    past = [s for s in sessions if s < day]
    how = f"learn.py coverage {slug} --done <ids> --date <session date>"
    if cov["updated"] is None:
        out.append(("FAIL", f"{COVERAGE_FILE} has no 'Updated: YYYY-MM-DD' line"))
    elif past and cov["updated"] < max(past):
        out.append(("FAIL", f"{COVERAGE_FILE} was last updated {cov['updated']} but log.md has a session on {max(past)}: "
                            f"record what that session did first ({how})"))
    owed, late = coverage_state(cov, sessions, day)
    top = [r for r in owed if r["kind"] == COVERAGE_GATE_KIND][:COVERAGE_TOP]
    known = {r["id"] for r in cov["rows"]}
    m = _COV_KEY.search(text)
    named = [w.strip("`*_ .") for w in re.split(r"[,;\s]+", m.group(1))] if m else []
    named = [w for w in named if w]
    most = ", ".join(_cov_label(r) for r in top) or "none owed"
    if not named:
        out.append(("FAIL", f"key names no coverage rows: add 'Coverage: <ids>', the rows of {COVERAGE_FILE} this "
                            f"session does. Outcome rows most overdue: {most}"))
    else:
        unknown = [w for w in named if w not in known]
        if unknown:
            out.append(("FAIL", f"key's Coverage line names {', '.join(unknown)}: not a row of {COVERAGE_FILE}"))
        if cov["pick_from"] and day >= cov["pick_from"]:
            out += pick_findings(st, slug, day, text, named)  # the main activity is drawn, not chosen
        elif top and not {r["id"] for r in top} & set(named) and not _COV_SKIP.search(text):
            out.append(("FAIL", f"key covers none of the {len(top)} most overdue outcome rows ({most}): put one in this "
                                "session, or add 'Coverage-skip: <reason>'"))
        twice = [r["id"] for r in owed if r["since"] >= 2 * r["every"] and r["id"] not in named]
        if twice:
            out.append(("WARN", f"{len(twice)} coverage row(s) owed twice over and not in this session: {', '.join(twice[:8])}"))
    if late:
        out.append(("WARN", "dated coverage rows past their date: "
                            + ", ".join(f"{r['id']} (by {r['by']})" for r in late)))
    drawn = pick_for(st, slug, day) if cov["pick_from"] and day >= cov["pick_from"] else None
    if cov["theme"] and not (drawn and drawn.get("baseline")):  # a baseline sample is official, unthemed material
        tm = _THEME_KEY.search(text)
        if (tm is None or tm.group(1).lower() != cov["theme"].lower()) and not _THEME_SKIP.search(text):
            out.append(("FAIL", f"key is outside the current theme {cov['theme']} ({COVERAGE_FILE}): add 'Theme: "
                                f"{cov['theme']}' and take the session's words, text and task from it, or add "
                                "'Theme-skip: <reason>'"))
        if cov["theme_started"] and cov["theme_length"]:
            ran = sum(1 for s in past if s >= cov["theme_started"])
            if ran >= cov["theme_length"]:
                out.append(("WARN", f"theme {cov['theme']} has run {ran} sessions (planned {cov['theme_length']}): close "
                                    f"it with its review and production task, then `learn.py coverage {slug} --theme <next>`"))
    return out


# Owner, 2026-11-22 (f139), after a grammar lesson was followed by a session whose key said "not a grammar lesson":
# "now we have grammar 2 times in a row. deliberate or random?", "the idea is that it should be random". Measured on
# that key: 16.5 of 35.5 core minutes were form work (three pattern reviews, five A-or-B cards on want/omdat, an
# overview card, two built sentences), entered through five ledger rows (`patterns`, `choice`, `e01`, `connectors`,
# `sentence-task`) plus the last session's error. The gate only asked that the key NAME one overdue outcome row, and
# the Format line was the tutor's own label, so nothing counted what the minutes were spent on and nothing stopped
# the tutor from steering each session by the last remark or the last error. Two checks, each switched on by a date
# in the ledger head so that keys written before it are left alone:
#   Mix-from:  the key counts its core minutes by kind of work (`Mix: words 5, grammar 9, read 8, write 7`). No
#              session spends more than MIX_CAP of them on `grammar` (unless it is the grammar lesson) or on `words`,
#              and the kind with the most minutes, words aside, is not the one that led the previous session.
#   Pick-from: the main activity is drawn by lot among the outcome rows, weighted by how overdue each is
#              (`coverage SLUG --pick`, recorded in picks.jsonl and never redrawn without a stated reason); the key
#              carries `Picked: <id>` and its Coverage line names it.
MIX_KINDS = ("words", "grammar", "listen", "read", "write", "speak", "phrases")
MIX_CAP = 0.35
MIX_CAPPED = ("grammar", "words")
MIX_MIN_COUNTED = 0.8  # the Mix line must account for at least this share of the stated minutes
PICKS_FILE = "picks.jsonl"
PICK_SIDES = 2
_MIX_KEY = re.compile(r"(?im)^[\s>*_-]*Mix\s*\**\s*:\s*\**\s*(.+)$")
_MIX_SKIP = re.compile(r"(?im)^[\s>*_-]*Mix-skip\s*\**\s*:\s*\**\s*\w")
_MIX_REPEAT = re.compile(r"(?im)^[\s>*_-]*Mix-repeat\s*\**\s*:\s*\**\s*\w")
_MIX_PART = re.compile(r"^`?([a-z][a-z-]*)`?\s*[:=]?\s*(\d+(?:\.\d+)?)\s*(?:min(?:utes)?)?$", re.I)
_PICKED_KEY = re.compile(r"(?im)^[\s>*_-]*Picked\s*\**\s*:\s*\**\s*`?([a-z][a-z0-9-]*)")


def key_mix(text: str) -> tuple[dict[str, float] | None, str | None]:
    """The key's last `Mix:` line as {kind: minutes} (a later Run section overrides), or (None, why not)."""
    lines = _MIX_KEY.findall(text)
    if not lines:
        return None, None
    mix: dict[str, float] = {}
    for part in re.split(r"[,;]", lines[-1]):
        part = part.strip().strip(".")
        if not part:
            continue
        m = _MIX_PART.match(part)
        if not m:
            return None, f"'{part}' is not '<kind> <minutes>'"
        kind = m.group(1).lower()
        if kind not in MIX_KINDS:
            return None, f"'{kind}' is not one of {', '.join(MIX_KINDS)}"
        mix[kind] = mix.get(kind, 0.0) + float(m.group(2))
    return (mix, None) if mix and sum(mix.values()) > 0 else (None, "it counts no minutes")


def mix_lead(mix: dict[str, float]) -> str | None:
    """The kind of work with the most minutes, words aside (words open every session)."""
    rest = {k: v for k, v in mix.items() if k != "words" and v > 0}
    return max(rest, key=lambda k: (rest[k], -MIX_KINDS.index(k))) if rest else None


def mix_findings(st: State, slug: str, day: dt.date, key: Path, text: str) -> list[tuple[str, str]]:
    cov = read_coverage(st, slug)
    if cov is None or cov["mix_from"] is None or day < cov["mix_from"]:
        return []
    how = (f"add 'Mix: <kind> <minutes>, ...' counting every core card's minutes by kind of work "
           f"({', '.join(MIX_KINDS)}; grammar = any card whose point is a form or word order, pattern reviews and "
           "A-or-B cards on forms included)")
    mix, why = key_mix(text)
    if mix is None:
        return [("FAIL", "key has no Mix line: " + how if why is None else f"key's Mix line: {why}; {how}")]
    out: list[tuple[str, str]] = []
    total = sum(mix.values())
    heads = list(_RUN_HEAD.finditer(text))
    mins = re.search(r"(\d+)\s*min\b", heads[-1].group(0)) if heads else re.search(r"\((\d+) min\)", text)
    if mins and total < MIX_MIN_COUNTED * int(mins.group(1)):
        out.append(("FAIL", f"key's Mix line counts {total:g} min for a {mins.group(1)}-min session: count every core "
                            "card (extras stay out)"))
    fmt = key_format(text)
    shares = ", ".join(f"{k} {v / total:.0%}" for k, v in sorted(mix.items(), key=lambda kv: -kv[1]))
    if not _MIX_SKIP.search(text):
        for kind in MIX_CAPPED:
            if kind == "grammar" and fmt == "grammar":
                continue  # the grammar lesson is that session's main activity
            if mix.get(kind, 0.0) / total > MIX_CAP:
                out.append(("FAIL", f"{mix[kind] / total:.0%} of the core minutes are {kind} ({shares}): at most "
                                    f"{MIX_CAP:.0%}" + (" outside a grammar lesson" if kind == "grammar" else "")
                                    + "; move the overflow under the extras (due reviews keep their date and come "
                                    "first next time), or add 'Mix-skip: <reason>' (f139)"))
    prev = previous_key(st.topics_dir / slug / "prep", key, day)
    if prev is not None and not _MIX_REPEAT.search(text):
        prev_text = re.sub(r"~~.*?~~", "", prev.read_text(encoding="utf-8"))
        prev_mix, _ = key_mix(prev_text)
        prev_lead = mix_lead(prev_mix) if prev_mix else ("grammar" if key_format(prev_text) == "grammar" else None)
        lead = mix_lead(mix)
        # Where the main activity was drawn, the draw decides what leads: chance may bring two writing sessions
        # running, and that is what "random" means. Grammar stays barred from leading twice, drawn or not.
        drawn = bool(cov["pick_from"] and day >= cov["pick_from"] and pick_for(st, slug, day))
        if lead and lead == prev_lead and (lead in MIX_CAPPED or not drawn):
            out.append(("FAIL", f"this session is led by {lead} ({shares}), as the previous one was ({prev.name}): "
                                "lead with another kind of work, or add 'Mix-repeat: <reason>'"
                                + (f"; if the draw gave this, `learn.py coverage {slug} --repick \"<reason>\" "
                                   f"--date {day.isoformat()}`" if drawn else "") + " (f139)"))
    return out


def read_picks(st: State, slug: str) -> list[dict]:
    return read_jsonl(st.topics_dir / slug / PICKS_FILE)


def pick_for(st: State, slug: str, day: dt.date) -> dict | None:
    """The recorded draw for a session date (the last one, when it was redrawn)."""
    rows = [r for r in read_picks(st, slug) if r.get("date") == day.isoformat()]
    return rows[-1] if rows else None


def pick_pool(cov: dict, sessions: list[dt.date], day: dt.date) -> tuple[list[dict], list[dict]]:
    """Rows a draw is made from, each with its weight = sessions since it was last done / how often it is owed, so
    a row done in the last session cannot be drawn and an overdue one is likelier. Main: the tracked outcome rows.
    Sides: the owed format, card and strand rows."""
    past = [s for s in sessions if s < day]
    main, sides = [], []
    for r in cov["rows"]:
        if not r["every"]:
            continue
        since = sum(1 for s in past if r["last"] is None or s > r["last"])
        w = round(since / r["every"], 2)
        if r["kind"] == COVERAGE_GATE_KIND:
            main.append({"id": r["id"], "weight": w})
        elif r["kind"] in ("format", "card", "strand") and w >= 1:
            sides.append({"id": r["id"], "weight": w})
    if main and not any(p["weight"] > 0 for p in main):
        main = [dict(p, weight=1.0) for p in main]
    return [p for p in main if p["weight"] > 0], sides


# Pilot design, 2026-12-12: during initial measurement the main activity is a timed sample. From the ledger's
# `Baseline-from` date, while a `baseline` row has never been done and is not listed in `Baseline-blocked`, the draw
# is made among those rows alone, with equal chances; a redraw for the same date leaves out the rows already drawn
# for it (the microphone is down: the next feasible sample, not the same one again). A blocked row stays visibly
# outstanding and cannot be closed (`coverage --done` refuses it). When none is left, the weighted rotation resumes.
BASELINE_KIND = "baseline"


def baseline_state(cov: dict) -> tuple[list[str], list[str], dict[str, str]]:
    """(sampled, missing and feasible, blocked with why) among the ledger's baseline rows."""
    rows = [r for r in cov["rows"] if r["kind"] == BASELINE_KIND]
    blocked = {r["id"]: cov["baseline_blocked"][r["id"]] for r in rows if r["id"] in cov["baseline_blocked"]}
    return ([r["id"] for r in rows if r["last"] is not None],
            [r["id"] for r in rows if r["last"] is None and r["id"] not in blocked],
            {i: why for i, why in blocked.items() if next(r for r in rows if r["id"] == i)["last"] is None})


def baseline_pool(st: State, slug: str, cov: dict, day: dt.date) -> list[dict] | None:
    """The baseline draw for `day`, or None outside the sampling cycle (no feasible sample missing). A redraw never
    falls through to the ordinary rotation while a feasible sample is missing: when every one was drawn for the day,
    it stops (an owner's explicit request is the key's Coverage-skip)."""
    if not cov.get("baseline_from") or day < cov["baseline_from"]:
        return None
    missing = baseline_state(cov)[1]
    tried = {r["picked"] for r in read_picks(st, slug) if r.get("date") == day.isoformat()}
    pool = [i for i in missing if i not in tried]
    if missing and not pool:
        sys.exit(f"every feasible baseline sample was drawn for {day} ({', '.join(missing)}) and none could run: no "
                 f"ordinary draw replaces them. List one that cannot run under Baseline-blocked in {COVERAGE_FILE}, "
                 "run one another day, or, when the owner asks for something else, write 'Coverage-skip: <their "
                 "request>' in the key")
    return [{"id": i, "weight": 1.0} for i in pool] or None


def draw_pick(st: State, slug: str, cov: dict, day: dt.date, reason: str | None = None) -> dict:
    import random
    rng = random.SystemRandom()
    main, sides = pick_pool(cov, session_dates(st, slug), day)
    base = baseline_pool(st, slug, cov, day)
    if base:
        main, sides = base, []
    if not main:
        sys.exit(f"{COVERAGE_FILE} has no tracked outcome rows to draw from")
    picked = rng.choices([p["id"] for p in main], weights=[p["weight"] for p in main])[0]
    drawn_sides: list[str] = []
    pool = list(sides)
    while pool and len(drawn_sides) < PICK_SIDES:
        s = rng.choices(pool, weights=[p["weight"] for p in pool])[0]
        drawn_sides.append(s["id"])
        pool.remove(s)
    row = {"date": day.isoformat(), "picked": picked, "pool": main, "sides": drawn_sides,
           "at": dt.datetime.now().isoformat(timespec="seconds")}
    if base:
        row["baseline"] = True
    if cov.get("baseline_from") and baseline_state(cov)[2]:  # blocked samples stay visible, cycle over or not
        row["outstanding"] = sorted(baseline_state(cov)[2])
    if reason:
        row["redrawn"] = reason
    rows = read_picks(st, slug)
    rows.append(row)
    write_jsonl(st.topics_dir / slug / PICKS_FILE, rows)
    return row


def pick_line(row: dict) -> str:
    pool = ", ".join(f"{p['id']} {p['weight']:g}" for p in sorted(row["pool"], key=lambda p: -p["weight"]))
    return (f"picked for {row['date']}: {row['picked']}  ("
            + ("baseline sample, drawn without replacement from the feasible missing rows: " if row.get("baseline")
               else "drawn by lot from: ") + f"{pool})"
            + (f"; still outstanding, blocked: {', '.join(row['outstanding'])}" if row.get("outstanding") else "")
            + (f"; alongside, if they fit it: {', '.join(row['sides'])}" if row.get("sides") else "")
            + (f"; redrawn: {row['redrawn']}" if row.get("redrawn") else ""))


def pick_findings(st: State, slug: str, day: dt.date, text: str, named: list[str]) -> list[tuple[str, str]]:
    if _COV_SKIP.search(text):
        return []  # the owner asked for something else
    how = f"learn.py coverage {slug} --pick --date {day.isoformat()}"
    rec = pick_for(st, slug, day)
    if rec is None:
        return [("FAIL", f"no main activity was drawn for {day}: run `{how}` and build the session on the row it "
                         "prints; the tutor does not choose it (f139). 'Coverage-skip: <reason>' when the owner "
                         "asked for something else")]
    m = _PICKED_KEY.search(text)
    out: list[tuple[str, str]] = []
    if m is None or m.group(1).lower() != rec["picked"]:
        out.append(("FAIL", f"key has no 'Picked: {rec['picked']}' line: the draw for {day} was {rec['picked']}"
                            + (f", the key says {m.group(1)}" if m else "")
                            + f" (`{how} --repick \"<reason>\"` draws again and records why)"))
    if rec["picked"] not in named:
        out.append(("FAIL", f"key's Coverage line does not name the drawn main activity {rec['picked']}"))
    return out


def coverage_lines(st: State, slug: str, today: dt.date) -> list[str]:
    """What `status` prints for a topic that keeps a ledger."""
    cov = read_coverage(st, slug)
    if cov is None:
        return []
    sessions = session_dates(st, slug)
    owed, late = coverage_state(cov, sessions, today + dt.timedelta(days=1))
    tracked = sum(1 for r in cov["rows"] if r["every"])
    out = [f"  coverage: {len(owed)} of {tracked} tracked rows owed"
           + (": " + ", ".join(_cov_label(r) for r in owed[:COVERAGE_TOP + 2]) if owed else "")
           + f"  (all: learn.py coverage {slug})"]
    if cov["bad"]:
        out.append(f"  coverage: {len(cov['bad'])} unreadable row(s) in {COVERAGE_FILE}, first on line {cov['bad'][0][0]}")
    if late:
        out.append("  coverage, past their date: " + ", ".join(f"{r['id']} (by {r['by']})" for r in late))
    if cov["updated"] and sessions and cov["updated"] < max(sessions):
        out.append(f"  coverage: ledger updated {cov['updated']}, last session {max(sessions)}: "
                   f"learn.py coverage {slug} --done <ids> --date {max(sessions)}")
    done_, missing, blocked = baseline_state(cov)
    if missing or blocked:
        out.append(f"  baseline samples: done {', '.join(done_) or 'none'}; missing {', '.join(missing) or 'none'}"
                   + (f"; outstanding, blocked: " + ", ".join(f"{i} ({why or 'no reason given'})"
                                                          for i, why in blocked.items()) if blocked else ""))
    if cov["theme"]:
        ran = sum(1 for s in sessions if cov["theme_started"] and s >= cov["theme_started"])
        out.append(f"  theme: {cov['theme']}" + (f", {ran} of {cov['theme_length']} sessions run"
                                                if cov["theme_started"] and cov["theme_length"] else ""))
    return out


def _cov_set_head(text: str, name: str, value: str) -> str:
    pat = re.compile(r"(?im)^([\s>*_-]*" + re.escape(name) + r"\s*\**\s*:\s*\**\s*)`?[A-Za-z0-9-]+`?")
    if not pat.search(text):
        sys.exit(f"{COVERAGE_FILE} has no '{name}:' line to set")
    return pat.sub(lambda m: m.group(1) + value, text, count=1)


def cmd_coverage(st: State, args, today: dt.date) -> None:
    """Show the ledger, most overdue first; --done stamps rows for a session; --theme starts the next theme."""
    st.topic(args.slug)
    cov = read_coverage(st, args.slug)
    if cov is None:
        sys.exit(f"topics/{args.slug}/{COVERAGE_FILE} does not exist: this topic keeps no coverage ledger")
    day = parse_day(args.date, today)
    if args.done is not None or args.theme:
        if cov["bad"]:
            sys.exit(f"{COVERAGE_FILE} line {cov['bad'][0][0]}: {cov['bad'][0][1]} (fix it first)")
        by_id = {r["id"]: r for r in cov["rows"]}
        unknown = [i for i in (args.done or []) if i not in by_id]
        if unknown:
            sys.exit(f"not a row of {COVERAGE_FILE}: {', '.join(unknown)}")
        samples = [i for i in dict.fromkeys(args.done or []) if by_id[i]["kind"] == BASELINE_KIND]
        blocked = [i for i in samples if i in cov["baseline_blocked"]]
        if blocked:
            sys.exit(f"{', '.join(blocked)} is blocked in {COVERAGE_FILE} (Baseline-blocked: "
                     f"{cov['baseline_blocked'][blocked[0]] or 'no reason given'}): it stays outstanding until its "
                     "method exists; a typed answer does not close a speaking sample")
        if samples and not (args.evidence or "").strip():
            sys.exit(f"{', '.join(samples)} is a baseline sample: --evidence \"<where the first answers, time and "
                     "provenance are kept>\" (only an attempted sample is recorded)")
        for i in samples:  # an initial sample is recorded once, on the day it was done, never before its draw
            if by_id[i]["last"] is not None:
                sys.exit(f"{i} already has its initial sample ({by_id[i]['last']}): it is kept; a later comparable "
                         "sample goes in log.md")
            last_pick = {dt.date.fromisoformat(p['date']): p.get('picked') for p in read_picks(st, args.slug)}
            drawn = sorted(d for d, p in last_pick.items() if p == i)
            if not drawn:
                sys.exit(f'sample {i}: no current recorded draw (none recorded, or superseded by a later repick for its date); record the draw before stamping')
            floor = min(drawn)
            if day > today or (floor and day < floor):
                sys.exit(f"{i}: --date {day} is " + (f"after today ({today})" if day > today else
                         f"before its {'draw' if drawn else 'Baseline-from'} ({floor})") + ": give the day the sample "
                         "was actually done (it may be later than the booking it was drawn for)")
        if samples and (len(args.evidence.split()) < 3 or re.search(
                r"(?i)\b(?:not|never|un)[ -]?(?:attempted|done|started|run)\b|\bskipped\b|\bno (?:answers?|attempt)\b",
                args.evidence)):
            sys.exit(f"--evidence \"{args.evidence}\" does not show an attempted sample: only a sample the owner "
                     "attempted is recorded; one that did not run stays missing (or is redrawn with --repick)")
        lines = cov["text"].split("\n")
        for i in dict.fromkeys(args.done or []):
            r = by_id[i]
            cells = lines[r["lineno"] - 1].split("|")
            cells[4], cells[5] = f" {day.isoformat()} ", f" {r['n'] + 1} "
            lines[r["lineno"] - 1] = "|".join(cells)
        text = "\n".join(lines)
        if samples:  # the evidence sits in the ledger, under its own heading (pilot design: no new ledger)
            add = "".join(f"- {day.isoformat()} `{i}`: {' '.join(args.evidence.split())}\n" for i in samples)
            m = re.search(r"(?m)^## Baseline samples[^\n]*\n", text)
            if m:
                nxt = re.search(r"(?m)^## ", text[m.end():])
                at_ = m.end() + nxt.start() if nxt else len(text)
                body = text[m.end():at_].rstrip("\n")
                gap = "\n" if body and not body.splitlines()[-1].lstrip().startswith("- ") else ""  # after prose
                text = text[:m.end()] + (body + "\n" + gap if body else "") + add + ("\n" if nxt else "") + text[at_:]
            else:
                text = text.rstrip("\n") + "\n\n## Baseline samples\n\n" + add
        if args.done is not None:  # never backdated: a later --done for an earlier day keeps the later date
            text = _cov_set_head(text, "Updated", max(day, cov["updated"] or day).isoformat())
        if args.theme:
            text = _cov_set_head(text, "Theme", args.theme)
            text = _cov_set_head(text, "Theme-started", day.isoformat())
        write_text(cov["path"], text)
        cov = read_coverage(st, args.slug)
        print(f"{COVERAGE_FILE}: " + (f"{len(set(args.done))} row(s) done on {day}; " if args.done is not None else "")
              + (f"theme {args.theme} from {day}; " if args.theme else "") + f"updated {cov['updated']}")
    sessions = session_dates(st, args.slug)
    if args.pick or args.repick:
        # The draw for the session prepared for --date: made once and kept, so a draw is never repeated until it suits.
        if cov["bad"]:
            sys.exit(f"{COVERAGE_FILE} line {cov['bad'][0][0]}: {cov['bad'][0][1]} (fix it first)")
        if cov["updated"] and sessions and cov["updated"] < max(s for s in sessions):
            sys.exit(f"{COVERAGE_FILE} was last updated {cov['updated']} but log.md has a session on {max(sessions)}: "
                     f"record what it did first (learn.py coverage {args.slug} --done <ids> --date {max(sessions)})")
        rec = pick_for(st, args.slug, day)
        if rec is None or args.repick:
            rec = draw_pick(st, args.slug, cov, day, args.repick)
        print(pick_line(rec))
        print(f"  key: 'Picked: {rec['picked']}', and name it in the Coverage line; prep-check holds the key to this draw")
        return
    owed, late = coverage_state(cov, sessions, day + dt.timedelta(days=1))
    print(f"coverage {args.slug} as of {day}: {len(sessions)} sessions in log.md, ledger updated {cov['updated']}, "
          f"theme {cov['theme'] or '-'}")
    for n, why in cov["bad"]:
        print(f"  UNREADABLE line {n}: {why}")
    for r in owed:
        print(f"  OWED x{r['since'] / r['every']:.1f}  {_cov_label(r)}, done {r['n']}x [{r['kind']}]  {r['line']}")
    for r in late:
        print(f"  LATE  {r['id']} (by {r['by']}) [{r['kind']}]  {r['line']}")
    owed_ids = {r["id"] for r in owed} | {r["id"] for r in late}
    for r in cov["rows"]:
        if r["id"] not in owed_ids:
            when = f"by {r['by']}" if r["by"] else (f"every {r['every']}" if r["every"] else "not tracked")
            print(f"  ok    {r['id']} ({'never' if r['last'] is None else 'last ' + r['last'].isoformat()}, {when}), "
                  f"done {r['n']}x [{r['kind']}]")


def selftest_coverage(p: argparse.ArgumentParser) -> None:
    """The coverage ledger in prep-check, status and `coverage --done` (owner, 2026-11-18, f128, f129)."""
    with tempfile.TemporaryDirectory() as tmp:
        st = State(Path(tmp))
        now = dt.datetime(2026, 11, 8, 20, 0)
        run = lambda *a, at=now: _capture(st, p, at, *a)
        run("init")
        run("topic", "new", "dutch", "--type", "practical", "--goal", "g")
        d = st.topics_dir / "dutch"
        run("review", "add", "--topic", "dutch", "--prompt", "Complete the gap: c", "--criterion", "c")  # due 11-11
        write_text(d / "page" / "dutch.html", '<textarea data-q="Q1" data-no-hint></textarea>'
                   '<textarea data-q="Review r001" data-no-hint></textarea>')
        base = ("# key\nReviews: r001\n## Plan\n- r001 on the page\n## Likely mistakes\n- x\n## Exit\nq\n"
                "## 10-minute version\nr001\nFormat: situation\n")
        key = d / "prep" / "2026-11-12.tutor-only.md"
        write_text(d / "log.md", "# dutch\n## Sessions\n### 2026-11-08 (session 1)\nx\n### 2026-11-08 evening (session 2)\nx\n"
                                 "### 2026-11-10 evening (session 3)\nx\n")
        ledger = ("# ledger\nUpdated: {u}\nApplies-from: {a}\nTheme: `T1`\nTheme-started: 2026-11-08\nTheme-length: 3\n\n"
                  "| id | kind | every | last | n | line |\n| --- | --- | --- | --- | --- | --- |\n"
                  "| `listen-video` | outcome | 2 | never | 0 | a video |\n"
                  "| `words` | card | 1 | 2026-11-10 | 3 | due words |\n"
                  "| `picture` | outcome | 6 | never | 0 | a picture |\n"
                  "| `baseline` | milestone | by 2026-11-09 | never | 0 | four skills |\n"
                  "| `songs` | format | - | never | 0 | listed only |\n"
                  "| `choice` | card | 1 | never | 0 | A or B |\n")
        cov = d / "coverage.md"
        write_text(key, base)
        assert run("prep-check", "dutch", "2026-11-12")[0] == 0  # no ledger: nothing asked
        write_text(cov, ledger.format(u="2026-11-09", a="2026-11-20"))
        code, out = run("prep-check", "dutch", "2026-11-12")
        assert code == 0 and "overage" not in out, out  # a key dated before Applies-from is left alone
        write_text(cov, ledger.format(u="2026-11-09", a="2026-11-12"))
        code, out = run("prep-check", "dutch", "2026-11-12")
        assert code == 1 and "was last updated 2026-11-09 but log.md has a session on 2026-11-10" in out, out
        assert "key names no coverage rows" in out and "listen-video (never, owed every 2)" in out, out
        assert "key is outside the current theme T1" in out, out
        assert "dated coverage rows past their date: baseline (by 2026-11-09)" in out, out
        assert "theme T1 has run 3 sessions (planned 3)" in out, out
        write_text(cov, ledger.format(u="2026-11-10", a="2026-11-12"))
        write_text(key, base + "Coverage: words, nope\nTheme: T1\n")
        code, out = run("prep-check", "dutch", "2026-11-12")
        assert code == 1 and "names nope: not a row" in out and "covers none of the 1 most overdue outcome rows" in out, out
        assert "was last updated" not in out and "outside the current theme" not in out, out
        write_text(key, base + "Coverage: words\nCoverage-skip: the owner asked for words only\nTheme-skip: review day\n")
        code, out = run("prep-check", "dutch", "2026-11-12")
        assert code == 0 and "owed twice over and not in this session: choice" in out, out  # a warning, never a FAIL
        write_text(key, base + "Coverage: choice\nTheme: T1\n")  # a card type does not satisfy the gate
        assert "covers none of the 1 most overdue outcome rows" in run("prep-check", "dutch", "2026-11-12")[1]
        write_text(key, base + "**Coverage:** `listen-video`, words\nTheme: t1\n")
        code, out = run("prep-check", "dutch", "2026-11-12")
        assert code == 0, out
        code, out = run("status", "--date", "2026-11-11")
        assert "coverage: 2 of 4 tracked rows owed: listen-video (never, owed every 2), choice (never, owed every 1)" in out, out
        assert "past their date: baseline (by 2026-11-09)" in out and "theme: T1, 3 of 3 sessions run" in out, out
        # Closing a session stamps its rows; the row is no longer owed, so a key resting on it fails.
        code, out = run("coverage", "dutch", "--done", "listen-video", "baseline", "--date", "2026-11-11")
        assert code == 0 and "2 row(s) done on 2026-11-11" in out, out
        rows = {r["id"]: r for r in read_coverage(st, "dutch")["rows"]}
        assert rows["listen-video"]["last"] == dt.date(2026, 11, 11) and rows["listen-video"]["n"] == 1, rows
        assert read_coverage(st, "dutch")["updated"] == dt.date(2026, 11, 11) and rows["words"]["n"] == 3
        write_text(key, base + "Coverage: listen-video\nTheme: T1\n")
        code, out = run("prep-check", "dutch", "2026-11-12")
        assert code == 0 and "past their date" not in out, out  # nothing owed: listen-video 0 of 2, picture 3 of 6
        code, out = run("coverage", "dutch", "--theme", "T2", "--date", "2026-11-12")
        got = read_coverage(st, "dutch")
        assert code == 0 and got["theme"] == "T2" and got["theme_started"] == dt.date(2026, 11, 12), out
        assert "key is outside the current theme T2" in run("prep-check", "dutch", "2026-11-12")[1]
        assert run("coverage", "dutch", "--done", "nope")[0] != 0
        write_text(cov, ledger.format(u="2026-11-11", a="2026-11-12") + "| `broken` | main | often | never | 0 | x |\n")
        code, out = run("prep-check", "dutch", "2026-11-12")
        assert code == 1 and "coverage.md line 16: row `broken`: every 'often'" in out, out
        # The drawn main activity and the Mix line (owner, 2026-11-22, f139), switched on by dates in the head.
        # picture was done in the last session, so the draw can only give listen-video; choice is the one owed side.
        drawn = (ledger.replace("Theme: `T1`", "Mix-from: 2026-11-12\nPick-from: 2026-11-12\nTheme: `T1`")
                 .replace("| `picture` | outcome | 6 | never | 0 |", "| `picture` | outcome | 6 | 2026-11-10 | 1 |"))
        write_text(cov, drawn.format(u="2026-11-09", a="2026-11-12"))
        assert run("coverage", "dutch", "--pick", "--date", "2026-11-12")[0] != 0  # ledger older than the last session
        write_text(cov, drawn.format(u="2026-11-11", a="2026-11-12"))
        head = "Coverage: listen-video\nTheme: T1\n"
        write_text(key, base + head)
        code, out = run("prep-check", "dutch", "2026-11-12")
        assert code == 1 and "no main activity was drawn for 2026-11-12" in out and "key has no Mix line" in out, out
        assert "most overdue outcome rows" not in out, out  # the draw replaces the top-three rule
        code, out = run("coverage", "dutch", "--pick", "--date", "2026-11-12")
        assert code == 0 and "picked for 2026-11-12: listen-video" in out and "if they fit it: choice" in out, out
        assert "picked for 2026-11-12: listen-video" in run("coverage", "dutch", "--pick", "--date", "2026-11-12")[1]
        assert len(read_picks(st, "dutch")) == 1  # asked twice, drawn once
        write_text(key, base + head + "Picked: picture\nMix: words 5, listen 12, grammar 5\n")
        code, out = run("prep-check", "dutch", "2026-11-12")
        assert code == 1 and "the draw for 2026-11-12 was listen-video, the key says picture" in out, out
        ok = base + head + "Picked: listen-video\n"
        write_text(key, ok + "Mix: words 5, listen 12, grammar 5\n")
        code, out = run("prep-check", "dutch", "2026-11-12")
        assert code == 0, out
        write_text(key, base + "Coverage: words\nCoverage-skip: the owner asked for a text\nTheme: T1\nMix: words 5, read 12\n")
        code, out = run("prep-check", "dutch", "2026-11-12")
        assert code == 0, out  # Coverage-skip: the owner's request stands in for the draw
        write_text(key, ok + "Mix: words 5, grammar 16, listen 9\n")
        code, out = run("prep-check", "dutch", "2026-11-12")
        assert code == 1 and "53% of the core minutes are grammar" in out and "outside a grammar lesson" in out, out
        write_text(key, ok + "Mix: words 5, grammar 16, listen 9\nMix-skip: the owner asked for a drill day\n")
        assert run("prep-check", "dutch", "2026-11-12")[0] == 0
        write_text(key, ok.replace("Format: situation", "Format: grammar") + "Mix: words 5, grammar 16, listen 9\n")
        assert run("prep-check", "dutch", "2026-11-12")[0] == 0  # the grammar lesson itself is not capped
        write_text(key, ok + "Mix: words 12, listen 12, read 6\n")
        assert "40% of the core minutes are words" in run("prep-check", "dutch", "2026-11-12")[1]
        write_text(key, ok + "Mix: words 5, drills 9\n")
        assert "'drills' is not one of" in run("prep-check", "dutch", "2026-11-12")[1]
        write_text(key, ok.replace("# key", "# key (30 min)") + "Mix: words 4, listen 6\n")
        assert "Mix line counts 10 min for a 30-min session" in run("prep-check", "dutch", "2026-11-12")[1]
        older = d / "prep" / "2026-11-10.tutor-only.md"
        write_text(older, "# key\nFormat: video\nMix: words 5, listen 20\n")
        write_text(key, ok + "Mix: words 5, listen 12, grammar 5\n")
        assert run("prep-check", "dutch", "2026-11-12")[0] == 0  # drawn: chance may repeat a kind, grammar aside
        write_text(cov, drawn.replace("Pick-from: 2026-11-12\n", "").format(u="2026-11-11", a="2026-11-12"))
        code, out = run("prep-check", "dutch", "2026-11-12")  # no draw in this ledger: no kind leads twice running
        assert code == 1 and "led by listen" in out and "as the previous one was (2026-11-10.tutor-only.md)" in out, out
        write_text(key, ok + "Mix: words 5, listen 12, grammar 5\nMix-repeat: second half of one long clip\n")
        assert run("prep-check", "dutch", "2026-11-12")[0] == 0
        write_text(cov, drawn.format(u="2026-11-11", a="2026-11-12"))
        write_text(older, "# key\nFormat: grammar\n")  # an older key with no Mix line: a grammar lesson led by grammar
        write_text(key, ok + "Mix: words 7, grammar 7, read 6\n")
        code, out = run("prep-check", "dutch", "2026-11-12")
        assert code == 1 and "led by grammar" in out and "core minutes are" not in out, out  # at the cap, not over it
        write_text(key, ok + "Mix: words 7, grammar 6, read 7\n")
        assert run("prep-check", "dutch", "2026-11-12")[0] == 0
        older.unlink()
        code, out = run("coverage", "dutch", "--repick", "the clip is offline", "--date", "2026-11-12")
        assert code == 0 and "redrawn: the clip is offline" in out and len(read_picks(st, "dutch")) == 2, out
        write_text(cov, ledger.format(u="2026-11-11", a="2026-11-12"))
        run("topic", "new", "nets", "--type", "concept", "--goal", "g")
        assert run("coverage", "nets")[0] != 0  # a topic without a ledger says so


# The gate's version. Bumped when what "ready" means changes; a session marked ready under an older version is
# shown by `status` as not prepared under the current one (it never silently stays ready).
#   1: prep-check + mechanical explanation format + an Astra review file + block stamps (until 2026-11-14)
#   2: prep-check + functional page checks + independent reader on the page as it stands + key comparison
#   3: as 2, plus per answer box the reader's DECODE / EFFORT lines (no box whose work is decoding), a Checks: line per
#      key section, and a reader calibrated on the must-flag fixtures with its prompt as it stands (2026-11-15)
#   4: as 3, plus the key's review selection checked against the queue on the run date (each selected item a box
#      of its own) and, where the key's DESIGN cites a log entry for KNOWN, the key comparison's KNOWN-CHECK
#      (pilot design, 2026-12-12)
GATE_VERSION = 4


# Independent reader (owner, 2026-11-14: "before you present questions and material, have a cold, very critical
# 'test student' try to go over it"). test_student.py appends one round per run to the report. A page is prepared
# only when the last round read the page as it now stands, left no blocking objection that the tutor has not either
# fixed (which changes the page and needs a new round) or overruled in writing, and, where the page asks
# questions, its recorded answers were compared with the key excerpt as it now stands.
def test_student_path(st: State, slug: str, day: dt.date) -> Path:
    return st.home / "tutor-reviews" / f"{day.isoformat()}-test-student-{slug}.md"


def review_key_path(st: State, slug: str, day: dt.date) -> Path:
    """The key excerpt sent to the key comparison: expected answers, accepted alternatives and grading notes for
    the questions on the page. No personal details, no session history; the tutor-only key itself is never sent."""
    return st.topics_dir / slug / "prep" / f"{day.isoformat()}.key-excerpt.md"


def test_student_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location("test_student", SKILL_DIR / "scripts" / "test_student.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_student_findings(st: State, slug: str, day: dt.date, page_path: Path) -> list[tuple[str, str]]:
    """Every topic type. What decides is what the page file holds, not the topic's type."""
    ts = test_student_module()
    content = ts.static_content(str(page_path))
    if not content["explain"] and not content["questions"]:
        if content.get("practice"):
            return [("INFO", f"all {content['practice']} static box(es) on the page are live practical "
                             "recollection/roleplay/retake/log boxes (data-kind): no blind-solver round or key "
                             "comparison is owed")]
        return [("WARN", "the page file holds no explanation block and no question box (its items are rendered from "
                         "the page database): the independent reader cannot read them, so nothing cold-reads this "
                         "session's items before the owner does (recurring-feedback.md, rule test-student, Gap)")]
    report = test_student_path(st, slug, day)
    key = review_key_path(st, slug, day)
    script = SKILL_DIR / "scripts" / "test_student.py"
    how = (f"python {script} {page_path} --out {report} "
           '--learner "<one line from profile.md, no personal details>" [--notes <what is revealed in session>]'
           + (f" --key {key}" if content["questions"] else ""))
    if not report.exists():
        return [("FAIL", f"no test-student report {report.name}: an independent, critical reader with no key goes over "
                         f"the page before the owner does. Run: {how}")]
    last = ts.last_round(report.read_text(encoding="utf-8"))
    if last is None or last["hash"] is None or last["blocking"] is None:
        return [("FAIL", f"{report.name} holds no complete test-student round (page-hash and BLOCKING lines). Run: {how}")]
    match = ts.page_matches(last, ts.fingerprint(str(page_path)))
    if not match:
        after_cap = ("" if (last.get("rounds") or 0) < ts.ROUND_CAP else
                     f" This report already holds {last['rounds']} rounds (the cap): bind a fix made after it with "
                     f"python {script} {page_path} --out {report} --post-cap --why \"<edited blocks; re-audit CLEAR>\"")
        return [("FAIL", f"the page changed since the test student read it ({report.name}): run another round. {how}"
                         + after_cap)]
    out: list[tuple[str, str]] = []
    if match == "post-cap":
        out.append(("WARN", f"the page was edited after the capped round {last['rounds']} and not re-read "
                            f"(EDITED-AFTER-CAP in {report.name}): tell the owner each edit in a line when presenting"))
        # f150 (owner, 2026-12-10: a check-in reworded after the cap was "very strangely formulated"): a question
        # whose wording no reader has read does not reach the owner, cap or no cap.
        unread = ts.unread_stems(last, str(page_path))
        if unread:
            out.append(("FAIL", f"{len(unread)} question stem(s) were reworded after round {last['rounds']} and no "
                                f"reader has read the new wording ({'; '.join(unread[:6])}): python {script} {page_path} "
                                f"--out {report} " + " ".join(f'--stem "{q}"' for q in unread[:6])
                                + " (one reader call, not a round), or cut the box and state its point"))
        elif unread is None:
            out.append(("WARN", f"round {last['rounds']} in {report.name} recorded no stem hashes (it predates them): "
                                "a question reworded after it cannot be detected; read each changed stem with "
                                "test_student.py --stem before the owner does"))
        # f158: an edit to an explanation block can disclose or break an item further down whose own wording did
        # not change, so the boxes after a changed block are listed for a re-read.
        rr = ts.reread_boxes(last, str(page_path))
        if rr and rr[1]:
            out.append(("WARN", f"re-read: block(s) {', '.join(rr[0])} changed after round {last['rounds']}, and an "
                                f"earlier edit can disclose or break a later item. Answer boxes after it not yet read "
                                f"on the page as it stands: {'; '.join(rr[1][:10])}. python {script} {page_path} --out "
                                f"{report} " + " ".join(f'--stem "{q}"' for q in rr[1][:10])))
    # An expert model answers a vague or trivial question without noticing. Whether this reader notices is measured
    # on the held-out fixtures (planted defects + clean look-alike controls per failure type), with its prompt as
    # it stands (lea-12). Unmeasured/stale held-out fails; empirically failed types warn loudly as advisory.
    cal = ts.calibration_report(last.get("model") or "astra")
    if not cal["ok"]:
        out.append(("FAIL", f"{cal['line']}: {report.name} does not make the page 'prepared for owner use'"))
    elif cal["advisory"]:
        out.append(("WARN", cal["line"]))
    typed = bool(last.get("typed"))   # f158: findings typed DEMONSTRATED / OPINION; only a replayable one blocks
    if typed and last.get("questions_missing"):
        out.append(("FAIL", f"the reader did not answer {'; '.join(last['questions_missing'])} in {report.name} (the "
                            "first unsupported given, a demonstrated shortcut, the weakest part: findings or 'none "
                            "found' each): run another round"))
    if typed and last["blocking"] > last["overruled"]:
        out.append(("FAIL", f"test student: {last['blocking']} demonstrated finding(s), {last['overruled']} overruled "
                            f"({report.name}). Replay each from its REPLAY line first. One that reproduces is repaired "
                            "(a page change needs a new round); one that does not gets 'OVERRULED <where>: <why the "
                            "demonstration fails>' under the last round. The "
                            f"{last.get('opinions', 0)} opinion finding(s) are weighed and do not block"))
    elif typed and last.get("opinions"):
        out.append(("WARN", f"test student: {last['opinions']} opinion finding(s) in {report.name} (a part to remove, "
                            "padding, level): weigh them; they do not block"))
    if not typed and last["blocking"] > last["overruled"]:
        out.append(("FAIL", f"test student: {last['blocking']} blocking objection(s), {last['overruled']} overruled "
                            f"({report.name}). Fix them and run another round, or write one 'OVERRULED <where>: <reason>' "
                            "line per rejected objection under the last round"))
    elif last["overruled"]:
        out.append(("WARN", f"test student: {last['overruled']} blocking objection(s) overruled in {report.name}: tell "
                            "the owner each one in a line when presenting the page"))
    # Human-learning explanation quality (2026-12-19): concrete opening stake in the learner's domain, and no
    # unaddressed teaching/overcompression gaps in explanation blocks.
    if content["explain"]:
        if last.get("stake") is not None:
            has_stake, stake_why = last["stake"]
            if not has_stake and not last.get("stake_overruled"):
                out.append(("FAIL", f"test student: opening motivation states no concrete problem or decision in the "
                                    f"learner's world ({stake_why}; {report.name}). Open the page on a real failure "
                                    "mode or decision at stake (a page change needs a new round), or write "
                                    "'STAKE-OVERRULED: <where the page states it>'"))
            elif not has_stake and last.get("stake_overruled"):
                out.append(("WARN", f"test student: STAKE: none overruled in {report.name}: tell the owner in a line"))
        if last.get("teaching_gaps") is not None:
            addr = set(last.get("gap_addressed") or [])
            unaddressed = [(lab, g) for lab, g in last["teaching_gaps"] if ts._key(lab) not in addr]
            if unaddressed:
                out.append(("FAIL", f"test student: {len(unaddressed)} explanation block(s) have an unaddressed "
                                    f"teaching gap / overcompression ({'; '.join(f'{lab}: {g[:80]}' for lab, g in unaddressed[:4])}; "
                                    f"{report.name}). Supply the missing causal bridge, failure-before-repair "
                                    "motivation or defining formula in connected prose (a page change needs a new "
                                    "round), or write 'GAP-ADDRESSED <block>: <why it is already home ground>'"))
            elif last["teaching_gaps"]:
                out.append(("WARN", f"test student: {len(last['teaching_gaps'])} teaching gap(s) marked GAP-ADDRESSED "
                                    f"in {report.name}: tell the owner in a line"))
    # f155 (owner, 2026-12-10: "part 4 looks completely random and out of nowhere - not clear what point you're
    # trying to make"): every part opens by saying what it settles, and holds nothing that does not serve that.
    if content["explain"] and not typed:   # a typed round asks for the weakest whole part instead (an opinion)
        if last.get("purpose_none") is None:
            out.append(("WARN", f"the last round in {report.name} has no PURPOSE lines (it predates them): no reader "
                                "has said what question each part answers. Check each part's opening against "
                                "authoring.md (what is in hand, what the part settles) before the owner does"))
        else:
            flagged = len(last["purpose_none"]) + len(last["off_topic"])
            if flagged > last["part_overruled"]:
                what = ([f"{lab}: no stated question" for lab, _ in last["purpose_none"]]
                        + [f"{lab}: off-topic: {v[:70]}" for lab, v in last["off_topic"]])
                out.append(("FAIL", f"test student: {len(last['purpose_none'])} part(s) open without saying what they "
                                    f"settle, {len(last['off_topic'])} piece(s) of content off their part's question, "
                                    f"{last['part_overruled']} overruled ({'; '.join(what[:5])}; {report.name}). Open "
                                    "the part with what is in hand and the question it answers; cut what does not "
                                    "serve it or fold it away after the exercises (a page change needs a new round). "
                                    "Or write one 'PART-OVERRULED <part>: <reason>' line each"))
            elif last["part_overruled"]:
                out.append(("WARN", f"test student: {last['part_overruled']} part verdict(s) overruled in "
                                    f"{report.name}: tell the owner each one in a line when presenting the page"))
    # f159 (owner, 2026-12-10: "have a critical student agent review the adequacy"): the reader has passed every
    # open box's hints as they stand; none gives the answer away, at least one helps, the last leaves a step.
    tkey = find_key(st, slug, day)
    if tkey is not None and tkey.exists():
        bad = ts.hints_read_findings(str(page_path), str(tkey), report.read_text(encoding="utf-8"))
        if bad:
            out.append(("FAIL", f"hints ({tkey.name}): " + "; ".join(bad[:5]) + f". Run: python {script} {page_path} "
                                f"--out {report} --hints --key {tkey} (it also writes the page's hints file)"))
    # f156 (owner, 2026-12-10, after reading the book section a part was built on: "way better written and easier
    # to understand", "something was lost in the translation"): a part whose key names its source passage is
    # compared with it; nothing the passage says is dropped unexplained, and the part is not the harder read.
    for kp in [k for k in (key, find_key(st, slug, day)) if k is not None and k.exists()]:
        bad = ts.source_findings(ts.source_state(str(page_path), str(kp), report.read_text(encoding="utf-8")))
        if bad:
            out.append(("FAIL", f"source passage ({kp.name}): " + "; ".join(bad[:4]) + f". Run: python {script} "
                                f"{page_path} --out {report} --source --key {kp}; then follow the passage's order, put "
                                "back what was lost, or write 'LOST-EXPLAINED <block>: <reason>' under the comparison "
                                "('HARDER-OVERRULED <block>: <what the extra difficulty buys this learner>' for a "
                                "harder verdict you do not share)"))
    if not content["questions"]:
        return out
    # The stem carries its own givens: the reader lists, per answer box, what its answer needed from elsewhere.
    labels = ts.question_labels(str(page_path))
    have = {ts._key(x) for x in last["imported_labels"]}
    missing = [q for q in labels if ts._key(q) not in have]
    if last["imported"] is None:
        out.append(("FAIL", f"the last round in {report.name} has no GIVEN (or IMPORTED-GIVENS) lines: the reader was not asked "
                            "what each answer needs that its stem does not state (an initial state, a parameter, what "
                            f"is held fixed). Run another round: {how}"))
    elif missing:
        out.append(("FAIL", f"the reader gave no GIVEN (or IMPORTED-GIVENS) line for {len(missing)} answer box(es) "
                            f"({'; '.join(missing[:6])}) in {report.name}: run another round"))
    elif last["imported"] > last["imported_overruled"]:
        out.append(("FAIL", f"test student: {last['imported']} question(s) needed a value or condition their own stem "
                            f"does not state, {last['imported_overruled']} overruled ({report.name}; the "
                            "IMPORTED-GIVENS lines). Put it in the stem, even when it is elsewhere on the page (a page "
                            "change needs a new round), or write one 'IMPORTED-OVERRULED <question>: <where the stem "
                            "states it>' line each"))
    elif last["imported_overruled"]:
        out.append(("WARN", f"test student: {last['imported_overruled']} imported given(s) overruled in {report.name}: "
                            "tell the owner each one in a line when presenting the page"))
    # Where the solver's work goes: the subject, working out what is wanted, or nowhere (owner, 2026-11-14).
    dhave = {ts._key(x) for x in last["decode_labels"]}
    dmissing = [q for q in labels if ts._key(q) not in dhave]
    if last["decode_blocked"] is None:
        out.append(("FAIL", f"the last round in {report.name} has no DECODE / EFFORT lines: the reader was not asked "
                            "what it had to interpret to know what each box asks, and whether the work of answering is "
                            f"the subject, the decoding, or none (trivial). Run another round: {how}"))
    elif dmissing:
        out.append(("FAIL", f"the reader gave no DECODE and EFFORT line for {len(dmissing)} answer box(es) "
                            f"({'; '.join(dmissing[:6])}) in {report.name}: run another round"))
    elif last["decode_blocked"] > last["decode_overruled"]:
        out.append(("FAIL", f"test student: {last['decode_blocked']} question(s) cost more to decode than to answer, "
                            f"{last['decode_overruled']} overruled ({report.name}; the DECODE and EFFORT lines). An "
                            "easy question is fine; one whose ask has to be worked out is not. Make the stem say what "
                            "is to be produced, or state the point instead of asking it (a page change needs a new "
                            "round). Or write one 'DECODE-OVERRULED <question>: <reason>' line each"))
    elif last["decode_overruled"]:
        out.append(("WARN", f"test student: {last['decode_overruled']} decoding verdict(s) overruled in "
                            f"{report.name}: tell the owner each one in a line when presenting the page"))
    # f153 (owner, 2026-12-10: "not sure what i'm supposed to take out of Q3 other than do arithmetic"; "conceptual
    # qns are better"): a box whose answering is mostly calculation fails unless the key says the calculation is
    # the thing to learn.
    if last.get("arith") is None:
        out.append(("WARN", f"the last round in {report.name} has no ARITHMETIC lines (it predates them): no reader "
                            "has said whether a box is mostly calculation. Read each box against authoring.md "
                            "(conceptual by default), or run the single-stem read (--stem), which reports it"))
    else:
        ahave = {ts._key(x) for x in last["arith_labels"]}
        amissing = [q for q in labels if ts._key(q) not in ahave]
        ablocked = ts.arithmetic_blocked(last["arith"], key.read_text(encoding="utf-8") if key.exists() else "")
        if amissing:
            out.append(("FAIL", f"the reader gave no ARITHMETIC line for {len(amissing)} answer box(es) "
                                f"({'; '.join(amissing[:6])}) in {report.name}: run another round"))
        elif ablocked:
            out.append(("FAIL", f"test student: answering {len(ablocked)} question(s) is mostly calculation "
                                f"({'; '.join(f'{lab}: {v[:80]}' for lab, v in ablocked[:4])}; {report.name}). Ask for "
                                "the idea instead (a page change needs a new round, or --stem after the cap), or, when "
                                "the calculation is itself the thing to learn, say so in the box's Point line and "
                                f"write 'CALCULATION-IS-THE-POINT <question>: <what is practised>' in {key.name}"))
        elif last["arith"]:
            out.append(("WARN", f"test student: {len(last['arith'])} question(s) are mostly calculation and the key "
                                f"marks the calculation as the point ({report.name}): tell the owner in a line"))
    compare = f"python {script} {page_path} --out {report} --key {key} --compare"
    lacking = ts.key_form(key.read_text(encoding="utf-8")) if key.exists() else []
    if lacking:
        out.append(("FAIL", f"{key.name}: no 'Checks:' line in {'; '.join(lacking[:6])}. Each question's key entry says "
                            "in one sentence what understanding the question tests; a question for which that sentence "
                            f"cannot be written is cut. Then: {compare}"))
    if not key.exists():
        out.append(("FAIL", f"no key excerpt {key.name} for the key comparison: write the expected answers, accepted "
                            f"alternatives and grading notes for the page's {content['questions']} question box(es) "
                            f"(no personal details), then: {compare}"))
    elif last["key_hash"] is None or last["key_blocked"] is None:
        out.append(("FAIL", f"the last round in {report.name} has no key comparison: the reader's answers have not "
                            f"been checked against the key. Run: {compare}"))
    elif last["key_hash"] != ts.key_hash(str(key)):
        out.append(("FAIL", f"{key.name} changed since the key comparison in {report.name}: run it again. {compare}"))
    elif last["key_blocked"] > last["key_overruled"]:
        out.append(("FAIL", f"key comparison: {last['key_blocked']} question(s) BLOCKED, {last['key_overruled']} "
                            f"overruled ({report.name}). Fix the question or the key (a page change needs a new round), "
                            "or write one 'KEY-OVERRULED <question>: <derivation or counterexample>' line each"))
    elif last["key_overruled"]:
        out.append(("WARN", f"key comparison: {last['key_overruled']} BLOCKED question(s) overruled in {report.name}: "
                            "tell the owner each one in a line"))
    # Pilot design, 2026-12-12: the prerequisite the page builds on is what the owner did unaided, not what the tutor
    # supplied. Where the key's DESIGN KNOWN line quotes the log, the key comparison sees the same claim beside one
    # minimal evidence line (the excerpt's `## KNOWN` section) and answers one KNOWN-CHECK. No extra reader call, no
    # overrule: an unsupported claim is narrowed, or its step supplied on the page.
    dsg = ts.design(tkey.read_text(encoding="utf-8")) if tkey is not None and tkey.exists() else None
    log_p = st.topics_dir / slug / "log.md"
    log_text = log_p.read_text(encoding="utf-8") if log_p.exists() else ""
    if dsg and dsg.get("known") and ts.known_cite(dsg["known"], log_text) is not None:
        bad = ts.known_excerpt_findings(key.read_text(encoding="utf-8") if key.exists() else "", dsg["known"], log_text)
        if bad:
            out += [("FAIL", f"KNOWN ({key.name}): {b}") for b in bad[:4]]
            out.append(("INFO", f"then: {compare}"))
        elif last["key_hash"] == ts.key_hash(str(key)):
            verdict, why = ts.known_verdict(last.get("known_checks") or [])
            if verdict is None:
                out.append(("FAIL", f"the key comparison in {report.name}: {why} for the KNOWN claim: {compare}"))
            elif verdict == "UNSUPPORTED":
                out.append(("FAIL", f"KNOWN-CHECK UNSUPPORTED ({report.name}): {why[:160]}. Supply that step on the "
                                    "page when it is incidental, or make it the problem when it is central (a page "
                                    "change needs a new round), and narrow the KNOWN claim to what the owner did unaided"))
    return out


def cmd_stamp(st: State, args, today: dt.date) -> None:
    """Retired 2026-11-14 (gate version 2). Kept as a no-op so an old command line does not crash."""
    print("stamp is retired: readiness no longer rests on a review file and block fingerprints. The independent "
          "reader's round is tied to the page by its page-hash (test_student.py); see learn.py ready-check.")


def run_script(script: str, *argv: str) -> tuple[int | None, str]:
    path = SKILL_DIR / "scripts" / script
    if not path.exists():
        return None, f"{script} not found"
    try:
        res = subprocess.run([sys.executable, str(path), *argv], capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=180)
    except subprocess.TimeoutExpired:
        return 99, f"{script} timed out"
    return res.returncode, (res.stdout + res.stderr).strip()


def tail(text: str, n: int = 4) -> str:
    keep = [ln for ln in text.splitlines() if ln.strip()]
    hits = [ln for ln in keep if "FAIL" in ln] or keep
    return " | ".join(hits[-n:])[:600]


def ready_findings(st: State, slug: str, day: dt.date, page: str | None = None,
                   run_day: dt.date | None = None) -> tuple[list[tuple[str, str]], Path | None]:
    """The readiness gate, for every topic type: prep-check; the page's functional checks (check_page.py, which
    includes the explanation markup, and a headless render that every answer box got its Submit and shows a
    verdict); the independent reader's last round on the page as it stands; its key comparison. Passing means
    "prepared for owner use". It never means the owner accepted anything."""
    out, _, page_path = prep_findings(st, slug, day, page, run_day)
    if page_path and page_path.exists():
        out += test_student_findings(st, slug, day, page_path)
    if RUN_PAGE_SCRIPTS and page_path and page_path.exists():
        code, text = run_script("check_page.py", str(page_path))
        if code != 0:
            out.append(("FAIL", f"check_page.py: {tail(text) if code is not None else text}"))
        # f157 (owner, 2026-12-10: "the 'you may choose' etc should come after the ask"): check_page only warns
        # (practice-log boxes are not questions), so the warning is carried to the gate's output here.
        for ln in (text or "").splitlines():
            if ln.startswith("WARN") and "opens with setup" in ln:
                out.append(("WARN", "check_page.py: " + ln[5:].strip()))
        code, text = run_script("render_check.py", str(page_path))
        if code != 0:
            out.append(("FAIL", f"render_check.py: {tail(text) if code is not None else text}"))
    return out, page_path


def is_gate_side_fail(msg: str) -> bool:
    """True only for external runner/browser unavailability or unrun held-out calibration; never for a page, key,
    review, hint, source or recorded reader defect."""
    if msg.startswith("reader uncalibrated:"):
        return True
    if msg.startswith("no test-student report "):
        return True
    if msg.startswith("render_check.py:") and (
        "browser could not run" in msg or "no Chrome/Edge found" in msg or "timed out" in msg
    ):
        return True
    if msg.startswith("check_page.py:") and "node not on PATH" in msg and msg.count("FAIL") == msg.count("node not on PATH") + 1:
        return True
    return False


def old_gate(prep: dict) -> bool:
    """True for a session marked ready under an earlier gate version (or by an override made under one)."""
    return prep.get("status") == "ready" and prep.get("gate_version") != GATE_VERSION


def print_findings(title: str, out: list[tuple[str, str]]) -> int:
    fails = sum(1 for level, _ in out if level == "FAIL")
    print(title)
    for level, msg in out:
        print(f"  {level} {msg}")
    print(f"  {'OK' if not fails else f'{fails} FAIL'}")
    return fails


def cmd_check(st: State, args, today: dt.date) -> None:
    if args.date is None:
        rows = booked(st, st.topic(args.slug))
        if rows and not any(ns["date"] == today.isoformat() for ns in rows):
            day = dt.date.fromisoformat(rows[0]["date"])
            run = parse_day(args.run_date, today) if args.run_date else (today if day <= today else None)
        else:
            day = today
            run = parse_day(args.run_date, today) if args.run_date else None
    else:
        day = parse_day(args.date, today)
        run = parse_day(args.run_date, today) if args.run_date else None
    at_ = f" (run {run})" if run and run != day else ""
    if args.cmd == "prep-check":
        out, key, page = prep_findings(st, args.slug, day, args.page, run)
        fails = print_findings(f"prep-check {args.slug} {day}{at_}: key {key or '-'}; page {page or '-'}", out)
    else:
        out, page = ready_findings(st, args.slug, day, args.page, run)
        fails = print_findings(f"ready-check {args.slug} {day}{at_}: page {page or '-'}", out)
    q = fb_queue(read_jsonl(st.feedback_path), today)
    if q["overdue"]:  # a warning, never a FAIL: draining the lane must not block the owner's learning (f090)
        print(f"WARN  {len(q['overdue'])} feedback row(s) open > {OPEN_DUE_DAYS} d ({' '.join(q['overdue'])}): "
              "drain them in this prep (learn.py feedback triage)")
    if fails:
        sys.exit(1)


# ---------- calendar plan ----------

def hm(s: str) -> int:
    h, m = s.split(":")
    return int(h) * 60 + int(m)


def at(day: dt.date, minutes: int) -> str:
    return (dt.datetime.combine(day, dt.time()) + dt.timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%S")


def build_plan(st: State, now: dt.datetime, days: int) -> list[dict]:
    """One event per booked session, plus one for due reviews on a day without a session, packed into
    slots. A day's due reviews ride with that day's first session."""
    today = now.date()
    topics = {s: m for s, m in st.topics().items() if m["status"] == "active"}
    reviews = [r for r in read_jsonl(st.reviews_path) if r["status"] == "active" and r["topic"] in topics]
    slots_cfg = st.slots()
    horizon = [today + dt.timedelta(days=i) for i in range(days)]

    # Demand per (day, topic). Overdue items land on today.
    demand: dict[tuple[dt.date, str], dict] = {}
    for r in reviews:
        day = max(dt.date.fromisoformat(r["due"]), today)
        if day in horizon:
            demand.setdefault((day, r["topic"]), {"reviews": [], "sessions": []})["reviews"].append(r)
    for slug, m in topics.items():
        for ns in booked(st, m):
            day = max(dt.date.fromisoformat(ns["date"]), today)
            if day in horizon:
                demand.setdefault((day, slug), {"reviews": [], "sessions": []})["sessions"].append(ns)

    events = []
    carry: list[tuple[str, dict]] = []
    for day in horizon:
        weekend = day.weekday() >= 5
        slots = [dict(s, used=0) for s in slots_cfg["weekend" if weekend else "weekday"]]
        if day == today:  # a slot that has already started is gone
            now_min = now.hour * 60 + now.minute
            slots = [s for s in slots if hm(s["start"]) > now_min]
        units = []
        for (d_day, slug), dd in sorted(demand.items(), key=lambda kv: kv[0][1]):
            if d_day == day:
                sessions = dd["sessions"] or [None]
                units += [(slug, {"reviews": dd["reviews"] if i == 0 else [], "session": ns})
                          for i, ns in enumerate(sessions)]
        todays = carry + units
        carry = []
        count: dict[str, int] = {}
        for slug, d in todays:
            n = len(d["reviews"])
            review_min = 0 if n == 0 else min(5 + 3 * n, 30 if weekend else 20)
            minutes = review_min + (d["session"]["minutes"] if d["session"] else 0)
            if (d["session"] or {}).get("at"):  # a one-off pinned time bypasses the slots
                start = hm(d["session"]["at"])
                count[slug] = count.get(slug, 0) + 1
                events.append(make_event(day, slug, topics[slug], d, start, start + minutes, count[slug]))
                continue
            # Reviews alone prefer the morning; a session uses its requested slot, else the evening.
            want = (d["session"] or {}).get("slot") or ("evening" if d["session"] else "morning")
            order = sorted(slots, key=lambda s: s["name"] != want)
            slot = next((s for s in order if hm(s["start"]) + s["used"] + minutes <= hm(s["end"])), None)
            if slot is None:
                # Too big for any slot: a session that exceeds a slot still takes the emptiest one whole.
                free = [s for s in order if s["used"] == 0]
                if d["session"] and free:
                    slot, minutes = free[0], hm(free[0]["end"]) - hm(free[0]["start"])
                else:
                    carry.append((slug, d))
                    continue
            start = hm(slot["start"]) + slot["used"]
            slot["used"] += minutes
            count[slug] = count.get(slug, 0) + 1
            events.append(make_event(day, slug, topics[slug], d, start, start + minutes, count[slug]))
    return events


def make_event(day: dt.date, slug: str, meta: dict, d: dict, start: int, end: int, n: int = 1) -> dict:
    parts = []
    if d["reviews"]:
        parts.append(f"review {len(d['reviews'])}")
    if d["session"]:
        parts.append("session")
    lines = [f"Start: say \"learn {slug}\" to Claude, Codex or pi.", ""]
    if d["session"]:
        lines += [f"Session ({d['session']['minutes']} min): {d['session']['task']}"]
        prep = d["session"].get("prep") or {"status": "pending", "note": ""}
        if prep["status"] == "blocked":
            lines.append(f"BEFORE THIS SESSION YOU MUST: {prep['note']}")
        else:
            lines.append(f"Prep: {prep['status']}" + (f" ({prep['note']})" if prep["note"] else ""))
        lines.append("")
    if d["reviews"]:
        # Counts only (lea-1, Astra review learning/tutor-reviews/2026-11-08-astra-dutch.md): a prompt shown in the
        # event lets the owner pre-think the answer and spoils cold retrieval. Prompts appear at session start.
        n_rev = len(d["reviews"])
        lines.append(f"{n_rev} review{'s' if n_rev != 1 else ''} due ({slug}) — prompts appear when the session starts;"
                     " answer cold.")
        lines.append("")
    lines.append("Short on energy? " + ("Do the first due item only." if d["reviews"] else "Do a 10-minute version.")
                 + " It still counts.")
    # The day's first event keeps the plain key, so calendars recorded before multi-booking still match.
    ev = {"key": f"{slug}:{day.isoformat()}" + (f":{n}" if n > 1 else ""), "summary": f"learn · {slug}: {' + '.join(parts)}",
          "start": at(day, start), "end": at(day, end), "description": "\n".join(lines)}
    ev["hash"] = hashlib.sha256(json.dumps([ev["summary"], ev["start"], ev["end"], ev["description"]]).encode()).hexdigest()[:16]
    return ev


def diff_plan(st: State, events: list[dict], now: dt.datetime) -> list[dict]:
    cal = read_json(st.calendar_path, {})
    actions = []
    planned = {e["key"]: e for e in events}
    for key, ev in planned.items():
        rec = cal.get(key)
        if not rec:
            actions.append({"action": "create", **ev})
        elif rec["hash"] != ev["hash"]:
            actions.append({"action": "update", "event_id": rec["event_id"], **ev})
    for key, rec in cal.items():
        # Only events still in the future are ours to remove; past ones are history.
        if key not in planned and rec.get("start", "") > now.strftime("%Y-%m-%dT%H:%M:%S"):
            actions.append({"action": "delete", "key": key, "event_id": rec["event_id"]})
    return actions


def cmd_plan(st: State, args, now: dt.datetime) -> None:
    events = build_plan(st, now, args.days)
    actions = diff_plan(st, events, now)
    # The plan is cached so `cal record` stores exactly what was sent.
    write_json(st.home / ".plan.json", {e["key"]: e for e in events})
    print(json.dumps({"now": now.isoformat(timespec="minutes"), "actions": actions,
                      "unchanged": len(events) - sum(a["action"] != "delete" for a in actions)}, indent=2, ensure_ascii=False))


def cmd_cal(st: State, args) -> None:
    cal = read_json(st.calendar_path, {})
    if args.action == "record":
        plan = read_json(st.home / ".plan.json", {})
        ev = plan.get(args.key)
        if not ev:
            sys.exit(f"{args.key} is not in the last plan; run plan first")
        cal[args.key] = {"event_id": args.event_id, "hash": ev["hash"], "start": ev["start"]}
        print(f"recorded {args.key}")
    elif args.action == "forget":
        cal.pop(args.key, None)
        print(f"forgot {args.key}")
    write_json(st.calendar_path, cal)


# ---------- status ----------

# Rules that recur but can't be checked by a script (tone, judgement). `status` prints them every session so they
# are in front of the tutor, not buried in SKILL.md. Scope: "all", a topic type, or "slug:<slug>". Ids are in
# feedback.jsonl; the ledger is references/recurring-feedback.md.
SESSION_CHECKLIST = [
    ("all", "Start only on gated material (`ready-check` + `prep-check <slug> <booked date> --run-date today`); open "
            "with 2-4 lines from log.md on where we stopped, and give bare file:/// URIs (+ PDF pages) for sources"),
    ("all", "Live session time is for learning: keep chat to the question, verdict, or requested explanation; log "
            "lane friction silently, never use time-of-day framing ('this session', not 'tonight's'), and withdraw a "
            "question after a second decoding complaint (state its point in two lines and move on)"),
    ("all", "Start with the problem. Motivate each step, including in chat. For every assigned passage say what "
            "it contains and why it matters (f175). Keep causal links and show the failure before the repair. Audit any general "
            "claim written live beyond the key (`check_explanations.py --audit FILE`)"),
    ("all", "Grading: first unaided attempt only (`review ungraded ID --why [--exposed]` when spoiled or skipped; a "
            "hint before attempting counts as help); grade on the core idea, never wording; acknowledge predictions "
            "first and post verdicts only after measured results"),
    ("all", "Close: one line per consequential decision in log.md linked to the answer (who supplied the decisive "
            "step, what stays open); no recap or rating scales; export and clear closed drill db items"),
    ("all", "Feedback & lane fixes: record owner corrections (`feedback add --rule <slug> --escaped <gate>`); fix in "
            "the shared skill across topic types (rows stay awaiting-owner until the owner's words accept, or become "
            "held after 2 same-type sessions without a repeat)"),
    ("concept", "Concept page module (f103, f104): notes, rendered formulas, computed figures, and answer boxes on a "
                "page linked to the source per section; after an in-session correction, switch to a prepared "
                "self-contained item and defer lane discussion until close"),
    ("paper", "Glossary before reading; choose scope upfront (whole-argument arc, mechanism, or evidence audit), and "
              "make review items only from material actually worked through (f007, f027, f170)"),
    ("slug:dutch", "Dutch: reviews <= 9 min of a 30-min session (`review list --due --budget`); draw main activity by "
                   "lot (`coverage dutch --pick`), add every unknown word to unknowns.md + vocab queue, and correct "
                   "via hint -> owner fix -> bolded correction + why + quick check (A2 prompts, no full translation)"),
    ("slug:communication", "Communication: no per-turn tags, no LLM-polished lines; owner writes redos; debrief after "
                           "3-5 exchanges (f044, f046)"),
]


def checklist_for(slug: str, meta: dict) -> list[str]:
    return [text for scope, text in SESSION_CHECKLIST if scope in (meta["type"], f"slug:{slug}")]


def cmd_status(st: State, args, now: dt.datetime) -> None:
    today = parse_day(args.date, now.date())
    topics = st.topics()
    reviews = [r for r in read_jsonl(st.reviews_path) if r["status"] == "active"]
    due = [r for r in reviews if r["due"] <= today.isoformat() and (not args.topic or r["topic"] == args.topic)]
    print(f"# learn status {today.isoformat()}  ({st.home})")
    if not topics:
        print("no topics yet")
    shown = []
    focus = st.topic_focus()
    for slug, m in topics.items():
        if m["status"] != "active" or (args.topic and slug != args.topic):
            continue
        shown.append(slug)
        mine = [r for r in due if r["topic"] == slug]
        print(f"\n## {slug} [{m['type']}] {m['goal']}")
        if slug in focus:
            print(f"  Focus (profile.md) - {focus[slug]}")
        rows = booked(st, m)
        if not rows:
            print("next session: not booked")
        for ns in rows:
            when = ns.get("at") or ns.get("slot") or "evening"
            print(f"session: {ns['date']} {when} {ns['minutes']} min - {ns['task']}")
            prep = ns.get("prep") or {"status": "pending", "note": ""}
            flag = {"pending": "  <- prepare before the slot", "blocked": "  <- owner action needed"}.get(prep["status"], "")
            gate = f" [{prep['gate']}]" if prep.get("gate") else (" [gate not run]" if prep["status"] == "ready" else "")
            label = prep["status"]
            if prep["status"] == "ready":
                label = ("marked ready under an EARLIER gate" if old_gate(prep)
                         else "prepared for owner use (not owner-accepted)")
            print(f"  prep: {label}{gate}{' - ' + prep['note'] if prep['note'] else ''}{flag}")
            if old_gate(prep):
                print(f"  NOT PREPARED under the current gate (version {GATE_VERSION}: independent reader + key "
                      f"comparison + review selection): run `learn.py ready-check {slug} --date {ns['date']}`, do what "
                      f"it lists, then `learn.py topic prep {slug} --status ready --date {ns['date']}`")
            # Every booked session, whatever its date: a booking is material waiting for the owner to start, and its
            # date is bookkeeping (f070). Until 2026-11-22 only sessions dated today or later were rechecked, so a
            # session booked for a past day kept reading "prepared" after its log or reviews had moved on (found in
            # the lane review of that day: stateful-nets 2026-11-17 and dutch 2026-11-20 both failed prep-check
            # while status showed them as prepared).
            # A booking whose date has come is checked against today's queue: it runs today, not on its date (pilot
            # design, 2026-12-12: a stale booking must not carry a selection made for another day).
            bday = dt.date.fromisoformat(ns["date"])
            run = today if bday <= today else None
            if bday < today:
                print(f"  stale booking: prepared for {bday}; its reviews are checked against the queue on {today}")
            found, _, _ = prep_findings(st, slug, bday, run_day=run)
            fails = [msg for level, msg in found if level == "FAIL"]
            if fails and prep["status"] == "ready" and not old_gate(prep):
                print(f"  NOT PREPARED as it stands: prep-check now fails on the key or page (the gate passed "
                      f"before something changed). Fix it before a session starts on it")
            print(f"  prep-check: " + ("ok" if not fails else f"{len(fails)} FAIL - {fails[0]}")
                  + f"  (full gate: learn.py ready-check {slug} --date {ns['date']})")
        for line in coverage_lines(st, slug, today):
            print(line)
        for line in anki_lines(st, slug, today):
            print(line)
        if mine:
            words = sum(1 for r in mine if r.get("kind") == "vocab")
            print(f"  queue: {len(mine)} due (oldest since {min(r['due'] for r in mine)}; {words} words, "
                  f"{len(mine) - words} other; {sum(review_minutes(r) for r in mine):g} planned min): selection "
                  f"`learn.py review list --due --topic {slug} --budget <min>`; unselected items keep their dates")
        for r in mine:
            print(f"  due {r['id']} (since {r['due']}): {r['prompt']}" + (f"  [{LEECH_NOTE}]" if r.get("leech") else ""))
        for r in reviews:
            if r["topic"] == slug and r.get("leech") and r not in mine:
                print(f"  {LEECH_NOTE} - {r['id']} (due {r['due']}): {r['prompt']}")
        for r in reviews:
            if r["topic"] == slug and r["due"] and (dt.date.fromisoformat(r["due"]) - last_check(r)).days < MIN_GAP_DAYS:
                print(f"  too soon: {r['id']} due {r['due']}, last checked {last_check(r)}: not selected before "
                      f"{last_check(r) + dt.timedelta(days=MIN_GAP_DAYS)}; it keeps its date")
    paused = [s for s, m in topics.items() if m["status"] != "active"]
    if paused:
        print(f"\ninactive: {', '.join(paused)}")
    allfb = read_jsonl(st.feedback_path)
    before_ = json.dumps(allfb, sort_keys=True)
    newly_held, hold_broken = fb_sweep_held(allfb, all_session_dates(st), today)
    if json.dumps(allfb, sort_keys=True) != before_:
        write_jsonl(st.feedback_path, allfb)
    fb = [r for r in allfb if r["status"] in OPEN_STATES]
    reopened = sum(1 for r in fb if r["status"] == "reopened")
    q = fb_queue(allfb, today)
    print(f"\nopen process feedback: {len(fb)}" + (f" ({reopened} reopened)" if reopened else "")
          + (f", {len(q['overdue'])} OVERDUE (> {OPEN_DUE_DAYS} d): drain them during prep - learn.py feedback triage"
             if q["overdue"] else ""))
    for r in sorted(fb, key=lambda r: -fb_age(r, today))[:3]:
        print(f"  {fb_line(r, today)}")
    if q["handedOff"]:
        print(f"handed off to other lanes: {len(q['handedOff'])} ({' '.join(q['handedOff'])})")
    waiting = [r for r in allfb if r["status"] == "awaiting-owner"]
    print(f"feedback changed and awaiting the owner: {len(waiting)}"
          + (f" ({' '.join(r['id'] for r in waiting[-12:])}): accepted only by the owner's words "
             "(feedback accept ID --quote), never on their behalf" if waiting else "")
          + f"; held after {HOLD_AFTER_SESSIONS} same-type sessions without a repeat: {q['held']}"
          + (f" (+{len(newly_held)} now)" if newly_held else "")
          + (f"; no longer held, the rule came back: {' '.join(hold_broken)}" if hold_broken else ""))
    if q["awaitingStale"]:
        print(f"  {len(q['awaitingStale'])} waited > {ASK_AFTER_DAYS} d: ask at this session's close "
              "(learn.py feedback confirm), one batched question")
    if CALENDAR_ON:
        pending = diff_plan(st, build_plan(st, now, 7), now)
        print(f"calendar: {'in sync' if not pending else f'{len(pending)} pending change(s) - run plan and apply'}")
    ready_ = [r for r in due if (today - last_check(r)).days >= MIN_GAP_DAYS]
    if ready_:
        print(f"\nshort version: {', '.join(r['id'] for r in ready_[:3])}")
    if shown:
        print("\n## session-start checklist (judgement rules; checked ones are in ready-check)")
        for text in checklist_for("", {"type": "all"}):
            print(f"- {text}")
        for slug in shown:
            for text in checklist_for(slug, topics[slug]):
                print(f"- [{slug}] {text}")


# ---------- Anki (opt-in per topic) ----------

# Owner, 2026-12-19: quick, deterministic word recall belongs in Anki, not on tutor pages: mental recall, reveal,
# self-grade. A topic opts in through $LEARN_HOME/anki.json (local: the collection path and the deck are the owner's,
# never in this skill). Its `vocab` items carry a learner-facing card (`card`: front, back, extra; the tutor's
# `criterion` never leaves reviews.jsonl) and are handed to Anki by `anki push`: the note is added through Anki's own
# Python API (scripts/anki_bridge.py), the collection is reopened and the note verified, and only then is the item
# marked `status: anki` and dropped from the tutor queue. Until that confirmation it stays an ordinary active item. A
# retry finds an added note by its guid (learn-<topic>-<id>) and adopts it, so a crash between Anki's write and ours
# never adds a card twice. Patterns, sentence production and context tasks stay with the tutor. Anki's review log
# comes back with `anki pull` (from a copy of the collection) and the hard words are shown at prep, to be met again
# in a fresh context, never as a review box.
ANKI_CONFIG = "anki.json"
ANKI_NOTE_TYPE = "learn-recall"
ANKI_BRIDGE = SKILL_DIR / "scripts" / "anki_bridge.py"
ANKI_DEFAULT_PYTHON = Path(os.environ.get("LOCALAPPDATA") or "~").expanduser() / "AnkiProgramFiles/.venv/Scripts/python.exe"
ANKI_HISTORY = "anki-history.json"
ANKI_SEED = "anki-seed.json"
ANKI_STALE_DAYS = 7         # prep warns when the pulled review log is older than this
ANKI_HARD_DAYS = 30         # window for "Again" presses
ANKI_HARD_TOP = 8           # hard words shown at prep
ANKI_TIMEOUT = 180          # seconds for one bridge call
CARD_MAX = 160              # characters per card side: a card is a cue and an answer, not a lesson
# Tutor-side words that must not reach a learner-facing card (the criterion's "ask once for the practised word",
# review ids, card and session references, error codes).
_CARD_LEAK = re.compile(r"(?i)\b(?:tutor|criterion|grade[ds]?|ask\s+once|say\s+so|unaided|hints?|review\s+item|"
                        r"card\s+\d+|s:\d{4}|pass(?:es|ed)?)\b|\br\d{3}\b|\bE\d{2}\b")
ANKI_HOOKS: dict = {}       # selftest replaces "call" and "running"


def anki_config(st: State) -> dict:
    return read_json(st.home / ANKI_CONFIG, {})


def anki_topic(st: State, slug: str) -> dict | None:
    """The topic's Anki settings, or None when the topic has not opted in."""
    cfg = anki_config(st)
    t = (cfg.get("topics") or {}).get(slug)
    if not t:
        return None
    return {"slug": slug, "python": t.get("python") or cfg.get("python") or str(ANKI_DEFAULT_PYTHON),
            "collection": t.get("collection") or cfg.get("collection"), "deck": t.get("deck"),
            "note_type": cfg.get("note_type") or ANKI_NOTE_TYPE,
            "backup_dir": cfg.get("backup_dir") or str(st.home / ".anki-backups"),
            "tag": f"learn::{slug}", "since": t.get("since")}


def anki_key(slug: str, rid: str) -> str:
    return f"{slug}-{rid}"


def anki_guid(slug: str, rid: str) -> str:
    return f"learn-{slug}-{rid}"


def handed(r: dict) -> bool:
    return r.get("status") == "anki"


def refuse_handed(row: dict, what: str) -> None:
    if handed(row):
        a = row.get("anki") or {}
        sys.exit(f"{row['id']} is scheduled in Anki since {a.get('handed')} (deck {a.get('deck')}): {what}; "
                 f"`learn.py anki unlink {row['topic']} {row['id']} --why ...` brings it back to the tutor queue")


def anki_pending(rows: list[dict], slug: str) -> list[dict]:
    """Active word items of the topic with a card, not kept with the tutor: waiting for the handoff."""
    return [r for r in rows if r.get("topic") == slug and r.get("status") == "active" and r.get("kind") == "vocab"
            and r.get("card") and not r.get("tutor_only")]


def card_of(row: dict) -> dict:
    c = row.get("card") or {}
    return {"front": (c.get("front") or row.get("prompt") or "").strip(), "back": (c.get("back") or "").strip(),
            "extra": (c.get("extra") or "").strip()}


def card_problems(row: dict) -> list[str]:
    """Why this item's learner-facing card cannot go to Anki; [] when it can. The front forces its word (the f111
    rules on the front), the back names the target, no side is long, and nothing tutor-only shows."""
    rid, c = row["id"], card_of(row)
    out = []
    if not c["back"]:
        out.append(f"{rid} card has no answer: learn.py review edit {rid} --answer \"<the word as the learner should "
                   "say it, with its article>\"")
    for m in vocab_prompt_problems({"id": rid, "kind": "vocab", "prompt": c["front"], "target": row.get("target")}):
        out.append(m.replace(" prompt ", " card front ").replace("--prompt", "--front").replace(" (f111)", ""))
    for word in targets_of(row):
        bare = re.sub(r"(?i)^(?:de|het|een)\s+", "", word)
        if c["back"] and not re.search(rf"(?<!\w){re.escape(bare)}(?!\w)", c["back"], re.I):
            out.append(f"{rid} card answer '{c['back']}' does not contain its target '{word}'")
    for side in ("front", "back", "extra"):
        if len(c[side]) > CARD_MAX:
            out.append(f"{rid} card {side} has {len(c[side])} characters (at most {CARD_MAX}): a cue and an answer, "
                       "not a lesson")
        m = _CARD_LEAK.search(c[side])
        if m:
            out.append(f"{rid} card {side} carries tutor-side text ('{m.group(0)}'): the card is learner-facing")
    return out


def anki_fields(slug: str, row: dict) -> dict:
    c = card_of(row)
    return {"Front": html_escape(c["front"]), "Back": html_escape(c["back"]), "Extra": html_escape(c["extra"]),
            "LearnId": anki_key(slug, row["id"])}


def html_escape(text: str) -> str:
    import html
    return html.escape(text, quote=False)


def anki_processes(lines: list[str], root: Path | None) -> list[str]:
    """Running Anki processes in `pid|name|path` lines: one named anki, or a Python of the Anki install `root`."""
    hits = []
    for ln in lines:
        parts = ln.strip().split("|", 2)
        if len(parts) < 2 or not parts[0].strip().isdigit():
            continue
        pid, name, path = int(parts[0]), parts[1].strip().lower(), (parts[2].strip() if len(parts) > 2 else "")
        if pid in (os.getpid(), os.getppid()):
            continue
        in_root = bool(root and path and Path(path).resolve().is_relative_to(root))
        if name in ("anki", "anki.exe") or (in_root and name.startswith(("python", "pythonw"))):
            hits.append(f"{name} (pid {pid}) {path}".strip())
    return hits


def _anki_running(cfg: dict) -> list[str] | None:
    """Anki processes now running, or None when the process list cannot be read (then nothing is opened)."""
    py = Path(cfg["python"])
    root = py.resolve().parents[2] if len(py.resolve().parents) > 2 else None
    try:
        if os.name == "nt":  # only these names: reading every process's path takes ~20 s
            cmd = ["powershell", "-NoProfile", "-NonInteractive", "-Command",
                   "Get-Process -Name anki,python,pythonw -ErrorAction SilentlyContinue | "
                   "ForEach-Object { '{0}|{1}|{2}' -f $_.Id, $_.ProcessName, $_.Path }; 'END'; exit 0"]
        else:
            cmd = ["sh", "-c", "ps -Ao pid=,comm= && echo END"]
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=60, encoding="utf-8", errors="replace")
    except (OSError, subprocess.SubprocessError):
        return None
    lines = out.stdout.splitlines()
    if out.returncode != 0 or "END" not in (ln.strip() for ln in lines):  # no sentinel: the list is not trusted
        return None
    if os.name != "nt":
        lines = ["|".join(ln.split(None, 1)) for ln in lines if ln.strip() and ln.strip() != "END"]
    return anki_processes(lines, root)


def anki_guard(cfg: dict) -> None:
    """Refuse unless the Anki app is known to be closed (a second process on an open collection is how cards get
    lost; Anki also holds the file with an exclusive SQLite lock, which the bridge reports as a second guard)."""
    running = ANKI_HOOKS.get("running", _anki_running)(cfg)
    if running is None:
        sys.exit("cannot read the process list, so Anki may be open: nothing was opened. Close Anki and run again")
    if running:
        sys.exit("Anki is open (" + "; ".join(running[:3]) + "): close it (sync first if you use AnkiWeb) and run "
                 "again. Nothing was changed")


def _anki_call(cfg: dict, req: dict) -> dict:
    py = Path(cfg["python"])
    if not py.is_file():
        return {"ok": False, "error": f"no Anki Python at {py}: set \"python\" in {ANKI_CONFIG}"}
    with tempfile.TemporaryDirectory(prefix="learn-anki-") as tmp:
        path = Path(tmp) / "request.json"
        path.write_text(json.dumps(req, ensure_ascii=False), encoding="utf-8")
        try:
            p = subprocess.run([str(py), "-I", str(ANKI_BRIDGE), str(path)], capture_output=True, text=True,
                               timeout=ANKI_TIMEOUT, encoding="utf-8", errors="replace")
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": f"the Anki bridge did not answer in {ANKI_TIMEOUT} s"}
    lines = [ln for ln in p.stdout.splitlines() if ln.strip()]
    try:
        return json.loads(lines[-1])
    except (IndexError, json.JSONDecodeError):
        return {"ok": False, "error": f"the Anki bridge failed (exit {p.returncode}): " + tail(p.stderr or p.stdout, 6)}


def anki_call(cfg: dict, req: dict) -> dict:
    return ANKI_HOOKS.get("call", _anki_call)(cfg, req)


def anki_need(st: State, slug: str) -> dict:
    cfg = anki_topic(st, slug)
    if cfg is None:
        sys.exit(f"{slug} has not opted in to Anki: learn.py anki enable {slug} --deck \"...\" --collection \"...\"")
    if not cfg.get("collection") or not cfg.get("deck"):
        sys.exit(f"{ANKI_CONFIG}: {slug} needs a collection and a deck")
    return cfg


def anki_collection(cfg: dict) -> Path:
    src = Path(cfg["collection"])
    if not src.is_file():
        sys.exit(f"no Anki collection at {src} (anki.json): nothing was changed")
    return src


def anki_copy(cfg: dict, into: Path) -> Path:
    """Copy the collection (with a leftover -wal) to `into`: dry runs and reads never open the real file."""
    import shutil
    src = anki_collection(cfg)
    dst = into / "collection.anki2"
    try:
        shutil.copy2(src, dst)
        wal = src.with_name(src.name + "-wal")
        if wal.exists():
            shutil.copy2(wal, dst.with_name(dst.name + "-wal"))
    except OSError as e:
        sys.exit(f"cannot copy the collection ({e}): Anki may be open. Nothing was changed")
    return dst


def anki_backup(st: State, cfg: dict | None, op: str, collection: bool = True) -> list[Path]:
    """Copies of reviews.jsonl and the collection taken before a write; never pruned from here."""
    import shutil
    d = Path((cfg or {}).get("backup_dir") or st.home / ".anki-backups")
    d.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    n = 0
    while any(d.glob(f"{stamp}-{n:02d}-*")):  # two writes in one clock tick never share a name
        n += 1
    stamp = f"{stamp}-{n:02d}"
    out = []
    if st.reviews_path.exists():
        out.append(d / f"{stamp}-before-{op}-reviews.jsonl")
        shutil.copy2(st.reviews_path, out[-1])
    if collection:
        src = anki_collection(cfg)
        out.append(d / f"{stamp}-before-{op}-{src.name}")
        shutil.copy2(src, out[-1])
        wal = src.with_name(src.name + "-wal")
        if wal.exists():
            shutil.copy2(wal, out[-1].with_name(out[-1].name + "-wal"))
    return out


def anki_push(st: State, slug: str, ids: list[str] | None = None, dry_run: bool = False, soft: bool = False,
              today: dt.date | None = None) -> int:
    """Hand the topic's waiting word items (or `ids`) to Anki. The caller holds reviews_lock. Returns how many were
    handed over. With `soft` (after review add) a failure is reported and the item simply stays in the tutor queue."""
    today = today or dt.date.today()

    def stop(msg: str) -> int:
        if soft:
            print(f"  anki: not handed over yet ({msg}); it stays in the tutor queue: learn.py anki push {slug}")
            return 0
        sys.exit(msg)

    cfg = anki_topic(st, slug)
    if cfg is None or not cfg.get("collection") or not cfg.get("deck"):
        return stop(f"{slug} has no Anki collection and deck in {ANKI_CONFIG}")
    rows = read_jsonl(st.reviews_path)
    by_id = {r["id"]: r for r in rows}
    if ids:  # named items go even when kept with the tutor (that mark is cleared once the handoff is confirmed)
        todo = []
        for rid in ids:
            r = by_id.get(rid)
            if r is None or r.get("topic") != slug:
                return stop(f"{rid} is not a {slug} review item")
            if handed(r):
                print(f"{rid}: already in Anki (note {r['anki'].get('note_id')})")
            elif r.get("status") == "active" and r.get("kind") == "vocab" and r.get("card"):
                todo.append(r)
            else:
                print(f"{rid}: not an active word item with a card (status {r['status']}, kind {r.get('kind')}): "
                      "nothing to hand over")
    else:
        todo = anki_pending(rows, slug)
    ready = []
    for r in todo:
        bad = card_problems(r)
        if bad:
            print(f"{r['id']}: kept in the tutor queue, its card cannot go yet: " + "; ".join(bad))
        else:
            ready.append(r)
    if not ready:
        print(f"anki push {slug}: nothing to hand over")
        return 0
    items = [{"key": anki_key(slug, r["id"]), "guid": anki_guid(slug, r["id"]), "fields": anki_fields(slug, r),
              "tags": ["learn", cfg["tag"]]} for r in ready]
    req = {"op": "push", "note_type": cfg["note_type"], "deck": cfg["deck"], "items": items}
    try:
        anki_guard(cfg)
    except SystemExit as e:
        return stop(str(e))
    if not Path(cfg["collection"]).is_file():
        return stop(f"no Anki collection at {cfg['collection']}")
    if dry_run:
        Path(cfg["backup_dir"]).mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="dry-run-", dir=cfg["backup_dir"]) as tmp:
            res = anki_call(cfg, {**req, "collection": str(anki_copy(cfg, Path(tmp)))})
        if not res.get("ok"):
            return stop(f"dry run on a copy failed: {res.get('error')}")
        acts = {}
        for x in res["results"]:
            acts.setdefault(x["action"], []).append(x["key"])
        print(f"dry run on a copy of {cfg['collection']} (the collection itself was not opened): "
              + "; ".join(f"{len(v)} {k}" for k, v in acts.items()) + f" in deck {cfg['deck']}")
        for x in res["results"]:
            r = next(r for r in ready if anki_key(slug, r["id"]) == x["key"])
            c = card_of(r)
            print(f"  {x['action']:8} {r['id']}  {c['front']}  ->  {c['back']}"
                  + (f"  [{c['extra']}]" if c["extra"] else "") + ("" if x.get("verified") else f"  NOT VERIFIED: {x.get('error')}"))
        return 0
    try:
        saved = anki_backup(st, cfg, "push")
    except OSError as e:
        return stop(f"cannot back up the collection before writing ({e}): Anki may be open. Nothing was changed")
    res = anki_call(cfg, {**req, "collection": cfg["collection"]})
    if not res.get("ok"):
        return stop(f"Anki push failed: {res.get('error')}. Nothing was marked as handed over; the items stay in the "
                    f"tutor queue. Run it again: a note that was added is found by its guid, never added twice "
                    f"(backup: {saved[-1]})")
    rows = read_jsonl(st.reviews_path)  # the same rows (the lock is held); re-read so nothing else is overwritten
    by_id = {r["id"]: r for r in rows}
    done, kept = 0, []
    for x in res["results"]:
        rid = x["key"][len(slug) + 1:]
        r = by_id.get(rid)
        if not x.get("verified") or r is None:
            kept.append(f"{rid} ({x['action']}: {x.get('error') or 'not verified'})")
            continue
        r["anki"] = {"note_id": x["note_id"], "card_id": x.get("card_id"), "guid": anki_guid(slug, rid),
                     "key": x["key"], "deck": x.get("deck") or cfg["deck"], "collection": cfg["collection"],
                     "handed": today.isoformat(), "action": x["action"],
                     "before": {"status": r["status"], "due": r.get("due")}}
        if x.get("fields_differ"):
            r["anki"]["fields_differ"] = x["fields_differ"]
        r["anki_log"] = r.get("anki_log", []) + [{"date": today.isoformat(), "event": x["action"],
                                                  "note_id": x["note_id"]}
                                                 | ({"tutor_only_cleared": r.pop("tutor_only")} if r.get("tutor_only") else {})]
        r.update(status="anki", due=None)
        done += 1
    write_jsonl(st.reviews_path, rows)
    print(f"anki push {slug}: {done} handed over to deck {cfg['deck']} and verified in the collection; they leave "
          f"the tutor queue" + (f". Kept in the tutor queue: {'; '.join(kept)}" if kept else "")
          + f" (backup before the write: {saved[-1]})")
    for x in res["results"]:
        if x.get("fields_differ"):
            print(f"  {x['key']}: adopted an existing note whose {', '.join(x['fields_differ'])} differ from the "
                  "card here; Anki's text is kept")
    return done


def anki_same_collection(a, b) -> bool:
    """Whether two paths name the same collection file (case, slashes and `.` parts aside)."""
    if not a or not b:
        return False

    def norm(p) -> str:
        return os.path.normcase(str(Path(p).expanduser().resolve(strict=False)))
    return norm(a) == norm(b)


def anki_item(slug: str, row: dict) -> dict:
    """The identity a handed item's note carries in Anki: the note id recorded at the handoff, the item's guid and
    its LearnId key (both fixed by the item id: anki_guid, anki_key)."""
    return {"key": anki_key(slug, row["id"]), "guid": anki_guid(slug, row["id"]),
            "note_id": (row.get("anki") or {}).get("note_id")}


def anki_identity_problems(slug: str, cfg: dict, rows: list[dict]) -> list[str]:
    """Why these handed items' notes may not be removed from cfg's collection; [] when every item names its note
    exactly: a note id, the guid and LearnId this topic gives it, recorded at the handoff to this same collection.
    A note id alone means nothing in another profile, or after a full sync from another collection."""
    out = []
    for r in rows:
        a, rid = r.get("anki") or {}, r["id"]
        nid = a.get("note_id")
        if not (isinstance(nid, int) and not isinstance(nid, bool) and nid > 0):
            out.append(f"{rid}: no note id recorded ({nid!r})")
        if a.get("guid") != anki_guid(slug, rid):
            out.append(f"{rid}: recorded guid {a.get('guid')!r}, not {anki_guid(slug, rid)!r}")
        if a.get("key") != anki_key(slug, rid):
            out.append(f"{rid}: recorded LearnId {a.get('key')!r}, not {anki_key(slug, rid)!r}")
        if not anki_same_collection(a.get("collection"), cfg["collection"]):
            out.append(f"{rid}: handed to the collection {a.get('collection')!r}, but {ANKI_CONFIG} now names "
                       f"{cfg['collection']!r} (another profile?)")
    return out


def anki_reply_problems(slug: str, rows: list[dict], res: dict) -> list[str]:
    """Why a remove reply does not match its request: every asked note removed or already gone, and every removed
    note's snapshot carries the item's guid and LearnId (a second check on the bridge)."""
    want = {r["anki"]["note_id"]: anki_item(slug, r) for r in rows}
    removed, before = list(res.get("removed") or []), list(res.get("missing_before") or [])
    out = []
    if sorted(removed + before) != sorted(want):
        out.append(f"removed {removed} and already gone {before}, but asked for {sorted(want)}")
    for nid in removed:
        s, w = (res.get("snapshots") or {}).get(str(nid)) or {}, want.get(nid)
        if w is None or s.get("guid") != w["guid"] or (s.get("fields") or {}).get("LearnId") != w["key"]:
            out.append(f"note {nid}: the removed note carries guid {s.get('guid')!r} and LearnId "
                       f"{(s.get('fields') or {}).get('LearnId')!r}, not {w and w['guid']!r} / {w and w['key']!r}")
    return out


def anki_pull(st: State, slug: str, today: dt.date) -> dict:
    """Read the linked notes' cards and review logs from a copy of the collection into topics/<slug>/anki-history.json.
    An item takes a note's history only when that note carries the item's guid and LearnId (the bridge checks it,
    and so does this): a recorded note id alone may name an unrelated note after a profile change or a full sync."""
    cfg = anki_need(st, slug)
    rows = [r for r in read_jsonl(st.reviews_path) if r.get("topic") == slug and handed(r)]
    anki_guard(cfg)
    items = [anki_item(slug, r) for r in rows]
    Path(cfg["backup_dir"]).mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="pull-", dir=cfg["backup_dir"]) as tmp:
        res = anki_call(cfg, {"op": "pull", "collection": str(anki_copy(cfg, Path(tmp))), "items": items,
                              "tag": cfg["tag"]})
    if not res.get("ok"):
        sys.exit(f"Anki pull failed: {res.get('error')} (the cached history is unchanged)")
    out = {"pulled": dt.datetime.now().isoformat(timespec="seconds"), "date": today.isoformat(),
           "collection": cfg["collection"], "deck": cfg["deck"], "items": {}, "orphans": res.get("orphans", [])}
    elsewhere = [r["id"] for r in rows
                 if not anki_same_collection((r.get("anki") or {}).get("collection"), cfg["collection"])]
    if elsewhere:
        out["collection_mismatch"] = elsewhere
    ident = res.get("identity") or {}
    for r in rows:
        want = anki_item(slug, r)
        st_, idn = res["items"].get(want["key"]), dict(ident.get(want["key"]) or {})
        word = ", ".join(targets_of(r)) or card_of(r)["back"]
        if st_ and (st_.get("guid") != want["guid"] or (st_.get("fields") or {}).get("LearnId") != want["key"]):
            idn = {"status": "conflict",
                   "error": f"the bridge returned note {st_.get('note_id')} (guid {st_.get('guid')!r}, LearnId "
                            f"{(st_.get('fields') or {}).get('LearnId')!r}), not this item's: nothing taken from it"}
            st_ = None
        if not st_ or not st_.get("cards"):
            out["items"][r["id"]] = {"word": word, "exists": False}
            if idn.get("status") in ("stale", "conflict"):
                out["items"][r["id"]].update(identity=idn["status"], error=idn.get("error"))
            continue
        c = st_["cards"][0]
        out["items"][r["id"]] = {
            "word": word, "exists": True, "note_id": st_["note_id"], "card_id": c["card_id"], "deck": c["deck"],
            "type": c["type"], "queue": c["queue"], "interval": c["interval"], "reps": c["reps"],
            "lapses": c["lapses"], "due_date": c["due_date"], "difficulty": c["difficulty"],
            "revlog": [[dt.datetime.fromtimestamp(t).date().isoformat(), b, k, ivl] for t, b, k, ivl in c["revlog"]]}
        if want["note_id"] != st_["note_id"]:
            out["items"][r["id"]]["relinked_from"] = want["note_id"]
        if idn.get("others"):
            out["items"][r["id"]]["copies"] = idn["others"]
    write_json(st.topics_dir / slug / ANKI_HISTORY, out)
    return out


def anki_cache(st: State, slug: str) -> dict | None:
    return read_json(st.topics_dir / slug / ANKI_HISTORY, None)


def hard_words(st: State, slug: str, today: dt.date, days: int = ANKI_HARD_DAYS,
               top: int = ANKI_HARD_TOP) -> list[tuple[str, str, str]]:
    """(id, word, why) for the topic's hard words, hardest first: in Anki, two or more Again presses within `days`,
    a lapse, or Again as the last answer; before its first Anki review, two or more tutor misses."""
    cache = anki_cache(st, slug) or {"items": {}}
    rows = {r["id"]: r for r in read_jsonl(st.reviews_path) if r.get("topic") == slug and handed(r)}
    since = (today - dt.timedelta(days=days)).isoformat()
    found = []
    for rid, r in rows.items():
        it = cache["items"].get(rid) or {}
        if it and not it.get("exists"):
            continue
        log = [e for e in it.get("revlog", []) if e[1] in (1, 2, 3, 4)]  # manual reschedules carry no answer
        again = sum(1 for e in log if e[1] == 1 and e[0] >= since)
        lapses = it.get("lapses", 0)
        last_again = bool(log) and log[-1][1] == 1
        tutor = sum(1 for h in r.get("history", []) if h.get("grade") == "again" and not h.get("retry")
                    and not h.get("voided"))
        why = []
        if again >= 2:
            why.append(f"{again}x Again in {days} d")
        if lapses:
            why.append(f"{lapses} lapse(s)")
        if last_again:
            why.append("last answer Again")
        if not log and tutor >= 2:
            why.append(f"{tutor} misses with the tutor, not yet reviewed in Anki")
        if why:
            word = it.get("word") or ", ".join(targets_of(r))
            found.append(((again + 2 * lapses + last_again, tutor), rid, word, ", ".join(why)))
    found.sort(key=lambda x: (-x[0][0], -x[0][1], x[1]))
    return [(rid, word, why) for _, rid, word, why in found[:top]]


def anki_findings(st: State, slug: str, run: dt.date) -> list[tuple[str, str]]:
    """prep-check lines for a topic whose words go to Anki (none for a topic that has not opted in)."""
    rows = [r for r in read_jsonl(st.reviews_path) if r.get("topic") == slug]
    linked = [r for r in rows if handed(r)]
    cfg = anki_topic(st, slug)
    if cfg is None:
        return [("FAIL", f"{len(linked)} {slug} item(s) are scheduled in Anki but {slug} is not in {ANKI_CONFIG}: "
                         f"enable it again, or bring them back (learn.py anki unlink {slug} --all --why ...)")] if linked else []
    out: list[tuple[str, str]] = []
    for r in rows:
        if r.get("status") != "active" or r.get("kind") != "vocab" or r.get("tutor_only"):
            continue
        if not r.get("card"):
            out.append(("FAIL", f"{r['id']} is a word item of an Anki topic with no learner-facing answer: learn.py "
                                f"review edit {r['id']} --answer \"...\" (or --tutor-only \"<why it needs the tutor>\")"))
        else:
            out += [("FAIL", m) for m in card_problems(r)]
    pending = [r for r in anki_pending(rows, slug) if not card_problems(r)]
    if pending:
        out.append(("WARN", f"{len(pending)} word item(s) wait for the Anki handoff and stay in the tutor queue until it "
                            f"is confirmed ({', '.join(r['id'] for r in pending[:8])}): learn.py anki push {slug} with "
                            "Anki closed"))
    if not linked:
        return out
    cache = anki_cache(st, slug)
    if cache is None:
        out.append(("WARN", f"Anki review history never pulled: learn.py anki pull {slug} (Anki closed) before "
                            "choosing words for this session"))
    else:
        age = (run - dt.date.fromisoformat(cache["date"])).days
        if age > ANKI_STALE_DAYS:
            out.append(("WARN", f"Anki review history is {age} days old (pulled {cache['date']}): learn.py anki pull "
                                f"{slug} (Anki closed)"))
        ids = {r["id"] for r in linked}
        gone = [rid for rid, it in cache["items"].items()
                if not it.get("exists") and not it.get("identity") and rid in ids]
        if gone:
            out.append(("WARN", f"{', '.join(gone)}: the Anki note is gone (deleted in Anki?), so no scheduler has "
                                f"the word: learn.py anki unlink {slug} {' '.join(gone)} --why \"note deleted in Anki\""))
        clash = [rid for rid, it in cache["items"].items() if it.get("identity") and rid in ids]
        if clash:
            out.append(("WARN", f"{', '.join(clash)}: no single Anki note carries the item's guid and LearnId (the "
                                "note at the recorded id is another note, or several notes claim it), so nothing was "
                                "read for them and --remove-notes refuses them: look in Anki (Browse: "
                                f"LearnId:{anki_key(slug, clash[0])}) and check the collection in {ANKI_CONFIG}"))
        if cache.get("orphans"):
            out.append(("WARN", f"{len(cache['orphans'])} note(s) carry the tag {cfg['tag']} but no item here names "
                                "them: " + ", ".join(str(o.get("LearnId") or o["note_id"]) for o in cache["orphans"][:6])))
    elsewhere = [r["id"] for r in linked
                 if not anki_same_collection((r.get("anki") or {}).get("collection"), cfg["collection"])]
    if elsewhere:
        out.append(("WARN", f"{', '.join(elsewhere[:8])}: handed to another collection than the one {ANKI_CONFIG} "
                            f"names now ({cfg['collection']}): --remove-notes refuses them; set the collection back, "
                            "or unlink them without --remove-notes"))
    hard = hard_words(st, slug, run)
    if hard:
        out.append(("INFO", "hard words from Anki, to meet in a fresh context in this session (a text, a task, a "
                            "question; never a review box: Anki schedules them): "
                            + "; ".join(f"{w} ({rid}: {why})" for rid, w, why in hard)))
    return out


def anki_lines(st: State, slug: str, today: dt.date) -> list[str]:
    rows = [r for r in read_jsonl(st.reviews_path) if r.get("topic") == slug]
    linked = [r for r in rows if handed(r)]
    cfg = anki_topic(st, slug)
    if cfg is None and not linked:
        return []
    out = []
    if cfg is None:
        return [f"  anki: {len(linked)} item(s) scheduled in Anki but {slug} is not in {ANKI_CONFIG}"]
    pending = anki_pending(rows, slug)
    out.append(f"  anki: {len(linked)} word(s) scheduled in Anki (deck {cfg['deck']})"
               + (f"; {len(pending)} wait for the handoff and stay in the tutor queue until it is confirmed "
                  f"({', '.join(r['id'] for r in pending[:8])}): learn.py anki push {slug}" if pending else ""))
    cache = anki_cache(st, slug)
    if linked:
        out.append("  anki: review history " + (f"pulled {cache['date']}" if cache else "never pulled")
                   + (f" ({(today - dt.date.fromisoformat(cache['date'])).days} d ago)" if cache else "")
                   + (f"; refresh: learn.py anki pull {slug} (Anki closed)" if not cache or
                      (today - dt.date.fromisoformat(cache["date"])).days > ANKI_STALE_DAYS else ""))
    hard = hard_words(st, slug, today)
    if hard:
        out.append("  anki: hard words for a fresh context: " + "; ".join(f"{w} ({why})" for _, w, why in hard))
    for f in anki_findings(st, slug, today):
        if f[0] in ("FAIL", "WARN") and "wait for the Anki handoff" not in f[1] and "history" not in f[1]:
            out.append(f"  anki {f[0]}: {f[1]}")
    return out


def anki_seed(st: State, slug: str, path: Path, today: dt.date, dry_run: bool) -> None:
    """Apply a seed file (the topic's cards for existing word items, splits of combined items, items kept with the
    tutor) to reviews.jsonl. All or nothing: a stale or bad entry refuses the whole file. A second run changes
    nothing."""
    spec = read_json(path, None)
    if spec is None:
        sys.exit(f"no seed file {path}")
    if spec.get("topic") not in (None, slug):
        sys.exit(f"{path} is for topic {spec.get('topic')}, not {slug}")
    rows = read_jsonl(st.reviews_path)
    by_id = {r["id"]: r for r in rows}
    errors, plan = [], []
    new_rows: list[dict] = []

    def card(c: dict) -> dict:
        return {"front": c["front"].strip(), "back": c["back"].strip(), "extra": (c.get("extra") or "").strip()}

    for c in spec.get("cards", []):
        target = clean_target(c["target"])
        if c.get("id"):
            r = by_id.get(c["id"])
            if r is None or r.get("topic") != slug:
                errors.append(f"{c['id']}: not a {slug} review item")
                continue
            if r.get("kind") != "vocab":
                errors.append(f"{c['id']}: kind {r.get('kind')}, not vocab")
                continue
            if r.get("target") != target:
                errors.append(f"{c['id']}: its target is now '{r.get('target')}', the seed expects '{target}' (the "
                              "item changed since the seed was written: compare before writing)")
                continue
            if r["status"] not in ("active", "anki"):
                errors.append(f"{c['id']}: status {r['status']}")
                continue
            if r.get("card") == card(c):
                continue
            if handed(r):
                errors.append(f"{c['id']}: already in Anki with another card text; change the note in Anki")
                continue
            plan.append((r, {"card": card(c)}))
            errors += card_problems({**r, "card": card(c)})
        elif c.get("split"):
            parent = by_id.get(c["split"])
            if parent is None or parent.get("topic") != slug:
                errors.append(f"split {c['split']}: not a {slug} review item")
                continue
            words = targets_of(parent)
            if target not in words:
                errors.append(f"split {c['split']}: '{target}' is not one of its targets ({parent.get('target')})")
                continue
            part = next((r for r in rows + new_rows if r.get("supersedes") == c["split"] and r.get("target") == target), None)
            if part is not None:
                if part.get("card") != card(c):
                    if handed(part):
                        errors.append(f"{part['id']} (part of {c['split']}): already in Anki with another card text")
                    else:
                        plan.append((part, {"card": card(c)}))
                continue
            rid = next_id(rows + new_rows, "r")
            part = {"id": rid, "topic": slug, "prompt": c["front"].strip(), "criterion": c["criterion"],
                    "error": "", "evidence": c.get("evidence") or f"part of {c['split']} ({parent.get('target')})",
                    "created": today.isoformat(), "due": (today + dt.timedelta(days=FIRST_DUE_DAYS)).isoformat(),
                    "kind": "vocab", "history": [], "status": "active", "state": "new", "stability": None,
                    "difficulty": None, "last_review": None, "interval": None, "reps": 0, "lapses": 0,
                    "target": target, "supersedes": c["split"], "card": card(c)}
            errors += card_problems(part)
            new_rows.append(part)
        else:
            errors.append(f"seed entry without id or split: {c}")
    for t in spec.get("tutor_only", []):
        r = by_id.get(t["id"])
        if r is None or r.get("topic") != slug:
            errors.append(f"tutor_only {t['id']}: not a {slug} review item")
        elif handed(r):
            errors.append(f"tutor_only {t['id']}: already in Anki (learn.py anki unlink first)")
        elif r.get("tutor_only") != t["why"]:
            plan.append((r, {"tutor_only": t["why"]}))
    splits = sorted({p["supersedes"] for p in new_rows} | {c["split"] for c in spec.get("cards", []) if c.get("split")})
    to_supersede = [by_id[s] for s in splits if s in by_id and by_id[s]["status"] == "active"]
    for s in splits:
        if s in by_id and by_id[s]["status"] not in ("active", "superseded"):
            errors.append(f"split {s}: status {by_id[s]['status']}, cannot be superseded")
    if errors:
        sys.exit(f"anki seed {slug}: nothing written, {len(errors)} problem(s):\n  " + "\n  ".join(errors))
    for r in to_supersede:
        print(f"{'would supersede' if dry_run else 'supersede'} {r['id']} (combined: {r.get('target')}); history kept")
    for r, change in plan:
        what = "card" if "card" in change else "tutor-only"
        val = (f"{change['card']['front']}  ->  {change['card']['back']}" if "card" in change else change["tutor_only"])
        print(f"{'would set' if dry_run else 'set'} {what} {r['id']}: {val}")
    for p in new_rows:
        print(f"{'would add' if dry_run else 'add'} {p['id']} (part of {p['supersedes']}, target {p['target']}): "
              f"{p['card']['front']}  ->  {p['card']['back']}")
    n = len(to_supersede) + len(plan) + len(new_rows)
    if dry_run or not n:
        print(f"anki seed {slug}: {n} change(s)" + (" (dry run, nothing written)" if dry_run else ", nothing to do"))
        return
    saved = anki_backup(st, anki_topic(st, slug), "seed", collection=False)
    for r in to_supersede:
        r["superseded"] = {"date": today.isoformat(), "why": "combined item split into one card per word for Anki "
                           "(anki seed)", "status": r["status"], "due": r.get("due")}
        r.update(status="superseded", due=None)
    for r, change in plan:
        r.update(change)
    rows += new_rows
    write_jsonl(st.reviews_path, rows)
    print(f"anki seed {slug}: {n} change(s) written" + (f" (backup: {saved[0]})" if saved else "")
          + f"; next: learn.py anki push {slug} --dry-run, then without --dry-run")


def anki_unlink(st: State, slug: str, ids: list[str], all_: bool, why: str, remove: bool, dry_run: bool,
                today: dt.date) -> None:
    """Bring handed-over items back to the tutor queue (status and due date as they were at the handoff), kept with
    the tutor from then on. With `remove`, their notes are removed from the collection first, after their review logs
    are copied onto the items; a failed removal changes nothing here."""
    why = reason(why, "--why")
    rows = read_jsonl(st.reviews_path)
    linked = [r for r in rows if r.get("topic") == slug and handed(r)]
    pick = linked if all_ else [r for r in linked if r["id"] in ids]
    missing = [] if all_ else [i for i in ids if i not in {r["id"] for r in linked}]
    if missing:
        sys.exit(f"not scheduled in Anki: {', '.join(missing)}")
    if not pick:
        print(f"anki unlink {slug}: nothing is scheduled in Anki")
        return
    snaps: dict = {}
    if remove:
        cfg = anki_need(st, slug)
        bad = anki_identity_problems(slug, cfg, pick)
        if bad:
            sys.exit(f"anki unlink {slug} --remove-notes refused, nothing was opened or changed: a note is removed only "
                     "when its recorded id, guid and LearnId all name it in this collection:\n  " + "\n  ".join(bad)
                     + "\n  (without --remove-notes the items come back to the tutor and their notes stay in Anki, "
                     "to delete there)")
        anki_guard(cfg)
        req = {"op": "remove", "note_type": cfg["note_type"], "items": [anki_item(slug, r) for r in pick]}
        if dry_run:
            Path(cfg["backup_dir"]).mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix="dry-run-", dir=cfg["backup_dir"]) as tmp:
                res = anki_call(cfg, {**req, "collection": str(anki_copy(cfg, Path(tmp)))})
            if not res.get("ok"):
                sys.exit(f"dry run on a copy failed: {res.get('error')}")
            bad = anki_reply_problems(slug, pick, res)
            if bad:
                sys.exit(f"dry run on a copy: the bridge's reply does not match the request: {'; '.join(bad)}")
            print(f"dry run on a copy: would remove {len(res['removed'])} note(s)"
                  + (f"; already gone: {res['missing_before']}" if res["missing_before"] else ""))
        else:
            try:
                saved = anki_backup(st, cfg, "unlink")
            except OSError as e:
                sys.exit(f"cannot back up the collection before removing notes ({e}): Anki may be open. Nothing changed")
            res = anki_call(cfg, {**req, "collection": cfg["collection"]})
            if not res.get("ok"):
                sys.exit(f"Anki removal failed: {res.get('error')}; nothing changed here (backup: {saved[-1]})")
            bad = anki_reply_problems(slug, pick, res)
            if bad:
                sys.exit(f"Anki removal: the bridge's reply does not match the request ({'; '.join(bad)}); nothing "
                         f"changed here: compare the collection with the backup {saved[-1]}")
            snaps = res.get("snapshots") or {}
    for r in pick:
        b = r["anki"].get("before") or {}
        print(f"{'would bring back' if dry_run else 'back in the tutor queue:'} {r['id']} "
              f"(status {b.get('status', 'active')}, due {b.get('due')})" + (" with its note removed" if remove else ""))
    if dry_run:
        if not remove:
            print("  the notes would stay in Anki: suspend or delete them there, or add --remove-notes")
        return
    for r in pick:
        a = r.pop("anki")
        b = a.get("before") or {}
        snap = snaps.get(str(a.get("note_id")))
        entry = {"date": today.isoformat(), "event": "unlinked", "why": why, "note_id": a.get("note_id"),
                 "handed": a.get("handed"), "removed": bool(remove)}
        if snap and snap.get("cards"):
            entry["anki_revlog"] = [[dt.datetime.fromtimestamp(t).date().isoformat(), btn, k, ivl]
                                    for t, btn, k, ivl in snap["cards"][0]["revlog"]]
        r["anki_log"] = r.get("anki_log", []) + [entry]
        r["status"] = b.get("status") or "active"
        r["due"] = b.get("due") or (today + dt.timedelta(days=MIN_GAP_DAYS)).isoformat()
        r["tutor_only"] = f"unlinked from Anki {today.isoformat()}: {why}"
    write_jsonl(st.reviews_path, rows)
    print(f"anki unlink {slug}: {len(pick)} item(s) back with the tutor"
          + ("" if remove else "; their notes are still in Anki: suspend or delete them there (or run again with "
             "--remove-notes before the next review there), or the word is scheduled twice"))


def cmd_anki(st: State, args, today: dt.date) -> None:
    slug = args.slug
    if args.action == "enable":
        st.topic(slug)
        cfg = anki_config(st)
        coll = args.collection or (cfg.get("topics", {}).get(slug) or {}).get("collection") or cfg.get("collection")
        if not coll:
            sys.exit("--collection is needed: the path of the profile's collection.anki2 (Anki closed)")
        if not Path(coll).is_file():
            sys.exit(f"no Anki collection at {coll}")
        if not args.deck.strip() or args.deck.strip().lower() == "default":
            sys.exit("--deck: give the topic its own deck (not the generic Default deck)")
        cfg.setdefault("collection", coll)
        if args.python:
            cfg["python"] = args.python
        cfg.setdefault("python", str(ANKI_DEFAULT_PYTHON))
        if args.backup_dir:
            cfg["backup_dir"] = args.backup_dir
        t = cfg.setdefault("topics", {}).get(slug, {})
        t.update(deck=args.deck.strip(), since=t.get("since") or today.isoformat())
        if coll != cfg["collection"]:
            t["collection"] = coll
        cfg["topics"][slug] = t
        if not Path(cfg["python"]).is_file():
            print(f"note: no Anki Python at {cfg['python']} yet (--python sets it)")
        write_json(st.home / ANKI_CONFIG, cfg)
        print(f"{slug}: words go to Anki deck '{t['deck']}' in {coll} ({st.home / ANKI_CONFIG}); "
              f"next: learn.py anki check {slug}")
    elif args.action == "disable":
        cfg = anki_config(st)
        linked = [r["id"] for r in read_jsonl(st.reviews_path) if r.get("topic") == slug and handed(r)]
        if linked:
            sys.exit(f"{len(linked)} {slug} item(s) are scheduled in Anki ({', '.join(linked[:8])}): bring them back "
                     f"first (learn.py anki unlink {slug} --all --remove-notes --why ...), so no word is left without "
                     "a scheduler")
        if slug in (cfg.get("topics") or {}):
            del cfg["topics"][slug]
            write_json(st.home / ANKI_CONFIG, cfg)
        print(f"{slug}: not an Anki topic; its word items stay with the tutor")
    elif args.action == "check":
        cfg = anki_need(st, slug)
        rows = [r for r in read_jsonl(st.reviews_path) if r.get("topic") == slug]
        print(f"config   {st.home / ANKI_CONFIG}: deck '{cfg['deck']}', note type {cfg['note_type']}, tag {cfg['tag']}")
        print(f"python   {cfg['python']}" + ("" if Path(cfg["python"]).is_file() else "  MISSING"))
        src = anki_collection(cfg)
        print(f"file     {src} ({src.stat().st_size / 1e6:.1f} MB, modified "
              f"{dt.datetime.fromtimestamp(src.stat().st_mtime).isoformat(timespec='minutes')})")
        anki_guard(cfg)
        print("app      closed")
        Path(cfg["backup_dir"]).mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="check-", dir=cfg["backup_dir"]) as tmp:
            res = anki_call(cfg, {"op": "probe", "collection": str(anki_copy(cfg, Path(tmp))),
                                  "note_type": cfg["note_type"], "deck": cfg["deck"], "tag": cfg["tag"]})
        if not res.get("ok"):
            sys.exit(f"probe on a copy failed: {res.get('error')}")
        print(f"anki     {res['anki_version']}: {res['notes_total']} notes; note type "
              f"{'present' if res['note_type'] else 'created at the first push'}; deck "
              f"{'present' if res['deck'] else 'created at the first push'}; {res['tagged_notes']} note(s) tagged "
              f"{cfg['tag']}")
        linked, pending = [r for r in rows if handed(r)], anki_pending(rows, slug)
        print(f"items    {len(linked)} in Anki, {len(pending)} waiting for the handoff, "
              f"{sum(1 for r in rows if r.get('tutor_only') and r.get('status') == 'active')} kept with the tutor")
        if res["tagged_notes"] != len(linked):
            print(f"note: {res['tagged_notes']} tagged note(s) vs {len(linked)} linked item(s): `anki pull` lists "
                  "the difference")
        for r in pending:
            for m in card_problems(r):
                print(f"FAIL {m}")
    elif args.action == "seed":
        anki_seed(st, slug, Path(args.file) if args.file else st.topics_dir / slug / ANKI_SEED, today, args.dry_run)
    elif args.action == "push":
        anki_need(st, slug)
        anki_push(st, slug, ids=args.ids or None, dry_run=args.dry_run, today=today)
    elif args.action == "pull":
        out = anki_pull(st, slug, today)
        gone = [rid for rid, it in out["items"].items() if not it.get("exists") and not it.get("identity")]
        print(f"anki pull {slug}: {len(out['items'])} item(s) read from a copy of the collection into "
              f"{st.topics_dir / slug / ANKI_HISTORY}"
              + (f"; notes gone: {', '.join(gone)}" if gone else "")
              + (f"; {len(out['orphans'])} tagged note(s) not linked here" if out["orphans"] else ""))
        for rid, it in out["items"].items():
            if it.get("identity"):
                print(f"  NOT READ {rid} ({it['identity']}): {it.get('error')}")
            if it.get("exists") and "relinked_from" in it:
                print(f"  {rid}: read from note {it['note_id']}, found by its guid and LearnId (recorded note id "
                      f"{it['relinked_from']})")
            if it.get("copies"):
                print(f"  {rid}: notes {it['copies']} also carry its guid or LearnId (a copy in Anki?)")
        if out.get("collection_mismatch"):
            print(f"  {', '.join(out['collection_mismatch'])}: handed to another collection than the one {ANKI_CONFIG} "
                  f"names now ({out['collection']}): --remove-notes refuses them")
        for rid, w, why in hard_words(st, slug, today):
            print(f"  hard: {w} ({rid}: {why})")
    elif args.action == "hard":
        found = hard_words(st, slug, today, args.days, args.top)
        cache = anki_cache(st, slug)
        print(f"hard words of {slug} (history pulled {cache['date'] if cache else 'never'}; window {args.days} d)")
        for rid, w, why in found:
            print(f"  {w} ({rid}: {why})")
        if not found:
            print("  none")
    elif args.action == "list":
        cache = anki_cache(st, slug) or {"items": {}}
        for r in read_jsonl(st.reviews_path):
            if r.get("topic") != slug or not (handed(r) or r in anki_pending([r], slug)):
                continue
            it = cache["items"].get(r["id"]) or {}
            c = card_of(r)
            state = ("waiting for the handoff" if not handed(r) else f"note {r['anki']['note_id']}, since "
                     f"{r['anki']['handed']}" + (f", {it.get('reps')} reviews, {it.get('lapses')} lapses"
                                                 if it.get("exists") else ", note gone" if it else ""))
            print(f"{r['id']}  {c['front']}  ->  {c['back']}  [{state}]")
    elif args.action == "unlink":
        if not args.ids and not args.all:
            sys.exit("name the items, or --all")
        anki_unlink(st, slug, args.ids, args.all, args.why, args.remove_notes, args.dry_run, today)


# ---------- selftest ----------

def selftest() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        st = State(Path(tmp))
        p = build_parser()
        now = dt.datetime(2026, 10, 30, 7, 0)  # a Friday, before the morning slot

        def run(*argv):
            dispatch(st, p.parse_args(list(argv)), now)

        run("init")
        # f100: every unknowns.md row names a review item of its topic.
        run("topic", "new", "nl", "--type", "practical", "--goal", "Dutch")
        (st.topics_dir / "nl" / "unknowns.md").write_text(
            "| item | meaning | came up | review |\n| --- | --- | --- | --- |\n| *het lek* | leak | s:1 | r099 |\n"
            "| *de levering* | delivery | s:1 | — |\n", encoding="utf-8")
        found = unknowns_findings(st, "nl")
        assert len(found) == 2 and "het lek" in found[0][1] and "not a nl review item" in found[0][1] \
            and "de levering" in found[1][1] and "no review item" in found[1][1], found
        run("review", "add", "--topic", "nl", "--kind", "vocab", "--prompt", "lek?", "--criterion", "het lek")
        (st.topics_dir / "nl" / "unknowns.md").write_text(
            "| item | meaning | came up | review |\n| --- | --- | --- | --- |\n| *het lek* | leak | s:1 | r001 |\n", encoding="utf-8")
        assert unknowns_findings(st, "nl") == [], unknowns_findings(st, "nl")
        (st.topics_dir / "nl" / "unknowns.md").unlink()
        write_jsonl(st.reviews_path, [])
        topic_dir = st.topics_dir / "nl"
        for f in sorted(topic_dir.rglob("*"), reverse=True):
            f.unlink() if f.is_file() else f.rmdir()
        topic_dir.rmdir()
        run("topic", "new", "tabpfn", "--type", "paper", "--goal", "judge TabPFN v2")
        run("review", "add", "--topic", "tabpfn", "--prompt", "Why does the prior matter?", "--criterion", "names SCM prior", "--due", "tomorrow", "--allow-soon", "selftest")
        run("review", "add", "--topic", "tabpfn", "--prompt", "When does it fail?", "--criterion", "n>10k, many features", "--due", "today", "--allow-soon", "selftest")
        run("topic", "next", "tabpfn", "--date", "today", "--minutes", "45", "--task", "pass 2")
        assert "Prep: pending" in build_plan(st, now, 7)[0]["description"]
        run("topic", "prep", "tabpfn", "--status", "blocked", "--note", "accept licence")
        assert "YOU MUST: accept licence" in build_plan(st, now, 7)[0]["description"]
        # --override is refused while page-side defects remain (missing key/page), and permitted once only gate-side
        # runner/report blocks remain.
        ov_code, ov_out = _capture(st, p, now, "topic", "prep", "tabpfn", "--status", "ready", "--override", "selftest")
        assert ov_code != 0 and "--override refused" in ov_out, ov_out
        tbd = st.topics_dir / "tabpfn"
        min_key = ("# key\nReviews: none\n## Plan\n- x\n## Glossary\n- t\n## Likely mistakes\n- x\n"
                   "## Exit\nq\n## 10-minute version\nx\nPaper: file:///x/p.pdf pp. 1-2\n")
        write_text(tbd / "prep" / "2026-10-30.tutor-only.md", min_key)
        write_text(tbd / "page" / "tabpfn.html",
                   '<div class="box q"><p class="point">Point: test the prior.</p><p>Which prior wins?</p>'
                   '<textarea data-q="Q1" data-no-hint></textarea></div><script src="submit-to-tutor.js"></script>')
        run("topic", "prep", "tabpfn", "--status", "ready", "--override", "selftest: the gate has its own test")
        events = build_plan(st, now, 7)
        assert [e["key"] for e in events] == ["tabpfn:2026-10-30", "tabpfn:2026-10-31"], events
        assert events[0]["start"].endswith("20:30:00"), "session prefers the evening slot"
        assert events[1]["start"].endswith("10:00:00"), "weekend review goes to the morning"
        # lea-1: the event carries a per-topic count, never a prompt or criterion (no spoiled cold retrieval).
        assert "1 review due (tabpfn)" in events[0]["description"], events[0]["description"]
        assert all("When does it fail?" not in e["description"] and "Why does the prior matter?" not in e["description"]
                   and "names SCM" not in e["description"] for e in events), [e["description"] for e in events]
        acts = diff_plan(st, events, now)
        assert [a["action"] for a in acts] == ["create", "create"]
        run("plan")
        for a in acts:
            run("cal", "record", a["key"], "evt-" + a["key"])
        assert diff_plan(st, build_plan(st, now, 7), now) == []
        run("review", "result", "r002", "pass")
        acts = diff_plan(st, build_plan(st, now, 7), now)
        # Passing r002 (first grading, good) empties today's review part (update). Its next review is at least
        # 6 days out (PASS_FLOOR, f136; FSRS alone gave 2), fuzzed to at most 8: past the 7-day plan or on its
        # last day, so no review event is asserted here.
        assert (acts[0]["action"], acts[0]["key"]) == ("update", "tabpfn:2026-10-30"), acts
        assert acts[0]["event_id"] == "evt-tabpfn:2026-10-30"
        rows = read_jsonl(st.reviews_path)
        assert "2026-11-05" <= rows[1]["due"] <= "2026-11-07" and rows[1]["reps"] == 1 and rows[1]["state"] == "review", rows[1]
        run("review", "result", "r002", "fail", "--correct", "selftest: the pass came after a cue")
        assert read_jsonl(st.reviews_path)[1]["due"] == "2026-11-01"  # MIN_GAP_DAYS: never the next day
        run("topic", "next", "tabpfn", "--date", "2026-10-31", "--minutes", "45", "--task", "pass 1", "--at", "07:45")
        sat = [e for e in build_plan(st, now, 7) if e["key"] == "tabpfn:2026-10-31"][0]
        assert sat["start"].endswith("07:45:00"), sat  # due reviews extend the end
        run("topic", "next", "tabpfn", "--date", "2026-10-31", "--minutes", "30", "--task", "eve", "--slot", "evening")
        evs = {e["key"]: e for e in build_plan(st, now, 7)}
        assert evs["tabpfn:2026-10-31"]["start"].endswith("07:45:00"), evs  # first session keeps the reviews
        assert evs["tabpfn:2026-10-31:2"]["start"].endswith("19:30:00") and "eve" in evs["tabpfn:2026-10-31:2"]["description"]
        assert "Due" not in evs["tabpfn:2026-10-31:2"]["description"]
        assert len(booked(st, st.topic("tabpfn"))) == 3
        later = dt.datetime(2026, 10, 31, 9, 0)  # after the 07:45 session: closing it books Monday
        dispatch(st, p.parse_args(["topic", "next", "tabpfn", "--date", "2026-11-02", "--minutes", "45", "--task", "mon"]), later)
        assert [ns["date"] for ns in booked(st, st.topic("tabpfn"))] == ["2026-10-31", "2026-11-02"]
        write_text(tbd / "prep" / "2026-11-02.tutor-only.md", min_key)
        run("topic", "prep", "tabpfn", "--status", "ready", "--date", "2026-11-02", "--override", "selftest")
        assert [ns["prep"]["status"] for ns in booked(st, st.topic("tabpfn"))] == ["pending", "ready"]
        run("topic", "set", "tabpfn", "--status", "paused")
        assert all(a["action"] == "delete" for a in diff_plan(st, build_plan(st, now, 7), now))
        run("feedback", "add", "too many traps", "--source", "owner")
        run("feedback", "resolve", "f001", "--change", "cap at one", "--escaped", "none: no gate counts traps")
        assert read_jsonl(st.feedback_path)[0]["status"] == "awaiting-owner"
    selftest_vocab(p)
    selftest_anki(p)
    selftest_anki_live(p)
    selftest_fsrs(p)
    selftest_feedback(p)
    selftest_focus(p)
    selftest_gate(p)
    selftest_pilot(p)
    selftest_coverage(p)
    selftest_anki_identity()
    selftest_docs()
    print("selftest ok")


# Numbers the docs state, pinned to the constants (Astra/Fable borrow review, 2026-11-09: prose drifts from the
# script). Change a constant and these phrases together.
DOC_PINS = [
    ("SKILL.md", f"first comes due {FIRST_DUE_DAYS} days later, {FIRST_DUE_DAYS_ERROR} with `--error`"),
    ("SKILL.md", f"`--first-due-days {FIRST_DUE_DAYS}` or more"),
    ("SKILL.md", f"sooner than {MIN_GAP_DAYS} days"),
    ("SKILL.md", f"answered in the last {MIN_GAP_DAYS} days"),
    ("references/recurring-feedback.md", f"first due at {FIRST_DUE_DAYS} days ({FIRST_DUE_DAYS_ERROR} with `--error`)"),
    ("references/recurring-feedback.md", f"`MIN_GAP_DAYS = {MIN_GAP_DAYS}`"),
    ("scripts/learn.py", f"next interval would exceed {RETIRE_AFTER_DAYS} days"),
    ("references/anki.md", f"older than {ANKI_STALE_DAYS} days"),
    ("references/anki.md", f"in the last {ANKI_HARD_DAYS} days"),
    ("references/anki.md", f"the hardest {ANKI_HARD_TOP}"),
    ("references/anki.md", f"longer than {CARD_MAX} characters"),
]


def selftest_anki_identity() -> None:
    """Anki identity guard (2026-12-19): a recorded note id alone never removes a note or takes its history. The
    bridge is mocked here; scripts/anki_bridge.py checks the same in the collection (identify, op_remove)."""
    saved_hooks = dict(ANKI_HOOKS)
    calls: list[dict] = []
    box: dict = {}
    today = dt.date(2026, 12, 19)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            st = State(Path(tmp))
            coll = Path(tmp) / "profile" / "collection.anki2"
            coll.parent.mkdir()
            coll.write_bytes(b"never opened: the bridge is mocked")
            other = str(Path(tmp) / "other-profile" / "collection.anki2")
            write_json(st.home / ANKI_CONFIG, {"collection": str(coll), "python": sys.executable,
                                                "backup_dir": str(Path(tmp) / "bk"), "topics": {"nl": {"deck": "NL::W"}}})
            (st.topics_dir / "nl").mkdir(parents=True)
            ANKI_HOOKS["running"] = lambda cfg: []
            ANKI_HOOKS["call"] = lambda cfg, req: (calls.append(req), box["reply"](req))[1]

            def row(rid, nid, collection=None):
                return {"id": rid, "topic": "nl", "kind": "vocab", "status": "anki", "due": None, "target": "de wijk",
                        "prompt": "wijk?", "criterion": "de wijk", "history": [],
                        "card": {"front": "Hoe zeg je 'district'?", "back": "de wijk", "extra": ""},
                        "anki": {"note_id": nid, "card_id": None, "guid": anki_guid("nl", rid),
                                 "key": anki_key("nl", rid), "deck": "NL::W", "collection": collection or str(coll),
                                 "handed": "2026-12-01", "action": "added",
                                 "before": {"status": "active", "due": "2026-12-05"}}}

            def note(nid, guid, key):
                return {"note_id": nid, "guid": guid, "fields": {"LearnId": key}, "tags": ["learn::nl"],
                        "cards": [{"card_id": nid + 1, "deck": "NL::W", "type": 2, "queue": 2, "interval": 5,
                                   "reps": 3, "lapses": 1, "due_date": "2026-12-25", "difficulty": 5.0,
                                   "stability": 4.0, "revlog": [[1765000000, 1, 1, 1], [1765100000, 3, 1, 5]]}]}

            def unlink(rid, dry=False):
                anki_unlink(st, "nl", [rid], False, "selftest identity", True, dry, today)

            def refused(fn, *words):
                try:
                    fn()
                except SystemExit as e:
                    assert all(w in str(e) for w in words), e
                    return
                raise AssertionError(f"not refused: {words}")

            # Handed to another profile, or no note id: refused before the bridge is called, nothing written.
            write_jsonl(st.reviews_path, [row("r001", 111, collection=other), row("r002", None)])
            before = st.reviews_path.read_text(encoding="utf-8")
            box["reply"] = lambda req: {"ok": True, "removed": [], "missing_before": [], "snapshots": {}}
            refused(lambda: unlink("r001"), "another profile", "nothing was opened")
            refused(lambda: unlink("r001", dry=True), "another profile")
            refused(lambda: unlink("r002"), "no note id recorded")
            assert calls == [] and st.reviews_path.read_text(encoding="utf-8") == before, calls

            # The request names note id, guid and LearnId (never bare ids); a reply whose removed note is another
            # note is refused and reviews.jsonl is left alone. The same path spelled with `.` is the same collection.
            write_jsonl(st.reviews_path, [row("r001", 111, collection=str(coll.parent / "." / coll.name))])
            before = st.reviews_path.read_text(encoding="utf-8")
            box["reply"] = lambda req: {"ok": True, "removed": [111], "missing_before": [], "still_there": [],
                                        "snapshots": {"111": note(111, "user-own-note", "")}}
            refused(lambda: unlink("r001"), "does not match", "nothing changed here")
            assert st.reviews_path.read_text(encoding="utf-8") == before
            assert "note_ids" not in calls[-1] and calls[-1]["note_type"] == ANKI_NOTE_TYPE and calls[-1]["items"] == [
                {"key": "nl-r001", "guid": "learn-nl-r001", "note_id": 111}], calls[-1]
            box["reply"] = lambda req: {"ok": True, "removed": [], "missing_before": [], "still_there": [],
                                        "snapshots": {}}
            refused(lambda: unlink("r001", dry=True), "does not match")
            box["reply"] = lambda req: {"ok": True, "removed": [111], "missing_before": [], "still_there": [],
                                        "snapshots": {"111": note(111, "learn-nl-r001", "nl-r001")}, "identity": {}}
            unlink("r001")
            r = read_jsonl(st.reviews_path)[0]
            assert r["status"] == "active" and "anki" not in r and r["anki_log"][-1]["removed"] \
                and len(r["anki_log"][-1]["anki_revlog"]) == 2, r

            # Pull: an item takes history only from a note carrying its guid and LearnId.
            write_jsonl(st.reviews_path, [row("r001", 111), row("r002", 222), row("r003", 333), row("r004", 999),
                                          row("r005", 555, collection=other)])

            def pull_reply(req):
                assert [it["note_id"] for it in req["items"]] == [111, 222, 333, 999, 555], req
                return {"ok": True, "orphans": [], "items": {
                    "nl-r001": note(111, "learn-nl-r001", "nl-r001"),
                    "nl-r002": note(222, "user-own-note", ""),  # what a bridge without the identity check returned
                    "nl-r003": None, "nl-r004": note(444, "learn-nl-r004", "nl-r004"), "nl-r005": None},
                    "identity": {"nl-r003": {"status": "stale", "error": "note 333 is not this item's note"},
                                 "nl-r004": {"status": "rediscovered", "note_id": 444, "others": []},
                                 "nl-r005": {"status": "missing"}}}
            box["reply"] = pull_reply
            got = anki_pull(st, "nl", today)["items"]
            assert got["r001"]["exists"] and got["r001"]["note_id"] == 111 and "relinked_from" not in got["r001"]
            assert not got["r002"]["exists"] and got["r002"]["identity"] == "conflict" \
                and "user-own-note" in got["r002"]["error"] and "revlog" not in got["r002"], got["r002"]
            assert not got["r003"]["exists"] and got["r003"]["identity"] == "stale", got["r003"]
            assert got["r004"]["exists"] and got["r004"]["note_id"] == 444 and got["r004"]["relinked_from"] == 999
            assert not got["r005"]["exists"] and "identity" not in got["r005"], got["r005"]
            msgs = [m for _, m in anki_findings(st, "nl", today)]
            assert any(m.startswith("r002, r003: no single Anki note") for m in msgs), msgs
            assert any(m.startswith("r005: the Anki note is gone") for m in msgs), msgs
            assert any(m.startswith("r005: handed to another collection") for m in msgs), msgs
            assert {rid for rid, _, _ in hard_words(st, "nl", today)} == {"r001", "r004"}
    finally:
        ANKI_HOOKS.clear()
        ANKI_HOOKS.update(saved_hooks)


def selftest_docs() -> None:
    missing = []
    for rel, phrase in DOC_PINS:
        text = " ".join((SKILL_DIR / rel).read_text(encoding="utf-8").split())
        if phrase not in text:
            missing.append(f"{rel}: {phrase!r}")
    assert not missing, "docs drifted from the constants:\n  " + "\n  ".join(missing)


def _capture(st: State, p: argparse.ArgumentParser, now: dt.datetime, *argv) -> tuple[int, str]:
    import contextlib
    import io
    out = io.StringIO()
    code = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            dispatch(st, p.parse_args(list(argv)), now)
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 1
            if not isinstance(e.code, int) and e.code:
                print(e.code)
    return code, out.getvalue()


def selftest_focus(p: argparse.ArgumentParser) -> None:
    """f171. A new recommendation must pick up a correction without copying it to the syllabus."""
    with tempfile.TemporaryDirectory() as tmp:
        st = State(Path(tmp))
        now = dt.datetime(2026, 12, 13)
        def run(*argv):
            code, out = _capture(st, p, now, *argv)
            assert code == 0, out
            return out

        run("init")
        run("topic", "new", "a", "--type", "practical", "--goal", "ear training")
        run("topic", "new", "a-b", "--type", "concept", "--goal", "waves")
        assert "Focus (profile.md)" not in run("status")
        profile = st.home / "profile.md"
        write_text(profile, "**Focus (a)** Tune intervals\n**Focus (a-b)** Compare spectra\nPrivate notes\n")
        for cmd in (("status",), ("topic", "list")):
            out = run(*cmd)
            assert "Tune intervals" in out and "Compare spectra" in out and "Private notes" not in out, out
        out = run("status", "--topic", "a")
        assert "Tune intervals" in out and "Compare spectra" not in out, out
        write_text(profile, "**Focus (a-b)** Detect harmonics\n")
        out = run("status", "--topic", "a-b")
        assert "Detect harmonics" in out and "Compare spectra" not in out and "waves" in out, out
        assert "Focus (profile.md)" not in run("status", "--topic", "a")


def selftest_feedback(p: argparse.ArgumentParser) -> None:
    """Repeat detector (owner, 2026-11-09): a repeat is flagged on add and can't be resolved with prose alone."""
    with tempfile.TemporaryDirectory() as tmp:
        st = State(Path(tmp))
        now = dt.datetime(2026, 11, 9, 9, 0)
        run = lambda *a: _capture(st, p, now, *a)
        run("init")
        code, out = run("feedback", "add", "Worked example should come before the general facts, not after.", "--rule", "example-first")
        assert code == 0 and "REPEAT" not in out, out
        # Same rule tag: a repeat whatever the wording.
        code, out = run("feedback", "add", "Motivate theory with analogues first.", "--rule", "example-first")
        assert "REPEAT of f001 (rule example-first, given 2 times)" in out, out
        # No tag, close wording: detected from the text; the rule is inherited.
        code, out = run("feedback", "add", "Per-answer Submit to tutor button on every page box, one answer at a time.", "--rule", "page-submit")
        code, out = run("feedback", "add", "Every page box needs its own Submit to tutor button, not one per page.")
        assert "REPEAT of f003 (rule page-submit, given 2 times)" in out, out
        rows = read_jsonl(st.feedback_path)
        assert rows[3]["repeat_of"] == "f003" and rows[3]["rule"] == "page-submit", rows[3]
        # Unrelated text: no repeat, asked to tag.
        code, out = run("feedback", "add", "Weekends are two sessions a day.")
        assert "REPEAT" not in out and "untagged" in out and read_jsonl(st.feedback_path)[4].get("repeat_of") is None, out
        # Resolving a repeat needs a check that exists, or a reason no check is possible.
        code, out = run("feedback", "resolve", "f004", "--change", "SKILL.md rule")
        assert code != 0 and "--check" in out and read_jsonl(st.feedback_path)[3]["status"] == "open", out
        code, out = run("feedback", "resolve", "f004", "--change", "x", "--check", "no_such_checker_zz.py")
        assert code != 0 and "does not exist" in out, out
        code, out = run("feedback", "resolve", "f004", "--change", "x", "--check", "a sentence without a script")
        assert code != 0, out
        # D1 (f151): a row that reached the owner names the gate it got past, and the change names that gate.
        code, out = run("feedback", "resolve", "f004", "--change", "x", "--check", "learn.py ready-check (render_check.py)")
        assert code != 0 and "which gate it got past" in out and read_jsonl(st.feedback_path)[3]["status"] == "open", out
        code, out = run("feedback", "tag", "f004", "--escaped", "render check on the published page")
        assert code == 0 and read_jsonl(st.feedback_path)[3]["escaped"] == "render check on the published page", out
        code, out = run("feedback", "resolve", "f004", "--change", "x", "--check", "learn.py prep-check")
        assert code != 0 and "does not mention that gate" in out, out
        code, out = run("feedback", "resolve", "f004", "--change", "x", "--check", "learn.py ready-check (render_check.py)")
        assert code == 0 and read_jsonl(st.feedback_path)[3]["check"].startswith("learn.py"), out
        code, out = run("feedback", "resolve", "f002", "--change", "x", "--no-check-possible", "tone; on the checklist",
                        "--escaped", "none: nothing reads tone")
        assert code == 0 and read_jsonl(st.feedback_path)[1]["no_check_possible"], out
        code, out = run("feedback", "resolve", "f005", "--change", "booked twice",  # not a repeat: prose is fine
                        "--escaped", "none: bookings are not checked")
        assert code == 0, out
        # Tagging later links a row to the earliest row of its rule.
        code, out = run("feedback", "tag", "f005", "--rule", "example-first")
        assert read_jsonl(st.feedback_path)[4]["repeat_of"] == "f001" and "given 3 times" in out, out
        code, out = run("feedback", "rules")
        assert out.splitlines()[0].startswith("example-first") and "3x" in out.splitlines()[0], out
        # States: a change leaves the row awaiting the owner; only a quote of the owner's words closes or reopens it.
        rows = read_jsonl(st.feedback_path)
        assert [r["status"] for r in rows] == ["open", "awaiting-owner", "open", "awaiting-owner", "awaiting-owner"], rows
        assert rows[3]["changed"] == "2026-11-09" and "resolved" not in rows[3], rows[3]
        code, out = run("feedback", "accept", "f001", "--quote", "fine now")
        assert code != 0 and "only a row with a recorded change" in out, out
        code, out = run("feedback", "accept", "f004", "--quote", "  yes, each box has its button now ")
        row = read_jsonl(st.feedback_path)[3]
        assert code == 0 and row["status"] == "accepted" and row["accept_quote"] == "yes, each box has its button now", out
        code, out = run("feedback", "reopen", "f002", "--quote", "still theory first")
        row = read_jsonl(st.feedback_path)[1]
        assert code == 0 and row["status"] == "reopened" and row["reopenings"][0]["was"] == "awaiting-owner", out
        code, out = run("feedback", "reopen", "f004", "--quote", "the button is gone again")
        assert code == 0 and read_jsonl(st.feedback_path)[3]["status"] == "reopened", out
        code, out = run("feedback", "list")
        assert "f005" in out and "awaiting-owner" in out and "f001" in out and "reopened" in out, out
        # A legacy row (closed by the tutor before 2026-11-14) stays readable and can still be accepted or reopened.
        rows = read_jsonl(st.feedback_path)
        rows[4].update(status="resolved", resolved="2026-11-01")
        write_jsonl(st.feedback_path, rows)
        code, out = run("status")
        assert "open process feedback: 4 (2 reopened)" in out and "awaiting the owner: 0" in out, out
        code, out = run("feedback", "accept", "f005", "--quote", "ok")
        assert code == 0 and read_jsonl(st.feedback_path)[4]["status"] == "accepted", out
    # Drain (owner, 2026-11-15): overdue open rows, hand-off, the confirm batch, multi-id accept, the queue JSON.
    with tempfile.TemporaryDirectory() as tmp:
        st = State(Path(tmp))
        day0, later = dt.datetime(2026, 11, 1, 9, 0), dt.datetime(2026, 11, 12, 9, 0)
        _capture(st, p, day0, "init")
        for text in ("Dated bookings are more trouble than help.", "Drill pages need a vocabulary deck.",
                     "Verdict text unreadable on the phone.", "Sources must be clickable in chat."):
            _capture(st, p, day0, "feedback", "add", text)
        _capture(st, p, day0, "feedback", "resolve", "f003", "--change", "verdicts under the box", "--escaped", "none: phone")
        _capture(st, p, later, "feedback", "add", "Fresh complaint from today.")
        code, out = _capture(st, p, later, "feedback", "queue", "--json")
        q = json.loads(out)
        assert q["open"] == 4 and q["overdue"] == ["f001", "f002", "f004"] and q["awaitingStale"] == ["f003"], q
        code, out = _capture(st, p, later, "feedback", "triage")
        assert "3 overdue" in out and "OVERDUE f001" in out and "  f005" in out and "feedback confirm" in out, out
        code, out = _capture(st, p, later, "feedback", "handoff", "f001", "--to", "lane scheduling-7490")
        assert code == 0 and read_jsonl(st.feedback_path)[0]["status"] == "handed-off", out
        code, out = _capture(st, p, later, "feedback", "handoff", "f003", "--to", "x")
        assert code != 0, out  # only open rows are handed off
        code, out = _capture(st, p, later, "status")
        assert "2 OVERDUE" in out and "handed off to other lanes: 1 (f001)" in out and "waited > 7 d" in out, out
        code, out = _capture(st, p, later, "feedback", "confirm")
        assert "1. f003" in out and "you said: Verdict text" in out and "changed:  verdicts under the box" in out, out
        _capture(st, p, later, "feedback", "resolve", "f002", "--change", "deck", "--escaped", "none: no deck gate")
        code, out = _capture(st, p, later, "feedback", "accept", "f002", "f004", "--quote", "x y")
        assert code != 0 and read_jsonl(st.feedback_path)[1]["status"] == "awaiting-owner", out  # all or nothing
        code, out = _capture(st, p, later, "feedback", "accept", "f002", "f003", "--quote", "both hold")
        rows = read_jsonl(st.feedback_path)
        assert code == 0 and rows[1]["status"] == rows[2]["status"] == "accepted", out
        assert rows[2]["accept_quote"] == "both hold", rows[2]
    # Rows without times: the same day counts as after the change, except a row repaired in that day's batch.
    a = {"id": "f001", "date": "2026-11-20", "changed": "2026-11-22", "rule": "x", "status": "awaiting-owner"}
    b = {"id": "f002", "date": "2026-11-22", "rule": "x", "status": "open"}
    assert fb_after_change(b, a) and not fb_after_change(a, b)
    assert not fb_after_change(dict(b, changed="2026-11-22", status="awaiting-owner"), a)
    assert fb_after_change(dict(b, date="2026-11-23", changed="2026-11-23"), a) and not fb_after_change(dict(b, date="2026-11-21"), a)
    assert not fb_after_change(dict(b, at="2026-11-22T09:00:00"), dict(a, changed_at="2026-11-22T10:00:00"))
    # f151, D2-D4: failed checks, the owner report, and rows held after sessions without a repeat.
    with tempfile.TemporaryDirectory() as tmp:
        st = State(Path(tmp))
        at = lambda d, h=9: dt.datetime(2026, 12, d, h, 0)
        _capture(st, p, at(1), "init")
        log = st.topics_dir / "nets" / "log.md"
        _capture(st, p, at(1), "feedback", "add", "The question could be read two ways.", "--rule", "question-standard",
                 "--escaped", "reader round", "--topic", "nets")
        code, out = _capture(st, p, at(1), "feedback", "resolve", "f001", "--change", "the reader round reports DECODE per box",
                             "--check", "test_student.py (DECODE)")
        assert code == 0 and read_jsonl(st.feedback_path)[0]["changed_at"].startswith("2026-12-01T09"), out
        _capture(st, p, at(1), "feedback", "add", "Sources must open from chat.", "--rule", "clickable-sources")
        _capture(st, p, at(1), "feedback", "resolve", "f002", "--change", "URIs in chat", "--escaped", "none: chat is unchecked")
        _capture(st, p, at(1), "feedback", "add", "Untagged remark.", "--source", "tutor")
        _capture(st, p, at(1), "feedback", "resolve", "f003", "--change", "noted")  # a tutor row needs no gate
        # one session and a sitting after the change on the row's kind of topic, and three sessions of another
        # kind: still awaiting (f158: a drill session does not exercise a rule for concept pages)
        write_text(st.topics_dir / "nets" / "meta.json", json.dumps({"slug": "nets", "type": "concept", "status": "active", "goal": "", "created": "2026-12-01", "sessions": []}))
        write_text(st.topics_dir / "drill" / "meta.json", json.dumps({"slug": "drill", "type": "practical", "status": "active", "goal": "", "created": "2026-12-01", "sessions": []}))
        write_text(st.topics_dir / "drill" / "log.md", "# drill\n### 2026-12-02 (a)\nx\n### 2026-12-02 (b)\nx\n### 2026-12-03 (c)\nx\n")
        write_text(log, "# nets\n### 2026-12-01 (session 1)\nx\n### 2026-12-02 (session 2)\nx\n"
                        "### Session 3, sitting 1: 2026-12-03 (stopped early)\nx\n")
        sd = all_session_dates(st)
        assert len(sd) == 5 and len(sd.by_type["concept"]) == 2 and sd.topic_type == {"drill": "practical", "nets": "concept"}, sd.by_type
        code, out = _capture(st, p, at(3), "feedback", "triage")
        rows = read_jsonl(st.feedback_path)
        # f001 is on the concept topic (1 session since); f002 and f003 name no topic: three practical sessions hold them
        assert "held (2)" in out and [r["status"] for r in rows] == ["awaiting-owner", "held", "held"], (out, rows)
        assert rows[1]["held_sessions"] == 3 and rows[1]["held_type"] == "", rows[1]
        code, out = _capture(st, p, at(3), "feedback", "confirm")
        assert "1. f001" in out and "2 sessions on a topic of the same type" in out, out
        # a row held under the earlier rule (three sessions of any kind) that the rule as it stands does not hold
        rows[0].update(status="held", held="2026-12-03", held_sessions=4)
        write_jsonl(st.feedback_path, rows)
        code, out = _capture(st, p, at(3), "feedback", "triage")
        rows = read_jsonl(st.feedback_path)
        assert "no longer held (1): fewer than 2 sessions on a topic of the row's type" in out and "f001" in out, out
        assert rows[0]["status"] == "awaiting-owner" and rows[0]["hold_reviewed"][0]["why"].startswith("1 of 2 sessions on a concept"), rows[0]
        write_text(log, log.read_text(encoding="utf-8") + "### 2026-12-04 (session 3)\nx\n")
        code, out = _capture(st, p, at(4), "feedback", "triage")
        rows = read_jsonl(st.feedback_path)
        assert "held (1)" in out and [r["status"] for r in rows] == ["held"] * 3 and rows[0]["held_sessions"] == 2, (out, rows)
        assert rows[0]["held_type"] == "concept", rows[0]
        code, out = _capture(st, p, at(4), "feedback", "confirm")
        assert "nothing awaiting the owner" in out, out
        code, out = _capture(st, p, at(4), "status")
        assert "awaiting the owner: 0" in out and "held after 2 same-type sessions without a repeat: 3" in out, out
        code, out = _capture(st, p, at(4), "feedback", "queue", "--json")
        assert json.loads(out)["held"] == 3 and json.loads(out)["awaiting"] == 0, out
        # held is not accepted: only the owner's words accept, and they still can; a reopen works too
        code, out = _capture(st, p, at(4), "feedback", "accept", "f002", "--quote", "links open now")
        assert code == 0 and read_jsonl(st.feedback_path)[1]["status"] == "accepted", out
        code, out = _capture(st, p, at(4), "feedback", "reopen", "f003", "--quote", "no")
        assert code == 0 and read_jsonl(st.feedback_path)[2]["reopenings"][0]["was"] == "held", out
        # the rule comes back: the held row is on watch again and its check has a miss
        code, out = _capture(st, p, at(5), "feedback", "add", "Check-in 2 was very strangely formulated.",
                             "--rule", "question-standard")
        rows = read_jsonl(st.feedback_path)
        assert "no longer held (the rule came back): f001" in out and rows[0]["status"] == "awaiting-owner", out
        assert rows[0]["hold_broken"][0]["by"] == ["f004"] and "check of f001 did not catch f004" in out, out
        assert "never been recorded catching anything" in out and "--replaces" in out and "--escaped" in out, out
        code, out = _capture(st, p, at(5), "feedback", "confirm")
        assert "1. f001" in out and "the rule came back since: f004" in out, out
        code, out = _capture(st, p, at(5), "feedback", "rules")
        assert "f001 caught 0 / got past 1  REPLACE" in out and "<- f004" in out, out
        # a further check beside a failed one is refused: replace it, or say why it is not the one that failed
        _capture(st, p, at(5), "feedback", "tag", "f004", "--escaped", "post-cap bind without a reader")
        code, out = _capture(st, p, at(5), "feedback", "resolve", "f004", "--change", "the post-cap bind refuses an unread stem",
                             "--check", "test_student.py (--stem)")
        assert code != 0 and "--replaces" in out and "f001" in out and read_jsonl(st.feedback_path)[3]["status"] == "open", out
        code, out = _capture(st, p, at(5), "feedback", "resolve", "f004", "--change", "the post-cap bind refuses an unread stem",
                             "--check", "test_student.py (--stem)", "--replaces", "f009")
        assert code != 0 and "not a row with a check" in out, out
        code, out = _capture(st, p, at(5), "feedback", "caught", "f001", "--note", "round 2 on the nets page blocked Q3")
        assert code == 0 and "1 so far" in out, out
        code, out = _capture(st, p, at(5), "feedback", "rules")
        assert "f001 caught 1 / got past 1:" in out and "REPLACE" not in out, out
        code, out = _capture(st, p, at(5), "feedback", "resolve", "f004", "--change", "the post-cap bind refuses an unread stem",
                             "--check", "test_student.py (--stem)")
        assert code == 0, out  # the earlier check has caught something: nothing is flagged, so nothing to replace
        rows = read_jsonl(st.feedback_path)
        rows[0].pop("catches")
        rows[3].update(status="open", change="")
        rows[3].pop("check")
        write_jsonl(st.feedback_path, rows)
        code, out = _capture(st, p, at(5), "feedback", "resolve", "f004", "--change", "the post-cap bind refuses an unread stem",
                             "--check", "test_student.py (--stem)", "--replaces", "f001")
        rows = read_jsonl(st.feedback_path)
        assert code == 0 and rows[0]["replaced_by"] == "f004" and rows[3]["replaces"] == ["f001"], out
        code, out = _capture(st, p, at(5), "feedback", "rules")
        assert "f001 caught" not in out and "f004 caught 0 / got past 0:" in out, out
        # the owner's page
        code, out = _capture(st, p, at(5), "feedback", "report")
        page = (st.home / "feedback-report.html").read_text(encoding="utf-8")
        assert code == 0 and "file:///" in out and "seen on nets" in page and "post-cap bind without a reader" in page, out
        assert "question-standard" in page and "Held: changed, then 2 same-type sessions" in page and "<script" not in page, page[:300]
        assert "links open now" in page and "Repeats after a check already existed (0)" in page, page[-600:]


def selftest_gate(p: argparse.ArgumentParser) -> None:
    """prep-check / ready-check and the ready gate on `topic prep` (owner, 2026-11-09, f047-f049, f056)."""
    global RUN_PAGE_SCRIPTS
    saved, RUN_PAGE_SCRIPTS = RUN_PAGE_SCRIPTS, False  # node and Chrome are tested by check_page/render_check
    saved_cal = os.environ.get("LEARN_CALIBRATION")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["LEARN_CALIBRATION"] = str(Path(tmp) / "calibration.json")  # never the real record
            st = State(Path(tmp))
            now = dt.datetime(2026, 11, 9, 7, 0)
            run = lambda *a, at=now: _capture(st, p, at, *a)
            run("init")
            run("topic", "new", "pfn", "--type", "paper", "--goal", "g")
            run("topic", "next", "pfn", "--date", "2026-11-12", "--minutes", "45", "--task", "t")
            code, out = run("prep-check", "pfn", "2026-11-12")
            assert code == 1 and "no prep key" in out and "no study page" in out, out
            code, out = run("topic", "prep", "pfn", "--status", "ready")
            assert code != 0 and "not marked ready" in out, out
            assert booked(st, st.topic("pfn"))[0]["prep"]["status"] == "pending"
            d = st.topics_dir / "pfn"
            # A review made on 11-08 (fine on 11-12) and one made on 11-11 (a next-day duplicate on 11-12).
            run("review", "add", "--topic", "pfn", "--prompt", "a", "--criterion", "c", at=dt.datetime(2026, 11, 8, 20))
            run("review", "add", "--topic", "pfn", "--prompt", "b", "--criterion", "c", "--due", "2026-11-12",
                "--allow-soon", "selftest", at=dt.datetime(2026, 11, 11, 20))
            run("review", "add", "--topic", "pfn", "--prompt", "z", "--criterion", "c", "--due", "2026-11-20")
            write_text(d / "prep" / "2026-11-12.tutor-only.md",
                       "# key\n## Plan\n- x\n## Likely mistakes\n- x\n")
            write_text(d / "page" / "pfn.html", '<textarea data-q="Q1" data-no-hint></textarea> r001 r002')
            code, out = run("prep-check", "pfn", "2026-11-12")
            assert "key selects no reviews: add 'Reviews: <ids>'" in out and "the 2 due on 2026-11-12" in out, out
            write_text(d / "prep" / "2026-11-12.tutor-only.md",
                       "# key\nReviews: r001, r002\n## Plan\n- r001 cold, in chat\n- r003 later\n## Likely mistakes\n- x\n")
            code, out = run("prep-check", "pfn", "2026-11-12")
            assert "no glossary" in out and "10-minute version" in out and "file:///" in out, out
            assert "r001 is routed to chat (key line 4)" in out, out
            assert "r002 is selected but has no answer box of its own" in out, out  # its name in the page text is no box
            assert "r002 was last checked 2026-11-11, 1 day(s) before" in out, out
            assert "WARN key line 5 names r003" in out, out
            assert "r001 was last checked" not in out, out
            # Defer the duplicate; it may not land before last check + MIN_GAP_DAYS.
            code, out = run("review", "defer", "r002", "--to", "2026-11-12")
            assert code != 0 and "not before 2026-11-13" in out, out
            code, out = run("review", "defer", "r002")
            assert code == 0 and "2026-11-13" in out, out
            write_text(d / "prep" / "2026-11-12.tutor-only.md",
                       "# key\nReviews: none\n## Plan\n- r001 waits: it keeps its date\n- ~~r003 in chat~~\n"
                       "## Glossary\n- t\n## Likely mistakes\n- x\n## Exit\nq\n## 10-minute version\nr001 only\n"
                       "Paper: file:///x/p.pdf pp. 1-3\n")
            code, out = run("prep-check", "pfn", "2026-11-12")
            assert code == 0 and "OK" in out and "1 due item(s) not selected keep their due dates" in out, out
            # Slot wording: a key must not tie the session to a time of day (f068).
            key = d / "prep" / "2026-11-12.tutor-only.md"
            good_key = key.read_text(encoding="utf-8")
            write_text(key, good_key + "Tonight we read section 2.\n")
            code, out = run("prep-check", "pfn", "2026-11-12")
            assert code == 1 and "says 'Tonight'" in out and "f068" in out, out
            # Load: core item rows must fit the minutes; EXTRA (held) rows don't count (f069).
            rows = "".join(f"| 2026-11-12-b1-{i:02d} | x{i} | 1 | task |\n" for i in range(1, 8))
            write_text(key, "# key (30 min)\n" + good_key + rows)
            code, out = run("prep-check", "pfn", "2026-11-12")
            assert code == 1 and "7 core page items for a 30-min session" in out, out
            write_text(key, "# key (30 min)\n" + good_key + rows.replace("| task |", "| EXTRA (held): task |", 2))
            code, out = run("prep-check", "pfn", "2026-11-12")
            assert code == 0, out
            # A rerun or a cut is a "## Run" section: its minutes and its own rows are the load (f112: a 20-min cut
            # of a 45-min key passed with 12 cards because none of them was an item row).
            run_head = "\n## Run 2026-11-13 (owner asked for about 20 min)\n\n"
            run_rows = "".join(f"| 2026-11-12-b0-{i:02d} | w{i} | {i} | task |\n" for i in range(1, 6))
            write_text(key, "# key (45 min)\n" + good_key + run_head + run_rows)
            code, out = run("prep-check", "pfn", "2026-11-12")
            assert code == 1 and "5 core page items for a 20-min run of 2026-11-13" in out and "f112" in out, out
            write_text(key, "# key (45 min)\n" + good_key + run_head + run_rows.replace("| task |", "| EXTRA (held): task |", 1))
            code, out = run("prep-check", "pfn", "2026-11-12")
            assert code == 1 and "its run of 2026-11-13 selects no reviews" in out, out  # the old run's line is not its
            write_text(key, "# key (45 min)\n" + good_key + run_head + "Reviews: none\n"
                       + run_rows.replace("| task |", "| EXTRA (held): task |", 1))
            code, out = run("prep-check", "pfn", "2026-11-12")
            assert code == 0, out
            write_text(key, "# key (45 min)\n" + good_key + run_head + "Words first, then the article.\n")
            code, out = run("prep-check", "pfn", "2026-11-12")
            assert code == 1 and "run of 2026-11-13 lists no item rows" in out, out
            write_text(key, "# key (45 min)\n" + good_key + "\n## Run 2026-11-13 (short cut)\n\n" + run_rows)
            code, out = run("prep-check", "pfn", "2026-11-12")
            assert code == 1 and "names no minutes" in out, out
            # A key with no item table is measured on its page: answer boxes outside a held <details>; Ask boxes
            # don't count (2026-11-10: 14-15 boxes for 45 min passed vacuously).
            load_page = d / "page" / "pfn.html"
            page_was = load_page.read_text(encoding="utf-8")
            box = lambda q: f'<div class="part"><textarea data-q="{q}" data-no-hint></textarea></div>\n'
            asks = '<div class="box ask"><textarea data-q="Ask: S1"></textarea></div>\n' * 3
            write_text(key, "# key (30 min)\n" + good_key)
            write_text(load_page, asks + "".join(box(f"Q{i}") for i in range(1, 8)))
            code, out = run("prep-check", "pfn", "2026-11-12")
            assert code == 1 and "7 answer boxes on the page for a 30-min session" in out, out
            write_text(load_page, asks + "".join(box(f"Q{i}") for i in range(1, 7))
                       + "<details><summary>If time: Q7</summary>" + box("Q7") + "</details>\n")
            code, out = run("prep-check", "pfn", "2026-11-12")
            assert code == 0, out
            # Activity-weighted load (f169): 6 quick checks (1.5m each = 9m) + 3 exercises (5m each = 15m) = 24m <= 30m.
            qchk = lambda i: (f'<div class="box q" data-kind="checkin"><span class="kind">Quick check · A{i}</span>'
                              f'<div class="part"><textarea data-q="A{i}" data-no-hint></textarea></div></div>\n')
            write_text(load_page, "".join(qchk(i) for i in range(1, 7)) + "".join(box(f"Q{i}") for i in range(1, 4)))
            code, out = run("prep-check", "pfn", "2026-11-12")
            assert code == 0, out
            assert core_boxes("<details><summary>Refresher</summary>" + box("R1") + "<details><summary>EXTRA (held)"
                              "</summary>" + box("R2") + "</details>" + box("R3") + "</details>" + box("R4")) == 3
            write_text(load_page, page_was)
            write_text(key, good_key)
            # A log.md written after the key means the key wasn't reconciled.
            key = d / "prep" / "2026-11-12.tutor-only.md"
            os.utime(key, (key.stat().st_mtime - 3600,) * 2)
            code, out = run("prep-check", "pfn", "2026-11-12")
            assert code == 1 and "log.md changed after the key" in out, out
            os.utime(key, None)
            # ready-check: the independent reader's round on the page as it stands, then the key comparison.
            ts = test_student_module()
            page = d / "page" / "pfn.html"
            ts_report = st.home / "tutor-reviews" / "2026-11-12-test-student-pfn.md"
            rkey = d / "prep" / "2026-11-12.key-excerpt.md"
            fp = lambda: ts.fingerprint(str(page))
            round_ = lambda h, n, extra="", imp="none", q="Q1", eff="material", dec="none": (
                f"# T\n\n## Test student round 1 (astra, 2026-11-12)\n\npage-hash: {h}\n\n### Report\n\n"
                + (f"DECODE {q}: {dec}\nEFFORT {q}: {eff}\n\n" if eff else "")
                + f"objections...\n\n" + (f"IMPORTED-GIVENS {q}: {imp}\n\n" if imp else "") + f"BLOCKING: {n}\n{extra}")
            comp = lambda kh, n, extra="": (f"\n### Key comparison (astra, 2026-11-12)\n\nkey-hash: {kh}\n\n"
                                            f"Q1 ...\n\nKEY-BLOCKED: {n}\n{extra}")
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 1 and "no test-student report" in out and "Astra" not in out, out
            write_text(ts_report, round_("0" * 16, 0))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 1 and "page changed since the test student read it" in out and "--post-cap" not in out, out
            # lea-9: after the capped third round, an edit is bound with EDITED-AFTER-CAP instead of a fourth round.
            three = lambda extra="": "".join(round_("0" * 16, 0).replace("round 1", f"round {k}").split("# T\n\n", 1)[-1]
                                             for k in (1, 2, 3)) + extra
            write_text(ts_report, "# T\n\n" + three())
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 1 and "page changed since the test student read it" in out and "--post-cap" in out, out
            write_text(ts_report, "# T\n\n" + three(f"\nEDITED-AFTER-CAP {fp()}: Q1 stem fixed; re-audit CLEAR\n"))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert "page changed since the test student read it" not in out and "edited after the capped round 3" in out, out
            assert "recorded no stem hashes" in out and "reworded after round 3" not in out, out
            # f150: a stem reworded after the capped round fails until a stem read covers the new wording.
            stem_now = ts.stem_hashes(str(page))
            q1 = next(iter(stem_now))
            hashed = lambda h: three().replace("page-hash: " + "0" * 16 + "\n", "page-hash: " + "0" * 16 + f"\nstem-hash {q1}: {h}\n")
            write_text(ts_report, "# T\n\n" + hashed("f" * 16) + f"\nEDITED-AFTER-CAP {fp()}: Q1 stem fixed; re-audit CLEAR\n")
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 1 and "reworded after round 3" in out and f'--stem "{q1}"' in out, out
            write_text(ts_report, "# T\n\n" + hashed("f" * 16) + f"\nEDITED-AFTER-CAP {fp()}: Q1 stem fixed; re-audit CLEAR\n"
                       f"\nSTEM-READ {q1} {stem_now[q1]}: CLEAR\n")
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert "reworded after round 3" not in out and "recorded no stem hashes" not in out, out
            write_text(ts_report, "# T\n\n" + hashed(stem_now[q1]) + f"\nEDITED-AFTER-CAP {fp()}: E1 typo; re-audit CLEAR\n")
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert "reworded after round 3" not in out and "recorded no stem hashes" not in out, out
            # f158: a block changed after the round: the answer boxes after it are listed for a re-read (WARN) until
            # each has a stem read made on the page as it stands.
            page_was = page.read_text(encoding="utf-8")
            write_text(page, page_was.replace("<textarea", '<div class="box" data-explain="E1"><p>The gate keeps a fraction.</p></div><textarea', 1))
            assert page.read_text(encoding="utf-8") != page_was
            stem_now = ts.stem_hashes(str(page))
            bh = ts.block_hashes(str(page))
            b1 = next(iter(bh))
            blocked_ = lambda h, extra="": ("# T\n\n" + hashed(stem_now[q1]).replace(
                f"\nstem-hash {q1}:", f"\nblock-hash {b1}: {h}\nstem-hash {q1}:") + f"\nEDITED-AFTER-CAP {fp()}: {b1} reworded; re-audit CLEAR\n" + extra)
            write_text(ts_report, blocked_(bh[b1]))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert "re-read: block(s)" not in out, out
            write_text(ts_report, blocked_("e" * 16))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert f"WARN re-read: block(s) {b1} changed after round 3" in out and f'--stem "{q1}"' in out, out
            write_text(ts_report, blocked_("e" * 16, "".join(f"STEM-READ-AT {q} {fp()}\n" for q in stem_now)))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert "re-read: block(s)" not in out, out
            write_text(page, page_was)
            stem_now = ts.stem_hashes(str(page))
            # lea-12: held-out calibration only; dev-only, incomplete or stale-hash fails ready-check, while
            # empirically measured advisory failure types emit a loud WARN without failing calibration.
            write_text(ts_report, round_(fp(), 0))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 1 and "reader uncalibrated" in out and "not make the page 'prepared for owner use'" in out, out
            ts.record_calibration("astra", {c["file"]: (True, []) for c in ts.fixture_cases("dev")}, split="dev")
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 1 and "reader uncalibrated" in out and "held-out suite" in out, out
            held_files = [c["file"] for c in ts.fixture_cases("held-out")]
            ts.record_calibration("astra", {f: (True, []) for f in held_files[1:]}, split="held-out")
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 1 and "reader uncalibrated" in out and "incomplete" in out, out
            ts.record_calibration("astra", {f: (True, []) for f in held_files}, split="held-out")
            cal_path = Path(os.environ["LEARN_CALIBRATION"])
            cal_raw = json.loads(cal_path.read_text(encoding="utf-8"))
            cal_raw["sets"]["held-out"]["prompt"] = "0" * 16
            write_text(cal_path, json.dumps(cal_raw))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 1 and "reader uncalibrated" in out and "stale" in out, out
            ts.record_calibration("astra", {f: (True, []) for f in held_files}, split="held-out")
            write_text(ts_report, round_(fp(), 2, "\nOVERRULED Q1: the stem does give w.\n"))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 1 and "2 blocking objection(s), 1 overruled" in out and "reader uncalibrated" not in out and "ADVISORY" not in out, out
            # BLOCKING 0 is not enough on a page with a question box: the answers must be compared with the key.
            write_text(ts_report, round_(fp(), 0))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 1 and "no key excerpt 2026-11-12.key-excerpt.md" in out, out
            code, out = run("topic", "prep", "pfn", "--status", "ready")
            assert code != 0 and "not marked ready" in out, out
            write_text(rkey, "Q1: 0.72 per day; accept 0.7 to 0.75.\n")
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 1 and "no 'Checks:' line in (the key excerpt)" in out, out
            write_text(rkey, "Q1: 0.72 per day; accept 0.7 to 0.75.\nChecks: the per-day factor is a product term.\n")
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 1 and "has no key comparison" in out and "--compare" in out and "Checks:" not in out, out
            write_text(ts_report, round_(fp(), 0, comp("0" * 16, 0)))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 1 and "changed since the key comparison" in out, out
            kh = ts.key_hash(str(rkey))
            write_text(ts_report, round_(fp(), 0, comp(kh, 1)))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 1 and "1 question(s) BLOCKED, 0 overruled" in out, out
            write_text(ts_report, round_(fp(), 0, comp(kh, 1, "\nKEY-OVERRULED Q1: w = 0.9 is in the stem, line 3.\n")))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 0 and "1 BLOCKED question(s) overruled" in out, out
            write_text(ts_report, round_(fp(), 1, "\nOVERRULED Q1: the stem does give w.\n" + comp(kh, 0)))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 0 and "1 blocking objection(s) overruled" in out, out
            # The stem carries its own givens: a value the reader had to import fails, wherever else it is stated.
            write_text(ts_report, round_(fp(), 0, comp(kh, 0), imp=""))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 1 and "has no GIVEN (or IMPORTED-GIVENS) lines" in out, out
            write_text(ts_report, round_(fp(), 0, comp(kh, 0), q="Q7"))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 1 and "no GIVEN (or IMPORTED-GIVENS) line for 1 answer box(es) (Q1)" in out, out
            write_text(ts_report, round_(fp(), 0, comp(kh, 0), imp="initial state h_0 (E1a's trace)"))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 1 and "1 question(s) needed a value or condition their own stem does not state" in out, out
            write_text(ts_report, round_(fp(), 0, comp(kh, 0, "\nIMPORTED-OVERRULED Q1: the stem says h_0 = 0.\n"),
                                         imp="initial state h_0 (E1a's trace)"))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 0 and "1 imported given(s) overruled" in out, out
            # Where the work goes: a box whose work is decoding fails, and so does a round without the lines. An easy
            # box (EFFORT trivial) passes: "it's ok if you ask simple questions" (owner, 2026-11-15).
            write_text(ts_report, round_(fp(), 0, comp(kh, 0), eff=""))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 1 and "has no DECODE / EFFORT lines" in out, out
            for eff, dec in (("decoding", "none"), ("material", "which of two readings")):
                write_text(ts_report, round_(fp(), 0, comp(kh, 0), eff=eff, dec=dec))
                code, out = run("ready-check", "pfn", "--date", "2026-11-12")
                assert code == 1 and "1 question(s) cost more to decode than to answer" in out, (eff, dec, out)
            for eff, dec in (("trivial", "none"), ("material", "[same-answer] 'the state' is the day-40 state")):
                write_text(ts_report, round_(fp(), 0, comp(kh, 0), eff=eff, dec=dec))
                code, out = run("ready-check", "pfn", "--date", "2026-11-12")
                assert code == 0, (eff, dec, out)
            write_text(ts_report, round_(fp(), 0, comp(kh, 0, "\nDECODE-OVERRULED Q1: the stem names it.\n"), eff="decoding"))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 0 and "1 decoding verdict(s) overruled" in out, out
            write_text(ts_report, round_(fp(), 0, comp(kh, 0)))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 0 and "test student" not in out and "key comparison" not in out, out
            # f153: a box whose answering is mostly calculation fails unless the key marks the calculation as the
            # point; a round from before the ARITHMETIC line only warns.
            assert "has no ARITHMETIC lines" in out, out
            write_text(ts_report, round_(fp(), 0, "ARITHMETIC Q1: no\n" + comp(kh, 0)))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 0 and "ARITHMETIC" not in out and "mostly calculation" not in out and "ADVISORY" not in out, out
            # lea-12: measured held-out with 1 advisory type (missed planted defect or false-blocked control) and all 5
            # failing: ready-check passes calibration with loud WARN naming advisory type(s), never FAIL uncalibrated;
            # concrete page DEMONSTRATED findings still FAIL as normal.
            ts.record_calibration("astra", {"held-07.html": (False, ["MISS"])}, split="held-out")
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 0 and "WARN reader ADVISORY for wrong" in out and "reader uncalibrated" not in out, out
            ts.record_calibration("astra", {"held-07.html": (True, []), "held-06.html": (False, ["MISS"])}, split="held-out")
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 0 and "WARN reader ADVISORY for decoding" in out and "reader uncalibrated" not in out, out
            ts.record_calibration("astra", {f: (False, ["MISS"]) for f in held_files}, split="held-out")
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 0 and "WARN reader ADVISORY for unsupported_given, shortcut, decoding, wrong, giveaway" in out and "No type is calibrated" in out, out
            write_text(ts_report, round_(fp(), 1, "ARITHMETIC Q1: no\n" + comp(kh, 0)))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 1 and "1 blocking objection(s), 0 overruled" in out and "WARN reader ADVISORY" in out, out
            ts.record_calibration("astra", {f: (True, []) for f in held_files}, split="held-out")
            write_text(ts_report, round_(fp(), 0, "ARITHMETIC Q1: no\n" + comp(kh, 0)))
            write_text(ts_report, round_(fp(), 0, "ARITHMETIC Q1: yes a 40th root, a logit, two linear equations\n" + comp(kh, 0)))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 1 and "answering 1 question(s) is mostly calculation" in out and "a 40th root" in out, out
            key_was = rkey.read_text(encoding="utf-8")
            write_text(rkey, key_was + "\nCALCULATION-IS-THE-POINT Q1: sizing a gate bias by hand\n")
            write_text(ts_report, round_(fp(), 0, "ARITHMETIC Q1: yes a 40th root, a logit, two linear equations\n"
                                         + comp(ts.key_hash(str(rkey)), 0)))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 0 and "the key marks the calculation as the point" in out, out
            write_text(rkey, key_was)
            # f155, f156: judged on a page that holds an explanation block (the page above holds only a question).
            alt = d / "page" / "pfn-parts.html"
            write_text(alt, '<section><h2>Part 1</h2><div class="box" data-explain="E1"><p>A gate.</p></div>'
                            '<div class="box q"><textarea data-q="Q1"></textarea></div></section>')
            afp, day_ = ts.fingerprint(str(alt)), dt.date(2026, 11, 12)
            finds = lambda: " | ".join(f"{a_}: {b_}" for a_, b_ in test_student_findings(st, "pfn", day_, alt))
            clean = "ARITHMETIC Q1: no\nPURPOSE Part 1: what a gate adds to a fixed fraction\nOFF-TOPIC Part 1: none\n"
            write_text(ts_report, round_(afp, 0, "ARITHMETIC Q1: no\n" + comp(kh, 0)))
            assert "has no PURPOSE lines" in finds(), finds()
            write_text(ts_report, round_(afp, 0, clean + comp(kh, 0)))
            assert "PURPOSE" not in finds() and "open without saying" not in finds(), finds()
            bad_part = ("ARITHMETIC Q1: no\nPURPOSE Part 1: none (opens on a worked example)\n"
                        "OFF-TOPIC Part 1: three practice notes; fold them away\n")
            write_text(ts_report, round_(afp, 0, bad_part + comp(kh, 0)))
            assert ("FAIL: test student: 1 part(s) open without saying what they settle, 1 piece(s) of content off"
                    in finds()), finds()
            write_text(ts_report, round_(afp, 0, bad_part + comp(kh, 0, "\nPART-OVERRULED Part 1: the opening line states it.\n"
                                                               "PART-OVERRULED Part 1: the notes are in a fold.\n")))
            assert "WARN: test student: 2 part verdict(s) overruled" in finds(), finds()
            # f158: a round in the typed format. Only a demonstrated finding blocks, and only until it is overruled
            # with a reason; the three questions must each be answered; no ARITHMETIC or PURPOSE lines are asked for.
            typed_ = lambda dem, extra="": (
                f"# T\n\n## Test student round 1 (astra, 2026-12-10)\n\npage-hash: {afp}\n\nblock-hash E1: "
                f"{ts.block_hashes(str(alt))['E1']}\n\n### Report\n\nDECODE Q1: none\nEFFORT Q1: material\n"
                "ARITHMETIC Q1: no\nGIVEN Q1: the keep fraction 0.9 [stem]\nUNSUPPORTED: none found\nWEAKEST-PART: none found\n"
                "FINDING SHORTCUT [DEMONSTRATED] Q1: the line above the box is the answer.\n"
                "REPLAY: copy 'the gate keeps a fraction' from the block above into the box: full credit.\n"
                "FINDING OTHER [OPINION] Part 1: the list is padded.\n"
                f"BLOCKING: 1\n\nIMPORTED: 0\nDECODE-BLOCKED: 0\nDEMONSTRATED: {dem}\nOPINION: 1\n{extra}" + comp(kh, 0))
            write_text(ts_report, typed_(1))
            assert "FAIL: test student: 1 demonstrated finding(s), 0 overruled" in finds() and "REPLAY line" in finds(), finds()
            assert "ARITHMETIC" not in finds() and "PURPOSE" not in finds() and "IMPORTED-GIVENS" not in finds(), finds()
            write_text(ts_report, typed_(0).replace("ARITHMETIC Q1: no", "ARITHMETIC Q1: yes a 40th root and a logit"))
            assert "mostly calculation" in finds(), finds()   # f153 holds for typed rounds too
            write_text(ts_report, typed_(1, "OVERRULED Q1: the block states the mechanism; the box asks which of two cases it excludes.\n"))
            assert "demonstrated finding(s)" not in finds() and "1 blocking objection(s) overruled" in finds(), finds()
            write_text(ts_report, typed_(0))
            assert "WARN: test student: 1 opinion finding(s)" in finds() and "FAIL: test student" not in finds(), finds()
            write_text(ts_report, typed_(0, "QUESTIONS-MISSING: SHORTCUT\n"))
            assert "FAIL: the reader did not answer SHORTCUT" in finds(), finds()
            # f159: an open box without hints in the key fails prep-check; hints the reader has not passed fail
            # ready-check.
            hk = find_key(st, "pfn", day_)
            hk_was = hk.read_text(encoding="utf-8")
            pf = lambda: " | ".join(f"{a_}: {b_}" for a_, b_ in prep_findings(st, "pfn", day_, str(alt))[0])
            assert 'hints: no hints prepared for "Q1"' in pf(), pf()
            write_text(hk, hk_was + "\nHINTS Q1:\n1. Look at one step.\n2. Which fraction is kept?\n")
            assert "no hints prepared" not in pf() and "pfn-parts.hints.json is missing" in pf(), pf()
            write_text(Path(ts.hints_file(str(alt))), json.dumps(ts.page_hints(str(alt), str(hk))))
            assert "hints:" not in pf(), pf()
            # f158: the key is written before the page. A key dated before the step warns; one with a DESIGN block
            # fails on what it lacks.
            assert "WARN: design: the key predates the design step" in pf() and "FAIL: design" not in pf(), pf()
            write_text(hk, hk.read_text(encoding="utf-8") + "\nDESIGN:\n- EXIT: Q1: the leak is halved\n")
            assert "FAIL: design: DESIGN has no 'KNOWN" in pf() and "no SOURCE for explanation block(s) E1" in pf(), pf()
            assert 'FAIL: design: the exit item "Q1" is not solved in the key' in pf(), pf()
            write_text(hk, hk.read_text(encoding="utf-8") + "- KNOWN: nothing on record; the page supplies the leaky unit\n"
                       "- SOURCE E1: bridge: the paper gives no worked decay\n\n## Q1\nAnswer: 0.2\n"
                       "MISTAKE: the leak adds to the weight of the old state => 0.9\nCONCLUSION: the kept share multiplies.\n")
            assert "design:" not in pf(), pf()
            # Pilot design, 2026-12-12: a KNOWN line that quotes the log is judged by the key comparison on the same
            # claim and one minimal evidence line (the excerpt's `## KNOWN` section); no new round, no overrule. The
            # help the tutor gave is often in a child bullet of the entry, and it counts.
            logp, hk_design, rkey_was = d / "log.md", hk.read_text(encoding="utf-8"), rkey.read_text(encoding="utf-8")
            log_was = logp.read_text(encoding="utf-8")
            write_text(logp, log_was + "\n### 2026-11-10 gates and leaks\n\n- Q3: the owner multiplied, with an "
                       "arithmetic slip in the last line\n  - the tutor named the kept fraction first\n- next item: blank\n")
            claim = "multiplies a kept fraction once it is named"
            known_ = lambda q: hk_design.replace("- KNOWN: nothing on record; the page supplies the leaky unit",
                                                 f'- KNOWN: {claim} (log.md: "{q}")')
            write_text(hk, known_("an arithmetic slip in the last line"))
            assert "design:" not in pf(), pf()
            write_text(ts_report, round_(afp, 0, clean + comp(kh, 0)))
            assert "no '## KNOWN' section" in finds(), finds()
            entry = "Q3: the owner multiplied, with an arithmetic slip in the last line"
            ev = "Evidence: task: Q3, the product of two kept fractions; did: " + entry
            for section, why in (
                    (f"{entry}\n  - the tutor named the kept fraction first\n", "only its Claim and Evidence lines"),
                    (f"Claim: multiplies any fraction\n{ev}; help: the tutor named it\n", "is not the key's DESIGN KNOWN"),
                    (f"Claim: {claim}\n{ev}; help: none\n", "records help (\"tutor\")"),
                    (f"Claim: {claim}\nEvidence: task: Q3; did: it; help: the tutor named it\n", "quoted words")):
                write_text(rkey, rkey_was + "\n## KNOWN\n\n" + section)
                assert why in finds() and "FAIL: KNOWN" in finds(), (why, finds())
            write_text(rkey, rkey_was + f"\n## KNOWN\n\nClaim: {claim}.\n{ev}; help: the tutor named the kept fraction\n")
            assert "FAIL: KNOWN (" not in finds(), finds()
            kh2 = ts.key_hash(str(rkey))
            write_text(ts_report, round_(afp, 0, clean + comp(kh2, 0)))
            assert "no KNOWN-CHECK line for the KNOWN claim" in finds(), finds()
            sup = "KNOWN-CHECK: SUPPORTED the multiplication is the owner's; the page names the fraction\n"
            unsup = "KNOWN-CHECK: UNSUPPORTED the tutor named the fraction; the attempt shows only the multiplication\n"
            write_text(ts_report, round_(afp, 0, clean + comp(kh2, 0, sup + unsup)))
            assert "2 KNOWN-CHECK lines" in finds(), finds()
            write_text(ts_report, round_(afp, 0, clean + comp(kh2, 0, unsup + "KNOWN-OVERRULED: the page supplies the "
                                                                       "fraction; only the multiplication is assumed\n")))
            assert "FAIL: KNOWN-CHECK UNSUPPORTED" in finds(), finds()  # no overrule shortcut
            write_text(ts_report, round_(afp, 0, clean + comp(kh2, 0, sup)))
            assert "KNOWN" not in finds(), finds()
            # One matcher: a heading, two entries or an ambiguous quote fail in prep-check and ready-check alike.
            for q, why in (("2026-11-10 gates and leaks", "quotes a log heading"),
                           ("kept fraction first next item", "run across two log entries")):
                write_text(hk, known_(q))
                assert why in pf() and why in finds(), (q, pf(), finds())
            write_text(logp, logp.read_text(encoding="utf-8") + "- Q4: again an arithmetic slip in the last line\n")
            write_text(hk, known_("an arithmetic slip in the last line"))
            assert "found in 2 log entries" in pf() and "found in 2 log entries" in finds(), pf()
            write_text(hk, hk_design)
            write_text(rkey, rkey_was)
            write_text(logp, log_was)
            write_text(ts_report, round_(afp, 0, clean + comp(kh, 0)))
            assert "Q1: hints not read by the reader" in finds() and "--hints --key" in finds(), finds()
            hh = ts.hints_hash(str(alt), "Q1", ["Look at one step.", "Which fraction is kept?"])
            write_text(ts_report, round_(afp, 0, clean + f"\nHINTS-READ Q1 {hh}: BLOCKED hint 2 gives the answer away: it names it\n" + comp(kh, 0)))
            assert "hints (" in finds() and "hint 2 gives the answer away" in finds(), finds()
            write_text(ts_report, round_(afp, 0, clean + f"\nHINTS-READ Q1 {hh}: OK\n" + comp(kh, 0)))
            assert "hints (" not in finds(), finds()
            write_text(hk, hk_was)
            Path(ts.hints_file(str(alt))).unlink()
            # f156: a key that names a source passage makes ready-check ask for the comparison with it.
            write_text(d / "sources" / "book.txt",
                       "Which pieces are necessary? " + "The unit has an update gate and a reset gate. " * 8 + "\n")
            tkey = find_key(st, "pfn", day_)
            tkey_was = tkey.read_text(encoding="utf-8")
            write_text(tkey, tkey_was + "\nSOURCE-PASSAGE E1: sources/book.txt lines 1-1\n")
            write_text(ts_report, round_(afp, 0, clean + comp(kh, 0)))
            assert "not compared with its source" in finds() and "--source --key" in finds(), finds()
            sst = ts.source_state(str(alt), str(tkey), "")
            for verdict, want in (("LOST 0, HARDER no", ""), ("LOST 2, HARDER no", "2 thing(s) the passage says"),
                                  ("LOST 0, HARDER yes", "harder to follow than the passage")):
                write_text(ts_report, round_(afp, 0, clean + f"\nSOURCE-COMPARED E1 {sst[0]['hash']}: {verdict}\n" + comp(kh, 0)))
                assert (want in finds()) if want else ("source passage" not in finds()), (verdict, finds())
            write_text(tkey, tkey_was)
            alt.unlink()
            write_text(ts_report, round_(fp(), 0, "ARITHMETIC Q1: no\n" + comp(kh, 0)))
            code, out = run("topic", "prep", "pfn", "--status", "ready", "--note", "n")
            prep = booked(st, st.topic("pfn"))[0]["prep"]
            assert code == 0 and prep["gate"].startswith("ready-check passed") and prep["gate_version"] == GATE_VERSION, out
            code, out = run("status")
            assert "prep-check: ok" in out and "session-start checklist" in out and "Glossary before reading" in out, out
            assert "prepared for owner use (not owner-accepted)" in out and "NOT PREPARED" not in out, out
            # A session marked ready under an earlier gate shows as not prepared, with the command to run.
            meta = st.topic("pfn")
            del meta["sessions"][0]["prep"]["gate_version"]
            st.save_topic(meta)
            code, out = run("status")
            assert "marked ready under an EARLIER gate" in out and "NOT PREPARED under the current gate" in out, out
            assert "learn.py ready-check pfn --date 2026-11-12" in out, out
            # Override is recorded and shown.
            ts_report.unlink()
            code, out = run("topic", "prep", "pfn", "--status", "ready", "--override", "astra down")
            assert code == 0 and "override: astra down" in run("status")[1]
            # An explanation-only page (Ask boxes, no question box) needs the reader's round but no key comparison.
            block = lambda bid, body: (f'<div class="box" data-explain="{bid}"><p>{body}</p></div>'
                                       f'<div class="box ask"><textarea data-q="Ask: {bid}"></textarea></div>')
            write_text(page, block("S1", "one") + block("S9", "nine"))
            rkey.unlink()
            write_text(ts_report, round_(fp(), 0))
            code, out = run("ready-check", "pfn", "--date", "2026-11-12")
            assert code == 0, out
            # The gate is the same for every topic type: a practical page with static questions is not exempt.
            run("topic", "new", "piano", "--type", "practical", "--goal", "g")
            run("topic", "next", "piano", "--date", "2026-11-12", "--minutes", "30", "--task", "t")
            pd_ = st.topics_dir / "piano"
            write_text(pd_ / "prep" / "2026-11-12.tutor-only.md", "# key\n## Plan\n- x\n## Likely mistakes\n- x\n"
                       "## Exit\nq\n## 10-minute version\nx\n")
            write_text(pd_ / "page" / "piano.html", '<div class="box q"><textarea data-q="P1" data-no-hint></textarea></div>')
            code, out = run("ready-check", "piano", "--date", "2026-11-12")
            assert code == 1 and "no test-student report" in out, out
            # A page whose items come only from its database: nothing static to read. Not a FAIL; the gap is said.
            write_text(pd_ / "page" / "piano.html", "<div id='app'></div><script>var t = '<textarea data-q=\"x\">';</script>")
            code, out = run("ready-check", "piano", "--date", "2026-11-12")
            assert code == 0 and "the independent reader cannot read them" in out, out
            # A practical page whose static boxes are all live recollection/roleplay/retake/log boxes owes no blind solver.
            write_text(pd_ / "page" / "piano.html",
                       '<div class="box q"><textarea data-q="take1" data-kind="retake"></textarea></div>')
            code, out = run("ready-check", "piano", "--date", "2026-11-12")
            assert code == 0 and "live practical recollection/roleplay/retake/log boxes" in out, out
            # lea-14: per-session "page" in meta.json beats a newer .html in page/, --page overrides it, and the
            # fallback scan ignores prep/ and held/ subdirectories.
            run("topic", "new", "sn", "--type", "concept", "--goal", "g")
            run("topic", "next", "sn", "--date", "2026-11-12", "--minutes", "45", "--task", "s3")
            run("review", "add", "--topic", "sn", "--prompt", "p", "--criterion", "c", at=dt.datetime(2026, 11, 8, 20))
            sn_rid = read_jsonl(st.reviews_path)[-1]["id"]
            snd = st.topics_dir / "sn"
            write_text(snd / "prep" / "2026-11-12.tutor-only.md",
                       f"# key\nReviews: {sn_rid}\n## Plan\n- x\n## Glossary\n- t\n## Likely mistakes\n- x\n"
                       "## Exit\nq\n## 10-minute version\nx\n")
            s3_p = snd / "page" / "s3.html"
            side_p = snd / "page" / "side-talk.html"
            write_text(s3_p, f'<div class="box q"><textarea data-q="Review {sn_rid}" data-no-hint></textarea></div>')
            write_text(side_p, '<div class="box q"><textarea data-q="Q1" data-no-hint></textarea></div>')
            scratch_p = snd / "prep" / "scratch.html"
            held_p = snd / "page" / "held" / "old.html"
            write_text(scratch_p, '<p>scratch</p>')
            write_text(held_p, '<p>held</p>')
            t0 = s3_p.stat().st_mtime
            os.utime(side_p, (t0 + 100, t0 + 100))
            os.utime(scratch_p, (t0 + 200, t0 + 200))
            os.utime(held_p, (t0 + 300, t0 + 300))
            # Fallback ignores prep/ and page/held/ and picks side-talk.html (newest real page).
            assert find_page(st, "sn", st.topic("sn")) == side_p
            code, out = run("prep-check", "sn", "2026-11-12")
            assert code == 1 and f"{sn_rid} is selected but has no answer box" in out, out
            # Pinning "page": "page/s3.html" via `topic prep --page` fixes prep-check, status and ready-check without --page or --date.
            run("topic", "prep", "sn", "--status", "blocked", "--note", "binding page", "--page", "page/s3.html")
            code, out = run("prep-check", "sn")
            assert code == 0 and "s3.html" in out, out
            code, out = run("status", "--topic", "sn")
            assert code == 0 and "prep-check: ok" in out, out
            code, out = run("ready-check", "sn", "--date", "2026-11-12")
            assert "s3.html" in out and f"{sn_rid} is selected but has no answer box" not in out, out
            # Bare filename resolves under page/, and --page still overrides session["page"].
            run("topic", "prep", "sn", "--status", "blocked", "--note", "bare filename", "--page", "s3.html")
            sn_meta = st.topic("sn")
            assert find_page(st, "sn", sn_meta, None, sn_meta["sessions"][0]) == s3_p
            code, out = run("prep-check", "sn", "2026-11-12", "--page", str(side_p))
            assert code == 1 and "side-talk.html" in out and f"{sn_rid} is selected but has no answer box" in out, out
            # stamp is retired and says so.
            code, out = run("stamp", "pfn", "--date", "2026-11-12")
            assert code == 0 and "retired" in out, out
    finally:
        RUN_PAGE_SCRIPTS = saved
        if saved_cal is None:
            os.environ.pop("LEARN_CALIBRATION", None)
        else:
            os.environ["LEARN_CALIBRATION"] = saved_cal
    selftest_formats(p)


def selftest_pilot(p: argparse.ArgumentParser) -> None:
    """Acceptance replays of the pilot design (2026-12-12), on disposable state: run-date selection and a stale
    booking, real boxes, omitted and invented selections, the review cap, duplicate Submit, retry, ungraded and
    corrected grades, an unanswered item, a miss on one word, combined-item supersession, the baseline draw with an
    unavailable microphone, the retired reading brief, and record snapshots compared before and after."""
    global RUN_PAGE_SCRIPTS, REVIEWS_LOCK_WAIT
    saved, RUN_PAGE_SCRIPTS = RUN_PAGE_SCRIPTS, False
    saved_cal, saved_wait = os.environ.get("LEARN_CALIBRATION"), REVIEWS_LOCK_WAIT
    try:
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["LEARN_CALIBRATION"] = str(Path(tmp) / "calibration.json")
            st = State(Path(tmp))
            run = lambda *a, at=dt.datetime(2026, 12, 1, 7, 0): _capture(st, p, at, *a)
            d13 = dt.datetime(2026, 12, 13, 9, 0)
            run("init")
            run("topic", "new", "dutch", "--type", "practical", "--goal", "A2")
            d = st.topics_dir / "dutch"
            words = [("a leak", "lek"), ("the delivery", "levering"), ("the stairs", "trap"), ("the roof", "dak"),
                     ("the rent", "huur"), ("the landlord", "verhuurder"), ("the lease", "huurcontract")]
            for en, nl in words:
                code, out = run("review", "add", "--topic", "dutch", "--kind", "vocab", "--criterion", "c",
                                "--prompt", f"Wat is het woord voor '{en}'?", "--target", nl)
                assert code == 0 and "note:" not in out, out
            for g in ("Complete the gap: ik ___ (moeten) bellen", "Complete the gap: we ___ (gaan) verhuizen"):
                assert run("review", "add", "--topic", "dutch", "--kind", "pattern", "--prompt", g, "--criterion", "c")[0] == 0
            dues = {"r001": "2026-12-05", "r002": "2026-12-06", "r003": "2026-12-07", "r004": "2026-12-08",
                    "r005": "2026-12-08", "r006": "2026-12-09", "r007": "2026-12-20", "r008": "2026-12-04",
                    "r009": "2026-12-13"}
            rows = read_jsonl(st.reviews_path)
            for r in rows:
                r["due"] = dues[r["id"]]
                if r["id"] == "r005":  # a prior miss: first among the words due that day
                    r["history"] = [{"date": "2026-12-03", "result": "fail", "grade": "again", "elapsed_days": 0,
                                     "interval": 2, "note": ""}]
            write_jsonl(st.reviews_path, rows)
            snap = lambda: {r["id"]: json.dumps(r, sort_keys=True) for r in read_jsonl(st.reviews_path)}
            row = lambda rid: next(r for r in read_jsonl(st.reviews_path) if r["id"] == rid)
            start = snap()

            # The order and the 9-minute budget: due words first, oldest first, a prior miss first on a tie, space
            # kept for the oldest pattern; the rest of the queue keeps its dates.
            code, out = run("review", "list", "--due", "--topic", "dutch", "--date", "2026-12-13", "--budget", "9")
            assert "Reviews: r001, r002, r003, r005, r008   (9 of 9 min; 3 keep their dates)" in out, out
            assert re.search(r"select r005 .*\[missed last time\]", out) and "queue  r004" in out and "r007" not in out, out
            assert out.index("select r005") < out.index("queue  r004"), out

            # A key prepared for 12-12 with a real box per selected item; the ledger allows 9 minutes per 30.
            write_text(d / "coverage.md",
                       "# ledger\nUpdated: 2026-12-01\nApplies-from: 2027-06-01\nReview-minutes: 9\n"
                       "Baseline-from: 2026-12-13\nBaseline-blocked: `baseline-speak` (no agreed recording method)\n\n"
                       "| id | kind | every | last | n | line |\n| --- | --- | --- | --- | --- | --- |\n"
                       "| `listen-video` | outcome | 2 | never | 0 | a video |\n"
                       "| `baseline-listen` | baseline | - | never | 0 | timed listening sample |\n"
                       "| `baseline-read` | baseline | - | never | 0 | timed reading sample |\n"
                       "| `baseline-write` | baseline | - | never | 0 | timed writing sample |\n"
                       "| `baseline-speak` | baseline | - | never | 0 | timed speaking sample |\n")
            run("topic", "next", "dutch", "--date", "2026-12-12", "--minutes", "30", "--task", "t")
            box = lambda q: f'<div class="box q"><textarea data-q="{q}" data-no-hint></textarea></div>\n'
            page = d / "page" / "dutch.html"
            sel = ["r001", "r002", "r003", "r005", "r008"]
            write_text(page, box("Q1") + "".join(box(f"Review {i}") for i in sel) + "<p>r004 waits.</p>\n")
            key = d / "prep" / "2026-12-12.tutor-only.md"
            tail = "## Plan\n- x\n## Likely mistakes\n- x\n## Exit\nq\n## 10-minute version\nQ1\nFormat: situation\n"
            good = "# key (30 min)\nReviews: " + ", ".join(sel) + "\n" + tail
            write_text(key, good)
            pc = lambda *extra, at=dt.datetime(2026, 12, 12, 7, 0): run("prep-check", "dutch", "2026-12-12", *extra, at=at)
            code, out = pc()
            assert code == 0 and "2 due item(s) not selected keep their due dates (oldest 2026-12-08): r004, r006" in out, out
            # Omitted: a box whose item is not in the Reviews line. Invented: an id not due, or not an item at all.
            write_text(key, good.replace(", r005", ""))
            code, out = pc()
            assert code == 1 and "r005 has an answer box but is due but not in the Reviews line" in out, out
            write_text(key, good.replace("r008", "r008, r007, r099"))
            code, out = pc()
            assert "r007 is in the Reviews line but is not due until 2026-12-20" in out, out
            assert "r099 is in the Reviews line but is not a dutch review item" in out, out
            # Selected without a box of its own (the page's prose mention is no box), and over the cap.
            write_text(key, good.replace("r008", "r008, r004"))
            code, out = pc()
            assert "r004 is selected but has no answer box of its own" in out, out
            assert "need 10.5 min" in out and "over the 9 min the ledger allows" in out, out
            write_text(key, good.replace("r008", "r008, r004") + "Review-cap-skip: the owner asked for more reviews\n")
            assert "over the 9 min" not in pc()[1]
            write_text(key, good)

            # Stale booking: the session runs on 12-13, after r001 was answered in chat on the 12th. The check on the
            # run date sees the queue as it is that day.
            assert run("review", "result", "r001", "pass", at=dt.datetime(2026, 12, 12, 20))[0] == 0
            code, out = pc("--run-date", "2026-12-13", at=d13)
            assert code == 1 and "booked for 2026-12-12, checked against the queue on the run date 2026-12-13" in out, out
            assert re.search(r"r001 is in the Reviews line but is not due until 2026-12-\d\d \(run date 2026-12-13\)", out), out
            assert "3 due item(s) not selected keep their due dates" in out and "r009" in out, out  # r009 came due
            code, out = run("status", at=d13)
            assert "stale booking: prepared for 2026-12-12; its reviews are checked against the queue on 2026-12-13" in out, out
            assert "prep-check: 1 FAIL - r001 is in the Reviews line" in out, out
            assert "queue: 7 due (oldest since 2026-12-04; 5 words, 2 other; 13.5 planned min)" in out, out
            assert "baseline samples: done none; missing baseline-listen, baseline-read, baseline-write; outstanding, " \
                   "blocked: baseline-speak (no agreed recording method)" in out, out
            # The tutor reselects for the run date: r001 out, the box goes too; the rest of the key stands.
            write_text(page, page.read_text(encoding="utf-8").replace(box("Review r001"), ""))
            write_text(key, good.replace("r001, ", ""))
            code, out = pc("--run-date", "2026-12-13", at=d13)
            assert code == 0, out
            start["r001"] = snap()["r001"]

            # Grades on 12-13. Duplicate Submit: the second grade is refused and the record does not move.
            g = lambda *a: run("review", *a, at=d13)
            assert g("result", "r002", "pass")[0] == 0
            after_first = snap()
            code, out = g("result", "r002", "pass")
            assert code != 0 and "already recorded (good)" in out and snap() == after_first, out
            # A retry after reteaching is history only: the first attempt stands and the date does not move.
            code, out = g("result", "r002", "fail", "--retry")
            assert code == 0 and row("r002")["due"] == json.loads(after_first["r002"])["due"], out
            assert [h.get("retry", False) for h in row("r002")["history"]] == [False, True]
            assert g("result", "r002", "pass", "--retry", "--correct", "x")[0] != 0
            # A hint requested before attempting is help: `again` on r003 only; the other words are untouched.
            assert g("result", "r003", "again", "--note", "hint requested before attempting")[0] == 0
            # An avoided target is not graded; the item keeps its date. Asking twice is a no-op.
            code, out = g("ungraded", "r005", "--why", "avoided the target in acceptable free production")
            assert code == 0 and row("r005")["due"] == "2026-12-08", out
            assert "already ungraded today" in g("ungraded", "r005", "--why", "again")[1]
            assert g("result", "r005", "pass")[0] != 0  # a later Submit does not grade it
            # A grade found wrong the same day: --correct replaces it from the saved schedule.
            r003_before = json.loads(start["r003"])
            code, out = g("result", "r003", "hard", "--correct", "the hint was for another box")
            want = dict(r003_before)
            fsrs_review(want, "hard", d13.date())
            got = row("r003")
            assert code == 0 and all(got[k] == want[k] for k in SCHEDULE_FIELDS if k in want), (got, want)
            assert [h.get("voided") for h in got["history"]] == ["the hint was for another box", None], got
            assert got["history"][-1]["corrects"] == "the hint was for another box"
            # A delivery failure found after grading: ungraded undoes today's grade; the record keeps it, voided.
            code, out = g("ungraded", "r002", "--why", "the verdict never reached the page")
            r2, r2_start = row("r002"), json.loads(start["r002"])
            assert code == 0 and "today's good undone" in out, out
            assert all(r2.get(k) == r2_start.get(k) for k in SCHEDULE_FIELDS), r2
            assert len(r2["history"]) == 3 and r2["history"][0]["voided"] and r2["history"][-1]["ungraded"], r2
            # The unanswered r008 and every item not touched keep their records exactly.
            now_ = snap()
            for rid in ("r004", "r006", "r007", "r008", "r009"):
                assert now_[rid] == start[rid], rid

            # A combined item: superseded with its history, parts scheduled fresh (no interval copied).
            code, out = run("review", "add", "--topic", "dutch", "--kind", "vocab", "--criterion", "c",
                            "--prompt", "Vul in: 'Kunt u een ___ ___?' (send a repair person)", "--target", "monteur, sturen", at=d13)
            assert code != 0 and "one target per item" in out, out
            # More than one block is due (13.5 planned min over the 9-min cap): no item for work that succeeded.
            code, out = g("add", "--topic", "dutch", "--kind", "vocab", "--criterion", "c", "--prompt",
                          "Wat is het woord voor 'the hall'?", "--target", "gang")
            assert code != 0 and "over one 9-min block" in out and "--error" in out, out
            combo = run("review", "add", "--topic", "dutch", "--kind", "vocab", "--criterion", "c", "--prompt",
                        "Vul in: 'Kunt u een ___ ___?' (send a repair person)", "--target", "monteur", "--error",
                        "both words missed", at=d13)[1].split()[0]
            assert g("edit", combo, "--target", "monteur, sturen")[0] != 0  # edit adds no second word
            rows = read_jsonl(st.reviews_path)
            c = next(r for r in rows if r["id"] == combo)
            c.update(state="review", stability=20.0, difficulty=5.0, last_review="2026-11-20", interval=23,  # a
                     due="2026-12-13", reps=3, history=[{"date": "2026-11-20", "grade": "good"}],  # legacy row
                     target="monteur, sturen")
            write_jsonl(st.reviews_path, rows)
            assert g("add", "--topic", "dutch", "--kind", "vocab", "--criterion", "c", "--prompt",
                     "Wat is het woord voor 'the repair person'?", "--target", "monteur", "--supersedes", combo)[0] != 0
            code, out = g("supersede", combo, "--why", "two words in one card")
            c = row(combo)
            assert code == 0 and c["status"] == "superseded" and c["due"] is None and c["stability"] == 20.0, c
            assert c["superseded"] == {"date": "2026-12-13", "why": "two words in one card", "status": "active",
                                       "due": "2026-12-13"} and c["history"] == [{"date": "2026-11-20", "grade": "good"}]
            assert g("result", combo, "pass")[0] != 0 and combo not in g("list", "--due", "--topic", "dutch")[1]
            code, out = g("add", "--topic", "dutch", "--kind", "vocab", "--criterion", "c", "--prompt",
                          "Wat is het woord voor 'the repair person'?", "--target", "monteur", "--supersedes", combo)
            part = row(out.split()[0])
            assert code == 0 and part["supersedes"] == combo and part["stability"] is None and part["interval"] is None, part
            assert part["due"] == "2026-12-16" and part["state"] == "new", part

            # The baseline draw: from Baseline-from, without replacement among the feasible missing rows; a blocked
            # row stays outstanding; a draw that cannot run (no microphone) is redrawn without it.
            code, out = run("coverage", "dutch", "--pick", "--date", "2026-12-12")
            assert code == 0 and "baseline sample" not in out, out  # before Baseline-from: the ordinary draw
            code, out = run("coverage", "dutch", "--pick", "--date", "2026-12-13")
            first_ = pick_for(st, "dutch", dt.date(2026, 12, 13))
            assert code == 0 and "baseline sample, drawn without replacement" in out, out
            assert first_["picked"] in ("baseline-listen", "baseline-read", "baseline-write"), first_
            assert "still outstanding, blocked: baseline-speak" in out, out
            code, out = run("coverage", "dutch", "--pick", "--date", "2026-12-13", "--repick", "no microphone today")
            second = pick_for(st, "dutch", dt.date(2026, 12, 13))
            assert second["picked"] != first_["picked"] and first_["picked"] not in {x["id"] for x in second["pool"]}, second
            code, out = run("coverage", "dutch", "--done", "baseline-speak", "--evidence", "typed", "--date", "2026-12-13", at=d13)
            assert code != 0 and "a typed answer does not close a speaking sample" in out, out
            code, out = run("coverage", "dutch", "--done", second["picked"], "--date", "2026-12-13", at=d13)
            assert code != 0 and "--evidence" in out, out
            # Not attempted, a blank, a future day or a day before its draw: nothing is recorded.
            for ev_, day_ in (("not attempted: no microphone", "2026-12-13"), ("ok", "2026-12-13"),
                              ("first answers kept in log.md", "2026-12-14"), ("first answers kept in log.md", "2026-12-12")):
                code, out = run("coverage", "dutch", "--done", second["picked"], "--date", day_, "--evidence", ev_, at=d13)
                assert code != 0, (ev_, day_, out)
            assert "before its draw (2026-12-13)" in out and read_coverage(st, "dutch")["updated"] == dt.date(2026, 12, 1), out
            ev = "log.md 2026-12-13: first answers verbatim, 12 min timed, no help, page dutch.html"
            code, out = run("coverage", "dutch", "--done", second["picked"], "--date", "2026-12-13", "--evidence", ev, at=d13)
            text = (d / "coverage.md").read_text(encoding="utf-8")
            assert code == 0 and f"## Baseline samples\n\n- 2026-12-13 `{second['picked']}`: {ev}\n" in text, text
            done_ = {r["id"]: r for r in read_coverage(st, "dutch")["rows"]}[second["picked"]]
            assert done_["last"] == dt.date(2026, 12, 13) and done_["n"] == 1, done_
            code, out = run("coverage", "dutch", "--done", second["picked"], "--date", "2026-12-15", "--evidence", ev,
                            at=dt.datetime(2026, 12, 15, 9))
            assert code != 0 and "already has its initial sample (2026-12-13)" in out, out  # never overwritten
            run("coverage", "dutch", "--pick", "--date", "2026-12-15")
            third = pick_for(st, "dutch", dt.date(2026, 12, 15))
            # Every feasible sample drawn for a day and none could run: no fall-through to the ordinary rotation.
            for _ in range(2):
                assert run("coverage", "dutch", "--pick", "--date", "2026-12-16", *(["--repick", "no audio"] if _ else []))[0] == 0
            code, out = run("coverage", "dutch", "--pick", "--date", "2026-12-16", "--repick", "no audio again")
            assert code != 0 and "every feasible baseline sample was drawn for 2026-12-16" in out, out
            assert pick_for(st, "dutch", dt.date(2026, 12, 16))["baseline"], read_picks(st, "dutch")
            # A key built on a baseline draw needs no theme (official practice material); any other draw still does.
            cov_p = d / "coverage.md"
            ledger_was = cov_p.read_text(encoding="utf-8")
            write_text(cov_p, ledger_was.replace("Applies-from: 2027-06-01\n", "Applies-from: 2026-12-12\n")
                       .replace("Baseline-from: 2026-12-13\n", "Baseline-from: 2026-12-12\nPick-from: 2026-12-12\n"
                                "Theme: `wonen`\n"))
            run("coverage", "dutch", "--pick", "--date", "2026-12-12", "--repick", "selftest: the sampling cycle starts")
            drawn = pick_for(st, "dutch", dt.date(2026, 12, 12))
            assert drawn["baseline"] and drawn["picked"] != second["picked"], drawn
            write_text(key, good + f"Coverage: {drawn['picked']}\nPicked: {drawn['picked']}\n")
            out = pc("--run-date", "2026-12-13", at=d13)[1]
            assert "key has no 'Picked:" not in out and "Coverage line does not name" not in out, out
            assert "outside the current theme" not in out, out
            write_text(cov_p, cov_p.read_text(encoding="utf-8").replace("Baseline-from: 2026-12-12\n", ""))
            run("coverage", "dutch", "--pick", "--date", "2026-12-12", "--repick", "selftest: the rotation")
            assert pick_for(st, "dutch", dt.date(2026, 12, 12))["picked"] == "listen-video"
            write_text(key, good + "Coverage: listen-video\nPicked: listen-video\n")
            out = pc("--run-date", "2026-12-13", at=d13)[1]
            assert "key is outside the current theme wonen" in out, out
            write_text(cov_p, ledger_was)
            assert {x["id"] for x in third["pool"]} == {"baseline-listen", "baseline-read", "baseline-write"} - {second["picked"]}, third

            # Pilot fixes (second pass, 2026-12-12). An ungraded record without exposure does not delay the item
            # (r002, r005 above); one where the owner saw the answer does, and status never pushes a deferral.
            d14, d15 = dt.datetime(2026, 12, 14, 9), dt.datetime(2026, 12, 15, 9)
            g14, g15 = (lambda *a: run("review", *a, at=d14)), (lambda *a: run("review", *a, at=d15))
            assert last_check(row("r002")) == dt.date(2026, 12, 1) and last_check(row("r005")) == dt.date(2026, 12, 3)
            assert g("ungraded", "r004", "--why", "the page showed its answer", "--exposed")[0] == 0
            for blank in ("  ", "?"):
                code, out = g("ungraded", "r006", "--why", blank)
                assert code != 0 and "needs a reason" in out and "ungraded" not in json.dumps(row("r006")), out
            out = run("status", at=d14)[1]
            assert "too soon: r004" in out and "not selected before 2026-12-15" in out and "review defer" not in out, out
            assert "too soon: r002" not in out and "too soon: r005" not in out, out
            assert re.search(r"(?m)^wait   r004 ", g14("list", "--due", "--topic", "dutch")[1])

            # The Reviews line: an explicit list (a printed budget may follow) or none; nothing else passes.
            sel2 = ["r002", "r005", "r006", "r008"]
            page_base = box("Q1") + "".join(box(f"Review {i}") for i in sel2)
            write_text(page, page_base)
            line2 = "r002, r005, r006, r008   (7.5 of 9 min; 2 keep their dates)"
            key2 = "# key (30 min)\nReviews: " + line2 + "\n" + tail
            write_text(key, key2)
            p14 = lambda: pc("--run-date", "2026-12-14", at=d14)
            code, out = p14()
            assert code == 0, out
            for bad, why in (("r0x1", "'r0x1' is not an id like r004"), ("", "is not an id like r004"),
                             ("r002, r005, r006, r008, r005", "names r005 twice"), ("r002 r005", "'r002 r005' is not")):
                write_text(key, key2.replace(line2, bad))
                code, out = p14()
                assert code == 1 and why in out, (bad, out)
            write_text(key, key2 + "Reviews: none\n")
            assert "has 2 Reviews lines" in p14()[1]
            assert key_reviews("Reviews: r1000, r999")[0] == ["r1000", "r999"] and ids_in("r999-r1001") == {"r999", "r1000", "r1001"}
            assert review_boxes('<textarea data-q="Review r1000"></textarea>')[0] == {"r1000": 1}
            # One enabled box of its own: disabled, readonly, commented, scripted, template, worked and shared boxes
            # do not count, and two boxes for one item fail.
            write_text(key, key2)
            for name, html in (("disabled", '<textarea data-q="Review r006" disabled></textarea>'),
                               ("readonly", '<textarea readonly data-q="Review r006"></textarea>'),
                               ("comment", '<!-- <textarea data-q="Review r006"></textarea> -->'),
                               ("script", '<script>const t = `<textarea data-q="Review r006"></textarea>`;</script>'),
                               ("template", '<template><textarea data-q="Review r006"></textarea></template>'),
                               ("worked", '<div data-worked="2026-12-01"><textarea data-q="Review r006"></textarea></div>'),
                               ("shared", '<textarea data-q="Review r006 + r002"></textarea>')):
                write_text(page, page_base.replace(box("Review r006"), html))
                code, out = p14()
                assert code == 1 and "r006 is selected but has no answer box of its own" in out, (name, out)
            assert "names several review items" in out, out
            write_text(page, page_base + box("Review r006"))
            assert "r006 has 2 answer boxes" in p14()[1]
            # A db card row in the key counts only with the exported card that grades the item.
            write_text(page, page_base.replace(box("Review r006"), ""))
            write_text(key, key2 + "| 2026-12-12-b1-05 | r006 | word |\n")
            code, out = p14()
            assert code == 1 and "r006 is a db card row (2026-12-12-b1-05)" in out and "2026-12-12.cards" in out, out
            card = d / "prep" / "2026-12-12.cards" / "items" / "2026-12-12-b1-05.json"
            write_text(card, json.dumps({"n": 5, "tutor": {"mode": "word", "review": "r002"}}))
            assert "no exported card grades it" in p14()[1]
            write_text(card, json.dumps({"n": 5, "tutor": {"mode": "word", "review": "r006"}}))
            code, out = p14()
            assert code == 0, out
            # A new Run section has its own selection; the earlier one's line and skip do not carry over.
            write_text(page, page_base + box("Review r009"))
            run_ = "\n## Run 2026-12-14 (30 min)\n\n| 2026-12-14-b1-01 | task | x |\n"
            write_text(key, key2 + run_)
            code, out = p14()
            assert code == 1 and "its run of 2026-12-14 selects no reviews" in out, out
            five = "Reviews: r002, r005, r006, r008, r009\n"
            write_text(key, key2 + "Review-cap-skip: the owner asked, last time\n" + run_ + five)
            code, out = p14()
            assert code == 1 and "need 10.5 min" in out, out
            write_text(key, key2 + run_ + five + "Review-cap-skip: the owner asked for every pattern\n")
            code, out = p14()
            assert code == 0, out

            # A new grade only for an item in the queue, due, and not met in the last two days.
            code, out = g14("result", "r007", "pass")
            assert code != 0 and "not due until 2026-12-20" in out, out
            code, out = g14("result", "r004", "pass")
            assert code != 0 and "was met on 2026-12-13" in out, out
            rows = read_jsonl(st.reviews_path)
            next(r for r in rows if r["id"] == "r009").update(state="review", stability=300.0, difficulty=3.0,
                                                              last_review="2026-06-01", interval=195, reps=6)
            write_jsonl(st.reviews_path, rows)
            code, out = g14("result", "r009", "easy")
            assert code == 0 and "retired" in out and row("r009")["status"] == "retired", out
            code, out = g15("result", "r009", "good")
            assert code != 0 and "is retired: not graded" in out, out
            code, out = g14("result", "r009", "again", "--correct", "the answer was on the page")
            assert code == 0 and row("r009")["status"] == "active" and row("r009")["due"] > "2026-12-14" \
                and row("r009")["history"][0]["voided"], row("r009")
            # A superseded record is closed: a same-day grade cannot be withdrawn or edited back to life.
            assert g15("result", "r008", "good")[0] == 0 and g15("supersede", "r008", "--why", "two patterns in one")[0] == 0
            for args_ in (("ungraded", "r008", "--why", "the verdict never arrived"), ("defer", "r008"),
                          ("result", "r008", "again", "--correct", "a cue gave it"), ("edit", "r008", "--prompt", "x"),
                          ("result", "r008", "good", "--retry")):
                code, out = g15(*args_)
                assert code != 0 and "is superseded" in out, (args_, out)
            assert row("r008")["status"] == "superseded" and row("r008")["due"] is None
            assert "needs a reason" in g15("supersede", "r006", "--why", " ")[1]
            # Two writers: the second waits for the lock, a stale lock is cleared, a refusal leaves none behind.
            lock = st.reviews_path.with_name("reviews.jsonl.lock")
            REVIEWS_LOCK_WAIT = 0.2
            write_text(lock, "4242 another session\n")
            code, out = g15("ungraded", "r006", "--why", "no answer opportunity")
            assert code != 0 and "another learn.py is writing" in out and lock.exists(), out
            assert "ungraded" not in json.dumps(row("r006"))
            os.utime(lock, (0, 0))  # left by a killed process
            code, out = g15("ungraded", "r006", "--why", "no answer opportunity")
            assert code == 0 and not lock.exists(), out
            assert g15("result", "r999", "good")[0] != 0 and not lock.exists()
            REVIEWS_LOCK_WAIT = saved_wait

            # Blocked samples stay visible after the cycle, when the ordinary rotation resumes.
            done3 = ledger_was
            for rid_ in ("baseline-listen", "baseline-read", "baseline-write"):
                done3 = done3.replace(f"| `{rid_}` | baseline | - | never | 0 |", f"| `{rid_}` | baseline | - | 2026-12-13 | 1 |")
            write_text(cov_p, done3)
            code, out = run("coverage", "dutch", "--pick", "--date", "2026-12-20")
            assert code == 0 and "picked for 2026-12-20: listen-video" in out and "blocked: baseline-speak" in out, out
            write_text(cov_p, ledger_was)

            # The retired reading brief: a legacy `mode: source` booking fails the gate.
            meta = st.topic("dutch")
            rows_ = booked(st, meta)
            rows_[0]["mode"] = "source"
            set_booked(st, meta, rows_)
            st.save_topic(meta)
            assert "retired 2026-12-12" in pc("--run-date", "2026-12-13", at=d13)[1]
    finally:
        RUN_PAGE_SCRIPTS, REVIEWS_LOCK_WAIT = saved, saved_wait
        if saved_cal is None:
            os.environ.pop("LEARN_CALIBRATION", None)
        else:
            os.environ["LEARN_CALIBRATION"] = saved_cal


def selftest_vocab(p: argparse.ArgumentParser) -> None:
    """A word prompt forces its word (owner, 2026-11-15, f111, a repeat of f100): every active vocab item names its
    target, its prompt does not contain it, and the prompt has a forcing form; other kinds are ignored."""
    with tempfile.TemporaryDirectory() as tmp:
        st = State(Path(tmp))
        now = dt.datetime(2026, 11, 16, 7, 0)
        run = lambda *a: _capture(st, p, now, *a)
        run("init")
        run("topic", "new", "nl", "--type", "practical", "--goal", "Dutch")
        run("topic", "new", "other", "--type", "practical", "--goal", "g")

        def add(prompt: str, target: str | None = None, kind: str = "vocab", topic: str = "nl") -> str:
            first = target.split(",")[0] if target and kind == "vocab" else target
            code, out = run("review", "add", "--topic", topic, "--kind", kind, "--prompt", prompt, "--criterion", "c",
                            *(["--target", first] if first is not None else []))
            assert code == 0, out
            if target != first:  # a two-word item can only be an old one now: write its words as a legacy row has them
                assert run("review", "edit", out.split()[0], "--target", target)[0] != 0  # edit adds no second word
                rows = read_jsonl(st.reviews_path)
                rows[-1]["target"] = clean_target(target)
                write_jsonl(st.reviews_path, rows)
            return out.split()[0]

        # One target per new item (pilot design, 2026-12-12).
        code, out = run("review", "add", "--topic", "nl", "--kind", "vocab", "--prompt", "Vul in: ___ ___ (x)",
                        "--criterion", "c", "--target", "monteur, sturen")
        assert code != 0 and "one target per item" in out and read_jsonl(st.reviews_path) == [], out

        # One passing prompt of each forcing form.
        gap = add("Vul in: 'Volgende maand ga ik ___.' (move house)", "verhuizen")
        add("Hoe zeg je 'dinner' (de maaltijd 's avonds)? Met lidwoord.", "avondeten")
        add("Hoe heet de ruimte met de trap in een flat?", "trappenhuis")
        add("Wat is het woord voor 'a leak'?", "lek")
        add("How do you say 'the delivery' in Dutch?", "levering")
        add("Een kast staat in de gang. Zeg het in een zin (get past = langs).", "er")
        two = add("Vul in, twee woorden: 'Kunt u een ___ ___?' (send a repair person)", "monteur,sturen ")
        assert read_jsonl(st.reviews_path)[-1]["target"] == "monteur, sturen"
        assert vocab_findings(st, "nl") == [], vocab_findings(st, "nl")
        # A pattern item is ignored, whatever its prompt and without a target; so is another topic's vocab item.
        pat = add("Translate: I am going to move house next month.", kind="pattern")
        add("Zeg iets over je huis.", topic="other")
        assert vocab_findings(st, "nl") == [], vocab_findings(st, "nl")
        assert len(vocab_findings(st, "other")) == 2  # no target, no forcing form

        def only(rid: str) -> list[str]:
            return [msg for _, msg in vocab_findings(st, "nl") if msg.startswith(rid + " ")]

        # No forcing form: the f111 situation card, answered by copying the task sentence.
        sit = add("Je gaat in een ander huis wonen. Vertel het aan je buurvrouw.", "verhuizen")
        assert len(only(sit)) == 1 and "no forcing form" in only(sit)[0] \
            and f"learn.py review edit {sit} --prompt" in only(sit)[0] and "--target" in only(sit)[0], only(sit)
        # A gap with no cue, and a gap whose only brackets are numbering, force nothing either.
        bare = add("(1) 'Volgende maand ga ik ___.'", "verhuizen")
        assert len(only(bare)) == 1 and "no forcing form" in only(bare)[0], only(bare)
        # The prompt leaks its target (r019: the task sentence held 'sturen'); case and word boundaries.
        leak = add("Vul in: 'Kunt u een monteur ___?' (STUREN, to send)", "monteur, sturen")
        assert len(only(leak)) == 2 and all("contains its target" in m and f"review edit {leak}" in m for m in only(leak)), only(leak)
        part = add("Vul in: 'Er zit een ___ in het dak.' (a leak, not lekker or gelekt)", "lek")
        assert only(part) == [], only(part)  # 'lekker' and 'gelekt' are other words
        # A separable verb is leaked by its split forms too (regular stems).
        for prompt in ("Vul in: 'Ik gooi ze ___.' (away) Ik gooi de schoenen weg.", "Vul in ___ (throw away; je hebt ze weggegooid)",
                       "Vul in ___ (throw away). Ik ben van plan ze weg te gooien."):
            rid = add(prompt, "weggooien")
            assert len(only(rid)) == 1 and "in split form" in only(rid)[0], (prompt, only(rid))
        for target, text in (("neerzetten", "Zet hem daar neer"), ("ophalen", "Hij haalt het pakket op"),
                             ("opgeven", "ik geef het op"), ("meenemen", "Neem je het mee?"),
                             ("aankomen", "De trein komt om drie uur aan"), ("voorlezen", "Zij heeft het voorgelezen"),
                             ("meeluisteren", "Luister je mee?"), ("neerzetten", "Ik heb hem neergezet")):
            assert split_form(target).search(text), (target, text)
        assert not split_form("weggooien").search("Ik gooi de bal. Ga weg!")  # not in one sentence
        assert not split_form("ophalen").search("Je staat in de hal en kijkt op je telefoon")  # 'hal' is not 'haal'
        assert split_form("avondeten") is None and split_form("levering") is None and split_form("er") is None
        # A vocab item with no target fails, with the command to run; review edit --target clears it and keeps the
        # prompt, the schedule and the edit history (a first target is not a rewrite).
        none = add("Vul in: 'Wanneer is de ___?' (the delivery)")
        assert len(only(none)) == 1 and f"review edit {none} --target" in only(none)[0], only(none)
        _, listing = run("review", "list", "--topic", "nl")
        line = lambda rid: next(x for x in listing.splitlines() if x.startswith(rid + " "))
        assert line(none).endswith("[no target]") and line(gap).endswith("(move house)  [target: verhuizen]"), listing
        assert line(two).endswith("[target: monteur, sturen]") and "target" not in line(pat), listing
        before = next(r for r in read_jsonl(st.reviews_path) if r["id"] == none)
        code, out = run("review", "edit", none, "--target", " levering ")
        after = next(r for r in read_jsonl(st.reviews_path) if r["id"] == none)
        assert code == 0 and "[target: levering]" in out and after == {**before, "target": "levering"}, (out, after)
        assert only(none) == []
        code, out = run("review", "edit", none, "--target", "bezorging")  # a changed target keeps the old one
        after = next(r for r in read_jsonl(st.reviews_path) if r["id"] == none)
        assert code == 0 and after["target"] == "bezorging" and after["edits"][-1]["target"] == "levering", after
        assert run("review", "edit", none, "--target", " , ")[0] != 0 and run("review", "edit", none)[0] != 0
        # Once the word was practised, its schedule is that word's: a new word is a new item (pilot fixes).
        rows = read_jsonl(st.reviews_path)
        next(r for r in rows if r["id"] == none)["history"] = [{"date": "2026-11-10", "grade": "good"}]
        write_jsonl(st.reviews_path, rows)
        code, out = run("review", "edit", none, "--target", "levering")
        assert code != 0 and "was practised as 'bezorging'" in out, out
        assert run("review", "edit", none, "--target", "bezorging")[0] == 0  # the same word: nothing changes
        # add and edit say at once what prep-check will fail; they never refuse.
        code, out = run("review", "edit", sit, "--prompt", "Vul in: 'Ik ga ___.' (move house)")
        assert code == 0 and "note:" not in out and only(sit) == [], out
        code, out = run("review", "add", "--topic", "nl", "--kind", "vocab", "--prompt", "lek?", "--criterion", "c")
        assert code == 0 and out.count("note: prep-check will fail this") == 2, out
        # A retired item (no due date) is never asked again and is not checked.
        rows = read_jsonl(st.reviews_path)
        assert len(vocab_findings(st, "nl")) >= 7, vocab_findings(st, "nl")
        for r in rows:
            if r["topic"] == "nl" and vocab_prompt_problems(r):
                r["due"] = None
        write_jsonl(st.reviews_path, rows)
        assert vocab_findings(st, "nl") == []
        # prep-check and ready-check carry the findings (page and source sessions alike).
        rid = add("Vertel over je week.")
        for cmd in ("prep-check", "ready-check"):
            code, out = run(cmd, "nl", "2026-11-16")
            assert code == 1 and f"FAIL {rid} (vocab) names no target word" in out and f"FAIL {rid} prompt has no forcing form" in out, out
        run("topic", "new", "nets", "--type", "concept", "--goal", "g")
        run("topic", "next", "nets", "--date", "2026-11-16", "--minutes", "30", "--task", "t")
        rid = add("Say it.", "gradient", topic="nets")
        code, out = run("prep-check", "nets", "2026-11-16")
        assert code == 1 and f"FAIL {rid} prompt has no forcing form" in out, out


class _FakeAnki:
    """In-memory stand-in for anki_bridge.py: the failure paths (a crash before or after Anki's write, a note
    deleted in Anki, a failed removal) are set per call."""

    def __init__(self) -> None:
        self.notes: dict[str, dict] = {}   # guid -> {note_id, fields, deck, tags, revlog}
        self.next_id = 1000
        self.fail: str | None = None       # "before" | "after" | "remove"
        self.running: list[str] | None = []
        self.calls: list[dict] = []

    def call(self, cfg: dict, req: dict) -> dict:
        self.calls.append(req)
        op = req["op"]
        if op == "probe":
            return {"ok": True, "anki_version": "fake", "note_type": True, "deck": True, "notes_total": len(self.notes),
                    "cards_total": len(self.notes), "tagged_notes": len(self.notes)}
        if op == "push":
            if self.fail == "before":
                return {"ok": False, "error": "selftest: failed before writing"}
            copy = req["collection"] != cfg["collection"]
            notes = {k: dict(v) for k, v in self.notes.items()} if copy else self.notes
            out = []
            for it in req["items"]:
                n = notes.get(it["guid"])
                if n:
                    out.append({"key": it["key"], "action": "adopted", "note_id": n["note_id"], "verified": True,
                                "card_id": n["note_id"] + 1, "deck": n["deck"],
                                "fields_differ": sorted(k for k in it["fields"] if n["fields"].get(k) != it["fields"][k])})
                    continue
                self.next_id += 10
                notes[it["guid"]] = {"note_id": self.next_id, "fields": dict(it["fields"]), "deck": req["deck"],
                                     "tags": it["tags"], "revlog": []}
                out.append({"key": it["key"], "action": "added", "note_id": self.next_id, "verified": True,
                            "card_id": self.next_id + 1, "deck": req["deck"]})
            if self.fail == "after" and not copy:
                return {"ok": False, "error": "selftest: crashed after Anki's write"}
            return {"ok": True, "results": out}
        if op == "pull":
            items = {}
            for it in req["items"]:
                n = self.notes.get(it["guid"])
                items[it["key"]] = None if n is None else {
                    "note_id": n["note_id"], "guid": it["guid"], "fields": n["fields"], "tags": n["tags"],
                    "cards": [{"card_id": n["note_id"] + 1, "deck": n["deck"], "type": 2, "queue": 2, "interval": 3,
                               "reps": len(n["revlog"]), "lapses": sum(1 for e in n["revlog"] if e[1] == 1 and e[2] == 1),
                               "due_date": None, "difficulty": None, "stability": None, "revlog": n["revlog"]}]}
            asked = {it["guid"] for it in req["items"]}
            return {"ok": True, "items": items, "orphans": [{"note_id": n["note_id"], "guid": g, "LearnId": n["fields"]["LearnId"]}
                                                           for g, n in self.notes.items() if g not in asked]}
        if op == "remove":
            if self.fail == "remove":
                return {"ok": False, "error": "selftest: removal failed"}
            assert "note_ids" not in req and req.get("note_type"), req  # the bridge refuses bare note ids
            copy = req["collection"] != cfg["collection"]
            # As the bridge: the whole batch is checked first; the note at each id must carry its guid and LearnId.
            wrong = [it["key"] for it in req["items"] if it["guid"] in self.notes and (
                self.notes[it["guid"]]["note_id"] != it["note_id"]
                or self.notes[it["guid"]]["fields"].get("LearnId") != it["key"])]
            if wrong:
                return {"ok": False, "error": f"remove refused, nothing was removed: {wrong} do not match their note"}
            snaps, removed, gone = {}, [], []
            for it in req["items"]:
                n = self.notes.get(it["guid"])
                if n is None:
                    gone.append(it["note_id"])
                    continue
                snaps[str(n["note_id"])] = {"note_id": n["note_id"], "guid": it["guid"], "fields": n["fields"],
                                            "cards": [{"revlog": n["revlog"]}]}
                removed.append(n["note_id"])
                if not copy:
                    del self.notes[it["guid"]]
            return {"ok": True, "removed": removed, "missing_before": gone, "still_there": [], "snapshots": snaps,
                    "identity": {}}
        return {"ok": False, "error": f"fake: no op {op}"}


def selftest_anki(p: argparse.ArgumentParser) -> None:
    """Anki handoff (owner, 2026-12-19): opt-in per topic; a word item leaves the tutor queue only after Anki's write
    is verified; a retry adopts a note already written; failures change nothing; history comes back as hard words;
    an ordinary topic behaves as before. The bridge itself is tested on a real temporary collection by
    selftest_anki_live."""
    fake = _FakeAnki()
    saved = dict(ANKI_HOOKS)
    ANKI_HOOKS.update(call=fake.call, running=lambda cfg: fake.running)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            st = State(Path(tmp))
            now = dt.datetime(2026, 12, 19, 9, 0)
            run = lambda *a: _capture(st, p, now, *a)
            rows = lambda: {r["id"]: r for r in read_jsonl(st.reviews_path)}
            run("init")
            coll = Path(tmp) / "profile" / "collection.anki2"
            coll.parent.mkdir()
            coll.write_bytes(b"selftest")
            for slug in ("plain", "nl"):
                run("topic", "new", slug, "--type", "practical", "--goal", "g")
            word = lambda topic, prompt, target, *extra: run("review", "add", "--topic", topic, "--kind", "vocab",
                                                             "--prompt", prompt, "--criterion", "c", "--target", target,
                                                             *extra)

            # An ordinary topic: no answer needed, nothing about Anki anywhere.
            code, out = word("plain", "Hoe zeg je 'leak'?", "lek")
            assert code == 0 and "anki" not in out.lower(), out
            assert run("review", "add", "--topic", "plain", "--prompt", "Zeg een zin.", "--criterion", "c",
                       "--answer", "x")[0] != 0  # a card is for words only
            _, out = run("status", "--topic", "plain")
            assert "anki" not in out.lower(), out
            assert anki_findings(st, "plain", now.date()) == []

            # Opt-in: own deck, an existing collection.
            assert "own deck" in run("anki", "enable", "nl", "--deck", "Default", "--collection", str(coll))[1]
            assert "no Anki collection" in run("anki", "enable", "nl", "--deck", "NL::W", "--collection",
                                               str(coll) + "x")[1]
            assert run("anki", "enable", "nl", "--deck", "NL::W", "--collection", str(coll))[0] == 0
            assert anki_topic(st, "nl")["deck"] == "NL::W" and anki_topic(st, "plain") is None

            # A word of an Anki topic needs its learner-facing answer (or the tutor keeps it).
            n = len(rows())
            code, out = word("nl", "Hoe zeg je 'district'?", "wijk")
            assert code != 0 and "--answer" in out and len(rows()) == n, out
            code, out = word("nl", "Vul in: 'Ik kan er niet ___.' (get past)", "langs", "--tutor-only", "a pattern")
            kept = out.split()[0]
            assert code == 0 and rows()[kept]["tutor_only"] == "a pattern" and not anki_pending(list(rows().values()), "nl")

            # Anki open: the item is added, stays in the tutor queue, and waits.
            fake.running = ["anki (pid 1)"]
            code, out = word("nl", "Hoe zeg je 'district'?", "wijk", "--answer", "de wijk", "--extra", "de wijken")
            rid = out.split()[0]
            assert code == 0 and "not handed over yet" in out and "Anki is open" in out, out
            assert rows()[rid]["status"] == "active" and rows()[rid]["card"]["back"] == "de wijk" and not fake.notes
            assert any("wait for the Anki handoff" in m for _, m in anki_findings(st, "nl", now.date()))
            _, out = run("status", "--topic", "nl")
            assert "1 wait for the handoff" in out, out
            fake.running = None  # the process list cannot be read: nothing is opened either
            code, out = run("anki", "push", "nl")
            assert code != 0 and "cannot read the process list" in out and not fake.notes, out
            fake.running = []

            # Dry run: on a copy, nothing changes.
            before = st.reviews_path.read_text(encoding="utf-8")
            code, out = run("anki", "push", "nl", "--dry-run")
            assert code == 0 and "1 added" in out and fake.calls[-1]["collection"] != str(coll) and not fake.notes, out
            assert st.reviews_path.read_text(encoding="utf-8") == before

            # A failure before Anki's write: nothing changes, the item stays in the tutor queue.
            fake.fail = "before"
            code, out = run("anki", "push", "nl")
            assert code != 0 and "Nothing was marked" in out and rows()[rid]["status"] == "active" and not fake.notes
            # A crash after Anki's write: the note exists, the item is still active; the retry adopts it, never adds twice.
            fake.fail = "after"
            code, out = run("anki", "push", "nl")
            assert code != 0 and len(fake.notes) == 1 and rows()[rid]["status"] == "active", out
            fake.fail = None
            code, out = run("anki", "push", "nl")
            r = rows()[rid]
            assert code == 0 and "1 handed over" in out and len(fake.notes) == 1, out
            assert r["status"] == "anki" and r["due"] is None and r["anki"]["action"] == "adopted" \
                and r["anki"]["before"]["status"] == "active" and r["anki"]["note_id"] == fake.notes[anki_guid("nl", rid)]["note_id"]
            assert fake.notes[anki_guid("nl", rid)]["fields"] == {"Front": "Hoe zeg je 'district'?", "Back": "de wijk",
                                                                  "Extra": "de wijken", "LearnId": f"nl-{rid}"}
            assert len(list(Path(anki_topic(st, "nl")["backup_dir"]).glob("*-before-push-collection.anki2"))) == 3
            code, out = run("anki", "push", "nl")
            assert code == 0 and "nothing to hand over" in out and len(fake.notes) == 1

            # Out of the tutor queue: not listed, not graded, not on a page.
            _, out = run("review", "list", "--topic", "nl")
            assert rid not in out, out
            for argv in (("review", "result", rid, "good"), ("review", "defer", rid),
                         ("review", "edit", rid, "--prompt", "x"), ("review", "ungraded", rid, "--why", "x y")):
                code, out = run(*argv)
                assert code != 0 and "scheduled in Anki" in out, (argv, out)
            run("topic", "next", "nl", "--date", "2026-12-19", "--minutes", "30", "--task", "t")
            (st.topics_dir / "nl" / "prep").mkdir(exist_ok=True)
            (st.topics_dir / "nl" / "prep" / "2026-12-19.tutor-only.md").write_text(f"Reviews: {rid}\n", encoding="utf-8")
            (st.topics_dir / "nl" / "page.html").write_text(f'<textarea data-q="Review {rid}"></textarea>', encoding="utf-8")
            _, out = run("prep-check", "nl", "2026-12-19")
            assert f"{rid} is in the Reviews line but is scheduled in Anki" in out and "never pulled" in out, out
            (st.topics_dir / "nl" / "prep" / "2026-12-19.tutor-only.md").write_text("Reviews: none\n", encoding="utf-8")
            _, out = run("prep-check", "nl", "2026-12-19")
            assert f"{rid} has an answer box but is scheduled in Anki" in out, out

            # History: two Again presses in the window make a hard word, shown at prep and in status.
            day = lambda d: int(dt.datetime(2026, 12, d, 12).timestamp())
            fake.notes[anki_guid("nl", rid)]["revlog"] = [[day(15), 1, 0, 0], [day(15), 3, 0, 1], [day(17), 1, 1, 0]]
            code, out = run("anki", "pull", "nl")
            assert code == 0 and "hard: wijk" in out and "2x Again" in out, out
            cache = anki_cache(st, "nl")
            assert cache["items"][rid]["exists"] and cache["items"][rid]["revlog"][0][0] == "2026-12-15"
            _, out = run("prep-check", "nl", "2026-12-19")
            assert "hard words from Anki" in out and "wijk" in out and "never pulled" not in out, out
            _, out = run("status", "--topic", "nl")
            assert "hard words for a fresh context: wijk" in out, out
            cache["date"] = "2026-12-01"
            write_json(st.topics_dir / "nl" / ANKI_HISTORY, cache)
            assert any("18 days old" in m for _, m in anki_findings(st, "nl", now.date()))
            # A note deleted in Anki is reported, never silently lost.
            del fake.notes[anki_guid("nl", rid)]
            fake.notes["stray"] = {"note_id": 5, "fields": {"LearnId": "nl-r999"}, "deck": "NL::W", "tags": [], "revlog": []}
            run("anki", "pull", "nl")
            found = anki_findings(st, "nl", now.date())
            assert any("the Anki note is gone" in m for _, m in found) and any("nl-r999" in m for _, m in found), found
            del fake.notes["stray"]

            # Rollback: back to the tutor queue with its old date, kept with the tutor; an explicit push re-adopts.
            assert "bring them back first" in run("anki", "disable", "nl")[1]
            code, out = run("anki", "unlink", "nl", rid, "--why", "note deleted in Anki")
            r = rows()[rid]
            assert code == 0 and r["status"] == "active" and r["due"] == "2026-12-22", r  # its date before the handoff
            assert "anki" not in r and r["tutor_only"].startswith("unlinked") and r["anki_log"][-1]["event"] == "unlinked"
            assert not anki_pending(list(rows().values()), "nl")
            code, out = run("anki", "push", "nl", "--ids", rid)
            r = rows()[rid]
            assert code == 0 and r["status"] == "anki" and "tutor_only" not in r \
                and r["anki_log"][-1].get("tutor_only_cleared"), (out, r)
            fake.notes[anki_guid("nl", rid)]["revlog"] = [[day(18), 1, 0, 0]]
            fake.fail = "remove"
            code, out = run("anki", "unlink", "nl", "--all", "--remove-notes", "--why", "rollback test")
            assert code != 0 and rows()[rid]["status"] == "anki" and fake.notes, out
            fake.fail = None
            code, out = run("anki", "unlink", "nl", "--all", "--remove-notes", "--why", "rollback test")
            r = rows()[rid]
            assert code == 0 and not fake.notes and r["status"] == "active" \
                and r["anki_log"][-1]["anki_revlog"] == [["2026-12-18", 1, 0, 0]], (out, r)
            assert run("anki", "disable", "nl")[0] == 0 and anki_topic(st, "nl") is None

            # Seed: all or nothing, compare before write, splits, idempotent.
            run("anki", "enable", "nl", "--deck", "NL::W", "--collection", str(coll))
            old = run("review", "add", "--topic", "plain", "--kind", "vocab", "--prompt", "Vul in: ___ ___ (x)",
                      "--criterion", "c", "--target", "a")[1].split()[0]
            rws = read_jsonl(st.reviews_path)
            for x in rws:
                if x["id"] == old:
                    x.update(topic="nl", target="verhuizen, neerzetten")  # a legacy combined item
            write_jsonl(st.reviews_path, rws)
            code, out = word("nl", "Hoe heet de ruimte met de trap?", "trappenhuis", "--no-push", "--tutor-only", "later")
            stair = out.split()[0]
            seed = {"topic": "nl", "cards": [
                {"id": stair, "target": "trappenhuis", "front": "Hoe heet de ruimte met de trap in een flat?",
                 "back": "het trappenhuis"},
                {"split": old, "target": "verhuizen", "front": "Vul in: 'Ik ga ___.' (move house)", "back": "verhuizen",
                 "criterion": "verhuizen"},
                {"split": old, "target": "neerzetten", "front": "Vul in: 'Kun je hem hier ___?' (put down)",
                 "back": "neerzetten", "criterion": "neerzetten"}]}
            path = Path(tmp) / "seed.json"
            bad = {**seed, "cards": [{**seed["cards"][0], "target": "trap"}] + seed["cards"][1:]}
            write_json(path, bad)
            before = st.reviews_path.read_text(encoding="utf-8")
            code, out = run("anki", "seed", "nl", "--file", str(path))
            assert code != 0 and "compare before writing" in out and st.reviews_path.read_text(encoding="utf-8") == before
            write_json(path, {**seed, "cards": seed["cards"][:2] + [{**seed["cards"][2], "front": "Zet hem hier neer (put)"}]})
            code, out = run("anki", "seed", "nl", "--file", str(path))
            assert code != 0 and "split form" in out and st.reviews_path.read_text(encoding="utf-8") == before, out
            write_json(path, seed)
            code, out = run("anki", "seed", "nl", "--file", str(path), "--dry-run")
            assert code == 0 and "4 change(s)" in out and st.reviews_path.read_text(encoding="utf-8") == before, out
            code, out = run("anki", "seed", "nl", "--file", str(path))
            parts = [x for x in rows().values() if x.get("supersedes") == old]
            assert code == 0 and rows()[old]["status"] == "superseded" and len(parts) == 2 \
                and {x["target"] for x in parts} == {"verhuizen", "neerzetten"} and all(x["state"] == "new" for x in parts)
            assert rows()[stair]["card"]["back"] == "het trappenhuis" and rows()[old]["history"] == []
            code, out = run("anki", "seed", "nl", "--file", str(path))
            assert code == 0 and "0 change(s)" in out and len([x for x in rows().values() if x.get("supersedes") == old]) == 2, out
            code, out = run("anki", "push", "nl")
            assert code == 0 and "2 handed over" in out and rows()[stair]["status"] == "active", out  # tutor-only stays

            # Card checks: tutor text, length, an answer without its word.
            row = {"id": "r900", "kind": "vocab", "target": "lek", "prompt": "Vul in: 'een ___' (a leak)"}
            assert card_problems({**row, "card": {"back": "het lek"}}) == []
            assert any("tutor-side" in m for m in card_problems({**row, "card": {"back": "het lek", "extra": "ask once"}}))
            assert any("characters" in m for m in card_problems({**row, "card": {"back": "het lek " + "x" * 200}}))
            assert any("does not contain" in m for m in card_problems({**row, "card": {"back": "de lekkage"}}))
            assert any("contains its target" in m for m in card_problems({**row, "card": {"front": "lek (a leak) ___",
                                                                                           "back": "lek"}}))
        # The process list: Anki itself, or a Python of the Anki install; not other Pythons, not this process.
        root = Path("Z:/A/AnkiProgramFiles")
        assert anki_processes(["1|anki|Z:/A/AnkiProgramFiles/anki.exe", "2|pythonw|Z:/A/AnkiProgramFiles/.venv/Scripts/pythonw.exe",
                               "3|python|Z:/Python312/python.exe", f"{os.getpid()}|anki|", "END"], root) == [
            "anki (pid 1) Z:/A/AnkiProgramFiles/anki.exe", "pythonw (pid 2) Z:/A/AnkiProgramFiles/.venv/Scripts/pythonw.exe"]
    finally:
        ANKI_HOOKS.clear()
        ANKI_HOOKS.update(saved)


def selftest_anki_live(p: argparse.ArgumentParser) -> None:
    """The bridge on a real, temporary Anki collection (skipped when Anki's Python is not installed): push, a repeat
    push, a crash after Anki's write (adopted, not duplicated), the collection held open (refused, nothing changed),
    review history and removal. Never touches a profile: the collection is created in a temp folder marked for the
    selftest, and only such a folder lets the bridge's test ops run."""
    py = Path(os.environ.get("LEARN_ANKI_PYTHON") or ANKI_DEFAULT_PYTHON)
    if not py.is_file():
        print(f"anki live selftest skipped: no Anki Python at {py} (set LEARN_ANKI_PYTHON)")
        return
    saved = dict(ANKI_HOOKS)
    ANKI_HOOKS["running"] = lambda cfg: []  # the app check is tested above; an open Anki must not fail the selftest
    try:
        with tempfile.TemporaryDirectory() as tmp:
            st = State(Path(tmp) / "home")
            now = dt.datetime.now().replace(microsecond=0)
            run = lambda *a: _capture(st, p, now, *a)
            prof = Path(tmp) / "profile"
            prof.mkdir()
            (prof / "LEARN-ANKI-SELFTEST").write_text("selftest\n", encoding="utf-8")
            coll = prof / "collection.anki2"
            cfg = {"python": str(py), "collection": str(coll)}
            bridge = lambda **req: _anki_call(cfg, req)
            try:
                assert not bridge(op="probe", collection=str(coll), note_type="n", deck="d", tag="t")["ok"]  # never created
            except PermissionError:
                print(f"anki live selftest skipped: {py} blocked by sandbox")
                return
            assert bridge(op="test-create", collection=str(coll))["ok"]
            run("init")
            run("topic", "new", "nl", "--type", "practical", "--goal", "g")
            assert run("anki", "enable", "nl", "--deck", "NL::Woorden", "--collection", str(coll), "--python", str(py))[0] == 0
            add = lambda prompt, target, answer, *x: run("review", "add", "--topic", "nl", "--kind", "vocab", "--prompt",
                                                         prompt, "--criterion", "c", "--target", target, "--answer",
                                                         answer, "--no-push", *x)[1].split()[0]
            a = add("Hoe zeg je 'district'?", "wijk", "de wijk", "--extra", "de wijken")
            b = add("Vul in: 'Er zit een ___ in het dak.' (a leak)", "lek", "lek & lekkage")
            probe = lambda: bridge(op="probe", collection=str(coll), note_type=ANKI_NOTE_TYPE, deck="NL::Woorden",
                                   tag="learn::nl")
            code, out = run("anki", "push", "nl", "--dry-run")
            assert code == 0 and "2 added" in out and probe()["notes_total"] == 0, out
            code, out = run("anki", "push", "nl")
            assert code == 0 and "2 handed over" in out and probe()["tagged_notes"] == 2, out
            assert run("anki", "push", "nl")[1].strip().endswith("nothing to hand over") and probe()["notes_total"] == 2
            # A crash after Anki's write: the note is in the collection, the item is not marked; the retry adopts it.
            c = add("Hoe zeg je 'thief'?", "dief", "de dief")
            item = {"key": anki_key("nl", c), "guid": anki_guid("nl", c), "tags": ["learn", "learn::nl"],
                    "fields": anki_fields("nl", next(r for r in read_jsonl(st.reviews_path) if r["id"] == c))}
            assert bridge(op="push", collection=str(coll), note_type=ANKI_NOTE_TYPE, deck="NL::Woorden", items=[item])["ok"]
            code, out = run("anki", "push", "nl")
            r = next(r for r in read_jsonl(st.reviews_path) if r["id"] == c)
            assert code == 0 and r["anki"]["action"] == "adopted" and probe()["notes_total"] == 3, out
            # The collection held open by another process (as the app holds it): refused, nothing marked.
            d = add("Hoe zeg je 'cause'?", "oorzaak", "de oorzaak")
            hold = subprocess.Popen([str(py), "-I", "-c", "import sys; from anki.collection import Collection; "
                                     "col = Collection(sys.argv[1]); print('open', flush=True); sys.stdin.read(); col.close()",
                                     str(coll)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            try:
                assert hold.stdout.readline().strip() == "open"
                code, out = run("anki", "push", "nl")
                r = next(r for r in read_jsonl(st.reviews_path) if r["id"] == d)
                assert code != 0 and ("Anki already open" in out or "Anki may be open" in out) and r["status"] == "active", out
            finally:
                hold.communicate("", timeout=60)
            assert run("anki", "push", "nl")[0] == 0 and probe()["notes_total"] == 4
            # The card is HTML-escaped on the way in; the review log comes back as hard words.
            assert bridge(op="test-answer", collection=str(coll), guid=anki_guid("nl", a), rating=1, times=2)["ok"]
            code, out = run("anki", "pull", "nl")
            cache = anki_cache(st, "nl")
            assert code == 0 and "hard: wijk" in out and cache["items"][a]["reps"] == 2, out
            pulled = bridge(op="pull", collection=str(coll), tag="learn::nl",
                            items=[{"key": anki_key("nl", b), "guid": anki_guid("nl", b)}])
            assert pulled["items"][anki_key("nl", b)]["fields"]["Back"] == "lek &amp; lekkage"
            # Rollback removes the notes through the API, after copying their logs onto the items.
            code, out = run("anki", "unlink", "nl", a, "--remove-notes", "--why", "selftest rollback")
            r = next(r for r in read_jsonl(st.reviews_path) if r["id"] == a)
            assert code == 0 and probe()["notes_total"] == 3 and r["status"] == "active" \
                and len(r["anki_log"][-1]["anki_revlog"]) == 2, out
            # Identity (2026-12-19): a bare note id is refused, and a stale id (another note's) removes nothing.
            ids = {r["id"]: r["anki"]["note_id"] for r in read_jsonl(st.reviews_path) if handed(r)}
            assert not bridge(op="remove", collection=str(coll), note_ids=[ids[c]])["ok"]
            res = bridge(op="remove", collection=str(coll), note_type=ANKI_NOTE_TYPE,
                         items=[{"key": anki_key("nl", b), "guid": anki_guid("nl", b), "note_id": ids[c]}])
            assert not res["ok"] and "stale note id" in res["error"] and probe()["notes_total"] == 3, res
            pulled = bridge(op="pull", collection=str(coll), tag="learn::nl",
                            items=[{"key": anki_key("nl", b), "guid": anki_guid("nl", b), "note_id": ids[c]}])
            assert pulled["items"][anki_key("nl", b)]["note_id"] == ids[b], pulled  # rediscovered, not c's history
            assert bridge(op="test-create", collection=str(Path(tmp) / "elsewhere.anki2"))["ok"] is False
    finally:
        ANKI_HOOKS.clear()
        ANKI_HOOKS.update(saved)


def selftest_formats(p: argparse.ArgumentParser) -> None:
    """Dutch format rotation, images and translation share in prep-check (owner, 2026-11-10, f065)."""
    with tempfile.TemporaryDirectory() as tmp:
        st = State(Path(tmp))
        now = dt.datetime(2026, 11, 8, 20, 0)
        run = lambda *a, at=now: _capture(st, p, at, *a)
        run("init")
        run("topic", "new", "dutch", "--type", "practical", "--goal", "g")
        d = st.topics_dir / "dutch"
        for prompt in ("Translate: a", "Translate: b", "Complete the gap: c"):
            run("review", "add", "--topic", "dutch", "--prompt", prompt, "--criterion", "c")  # due 11-11
        write_text(d / "page" / "dutch.html", '<textarea data-q="Q1" data-no-hint></textarea>'
                   + "".join(f'<textarea data-q="Review r00{i}" data-no-hint></textarea>' for i in (1, 2, 3)))
        base = ("# key\nReviews: r001-r003\n## Plan\n- r001-r003 on the page\n## Likely mistakes\n- x\n## Exit\nq\n"
                "## 10-minute version\nr001\n")
        key = d / "prep" / "2026-11-12.tutor-only.md"
        write_text(d / "prep" / "2026-11-09.tutor-only.md", base)  # a legacy key with no Format line
        write_text(key, base)
        code, out = run("prep-check", "dutch", "2026-11-12")
        assert code == 1 and "declares no main-activity format" in out, out
        assert "2 of 3 due reviews are 'Translate' prompts (r001, r002)" in out, out
        write_text(key, base + "Format: situation\nTranslate-override: selftest\n")
        code, out = run("prep-check", "dutch", "2026-11-12")
        assert code == 0 and "previous key 2026-11-09.tutor-only.md declares no Format" in out, out
        write_text(d / "prep" / "2026-11-10.tutor-only.md", base + "~~Format: image~~\n**Format:** situation\n")
        code, out = run("prep-check", "dutch", "2026-11-12")
        assert code == 1 and "format 'situation' repeats the previous key (2026-11-10.tutor-only.md)" in out, out
        write_text(key, base + "Format: situation\nFormat-repeat: owner asked for a second roleplay\n"
                   "Translate-override: selftest\n")
        code, out = run("prep-check", "dutch", "2026-11-12")
        assert code == 0 and "repeats" not in out, out
        # Image formats need an existing image under topics/dutch/; a written situation is not a substitute.
        write_text(key, base + "**Format:** image\nImage: images/scene.png\nTranslate-override: selftest\n")
        code, out = run("prep-check", "dutch", "2026-11-12")
        assert code == 1 and "format 'image' but the key names no existing image file" in out, out
        (st.home / "elsewhere.png").write_bytes(b"x")
        write_text(key, base + "Format: image\nImage: elsewhere.png\nTranslate-override: selftest\n")
        assert "names no existing image file" in run("prep-check", "dutch", "2026-11-12")[1]
        (d / "images").mkdir()
        (d / "images" / "scene.png").write_bytes(b"x")
        for ref in ("images/scene.png", "topics/dutch/images/scene.png", "![s](../images/scene.png)",
                    "file:///" + (d / "images" / "scene.png").resolve().as_posix()):
            write_text(key, base + f"Format: picture-sequence\nImage: {ref}\nTranslate-override: selftest\n")
            code, out = run("prep-check", "dutch", "2026-11-12")
            assert code == 0, (ref, out)
        # Rewriting one Translate prompt brings the share to half: no override needed.
        write_text(key, base + "Format: image\nImage: images/scene.png\n")
        assert "due reviews are 'Translate'" in run("prep-check", "dutch", "2026-11-12")[1]
        code, out = run("review", "edit", "r002", "--prompt", "Describe the picture: who waits, and why?")
        assert code == 0 and read_jsonl(st.reviews_path)[1]["edits"][0]["prompt"] == "Translate: b", out
        code, out = run("prep-check", "dutch", "2026-11-12")
        assert code == 0 and "Translate" not in out, out
        assert run("review", "edit", "r002")[0] != 0


def selftest_fsrs(p: argparse.ArgumentParser) -> None:
    import contextlib
    import io
    with tempfile.TemporaryDirectory() as tmp:
        st = State(Path(tmp))
        day0 = dt.date(2026, 11, 2)

        def run(day: dt.date, *argv) -> str:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                dispatch(st, p.parse_args(list(argv)), dt.datetime.combine(day, dt.time(7, 0)))
            return out.getvalue()

        def row(rid: str) -> dict:
            return next(r for r in read_jsonl(st.reviews_path) if r["id"] == rid)

        def add(kind: str = "pattern") -> str:
            return run(day0, "review", "add", "--topic", "dutch", "--prompt", "p", "--criterion", "c",
                       "--due", "today", "--kind", kind, "--allow-soon", "selftest").split()[0]

        run(day0, "init")
        run(day0, "topic", "new", "dutch", "--type", "practical", "--goal", "A2")
        # The formula reproduces the published parameters: at 90% retention the interval equals S.
        assert all(abs(fsrs_interval(fsrs_init_s(g)) - FSRS_W[g - 1]) < 1e-9 for g in range(1, 5))
        assert abs(fsrs_init_d(3) - (6.4133 - math.exp(0.8334 * 2) + 1)) < 1e-9

        # First due date of a new item: never tomorrow by default (owner, 2026-11-09: r011 duplicated S1,
        # answered the evening before). 3 days from a correct answer, 2 from an error; explicit flags win.
        def due_of(*extra) -> str:
            rid = run(day0, "review", "add", "--topic", "dutch", "--prompt", "q", "--criterion", "c", *extra).split()[0]
            return row(rid)["due"]
        assert due_of() == "2026-11-05"
        assert due_of("--error", "missed one") == "2026-11-04"
        assert due_of("--error", "minor", "--first-due-days", "4") == "2026-11-06"
        assert due_of("--due", "tomorrow", "--allow-soon", "selftest") == "2026-11-03"
        # The floor holds for explicit dates too (Astra borrow review, 2026-11-09).
        for extra in (("--due", "tomorrow"), ("--first-due-days", "1")):
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    due_of(*extra)
                raise AssertionError(f"{extra}: a first due date sooner than MIN_GAP_DAYS must be refused")
            except SystemExit as e:
                assert "MIN_GAP_DAYS" in str(e.code), e.code
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                p.parse_args(["review", "add", "--topic", "dutch", "--prompt", "q", "--criterion", "c",
                              "--due", "today", "--first-due-days", "3"])
            raise AssertionError("--due and --first-due-days together must be refused")
        except SystemExit:
            pass
        rows = read_jsonl(st.reviews_path)
        write_jsonl(st.reviews_path, rows[:-4])  # keep the ids below as they were (refused adds wrote nothing)

        # First review, each grade: again 2 (MIN_GAP_DAYS; FSRS alone gives under a day); a right answer moves
        # the item out (PASS_FLOOR, f136): hard at least 3 days, good at least 6, easy at least 10. The fuzz only
        # adds days to a floored interval.
        first = {}
        for grade in GRADES:
            rid = add()
            run(day0, "review", "result", rid, grade)
            first[grade] = row(rid)["interval"]
            assert row(rid)["history"][-1]["grade"] == grade and row(rid)["history"][-1]["elapsed_days"] == 0
        assert first["again"] == 2 and 3 <= first["hard"] <= 4 and 6 <= first["good"] <= 8 \
            and 10 <= first["easy"] <= 12, first
        assert row("r001")["lapses"] == 0, "a fail on the first grading is not a lapse"
        assert (pass_floor(1, 9, 9), pass_floor(2, 0, 0), pass_floor(2, 9, 30), pass_floor(3, 0, 0),
                pass_floor(3, 7, 7), pass_floor(3, 2, 9), pass_floor(4, 0, 0), pass_floor(4, 5, 5),
                pass_floor(4, 300, 300)) == (2, 3, 9, 6, 14, 18, 10, 15, MAX_INTERVAL)

        # The owner's cases (f136). r019: again, then good two days later: the gap must grow, not stay 2.
        rid = add("vocab")
        run(day0, "review", "result", rid, "again")
        day = dt.date.fromisoformat(row(rid)["due"])
        run(day, "review", "result", rid, "good")
        assert row(rid)["interval"] >= 6, row(rid)
        # r015: again twice (difficulty near the top, stability under a day), then good: at least 6 days.
        rid = add("vocab")
        for _ in range(2):
            run(dt.date.fromisoformat(row(rid)["due"]), "review", "result", rid, "again")
        day = dt.date.fromisoformat(row(rid)["due"])
        run(day, "review", "result", rid, "good")
        assert row(rid)["stability"] < 2 and row(rid)["interval"] >= 6, row(rid)
        # Each further right answer on the due day: good at least doubles, easy at least triples, hard never
        # shortens (and is at least 3 days); again falls back to the short gap.
        for grade, times in (("good", 2), ("easy", 3), ("hard", 1)):
            before, day = row(rid)["interval"], dt.date.fromisoformat(row(rid)["due"])
            run(day, "review", "result", rid, grade)
            assert row(rid)["interval"] >= max(before * times, PASS_FLOOR[GRADES[grade]][0]), (grade, before, row(rid))
        run(dt.date.fromisoformat(row(rid)["due"]), "review", "result", rid, "again")
        assert row(rid)["interval"] < 6, row(rid)
        # A deferred item answered right: the multiple applies to the days it really waited.
        rid = add()
        run(day0, "review", "result", rid, "good")
        late = day0 + dt.timedelta(days=row(rid)["interval"] + 5)
        run(late, "review", "result", rid, "good")
        assert row(rid)["interval"] >= 2 * row(rid)["history"][-1]["elapsed_days"], row(rid)

        # Aliases: pass = good, fail = again, recorded with both the typed outcome and the grade.
        rid = add()
        run(day0, "review", "result", rid, "pass")
        h = row(rid)["history"][-1]
        assert (h["result"], h["grade"]) == ("pass", "good") and 6 <= row(rid)["interval"] <= 8, h
        waited = row(rid)["interval"]  # graded on its due day: an early grade is refused (pilot fixes, 2026-12-12)
        run(day0 + dt.timedelta(days=waited), "review", "result", rid, "fail")
        h, r = row(rid)["history"][-1], row(rid)
        assert (h["result"], h["grade"], h["elapsed_days"], r["lapses"], r["state"]) == ("fail", "again", waited, 1, "relearning"), (h, r)

        # Repeated goods on the due day: intervals grow strictly until the item retires (> 120 days).
        rid, day, ivls = add(), day0, []
        while row(rid)["status"] == "active":
            run(day, "review", "result", rid, "good")
            if row(rid)["due"]:
                ivls.append(row(rid)["interval"])
                day = dt.date.fromisoformat(row(rid)["due"])
            assert len(ivls) < 12, ivls
        assert ivls == sorted(set(ivls)) and len(ivls) >= 3, ivls
        assert all(b >= 2 * a for a, b in zip(ivls, ivls[1:])), ivls
        assert row(rid)["due"] is None and row(rid)["history"][-1]["interval"] is None
        # Retired because the next interval (FSRS's, or twice the last one) would pass RETIRE_AFTER_DAYS.
        assert row(rid)["status"] == "retired" and ivls[-1] <= RETIRE_AFTER_DAYS + 8, (ivls, row(rid))

        # A lapse (again after goods) shortens the interval well below the last one.
        rid, day = add(), day0
        for _ in range(3):
            run(day, "review", "result", rid, "good")
            day = dt.date.fromisoformat(row(rid)["due"])
        before = row(rid)["interval"]
        run(day, "review", "result", rid, "again")
        assert row(rid)["interval"] < before / 2 and row(rid)["lapses"] == 1, (before, row(rid))

        # Leech: the fourth lapse flags the item; it stays active and status and list say so.
        rid, day = add("vocab"), day0
        run(day, "review", "result", rid, "good")
        for _ in range(4):
            day = dt.date.fromisoformat(row(rid)["due"])
            assert not row(rid).get("leech")
            run(day, "review", "result", rid, "again")
        r = row(rid)
        assert r["lapses"] == 4 and r["leech"] and r["status"] == "active", r
        listing = run(day, "review", "list")
        line = next(x for x in listing.splitlines() if x.startswith(rid))
        assert "vocab" in line and LEECH_NOTE in line, listing
        assert LEECH_NOTE in run(day, "status")
        lapses = row(rid)["lapses"]
        try:  # a second grade the same day is a duplicate, refused (pilot design, 2026-12-12)
            with contextlib.redirect_stdout(io.StringIO()):
                run(day, "review", "result", rid, "again")
            raise AssertionError("a second grade on the same day must be refused")
        except SystemExit as e:
            assert "already recorded" in str(e.code), e.code
        same = dict(row(rid))
        assert fsrs_review(same, "again", day)["elapsed_days"] == 0 and same["lapses"] == lapses  # same lapse

        # Retry after a miss and reteaching (Astra borrow review, 2026-11-09): history only; the miss stands.
        rid, day = add(), day0
        run(day, "review", "result", rid, "good")
        day = dt.date.fromisoformat(row(rid)["due"])
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                run(day, "review", "result", rid, "good", "--retry")
            raise AssertionError("--retry without today's unaided grade must be refused")
        except SystemExit:
            pass
        run(day, "review", "result", rid, "again")
        after_miss = {k: row(rid)[k] for k in ("due", "stability", "difficulty", "reps", "lapses", "state")}
        out = run(day, "review", "result", rid, "good", "--retry", "--note", "after reteaching")
        r = row(rid)
        assert {k: r[k] for k in after_miss} == after_miss and "schedule unchanged" in out, (after_miss, r)
        assert r["history"][-1]["retry"] and r["history"][-2]["grade"] == "again", r["history"]
        mig = dict(r, rung=1)
        mig.pop("stability")
        fsrs_migrate(mig)
        assert mig["reps"] == 2, "retries are not counted as graded reviews"

        # Migration of ladder-era rows (`rung`, no `stability`), on first touch only.
        old = {"topic": "dutch", "criterion": "c", "error": "", "evidence": "", "due": "2026-11-02", "status": "active"}
        rows = read_jsonl(st.reviews_path) + [
            dict(old, id="r900", prompt="old", created="2026-10-20", rung=2,
                 history=[{"date": "2026-10-23", "result": "pass", "note": ""}, {"date": "2026-10-26", "result": "pass", "note": ""}]),
            dict(old, id="r901", prompt="old2", created="2026-11-01", rung=0, history=[]),
            dict(old, id="r902", prompt="old3", created="2026-10-20", rung=0,
                 history=[{"date": "2026-10-21", "result": "pass", "note": ""}, {"date": "2026-11-01", "result": "fail", "note": ""}])]
        write_jsonl(st.reviews_path, rows)
        assert "old2" in run(day0, "review", "list")  # old rows list without conversion
        assert "stability" not in row("r900") and row("r900")["rung"] == 2
        r900 = row("r900")
        fsrs_migrate(r900)
        assert (r900["stability"], r900["state"], r900["last_review"], r900["reps"], r900["lapses"]) == (7.0, "review", "2026-10-26", 2, 0), r900
        assert r900["difficulty"] == fsrs_init_d(3) and r900["migrated_from_rung"] == 2 and "rung" not in r900
        run(day0, "review", "result", "r900", "good")  # 7 days after the last pass: on time, S grows
        r = row("r900")
        assert r["history"][-1]["elapsed_days"] == 7 and r["stability"] > 7 and r["interval"] > 7 and r["reps"] == 3, r
        assert "rung" not in r and "stability" not in row("r902"), "only the touched row is converted"
        run(day0, "review", "result", "r901", "good")  # never graded: an FSRS new card
        assert 6 <= row("r901")["interval"] <= 8 and row("r901")["reps"] == 1 and row("r901")["state"] == "review"
        r902 = row("r902")
        fsrs_migrate(r902)  # rung 0 after a fail: S0 of the last grade (again), one lapse
        assert (r902["stability"], r902["state"], r902["lapses"]) == (fsrs_init_s(1), "relearning", 1), r902


# ---------- cli ----------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="learn skill state")
    p.add_argument("--home", type=Path, default=None)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    sub.add_parser("selftest")
    s = sub.add_parser("status"); s.add_argument("--date"); s.add_argument("--topic")
    x = sub.add_parser("stamp", help="retired 2026-11-14 (no-op): readiness no longer uses block stamps")
    x.add_argument("slug", nargs="?"); x.add_argument("--date"); x.add_argument("--page"); x.add_argument("--baseline")
    for name in ("prep-check", "ready-check"):
        x = sub.add_parser(name); x.add_argument("slug"); x.add_argument("date", nargs="?")
        x.add_argument("--date", dest="date_opt"); x.add_argument("--page", help="the study page (default: session or meta page, else newest .html)")
        x.add_argument("--run-date", help="the day the session actually runs (start of a session: today); the review "
                       "selection is checked against the queue on that day (default: the booked date)")

    x = sub.add_parser("coverage", help="a topic's coverage ledger (coverage.md): what is owed; --done stamps rows")
    x.add_argument("slug"); x.add_argument("--date", help="the session's date (default: today)")
    x.add_argument("--done", nargs="*", metavar="ID", help="rows this session did: sets last and n, and Updated")
    x.add_argument("--theme", metavar="ID", help="start the next theme on --date")
    x.add_argument("--pick", action="store_true",
                   help="draw the main activity of the session prepared for --date by lot among the outcome rows "
                        "(weighted by how overdue each is); recorded in picks.jsonl and not redrawn (f139)")
    x.add_argument("--repick", metavar="WHY", help="draw again for --date and record the reason")
    x.add_argument("--evidence", metavar="WHERE", help="with --done on a baseline row: where its first answers, time "
                   "and provenance are kept (written under '## Baseline samples' in the ledger)")

    t = sub.add_parser("topic").add_subparsers(dest="action", required=True)
    x = t.add_parser("new"); x.add_argument("slug"); x.add_argument("--type", choices=TYPES, required=True); x.add_argument("--goal")
    x = t.add_parser("next"); x.add_argument("slug"); x.add_argument("--date", required=True)
    x.add_argument("--minutes", type=int, required=True); x.add_argument("--task", required=True)
    x.add_argument("--slot", choices=("morning", "evening"))
    x.add_argument("--at", help="pin a one-off start time HH:MM, outside the slots")
    x.add_argument("--page", help="bind this session to a specific study page path or filename")
    x = t.add_parser("prep"); x.add_argument("slug"); x.add_argument("--status", choices=("ready", "blocked"), required=True); x.add_argument("--note")
    x.add_argument("--date", help="which booked session (default: the earliest)"); x.add_argument("--slot", choices=("morning", "evening"))
    x.add_argument("--page", help="bind or update this session's study page path or filename")
    x.add_argument("--override", help="mark ready when only gate-side calibration/runner blocks remain; recorded on the session")
    x = t.add_parser("set"); x.add_argument("slug"); x.add_argument("--status", choices=("active", "paused", "done"), required=True)
    t.add_parser("list")

    r = sub.add_parser("review").add_subparsers(dest="action", required=True)
    x = r.add_parser("add"); x.add_argument("--topic", required=True); x.add_argument("--prompt", required=True)
    x.add_argument("--criterion", required=True); x.add_argument("--error"); x.add_argument("--evidence")
    g = x.add_mutually_exclusive_group(); g.add_argument("--due")
    g.add_argument("--first-due-days", type=int, choices=range(1, 31), metavar="N",
                   help=f"days until first due (default {FIRST_DUE_DAYS}, or {FIRST_DUE_DAYS_ERROR} with --error)")
    x.add_argument("--kind", choices=KINDS, default="pattern")
    x.add_argument("--target", help="the word(s) a vocab item is after, comma-separated; prep-check fails a vocab "
                   "item without one, a prompt that contains it, and a prompt with no forcing form (f111)")
    x.add_argument("--allow-soon", metavar="WHY", help=f"permit a first due date sooner than {MIN_GAP_DAYS} days (recorded)")
    x.add_argument("--supersedes", metavar="ID", help="this item is a part of a superseded combined item (fresh "
                   "schedule; nothing is copied from it)")
    card_args = lambda x: (
        x.add_argument("--answer", help="vocab: the learner-facing answer of its Anki card (the word with its article); "
                       "required for a word of an Anki topic, unless --tutor-only"),
        x.add_argument("--front", help="the card's cue when it differs from --prompt"),
        x.add_argument("--extra", help="a short learner-facing note on the back (plural, forms, accepted variants)"),
        x.add_argument("--tutor-only", metavar="WHY", help="keep this word item with the tutor (not handed to Anki)"))
    card_args(x)
    x.add_argument("--no-push", action="store_true", help="Anki topic: do not try the handoff now (anki push later)")
    x = r.add_parser("result"); x.add_argument("id"); x.add_argument("outcome", choices=(*GRADES, *GRADE_ALIASES)); x.add_argument("--note")
    x.add_argument("--retry", action="store_true",
                   help="a repair attempt after today's graded miss and reteaching: history only, schedule unchanged")
    x.add_argument("--correct", metavar="WHY", help="replace today's first-attempt grade or ungraded record (a cue "
                   "gave the answer, the delivery failed): the old record is kept, marked voided. A new grade is "
                   "refused for an item retired, superseded, not due, met in the last 2 days or already graded today")
    x = r.add_parser("ungraded", help="no grade for today's attempt (answer shown, target avoided, broken prompt, "
                     "delivery failed, assistance unknown): the date stays; today's grade, if any, is undone")
    x.add_argument("id"); x.add_argument("--why", required=True)
    x.add_argument("--exposed", action="store_true", help="the owner saw the answer (the page or earlier feedback "
                   "gave it): the item waits 2 days like after a check; without it nothing delays the item")
    x = r.add_parser("supersede", help="close a combined item as a record (history and schedule kept) before its "
                     "parts are added with review add --supersedes")
    x.add_argument("id"); x.add_argument("--why", required=True)
    x = r.add_parser("list"); x.add_argument("--due", action="store_true"); x.add_argument("--topic")
    x.add_argument("--date", help="with --due: the run date (default today)")
    x.add_argument("--budget", type=float, metavar="MIN", help="with --due: the review minutes of the session; prints "
                   "the selection that fits, in order, and a Reviews: line")
    x = r.add_parser("defer"); x.add_argument("id"); x.add_argument("--to", help=f"new due date (>= last check + {MIN_GAP_DAYS} days)")
    x = r.add_parser("edit", help="rewrite an item's prompt/criterion or name its target; schedule and history "
                     "unchanged (old text kept)")
    x.add_argument("id"); x.add_argument("--prompt"); x.add_argument("--criterion")
    x.add_argument("--target", help="the one word a vocab item is after; a graded item keeps its word")
    card_args(x)

    a = sub.add_parser("anki", help="opt-in per topic: word items go to an Anki deck (see references/anki.md)")
    a = a.add_subparsers(dest="action", required=True)
    x = a.add_parser("enable", help="opt the topic in: its collection and deck, in $LEARN_HOME/anki.json")
    x.add_argument("slug"); x.add_argument("--deck", required=True); x.add_argument("--collection")
    x.add_argument("--python", help="Anki's own Python (default: the Windows installer's)")
    x.add_argument("--backup-dir", help="where copies are kept before every write (default $LEARN_HOME/.anki-backups)")
    x = a.add_parser("disable", help="opt out (refused while items are scheduled in Anki)"); x.add_argument("slug")
    x = a.add_parser("check", help="config, app closed, a probe of a copy of the collection; changes nothing")
    x.add_argument("slug")
    x = a.add_parser("seed", help="give existing word items their cards from a seed file (all or nothing)")
    x.add_argument("slug"); x.add_argument("--file", help=f"default topics/<slug>/{ANKI_SEED}")
    x.add_argument("--dry-run", action="store_true")
    x = a.add_parser("push", help="hand waiting word items to Anki; verified before they leave the tutor queue")
    x.add_argument("slug"); x.add_argument("--ids", nargs="+", metavar="ID")
    x.add_argument("--dry-run", action="store_true", help="run the whole push on a copy of the collection")
    x = a.add_parser("pull", help=f"read the review log from a copy of the collection into topics/<slug>/{ANKI_HISTORY}")
    x.add_argument("slug")
    x = a.add_parser("hard", help="the hard words, from the last pull"); x.add_argument("slug")
    x.add_argument("--days", type=int, default=ANKI_HARD_DAYS); x.add_argument("--top", type=int, default=ANKI_HARD_TOP)
    x = a.add_parser("list", help="items in Anki and waiting for the handoff"); x.add_argument("slug")
    x = a.add_parser("unlink", help="bring items back to the tutor queue (rollback); --remove-notes removes their "
                     "notes from Anki after copying their review logs")
    x.add_argument("slug"); x.add_argument("ids", nargs="*"); x.add_argument("--all", action="store_true")
    x.add_argument("--why", required=True); x.add_argument("--remove-notes", action="store_true")
    x.add_argument("--dry-run", action="store_true")

    x = sub.add_parser("plan"); x.add_argument("--days", type=int, default=7); x.add_argument("--now")
    c = sub.add_parser("cal").add_subparsers(dest="action", required=True)
    x = c.add_parser("record"); x.add_argument("key"); x.add_argument("event_id")
    x = c.add_parser("forget"); x.add_argument("key")

    f = sub.add_parser("feedback").add_subparsers(dest="action", required=True)
    x = f.add_parser("add"); x.add_argument("text"); x.add_argument("--source", choices=("owner", "tutor"), default="owner"); x.add_argument("--topic")
    x.add_argument("--rule", help="cluster slug (see feedback rules / references/recurring-feedback.md)")
    x.add_argument("--escaped", help="the gate the failure got past (a script, the reader, the key, a rule applied by hand)")
    x = f.add_parser("list"); x.add_argument("--all", action="store_true")
    x = f.add_parser("tag"); x.add_argument("id"); x.add_argument("--rule"); x.add_argument("--escaped")
    x = f.add_parser("rules", help="rules by count; per check: caught / got past"); x.add_argument("--brief", action="store_true")
    x = f.add_parser("caught", help="a check stopped something: evidence that it works")
    x.add_argument("id"); x.add_argument("--note", required=True)
    x = f.add_parser("report", help="one local HTML page for the owner"); x.add_argument("--out")
    x = f.add_parser("resolve"); x.add_argument("id"); x.add_argument("--change", required=True)
    x.add_argument("--escaped", help="the gate it got past, when not yet on the row")
    x.add_argument("--replaces", nargs="+", help="check entries (row ids) of the same rule that this check replaces")
    x.add_argument("--extends", help="why none of the failed checks of the rule is replaced by this one")
    g = x.add_mutually_exclusive_group()
    g.add_argument("--check", help="the script/check that now enforces it (must name an existing file)")
    g.add_argument("--no-check-possible", help="why no script can check it (it goes on the session-start checklist)")
    x = f.add_parser("accept", help="the owner confirmed the change works; needs their own words")
    x.add_argument("ids", nargs="+"); x.add_argument("--quote", required=True)
    x = f.add_parser("reopen", help="the owner says the change did not hold; needs their own words")
    x.add_argument("ids", nargs="+"); x.add_argument("--quote", required=True)
    f.add_parser("triage", help="open rows oldest first with overdue flags, handed-off rows, stale awaiting rows")
    x = f.add_parser("handoff", help="another lane owns the fix"); x.add_argument("id"); x.add_argument("--to", required=True)
    x = f.add_parser("confirm", help="the batch of changes to put to the owner (one question)")
    x.add_argument("--topic"); x.add_argument("--min-age", type=int, default=0, help="only rows changed at least N days ago")
    x = f.add_parser("queue", help="queue counts (the weekly ai-hub check-in reads --json)"); x.add_argument("--json", action="store_true")
    return p


def dispatch(st: State, args, now: dt.datetime) -> None:
    today = now.date()
    if args.cmd == "init":
        cmd_init(st, args)
    elif args.cmd == "status":
        cmd_status(st, args, now)
    elif args.cmd in ("prep-check", "ready-check"):
        args.date = args.date or args.date_opt
        cmd_check(st, args, today)
    elif args.cmd == "topic":
        cmd_topic(st, args, now)
    elif args.cmd == "review":
        with reviews_lock(st):
            cmd_review(st, args, today)
    elif args.cmd == "feedback":
        cmd_feedback(st, args, today, now)
    elif args.cmd == "stamp":
        cmd_stamp(st, args, today)
    elif args.cmd == "coverage":
        cmd_coverage(st, args, today)
    elif args.cmd == "plan":
        cmd_plan(st, args, dt.datetime.fromisoformat(args.now) if args.now else now)
    elif args.cmd == "cal":
        cmd_cal(st, args)
    elif args.cmd == "anki":
        if args.action in ("seed", "push", "unlink"):
            with reviews_lock(st):
                cmd_anki(st, args, today)
        else:
            cmd_anki(st, args, today)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args()
    if args.cmd == "selftest":
        selftest()
        return
    dispatch(State(args.home or DEFAULT_HOME), args, dt.datetime.now())


if __name__ == "__main__":
    main()
