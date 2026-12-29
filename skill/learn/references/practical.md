# Practical skills: piano, guitar and voice, communication

The aim is a performance that is measurably better under realistic conditions. Feedback follows a
short attempt, not every movement.

## Common loop

1. **Baseline.** Record a short chunk, 4–8 bars or one phrase. For communication, one exchange.
2. **Owner first.** They name the weakest moment before seeing any report or hearing yours.
   Comparing their judgement with the measurement is itself training.
3. **Evidence.** Measured report first (`references/evidence.md`), then your reading, labelled
   *inferred*.
4. **One correction.** Pick a single change, for example: "left hand lands late on beat 3",
   "decision buried in sentence four". Then pick the drill:
   - slow it down;
   - isolate the chunk;
   - loop the transition across a chunk boundary (bad chunk boundaries become habits).
5. **Two focused takes,** then compare. If two takes are close, give the owner a blind A/B
   comparison before the numbers.
6. **Exit under changed conditions:**
   - at tempo;
   - from memory;
   - starting mid-phrase;
   - with an unexpected objection (communication).

Traps are mostly off here, except one: you misjudge a take on purpose and see whether they catch it.
Never give false technique advice.

**Study-page markup for live performance, recollection and roleplay boxes:** mark boxes where the owner logs a
real-world recollection, types an in-character roleplay turn, or records/evaluates a take with
`data-kind="recollection"`, `data-kind="roleplay"`, `data-kind="retake"`, or `data-kind="log"` on the
`<textarea data-q="...">`. `submit-to-tutor.js`, `check_page.py`, `render_check.py`, `test_student.py` and
`learn.py` treat those boxes consistently: no Hint button is shown, no `<p class="point">` ritual is forced, and
a practical page whose static boxes are all live performance/roleplay/recollection/log boxes (with 0 `data-explain`
blocks) owes no blind-solver round or key comparison.

## Piano (silent piano over MIDI)

1. Capture with `scripts/midi_capture.py` (check `--list` first; the first session verifies the
   port).
2. Compare with `scripts/midi_compare.py --ref <ref.mid> --take <take.mid> --from-bar a --to-bar b`.
   The reference is a score MIDI, or an earlier clean take at a slow tempo.
3. Work the worst bars it names: wrong, missed and extra notes, hesitations, timing outliers, tempo
   drift, velocity spread.
4. Expressive rubato shows up as timing deviation. Ask whether it was intended before calling it an
   error.

Store takes in `$LEARN_HOME/recordings/<slug>/`.

## Guitar and voice

1. Phone or interface recording, copied into `$LEARN_HOME/recordings/<slug>/` (cloud inbox script, Drive connector or USB).
2. For pitch work, record an **isolated** voice take as well. The analysis cannot separate voice from
   strummed guitar.
3. Measured: sung pitch against the target notes, onset timing and level
   (`references/evidence.md`, transcribe-performance).
4. Tone, breath support, placement and presence are not measured. Say so, and judge them from the
   owner's own A/B and their description, until a multimodal judge has been validated.

## Communication

Practise with text roleplay first. The point is phrasing and structure under pressure.

**Authenticity guard: no LLM clone** (owner, 2026-11-08; standing rule for every communication session).
The goal is better social skill with the owner's own voice kept.
- Never hand over lines to recite. Feedback names the *effect* of a line (opens a thread, closes it, edge,
  sounds like an interview) and leaves the wording to the owner. Every redo is written by the owner.
- Keep the owner's humour, bluntness, register and phrasing unless a line actually lands badly with the
  counterpart; "I'd phrase it differently" is not a correction.
- Watch for drift: if the owner's lines start sounding polished, balanced, over-qualified or assistant-like
  ("That's a great question!", tidy three-part answers), flag it as a defect like any sharp edge.
- If an example is truly needed, give 2–3 contrasting ones from different registers, never one model answer.
- Every few sessions, an outside model (Astra) reviews a session transcript for voice drift and for
  tutor rewrites that crept in; save it as `tutor-reviews/<date>-astra-comm-voice.md`.

