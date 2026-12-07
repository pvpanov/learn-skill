# Learn: study pages (build, Submit, verdicts, notifications)

Read when building or publishing a page, when a Submit, verdict or notification does not behave as `SKILL.md` says, and before running a drill on a cheaper model. This is the Rules bullet "Checks go on a page" in full. Moved unchanged from `SKILL.md` on 2026-11-16.

Sections cited by name: Start, Rules, Session shape, Close and Machine are in `SKILL.md`; "Prepare" is `prepare.md`; "What an explanation block has to do" and the question standard are in `authoring.md`; "Checks go on a page", "Text written during a session" and "One box per sub-question" are in `pages.md`; "Feedback on this skill", "Calendar" and "Scripts" are in `maintenance.md`.

- **Checks go on a page, not in the terminal** (owner, 2026-11-08: the terminal forces scrolling back and forth).
  No exception for material built from a source (owner, 2026-11-15, f103, after a source-based session ran as a
  reading brief and questions in chat: "you randomly decided to do terminal instead of fucking pages we spent tons
  of tokens to develop"; the formulas were unreadable in the terminal). For every session and topic type, put the questions, reading briefs and answer boxes on a page: an artifact with a db form,
  as with the Dutch Drill Book in `references/practical.md`. Build the page during prep, never during the slot. Every answer box gets its own **Submit to tutor**
  button (owner, 2026-11-08: one answer at a time, no typing "ready") and every non-Ask question/review box gets a **Hint** button (`button.tutor-hint`, owner 2026-12-06: requests escalating hints even when blank, rendered under the box; `data-no-hint` opts out), on every topic's page (owner, 2026-11-09:
  "learning overall", not tabpfn only). Use the shared `assets/submit-to-tutor.js`, never a per-page copy: give each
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
  the doc, pinned with `if_version`). The shared script shows it under the box at once and opens the fold it sits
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
  every box that teaches `data-explain="<id>"`. Each block is followed directly by an **"Ask about this" box**
  (`<div class="box ask">` with `<textarea data-q="Ask: <section>">`, submitted through the shared script like any
  answer; a question asked there is a side question, below) **and then by its own check question** (owner,
  2026-11-14: "good to also ask a question to check 'if anything is unclear'"). An Ask box alone is not a check:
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
  **Everything the owner answers goes in a page box, due reviews included** (owner, 2026-11-09, repeated: "many
  prompts, single submit" in chat broke this). Prep puts that day's due reviews on the page as boxes, each with its
  own Submit; a key that routes anything to chat is a prep defect. **One box per sub-question** (owner, 2026-11-09):
  each part ((a), (b)...) gets its own textarea and Submit, wrapped in `<div class="part">` so it has its own anchor
  and thread (the shared script anchors on `.part` and sends stem + part text); one box holding several
  sub-questions is a page defect. **Arm notifications at session start, yourself:**
  `ArtifactComments watch` on a link from a file arms auto-replies only if the owner pasted it, so republish the page
  (Artifact publish with its `url`, even a one-line date change) before the first question, then confirm
  `ArtifactComments watch` (no url) shows "auto-replies armed". Never ask the owner to paste a link or type "sent".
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
  material). A fork runs on its session's model and nothing overrides that, so the model is chosen by which
  session holds the watch: run the drill in its own session, `claude --model haiku --effort high`, load this
  skill there and arm the page from it. Measured 2026-11-15 (Claude Code 2.1.325): a Haiku 5.5 subagent loaded
  `ArtifactComments` and `ArtifactData`, read the Drill Book's threads and listed its `items`. From the tool's
  contract, not measured: any main-loop session (interactive, SDK, background) can hold a watch; a subagent or a
  print session cannot, so a Haiku subagent of this session cannot take the Submits. Not yet tried: one real
  Submit graded end to end in a Haiku session, and whether its verdicts hold up.
  Until a topic has its page, each chat verdict restates the question it grades in one line, so nothing needs
  scrolling up.
- **Running a study page outside Claude (`agy`, Codex, pi):** when `window.claude` is absent (outside a hosted Claude artifact),
  serve the page over `127.0.0.1` with `python $S/serve_page.py serve <page.html> [--port 8765]` (started unsandboxed on
  Windows so the owner's browser can reach it) and arm a background wakeup task with `python $S/serve_page.py wait
  <page.html>`. `submit-to-tutor.js` automatically posts each Submit to `/__tutor/submit` (`<page>.submissions.jsonl`)
  and streams inline verdicts from `/__tutor/events` (`<page>.verdicts.json`); write verdicts under the box with
  `python $S/serve_page.py verdict <page.html> --q "<data-q>" --verdict right|partial|wrong|answer|noted --text "..."`.
  During a slot, process changes get one line at the close, not in the middle of a question, and
  never with paths the owner might think they must open; fixes for the owner's own feedback follow "Feedback on
  this skill".
