# Learn: study pages (build, Submit, verdicts, notifications)

Read when building or publishing a page, when a Submit, verdict or notification does not behave as `SKILL.md` says, and before running a drill on a cheaper model. This is the Rules bullet "Checks go on a page" in full. Moved unchanged from `SKILL.md` on 2026-11-16.

Sections cited by name: Start, Rules, Session shape, Close and Machine are in `SKILL.md`; "Prepare" is `prepare.md`; "What an explanation block has to do" and the question standard are in `authoring.md`; "Checks go on a page", "Text written during a session" and "One box per sub-question" are in `pages.md`; "Feedback on this skill", "Calendar" and "Scripts" are in `maintenance.md`.

- **Checks go on a page, not in the terminal** (owner, 2026-11-08: the terminal forces scrolling back and forth).
  No exception for material built from a source (owner, 2026-11-15, f103, after a source-based session ran as a
  reading brief and questions in chat: "you randomly decided to do terminal instead of fucking pages we spent tons
  of tokens to develop"; the formulas were unreadable in the terminal). For every session and topic type, put the questions, reading briefs and answer boxes on a page: an artifact with a db form,
  as with the Dutch Drill Book in `references/practical.md`. Build the page during prep, never during the slot. Every answer box gets its own **Submit to tutor**
  button (owner, 2026-11-08: one answer at a time, no typing "ready") and every non-Ask question box gets a **Hint** button (`button.tutor-hint`, owner 2026-12-06: requests escalating hints even when blank, rendered under the box; `data-no-hint` or `data-kind="recollection|roleplay|retake|log"` opts out; cold review boxes `rNNN` / `Review` omit the Hint button by default so cold recall is un-cued, and show it automatically when `<stem>.hints.json`, `data-hints="<n>"` or `data-with-hint` supplies prepared hints for that review box), on every topic's page (owner, 2026-11-09:
  "learning overall", not tabpfn only). Use the shared `assets/submit-to-tutor.js`, never a diverging per-page copy (`check_page.py` fails any local `submit-to-tutor.js` whose contents differ from `assets/submit-to-tutor.js`): give each
  answer `<textarea data-q="<label>">`, load `<script src="submit-to-tutor.js">` after the content, and publish
  with `files: {"submit-to-tutor.js": "<this skill>/assets/submit-to-tutor.js"}` plus
  `capabilities: {comments: {}, db: {}}` (a page with its own db rules restates them). **The verdict goes on the
  page, under the box** (owner, 2026-11-14: "i think you didn't post the answer", "i thought you're supposed to post
  these on the artifact": a comment-thread reply is invisible until the viewer enters comment mode, and its pin is
  hidden while the box's fold is closed). Whoever grades (the fork, or the main session filling in) writes, with
  the thread reply, `ArtifactData set` on that artifact: collection `verdicts`, `doc_id` = the box's label
  lower-cased with every run of non-alphanumerics turned into `-` ("Ask: E1a" -> `ask-e1a`), data
  `{q: "<data-q label, exact>", verdict: "right|partial|wrong|answer|noted", at: "<ISO time>", text: "<the verdict>"}`
  (plain text; `**bold**` and line breaks render; `\(...\)` is typeset; a later verdict for the same box overwrites
  the doc, pinned with `if_version`). A verdict opens with its conclusion: the page shows the first substantive
  sentence in bold (the shared script; a one-word opening such as "Right." is carried into the sentence after
  it; bold of your own in the opening line is left as written), so write that sentence as what the answer shows.
  Owner, 2026-12-10, f154, on a long verdict whose point sat in its last paragraph: "mb boldface 'What the
  construction shows'", "i didn't notice it at first". The shared script shows the verdict under the box at once and opens the fold it sits
  in. Page text never tells the owner to look in a thread. It sends label + answer + question via `comments.sendToClaude`,
  continues the box's thread on a resubmit, falls back to copy-to-clipboard, and fires `tutor-submitted` so a
  db page can save too (usage in the file's header). The watching tutor session is notified deterministically;
  grade with `ArtifactComments` in that thread. Start new pages from `assets/page-skeleton.html`.
  Run `python $S/check_page.py <page>` after writing and before every publish of a study page: it fails a page
  with answer boxes but no submit script, and checks the local `<script src>` files too. Never put raw invisible
  or line-separator characters in page JS; use `\uXXXX` escapes (owner, 2026-11-09: raw U+2028 in a regex killed
  the script, so no Submit button rendered for a day; an agent's file-write tool can also turn written escapes
  into raw characters, so check after writing).
  **Explanation blocks** (functional rules; `check_page.py` runs them on every page of every topic type): mark
  every box that teaches `data-explain="<id>"`. The page carries **margin comments**: `data-comments="on"` on the
  `submit-to-tutor.js` script tag (owner, 2026-12-09: "could we add a 'comment' functionality? that could appear
  on the side of the screen. instead of 'anything unclear' beneath each block"). Every block then has a Comment
  button beside it, and selecting text in a block or a question box offers a Comment chip that quotes the
  selection. **Since 2026-12-19 comments are on by default** (no attribute needed; `data-comments="off"` opts out) and
  a selection in any other text of the page (paragraph, list item, heading, quote, table cell, caption) gets the chip
  too: that element becomes the block, id `text-<hash of its text>`, re-found after a reload (owner, f173: "select a
  small piece of text & comment specifically on that ... same for the artifacts you host in the learning lane";
  `scripts/tests/test_comment_anywhere.py`). A hosted artifact gets this only when republished with the current
  script. The note and the tutor's reply sit in the margin beside the passage (inside the block, at its end,
  when the window has under 220 px to the right of it). **The column uses the window** (owner, 2026-12-10, f152:
  "the learning units should be wider - i have a lot of space to the left and to the right"): `.wrap` is 68rem,
  and from 1100 px the skeleton's "wide column" block centres the column and the rail together so the notes
  still fit beside the text; figures stay capped at 46rem. `render_check.py` measures it at a 1440 px window:
  the widest explanation block under 60% of the window fails, as does a rail that falls under its block, a page
  that scrolls sideways, or a display formula that scrolls while the window has room. A comment arrives like an answer, as kind `comment` with
  q `Comment: <block id> #<n>` (a follow-up in the same thread: `<that q> /<k>`), its text followed by
  `[on: "<quoted selection>"]`; the reply is a verdict doc for that q (`verdict: "answer"`), and a question asked
  there is a side question, below. The header of the page says so in one line. Tested 2026-12-09 on a locally
  served page (send, reply with formulas, reload from another device's state, follow-up, narrow window); under
  claude.ai it uses the same send path as Submit and is UNCHECKED there. A page built before that date may still
  carry the older form, an **"Ask about this" box** directly after each block (`<div class="box ask">` with
  `<textarea data-q="Ask: <section>">`); `check_explanations.py` accepts either and fails a block that has
  neither. **Each block is then followed by its own check question** (owner, 2026-11-14: "good to also ask a
  question to check 'if anything is unclear'"). A comment button or an Ask box alone is not a check:
  the learner would have to know already what they missed. The check is a question that would show whether the
  block was misunderstood, in a `.box.q` with its own answer box and Submit, before the next explanation block or
  the end of the section. One check may serve two adjacent blocks only when it needs both; then they are one
  `data-explain` block. A check question is page content like any other: the independent reader solves it blind
  and the key comparison covers it (Prepare step 5), it is not trivial for this owner, and it does not pre-empt a
  later question. The script also fails an empty or nested block, an empty `<figure>`, a display formula outside
  every marked block, and a `concept` or `paper` page with explanation blocks and not one drawn figure. It prints
  each block's word, formula and figure counts as `INFO`: facts, not limits. Whether a block is worth reading is
  judged by the independent reader, never by a count.
  **Text written during a session is page content too** (2026-11-14: three factual errors in one day came from
  verdicts and done-notes the tutor wrote while answering, none from prepared material; each was caught only by the
  next reader round, after the owner could have read it). A verdict or done-note states what the key holds; every
  number in it is recomputed; a general claim that goes beyond the key is first run through
  `python $S/check_explanations.py --audit <file>` (the cheap factual audit) or left out. Gap: nothing reads such
  text blind before the owner does; the next reader round covers it afterwards.
  **Everything the owner answers goes in a page box, selected reviews included** (owner, 2026-11-09, repeated:
  "many prompts, single submit" in chat broke this). Prep puts the reviews the key selects (`Reviews:`,
  `prepare.md` step 4) on the page as boxes, each with its own Submit and a label naming only its id (one enabled box per id;
  a disabled, read-only, worked-example or commented-out box does not count); on a db page the cards are checked
  from their export (`ArtifactData list` saved under `topics/<slug>/prep/<run date>.cards/`); due items not
  selected keep their dates and are not on the page; a key that routes a selected review to chat is a prep
  defect. **A repeated Submit of a box is not a new first attempt** (pilot design, 2026-12-12): the grade is
  recorded once (`review result` refuses a second one the same day); the verdict on a resubmission restates the
  first attempt's verdict and says what the new answer repairs, and a repair after reteaching is recorded with
  `--retry`. A Hint pressed before any answer is help (`prepared_hint` in the submission row): the item's grade
  is `again`, and it does not touch another item's grade.
  **When a verdict or hint does not reach the page** (pilot design, 2026-12-12): switch to the pretested
  alternative route (the local server below, or the published artifact), never a timed db check in chat. If
  neither works, pause the affected exercise or offer another prepared activity; the item is `review ungraded`
  (no evidence against the owner; `--exposed` only when the answer itself was shown), and the repair waits until after the slot. A timed sample starts only on a
  page that has delivered one hint and one verdict in this session. **One box per sub-question** (owner, 2026-11-09):
  each part ((a), (b)...) gets its own textarea and Submit, wrapped in `<div class="part">` so it has its own anchor
  and thread (the shared script anchors on `.part` and sends stem + part text); one box holding several
  sub-questions is a page defect. **Arm notifications at session start, yourself:**
  `ArtifactComments watch` on a link from a file arms auto-replies only if the owner pasted it, so republish the page
  (Artifact publish with its `url`, even a one-line date change) before the first question, then confirm
  `ArtifactComments watch` (no url) shows "auto-replies armed". Never ask the owner to paste a link or type "sent".
  **No session starts on a page whose Submit cannot wake the tutor** (owner, 2026-12-12, f163, f164: "are you not
  watching the submissions to tutor?", "you should enable watcher when hosting these by default", "default for the
  learning lane", "don't do these 'wait n minutes' thing"). Measured that day on Claude Code 2.1.346, where the
  artifact tools come from the `claude-artifacts` MCP server: the publish and `watch` both answered
  `wake: not_armed, no_address` for a local session (the tool: "only a cloud session can be woken"), the page's
  `sendToClaude` was refused before anything was written (no thread existed after seven Submits), and a db page
  such as the Dutch Drill Book swallows that refusal: the answer is saved and nobody is told. So: when arming
  does not answer "armed", the session's page is served locally, `serve_page.py serve <page>` plus
  `serve_page.py wait <page>` as a background task (it ends within a second of a Submit; "Running a study page
  outside Claude" below), with the hints in `<stem>.hints.json`. Before the first question, prove the path
  with one test Submit (POST `/__tutor/submit` with q `wake-test`, see the `wait` task end, then
  `verdict --q wake-test --verdict noted`). Never stand in for a wake with a timed check of the db in chat.
  Gap: the Drill Book itself (db cards, hint rounds, self-grading choice cards) has no local form yet; on
  2026-12-12 its remaining cards were moved to plain local pages.
  **A page moved off the Drill Book keeps each card's hints and stays one session** (owner, 2026-12-12, f165,
  f166). The first local page dropped the prepared session's cards and offered no hint on a word review ("for
  'the cause' i just have no clue - 1/2 hints would have been nice"), and a second version put the due reviews
  and the new technologie cards on one page ("learn not to mix the sessions together ... should be different
  docs"). So: one page per session, named `<session date>-<title>.html`, each with its own server port and
  its own `wait` task; a card copied from the db brings its `tutor.hints` into `<stem>.hints.json` unchanged;
  a card written in the slot gets its hints written with it (one or two, never the answer), and only a choice
  card or a card whose rule says `maxHints: 0` carries `data-no-hint`. Due reviews that belong to no prepared
  session are not added to another session's page.
  **What "armed" does (measured 2026-11-10, Claude Code 2.1.322):** a comment sent to Claude starts a background
  fork of the main session for that thread. The fork inherits the session's context, this skill included, so this
  skill is how to instruct it. When the fork finishes, the main session gets an `artifact-auto-react` task
  notification: within about a second if idle, or when the current turn ends if busy (measured 72 s); notices
  close together can be merged into one. **As the fork on a Submit thread, read the item's doc first** (`items`
  collection: `rounds[].hint`, `fb`): the thread shows only what was posted in it, and a hint the main session put
  on the card is not there. A verdict says what the owner found alone and what a hint supplied (2026-11-10: the
  card hint gave *sturen* and *monteur*, and the thread reply praised the owner for finding them unaided). For the
  same reason a hint written to a card goes in that item's thread too, in the same words, whoever writes it.
  **The doc's `tutor` object is the card's own rule, and it wins over anything general** (2026-11-19; f114, f117,
  f124, f135: four sessions of forks that replied in the thread only and broke the key). It is tutor-only (the
  page never renders it) and holds `mode` (word, pattern, build, sentence, production, free, guess, content,
  choice, explain), `expect`, `accept` (correct forms that are never called wrong), `wrong`, `hints[]` (use these
  words), `maxHints`, `rewrite` (false = never ask the owner to write again), `review` (the id to grade) and `do`
  (the instruction for this card in one paragraph). Follow `do`; never give more hints than `maxHints`; never ask
  for a rewrite when `rewrite` is false. A `choice` card is graded by the page itself from `answer` and `key`:
  nothing to write. Prep writes a `tutor` object on every card.
  Then do the whole job: post the hint or
  verdict in the thread (one error at a time, per the language rules), **write the same verdict to the page's
  `verdicts` collection** (above; this is what the owner sees), then `ArtifactData update` the item's
  `rounds`/`fb` pinned with `if_version`, then, only for a first unaided answer to a review item,
  `learn.py review result <id> <grade>`. **As the main session, on every `artifact-auto-react` notice**, read all
  threads (not only the one named) and the `items` collection, fill in any card update or grade the fork missed,
  never post a second reply, and say at most one line in chat. **Do not trust the fork: check.** Dump the
  collection (`ArtifactData list`, collection `items`, `out_dir` a scratch folder) and run
  `python scripts/check_cards.py <out_dir> --session <id>`: it FAILs an answered card with no `rounds`/`fb`, a fix
  with no verdict, `fb` without `fb.ok`, more hints than the card's `tutor.maxHints` (or any hint where
  `tutor.rewrite` is false), an unanswered Ask question, and lists the self-graded choice cards. Fix every FAIL
  line before anything else. During a drill keep the main session idle (no long
  tool runs) so notices land quickly. The owner never has to type to get feedback (owner, 2026-11-10, f061).
  **Drill checks on a cheaper model** (owner, 2026-11-10: Haiku for drill grading, the main model for core
  material; owner, 2026-12-26: **drill grading only on Haiku — explain/Ask cards stay on Opus**). A fork runs on its session's model and nothing overrides that, so the model is chosen by which
  session holds the watch: run the drill in its own session, `claude --model haiku --effort high`, load this
  skill there and arm the page from it. Measured 2026-11-15 (Claude Code 2.1.325): a Haiku 5.5 subagent loaded
  `ArtifactComments` and `ArtifactData`, read the Drill Book's threads and listed its `items`. From the tool's
  contract, not measured: any main-loop session (interactive, SDK, background) can hold a watch; a subagent or a
  print session cannot, so a Haiku subagent of this session cannot take the Submits. Not yet tried: one real
  Submit graded end to end in a Haiku session, and whether its verdicts hold up.
  Until a topic has its page, each chat verdict restates the question it grades in one line, so nothing needs
  scrolling up.
- **A session page carries that session's material only** (owner, 2026-12-10, f160, on a page that still held
  the two parts finished three weeks before, folded at the bottom with their boxes: "why is part 1 still on the
  stateful nets btw? shouldn't it be a different documents? this is from a while before"). Parts finished in an
  earlier sitting or session are not kept on it, folded or not: they move to their own page beside it
  (`<page stem>-parts-<n>.html`, with a `<stem>.verdicts.json` holding the verdicts of its boxes, so they still
  show there), and the session page restates in one line what it uses from them, with the link. Checked:
  `check_page.py` fails a fold whose summary announces earlier material ("Reference: parts", "done on", "nothing
  new", "earlier session") and which holds answer boxes (selftest). Gap: earlier material kept unfolded, or
  under another summary, is not seen by the script.
- **Running a study page outside Claude (`agy`, Codex, pi):** when `window.claude` is absent (outside a hosted Claude artifact),
  serve the page over `127.0.0.1` with `python $S/serve_page.py serve <page.html> [--port 8765]` (started unsandboxed on
  Windows so the owner's browser can reach it) and arm a background wakeup task with `python $S/serve_page.py wait
  <page.html>`. `submit-to-tutor.js` automatically posts each Submit to `/__tutor/submit` (`<page>.submissions.jsonl`)
  and streams inline verdicts from `/__tutor/events` (`<page>.verdicts.json`); write verdicts under the box with
  `python $S/serve_page.py verdict <page.html> --q "<data-q>" --verdict right|partial|wrong|answer|noted --text "..."`.
  **Prepared hints** (owner, 2026-12-10, f159: "hints should be prepared ahead of time also", "a limited number
  of them"): `<page stem>.hints.json` beside the page maps a box's `data-q` label to its one to three hints in
  order; it is written from the key's `HINTS` blocks by `test_student.py <page> --out <report> --hints --key
  <key>`, which also has the reader judge them. A Hint press is answered at once with the next hint as the
  box's `hint` verdict, and the submission row records `prepared_hint: <n>`, so the later verdict says what the
  owner found alone and what a hint supplied. `/__tutor/state` tells the page the count, so the button reads
  "Hint 2 of 3" and is disabled after the last (on a published artifact, `data-hints="3"` on the textarea does
  the same); a press after the last gets the last hint again with a line saying there are no more. Nobody
  writes a further hint by hand. A hint row with `prepared_hint` needs no reply. The file is read on every
  request; the server code itself is loaded at start, so a server started before 2026-12-10 22:00 serves
  prepared hints only after a restart.
  Margin comments come through the same inbox (`inbox --unanswered` shows them as `(comment)`); answer one with
  `verdict --q "Comment: <block> #<n>" --verdict answer`.
  **Progressive reveal (`data-reveal-after="<data-q>[, <data-q2>]"`, f161):** when a downstream explanation block or
  exercise would give away an earlier box's answer, add `data-reveal-after="A3"` to the downstream element instead
  of writing custom `[data-hidden]` CSS/JS. `submit-to-tutor.js` hides it until `A3` is submitted (or already has a
  non-hint verdict), renders a compact gate bar with a `"Show anyway"` escape hatch (which logs a `kind: "reveal"`
  exposure event in `<page>.submissions.jsonl` so `serve_page.py inbox` marks a subsequent answer `[EXPOSED]`),
  re-typesets MathJax and re-lays out margin rails on reveal, and exposes `TutorSubmit.revealAll()` so
  `render_check.py` verifies both initial gating and full revealed layout at 1440 px.
  **Stale-tab detection (`pageHash`, f167):** `/__tutor/state` and `/__tutor/events` include the current `pageHash`
  and static `boxes` of the file on disk. If the page is edited or rebuilt while a tab is open, the tab displays a
  sticky reload banner (*"This study page was updated on disk. Reload to see the current version (your typed drafts
  are saved)."*), and `POST /__tutor/submit` rejects obsolete `data-q` labels with `code: "stale_page"` instead of
  silently recording answers against removed questions. Do not leave stale local copies of `submit-to-tutor.js` in
  topic folders (`serve_page.py` serves `assets/submit-to-tutor.js` directly when no local copy exists, and
  `check_page.py` fails any out-of-date local copy).
  During a slot, process changes get one line at the close, not in the middle of a question, and
  never with paths the owner might think they must open; fixes for the owner's own feedback follow "Feedback on
  this skill".