**Setting up.** Ask for the real situation: who the other person is, what the owner wants, what they
fear will happen. Play the counterpart realistically: interrupt, deflect, object. Don't play a
pushover.

**Feedback during the roleplay** (revised after an outside review: per-turn grading trains self-monitoring):
- no tags during the scene; stay in character for 3–5 exchanges, then debrief;
- debrief separates the *observable* ("you changed topic without picking up his answer") from the *possible
  effect* ("that can feel impersonal"); one moment that mattered, then the owner rewrites that turn;
- two questions per line the owner can judge: "was my interest readable?" (tutor's call) and "would I
  actually say this?" (owner's call, final);
- vary counterparts: receptive, distracted, unavailable. Practise continuing when welcome, not only exiting;
- say the line aloud before typing it once spoken drills exist (TTS counterpart, owner records; measure
  latency, pauses, fillers only).

**Real attempts are the core; roleplay prepares them** (Sandstrom 2022, Taylor & Alden 2011):
- each real rep is a behavioural experiment: one predicted outcome → attempt → what observably happened;
- one cue–action plan per rep (implementation intention: "passing reception → greet"), never a script;
- drop one safety behaviour per experiment (e.g. withholding reactions until asked), one cue at a time;
- rejection practice = genuine, reasonable bids with uncertain outcome, never a rejection quota;
- pass = initiating, following an answer, offering something genuine, respecting disengagement; a smile,
  number or date is not the grade. Reconstructed transcripts are recollections, not evidence of feelings.

**Form by situation:**
- work: the decision or ask comes first;
- hard conversations: acknowledgement → position → ask;
- social: questions that open threads, and talking about yourself as well as asking. Don't call questions
  bad in general: follow-up questions (building on what they just said) raise liking (Huang et al. 2017,
  JPSP, d≈0.3, contested by Kluger & Malloy 2019). The "interview" defect is topic-switching questions with
  nothing of one's own;
- warmth: holding back to look safe (self-monitoring, rehearsing lines, minimal answers) reads as cold;
  dropping those safety behaviours raises felt authenticity (Plasencia et al. 2016). Use behavioural
  experiments: predict, drop one, compare;
- speaking: one idea per breath, ending on the point.

**Real-world check.** The owner tries it for real and reports back, or pastes a transcript. Compare
what they did with what they rehearsed. Real conversations count for more than roleplays.

## Languages (Dutch)

- **Correction loop: self-repair first, one error at a time** (owner f019/f020/f021; bounds from Astra,
  `$LEARN_HOME/tutor-reviews/2026-11-08-astra-dutch-2.md`).
  1. Keep the first attempt. Check that it is really unacceptable, not a valid variant.
  2. Pick one priority error: meaning-blocking errors first, then the current teaching target. At most 2 repair
     targets per response, and about 8–10 min of correction per session.
  3. Hint = location + the distinction to consider, never the answer ("in the clause after *waarom*, check the
     finite verb: embedded question"). "Word order?" is too vague.
  4. The owner rewrites the whole sentence (page: `rounds[{hint, fix}]`, the tutor appends `{hint}`). Each hint
     ends with "rewrite the whole sentence"; a described fix ("verb first") counts as the right idea, but still
     ask for the sentence.
  5. Partial progress earns one stronger hint and one more rewrite (at most 2 attempts per error). If the owner lacks
     the construction or makes no progress, give it.
  6. Then show the minimal corrected sentence (changed words in bold) and 1–2 lines of why. Every graded fix opens
     with a clear verdict, **correct** or **not yet**: in the card's tags (`ok` / `bad`) and in the first words of
     the thread reply. Highlights (`**x**`) mark only what differs from the owner's **latest** attempt (last
     `rounds[].fix`, else the answer). A correct fix gets `fb.corrected` with no `**` markers and an `ok` tag;
     repeating the correct sentence is fine, but never re-show it as if it were corrected (owner, 2026-11-10,
     f062). The page also enforces this: when `fb.corrected` minus `**` equals the latest attempt (ignoring
     whitespace and case) it drops the marks, labels the row "your fix" (not "corrected") and prefixes "your fix
     is correct"; otherwise, after a fix, it prefixes "not yet". The word "corrected" appears only when the
     tutor's sentence differs from the owner's latest attempt (owner, 2026-11-10: "don't say corrected if the fix
     is already correct"). In the thread and in chat, likewise: a correct fix is "correct", never "corrected".
     Always set `fb.ok` (true/false) when grading a fix: it overrides the page's text comparison, which ignores
     punctuation but cannot tell an optional improvement from an error (f064, 2026-11-10: a fix missing its final
     full stop showed "not yet"). `fb.ok` judges the latest attempt: when a first answer was an accepted other
     word and the second try is wrong, the card is marked not right and `fb.why` says the first answer counted
     (owner, 2026-11-23, f143: "why is fix correct for 34? i used op instead of bij"; `check_cards.py` fails it).
  7. One quick check per distinct target: a new carrier, model hidden, 30–90 s (`check{q, answer, verdict, ok}`).
  Correct directly, with no hint, for: unfamiliar fixed expressions, typos outside the target, constructions not
  yet taught, and a repair that failed within the bounds. One "ready" covers the whole batch. If feedback lands
  after the session, the repair moves into the next session's focused block.
- **Corrected patterns: immediate repair, then the one scheduler** (pilot design, 2026-12-12, replacing the
  Drill Book's own check ladder, which was a second review clock beside `learn.py review`). A corrected pattern
  gets its immediate check (step 7) and, when worth re-testing, one review item; that item's schedule is the
  only clock. A later communicative task may use the pattern where it fits. It replaces a due card only when it
  tests the same capability at comparable demand and that step is observable on its own, decided before seeing
  the answer, and it counts once. Record outcomes as independent / after hint (repair, not a pass) / looked up
  (assisted) / target not observed.
- **Words come back** (owner, 2026-11-15, f100: "i don't remember words, and on the next session i'm not prompted
  to remember the words that give me trouble"; `unknowns.md` had been write-only, 7 of 10 words never returned).
  Every word, phrase or structure the owner didn't know (asked about, looked up, given in a hint, corrected as a
  wrong word) goes into `topics/<slug>/unknowns.md` and gets its own `vocab` review item in the same session: one
  word per item, a short prompt (fill a gap with an English cue, or "how do you say ..."), its word in
  `--target`, and the item's id in the row's `review` column. `prep-check` fails a row without one, and a `vocab`
  item with no target, with its target in the prompt, or with no forcing form.
  **A word prompt forces its word** (owner, 2026-11-15: "for the words where you want me to do a particular one -
  you need to push me to do it"; r009's two situation cards were answered in correct Dutch by copying the task
  sentence, *in een ander huis wonen* and *naar een andere plek brengen*, so *verhuizen* and *neerzetten* were
  never shown, and r019's task sentence contained its own target, *sturen*). The prompt leaves one way to answer:
  a gap with a cue in English, or "how do you say <meaning>". Never a situation that other correct words can
  answer, and never a task sentence that contains the target or a paraphrase the owner can copy. A word card the
  owner answered with other correct Dutch was a broken prompt: `review ungraded`, rewrite it (`review edit
  --prompt`), and it is asked in the forcing form when next selected, not again on the spot. Each later sighting
  of the word in a task is a free extra retrieval; the FSRS item keeps its own schedule. An old item with two
  words keeps its history: in the pilot its schedule is left alone and its words are practised for diagnosis
  only; at rollout it is superseded (`review supersede`) and each word gets its own item from a fresh attempt
  (`review add --supersedes`), never the combined interval. On a later miss, only the word that failed is
  revisited.
  **On a topic whose words go to Anki** (`references/anki.md`) the item also gets its learner-facing card
  (`--answer`, the word with its article; `--extra` for forms and accepted variants) and is handed to Anki: word
  checks leave the page, and the 9 review minutes go to patterns. The hard words Anki reports come back in a
  fresh context in the main activity, never as a review box. Phrases and structures that need a sentence stay
  with the tutor (`--tutor-only`).
- **Due reviews take at most 9 minutes of a 30-minute session** (pilot design, 2026-12-12, replacing "about a
  third" of 2026-11-22: that day 19 word and 9 pattern reviews were due, 55½ planned minutes at 1½ a word and 3
  a pattern, at least seven blocks at 9 minutes, and the page had carried whatever did not fit). All reviews
  together, less if needed; the ledger's `Review-minutes: 9` lets `prep-check` hold the key to it. The selection:
  due words first; space kept for the oldest eligible pattern when both kinds wait; oldest due first within a
  kind, a prior miss first on a tie; items that would expose one another skipped. `learn.py review list --due
  --topic dutch --date <run date> --budget 9` prints it and the `Reviews:` line (four words and one pattern from
  the snapshot). The rest keeps its dates in the queue; the page carries only the selection, plus at most a
  compact route to optional practice. Repairing a miss uses the same budget; at the limit, stop starting cards
  and finish the current feedback. While more than one block is due, `review add` refuses an item without
  `--error`: no speculative cards for work that succeeded; new consequential errors and unknown words still get
  an item each, one target per item. After
  three ordinary blocks, compare the oldest waiting date, incoming items and first attempts completed: stuck
  oldest items mean a collision or an overloaded kind (replace optional new material with retrieval in
  context); intake still above capacity is reported to the owner once. Nothing is silently deleted, postponed
  or marked learned.
- **Drills run on a page, not in chat** (owner, 2026-11-08). The language drill-book artifact
  (source `topics/<slug>/drill-page/`)
  keeps items in its db collection `items` (id `<date>-b<batch>-<nn>`; fields `session`, `batch`, `n`, `en`,
  `answer`, `lookedUp`, `lookedUpWhat` (the owner's note of what they looked up; copy it into `unknowns.md`), `fb{corrected, alt[], why[], tags[{t,k:ok|bad|warn}]}`, `thread[{q,a}]`, optional `src{url,label}`: an https source
link shown under the prompt, for news and video items, since `en` is plain text). The tutor
  adds a batch with `ArtifactData batch` (no answer field, no pattern tags on open items, since a tag would reveal the target).
  Each open answer has its own **Submit to tutor** (shared `assets/submit-to-tutor.js`, 2026-11-09): it saves the answer
  to the db and posts it to the item's comment thread, which notifies the watching tutor; Ask, Submit fix and Answer
  notify the same way. Its label is the item's `review` id, else a `label` field (set `label: "complaint"` etc. on
  non-review items), else the doc id. The batch "Submit answers" + "ready" still works. The tutor reads, then writes
  `fb` and answers each open `thread` question. Publish with `files` + `capabilities: {db: <its rules>, comments: {}}`.
  `**x**` marks changed words, `*x*` marks Dutch in running text.
  Card kinds (2026-11-19): `kind: "explain"` = an explanation card with `parts[]` (`{type: text|notes|examples|table,
  title, text | items[] | head[] + rows[][]}`), an Ask box and no answer box; `kind: "choice"` = option buttons
  (`options[]`, `key` = index of the right one, `why`): the first press writes `answer` ("B: …") and the page shows
  right or wrong and `why` at once, with no tutor notice (read the results at the close, or with
  `scripts/check_cards.py`); anything else is a text card. Every card carries a tutor-only `tutor` object
  (`pages.md`): the Submit fork reads the doc first, so the card's rules sit there, not only in the key.
  The page shows only open work (owner, 2026-11-08). When a session's items are graded, or an open repair is
  covered by a scheduled review, export them to `topics/<slug>/sessions/<date>-drill-page.json` and delete them
  from the db; the errors log and review items keep the patterns. Export and delete are one step: an export
  without the delete leaves stale cards up (owner, 2026-11-10: 11-08 items still showed two days later, though
  exported). At every session start, list the `items` collection and delete any doc whose session is already in
  `sessions/*-drill-page.json`, before the first question.
- **Task instructions sit below the task's level** (owner, 2026-11-08: the dense stairwell prompt was not understood).
  Write situation and task prompts in short sentences, one fact each, plus 2–3 frame phrases (greeting, a proposal
  opener). Don't translate or gloss the whole prompt (owner, 2026-11-08): the owner asks about what they don't know
  through the page's question box, which every open item has. Each unknown word, phrase or structure goes into
  `topics/<slug>/unknowns.md` and comes back in a later task: what they don't know yet is material, not a failure.
- **Don't correct acceptable Dutch.** Before calling something an error, check that it isn't an acceptable
  alternative or a style preference. Mark optional improvements as optional; never log them as errors (Sol,
  `tutor-reviews/2026-11-08-sol-dutch.md`).
- A free answer that doesn't use the target is "no diagnostic opportunity" unless the task really called for it.
  Only count avoidance when the construction was the natural choice. **Two separate judgments** (pilot design,
  2026-12-12): a clear message arranging a different appointment succeeds even when a particular preposition
  never occurs. Accept the message, leave the word unobserved and ungraded (`review ungraded`; it keeps its
  date), and do not ask for it again on the spot; if exact retrieval matters, a constrained card asks for it on a
  later occasion. A task that explicitly required
  the form and got an incorrect attempt is a miss for that form.
- Grade the target pattern separately from unrelated slips. A response that avoids the target is "not
  observed", not a pass (Astra, `tutor-reviews/2026-11-08-astra-dutch.md`).
- **Formats rotate; translation is a diagnostic only** (owner, 2026-11-10, f065: three sessions ran as translation
  plus written situations). Review prompts vary their form: describe a picture, transform a sentence, complete a
  gap, respond to a situation (`learn.py review edit ID --prompt` rewrites one). English→Dutch translation stays
  within plan.md's weekly cap. Prep follows the coverage ledger and the current theme (next rule). The tutor
  sources all material itself and never waits for the owner:
  images are generated locally (GPU guard) or found online (free-licensed, saved under `topics/dutch/`, source
  URL in the key). A missing image is fixed during prep, never swapped for a written situation. `prep-check`
  enforces it: the key's `Format:` line, no repeat of the previous key's format without `Format-repeat: <reason>`,
  an existing image for `image`/`picture-sequence`, and at most half the due reviews "Translate" prompts unless
  the key has `Translate-override: <reason>`.
- **The coverage ledger decides what a session is, not a week table** (owner, 2026-11-18, f128–f132: seven
  sessions with no listening until the last, no speaking, no exam-form item, no picture, no theme, although
  plan.md promised a weekly rotation). `topics/dutch/coverage.md` lists what the course owes: outcome rows
  (listen, read, grammar, write, speak, transfer, exam-form), the repertoire of formats, card types and strands
  with the books they were seen in, the error patterns, dated rows, the themes with their word sets, and the cut
  list with reasons. Words, text, video, picture, grammar examples and task come from the current theme. The key
  says so (`Coverage: <ids>`, `Theme: <id>`) and `prep-check` fails a key that sits outside the theme or was
  written before the last session was recorded (`Coverage-skip:` / `Theme-skip: <reason>` are the outs). The
  close records the rows the session did: `learn.py coverage dutch --done <ids> --date <day>`. An exercise type is
  a means: repertoire rows only warn. A new exercise type or strand enters through the ledger with where it was
  seen and what it trains, never straight into a key.
- **The main activity is drawn, and the session is counted by kind of work** (owner, 2026-11-22, f139: "now we
  have grammar 2 times in a row. deliberate or random?", "the idea is that it should be random"; a grammar lesson
  had been followed by a session whose key said "not a grammar lesson" and spent 16.5 of 35.5 core minutes on
  word order, brought in through five ledger rows and the last session's error). Prep starts with
  `learn.py coverage dutch --pick --date <key date>`: one outcome row drawn by lot, its chance set by how
  overdue it is, the row of the last session excluded, the draw kept in `topics/dutch/picks.jsonl` and redrawn
  only with a recorded reason (`--repick`). The key carries `Picked: <id>`, names it in `Coverage:`, and counts
  its core minutes by kind of work: `Mix: words 5, grammar 9, read 8, write 7` (kinds: words, grammar, listen,
  read, write, speak, phrases; grammar is any card whose point is a form or word order, pattern reviews and
  A-or-B cards on forms included). `prep-check` fails a key with more than 35% on grammar outside the grammar
  lesson, more than 35% on words, a count below 80% of the stated minutes, or the same leading kind of work as
  the key before (`Mix-skip:` / `Mix-repeat: <reason>` for an owner request). Where the main activity was drawn,
  only grammar is barred from leading twice running; the draw may repeat any other kind, which is chance. Both checks start at the dates in
  the ledger head (`Pick-from`, `Mix-from`) and work for any topic that keeps a ledger. The tutor does not steer
  a session by the last remark or the last error: an error gets its review item, which comes back on its own
  schedule as one card; a wish of the owner's becomes a ledger row and takes its turn.
- **Initial measurement: a timed sample is the main activity** (pilot design, 2026-12-12). From the ledger's
  `Baseline-from`, `coverage dutch --pick` draws without replacement among the baseline rows still missing and
  feasible; a row in `Baseline-blocked` (speaking, until a recording method is agreed) stays visibly
  outstanding, and a typed answer never closes speaking. When every feasible row was drawn and repicked the draw
  stops rather than falling back to rotation: block the row or name the owner's substitute with `Coverage-skip:`. One unseen sample per skill from official practice
  material:
  - listening: one passage under its playback rules; keep the first answers and time, replay only for diagnosis;
  - reading: one text and its questions; keep the decisions, time and the key detail behind a miss;
  - writing: two sentence items and a short functional response; keep the unedited text, time, whether the
    recipient can act, and one consequential error;
  - speaking: two short and one medium response under the prompt's timing; keep the first take, completeness and
    time, from an agreed recording method or a teacher-observed attempt with provenance; pronunciation stays with
    the teacher.

  Before a sample starts, the page has delivered one hint and one verdict (`pages.md`). A sample that cannot run
  (no microphone, a failed recording) is redrawn with `--repick "<reason>"`; it is not recorded and is no evidence.
  An attempted sample is closed with `coverage dutch --done <row> --date <day it ran> --evidence "<where the first
  answers, time and provenance are kept>"`, which writes a dated line under the ledger's `## Baseline samples`; the
  day may be later than the booking but not before the draw or in the future. A row keeps its initial sample (a
  second `--done` is refused), and blank or "not attempted" evidence closes nothing. A key built on a
  baseline draw needs no `Theme:` line (official material; `prep-check` reads the draw). An explicit lesson
  request wins. A repeated sample uses comparable fresh material. A short sample informs instruction and cannot
  establish a CEFR level. When every feasible row has its sample, the draw returns to the weighted rotation.
- **An ordinary 30-minute lesson:** five to nine minutes of reviews, fifteen for one meaningful communicative task,
  the balance for diagnosis and another attempt. **Uncued communicative choice comes before and after targeted form
  drills:** open or anchor the main task with a short uncued message/response where the owner chooses the
  connectors and clause order themselves, drill only the 1–2 forms that actually need repair, and close with an
  uncued transfer response—never a 13-card stack where every prompt pre-names the exact connector (`"use 'omdat'"`)
  and removes structure selection. The task comes first when a warm-up could supply its answer, and
  the original attempt is kept once feedback starts.

**Delivery.** Delivery needs audio. Until it's validated, judge content and structure from text,
and judge delivery only from metrics (pace, pauses, filler words) if a transcript with timestamps
exists.
