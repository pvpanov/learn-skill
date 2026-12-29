# Word recall in Anki (opt-in per topic)

Read when a topic sends its words to Anki: adding a word item, preparing a session, cutover, rollback.

**Why.** A word check is quick, deterministic recall: see the cue, say the word in your head, reveal, grade
yourself. A tutor page adds nothing to that and costs a Submit, a fork and a verdict per word. Anki does it in
seconds and uses the existing Anki scheduling settings. Patterns, sentence production and context tasks stay with the tutor: they
need an answer judged, not a self-grade.

**One scheduler per word.** An item handed to Anki has `status: anki` in `reviews.jsonl`: it leaves the tutor
queue (`review list`, `status`, the `Reviews:` selection), `review result`, `ungraded`, `defer`, `edit` and
`supersede` refuse it, and `prep-check` fails a `Reviews:` line or an answer box that names it. Its tutor history,
schedule and earlier records stay on the row; `anki.before` keeps its status and due date at the handoff.

## The local configuration

`$LEARN_HOME/anki.json`, written by `learn.py anki enable` (never part of this skill):

```json
{"python": "<Anki's own python.exe>", "collection": "<profile folder>/collection.anki2",
 "backup_dir": "<optional; default $LEARN_HOME/.anki-backups>",
 "topics": {"<slug>": {"deck": "<the topic's own deck>", "since": "<date>"}}}
```

A topic is an Anki topic only when it is listed there. The generic `Default` deck is refused. The note type
`learn-recall` (fields Front, Back, Extra, LearnId; one card: Front, then Front + Back + Extra) and the deck are
created at the first push; an existing note type with other fields is refused, never changed (a field change
forces a full sync). Notes carry the guid `learn-<slug>-<id>`, the LearnId `<slug>-<id>` and the tags `learn`
and `learn::<slug>`.

## The card

A word item of an Anki topic carries `card: {front, back, extra}`, learner-facing only. The tutor's `criterion`,
error and evidence never leave `reviews.jsonl`.

- **front**: the cue (default: the item's prompt). It forces its word as a word prompt must: a gap with a cue in
  brackets, or "how do you say / hoe zeg je / hoe heet ...", and it does not contain the word (the f111 checks).
- **back**: the answer to say before revealing, with its article where the language has one. It contains the
  target. One word per card.
- **extra**: forms and the variants that also count as right, so the self-grade is not a judgment call.
- No side longer than 160 characters; no tutor-side text (ids, "ask once", "criterion", grades, card numbers).

`card_problems()` checks all of this in `review add`, `anki seed`, `anki push` (an item with a problem stays in
the tutor queue) and `prep-check` (FAIL).

## Adding a word (Close, step 2)

```
learn.py review add --topic <slug> --kind vocab --prompt "<cue>" --target <word> --answer "<word, with article>" `
  [--extra "<forms; also right: ...>"] [--front "<card cue, when it differs from the prompt>"] --criterion "..." --error "..."
```

On an Anki topic `--answer` is required for a `vocab` item, or `--tutor-only "<why>"` keeps it with the tutor (a
word that only makes sense in a sentence). The add then tries the handoff at once (`--no-push` skips it). When
Anki is open or the write fails, the item stays an ordinary active item in the tutor queue and the next
`anki push` hands it over. While more than one review block is due, a word with a card is not refused for lack
of `--error`: it does not load the tutor queue once handed over. `review edit ID --answer/--extra/--front` sets
or changes the card before the handoff; after it, the note is edited in Anki.

## The handoff (`anki push`)

1. The Anki app must be closed: the process list is read (`anki`, or a Python of Anki's install); a list that
   cannot be read refuses too. Anki also holds an open collection with an exclusive SQLite lock, which the bridge
   reports ("Anki already open") as a second guard.
2. `reviews.jsonl` and the collection file are copied to the backup folder (never pruned from here).
3. `scripts/anki_bridge.py`, run by Anki's own Python, adds the notes through the collection API (no SQL writes,
   so Anki's sync sees ordinary local edits), closes the collection, reopens it and verifies each note: guid,
   LearnId, one card, the deck.
4. Only verified items are marked `status: anki`. Anything else stays in the tutor queue with the reason printed.

A retry is safe: a note already in the collection with the item's guid (a crash after Anki's write, before
ours) is adopted, never added twice; Anki's text is kept if it differs. `--dry-run` runs the whole push on a copy
of the collection and prints each card; the collection itself is not opened.

## Hard words at prep (`anki pull`)

`anki pull <slug>` (Anki closed) reads each linked note's card and review log from a copy of the collection into
`topics/<slug>/anki-history.json`. A word is hard when, in the last 30 days, it got Again twice or more, has a
lapse, or got Again as its last answer; before its first Anki review, two or more tutor misses count. `status`
and `prep-check` (INFO) list the hardest 8. Use them **in a fresh context** in the session's main activity (the
text, the task, a question that needs the word), never as a review box: Anki schedules them. `prep-check` warns
when the pulled history is older than 7 days or was never pulled, when a note is gone from the collection (no
scheduler has that word: `anki unlink`), and when tagged notes are not linked to any item.

## Cutover and rollback

Cutover, Anki closed: `anki enable` → `anki check` → `anki seed --dry-run` → `anki seed` → `anki push --dry-run`
→ `anki push` → open Anki and sync. A seed file (`topics/<slug>/anki-seed.json`) gives existing word items their
cards: `{"cards": [{"id": ..., "target": ..., "front": ..., "back": ..., "extra": ...}, {"split": <old combined
id>, "target": ..., "front": ..., "back": ..., "criterion": ...}], "tutor_only": [{"id": ..., "why": ...}]}`. All
or nothing: an item whose target is no longer the one the seed names (it changed since the seed was written), a
card with a problem, or a status that does not fit refuses the whole file. A `split` supersedes the combined item
(history kept) and adds one fresh item per word, never copying the combined interval. A second run changes
nothing.

Rollback: `anki unlink <slug> <ids>|--all --why "..." [--remove-notes] [--dry-run]` brings items back to the
tutor queue with the status and due date they had at the handoff, marked `tutor_only` so that no later push
takes them again (`anki push --ids` does, on purpose). `--remove-notes` first copies each note's review log onto
the item (`anki_log`), then removes the notes through the API; a failed removal changes nothing. Without it the
notes stay in Anki: suspend or delete them there, or the word is scheduled twice. `anki disable` is refused while
any item is still in Anki. Last resort, Anki closed: restore the collection copy from the backup folder (after a
sync since, Anki will ask for a one-way sync).

## Limits

- Card text edited after the handoff lives in Anki; `learn.py` does not push edits to an existing note.
- Items handed over start as new cards in Anki; their tutor schedule is kept on the row, not copied.
- The app check knows the Windows installer layout and `anki` processes; another layout needs `python` set in
  `anki.json` to Anki's own interpreter.
