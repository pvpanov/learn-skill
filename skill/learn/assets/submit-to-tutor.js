/* submit-to-tutor.js: the shared per-answer "Submit to tutor" for learn study pages (owner, 2026-11-09).
 *
 * Load it once, after the page content:  <script src="submit-to-tutor.js" [data-drafts="KEY"|"off"]></script>
 * Publish it as a supporting file:       files: {"submit-to-tutor.js": "<abs path of this file>"}
 * and declare                            capabilities: {comments: {}}  (plus whatever else the page uses, e.g. db).
 *
 * What it does
 * - Every textarea[data-q], including ones the page renders later, gets a Submit button and a status line.
 *   data-q is the label the tutor sees ("r003", "Q1a"); keep it unique on the page.
 * - Anchor (where the comment thread sits): closest [data-tutor-anchor], else the closest .part (one sub-question),
 *   else the closest .box / .item / section.
 * - Question text sent with the answer: textarea[data-question] when set; otherwise the outer box's stem
 *   ([data-stem] or its first <p>) plus the .part's first <p>.
 * - Text sent (one line, under 4 KiB): "<q> answer: <answer> || Question: <question>".
 * - A second submit from the same box in the same visit replies into the same thread (data-thread="new" opts out).
 * - Bar placement: after the textarea, or after the element whose id is in data-submit-after.
 * - data-clear-on-send empties the box after a successful send (roleplay turns typed into one box).
 * - Drafts: kept in localStorage per data-q (key = data-drafts, else "tutor-drafts:" + document.title);
 *   data-drafts="off" when the page keeps its own drafts.
 * - Falls back to copying (or selecting) the answer when comments are unavailable or the send fails.
 * - Verdicts ON THE PAGE (owner, 2026-11-14: a verdict that lives only in a comment thread is invisible until the
 *   viewer enters comment mode, and its pin is hidden inside a closed <details>). When the page declares the db
 *   capability, the script subscribes to the collection "verdicts" and shows each doc {q, text, at[, verdict]}
 *   directly under the box whose data-q equals q (plain text; **bold** and line breaks kept; the first substantive
 *   sentence is shown in bold unless the opening line has bold of its own; MathJax typeset when loaded). The tutor writes one doc per box (id = TutorSubmit.docId(q)) with the same text it posts in the thread.
 *
 * Hooks for pages with their own saving (e.g. a db form)
 * - "tutor-before-submit" (bubbles, cancelable) on the textarea; detail {q, answer}. Change detail.answer to add
 *   context; preventDefault() cancels the send.
 * - "tutor-submitted" (bubbles) after a successful send; detail {q, answer, text, threadId, el}. Fired on the
 *   textarea, or on document if the page re-rendered it away meanwhile. Save to your db here.
 * - window.TutorSubmit.send({q, answer, question, el, kind, threadKey, newThread}) -> Promise<{threadId, text}>,
 *   rejects {code}. Call it straight from a click handler (sendToClaude needs the viewer's recent gesture), e.g.
 *   before awaiting a db write. kind replaces the word "answer" ("question", "fix").
 * - window.TutorSubmit.wire(): attach now (a MutationObserver also does it).
 * - A button[data-tutor-copy-all] copies every answer on the page.
 *
 * Comments in the margin (owner, 2026-12-09: "a comment functionality ... on the side of the screen, instead of
 * 'anything unclear' beneath each block"). On by default since 2026-12-19 (owner: comments on every hosted
 * learning page, on any piece of selected text); data-comments="off" on this script tag turns them off.
 * - Every [data-explain] block (and any [data-comment="<id>"] element) gets a small Comment button beside it; a
 *   text selection inside a block or a question box shows a Comment chip that quotes the selection.
 * - A selection in any other text (paragraph, list item, heading, quote, table cell, caption) also gets the chip;
 *   that element is the block, id "text-<hash of its text>", so the note finds it again after a reload.
 * - The note is sent like an answer: q = "Comment: <block id> #<n>", kind "comment", answer = the text plus
 *   [on: "<quoted selection>"]. A follow-up in the same thread is q = "<that q> /<k>".
 * - The tutor's reply is a verdict doc for that q (collection "verdicts" / serve_page.py verdict --q "<q>"); it
 *   shows under the note, in the margin. Notes sit beside the passage when the window has room to the right of the
 *   block (220 px or more), otherwise inside the block, at its end.
 * - Notes are kept in localStorage; the local server also returns them in /__tutor/state ("comments").
 *
 * Keep this file ASCII: invisible or line-separator characters go in as \u escapes (check_page.py checks).
 */
(function () {
  'use strict';
  if (window.TutorSubmit) return;

  var me = document.currentScript;
  var draftsAttr = me ? me.getAttribute('data-drafts') : null;
  var KEY = draftsAttr === 'off' ? null : (draftsAttr || 'tutor-drafts:' + (document.title || location.pathname));
  var saved = {};
  if (KEY) { try { saved = JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch (e) { saved = {}; } }
  function persist() { if (KEY) { try { localStorage.setItem(KEY, JSON.stringify(saved)); } catch (e) {} } }

  var MAX_ANSWER = 2800, MAX_QUESTION = 700, MAX_BYTES = 4000;
  function clean(x) {
    return String(x == null ? '' : x)
      .replace(/[\u0000-\u001F\u007F\u00A0\u200B-\u200F\u2028\u2029\uFEFF]+/g, ' ')
      .replace(/\s+/g, ' ').trim();
  }
  function bytes(s) { try { return new TextEncoder().encode(s).length; } catch (e) { return s.length * 3; } }

  var commentsP = null;
  var localApi = false;
  function comments() {
    if (!commentsP) {
      commentsP = (window.claude && window.claude.use)
        ? Promise.resolve(window.claude.use('comments')).catch(function () { return null; })
        : Promise.resolve(null);
    }
    return commentsP;
  }

  function localEndpointOk() {
    return !(window.claude && window.claude.use) &&
      typeof window.fetch === 'function' &&
      (location.protocol === 'http:' || location.protocol === 'https:');
  }

  function anchorEl(t) {
    return t.closest('[data-tutor-anchor]') || t.closest('.part') || t.closest('.box, .item, section') || t;
  }
  function questionText(t) {
    if (t.hasAttribute('data-question')) return clean(t.getAttribute('data-question')).slice(0, MAX_QUESTION);
    var part = t.closest('.part');
    var outer = t.closest('.box, .item, section') || part;
    var stem = outer ? (outer.querySelector('[data-stem]') || outer.querySelector('p:not(.point)')) : null;
    if (stem && part && part.contains(stem) && outer !== part) stem = null;
    var own = part ? part.querySelector('p:not(.point)') : null;
    if (own === stem) own = null;
    return clean((stem ? stem.textContent.slice(0, 300) : '') + (own ? ' ' + own.textContent : '')).slice(0, MAX_QUESTION);
  }

  var threads = {};  // threadKey -> threadId, this visit only
  function sendLocal(o, ans, text, key) {
    var tid = o.newThread ? null : threads[key];
    return window.fetch('/__tutor/submit', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        q: o.q, kind: o.kind || 'answer', answer: ans,
        question: clean(o.question || ''), text: text,
        threadKey: key, threadId: tid || null, newThread: !!o.newThread, meta: o.meta || null
      })
    }).then(function (res) {
      if (!res || !res.ok) throw { code: 'no_comments' };
      return res.json();
    }).then(function (r) {
      if (!r || !r.ok) throw { code: (r && r.code) || 'error' };
      localApi = true;
      hasDb = true;
      if (r.threadId && !o.newThread) threads[key] = r.threadId;
      return { threadId: r.threadId || null, text: text };
    });
  }
  function send(o) {
    var ans = clean(o.answer);
    if (!ans) return Promise.reject({ code: 'empty' });
    if (ans.length > MAX_ANSWER) ans = ans.slice(0, MAX_ANSWER) + ' [cut at ' + MAX_ANSWER + ' characters]';
    var text = o.q + ' ' + (o.kind || 'answer') + ': ' + ans + (o.question ? ' || Question: ' + clean(o.question) : '');
    while (bytes(text) > MAX_BYTES) text = text.slice(0, text.length - 200);
    var key = o.threadKey || o.q;
    return comments().then(function (c) {
      if (!c) {
        if (localEndpointOk()) return sendLocal(o, ans, text, key);
        throw { code: 'no_comments' };
      }
      var el = o.el;
      if (el && !el.isConnected && el.id) el = document.getElementById(el.id) || el;
      var fresh = function () {
        return c.anchorFor(el).then(function (anchor) { return c.sendToClaude({ anchor: anchor, text: text }); });
      };
      var tid = o.newThread ? null : threads[key];
      var p = tid
        ? c.sendToClaude({ threadId: tid, text: text }).catch(function (err) {
            if (err && err.code === 'not_found') { delete threads[key]; return fresh(); }
            throw err;
          })
        : fresh();
      return p.then(function (r) {
        if (r && r.threadId && !o.newThread) threads[key] = r.threadId;
        return { threadId: r && r.threadId, text: text };
      });
    });
  }

  function failMessage(code) {
    if (code === 'stale_page') return 'This question is from an older version of the page. Reload this tab (your typed drafts are saved).';
    if (code === 'no_comments') return 'Sending is not available in this view.';
    if (code === 'claude_unavailable') return 'No tutor session is listening right now.';
    if (code === 'consent_required') return 'Not sent: commenting from this page was not allowed.';
    if (code === 'forbidden') return 'Commenting from this page is off here.';
    return 'Sending failed (' + (code || 'error') + ').';
  }

  var initialPageHash = null, staleBanner = null;
  function showStaleBanner() {
    if (staleBanner && staleBanner.isConnected) return;
    staleBanner = document.createElement('div');
    staleBanner.className = 'tutor-stale-banner';
    staleBanner.setAttribute('role', 'alert');
    staleBanner.style.cssText = 'position:sticky;top:0;z-index:80;display:flex;flex-wrap:wrap;gap:10px;align-items:center;' +
      'justify-content:space-between;padding:10px 14px;margin:0 0 12px;background:var(--accent-soft,#e2f1f2);' +
      'color:var(--fg,#1b2328);border:1px solid var(--accent,#0f6e78);border-radius:8px;font-size:.92rem;';
    var msg = document.createElement('span');
    msg.textContent = 'This study page was updated on disk. Reload to see the current version (your typed drafts are saved).';
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.textContent = 'Reload page';
    btn.style.cssText = 'padding:6px 12px;font-size:.86rem;';
    btn.addEventListener('click', function () { location.reload(); });
    staleBanner.appendChild(msg);
    staleBanner.appendChild(btn);
    var root = document.querySelector('.wrap') || document.body;
    if (root) root.insertBefore(staleBanner, root.firstChild);
  }
  function checkPageHash(ph) {
    if (!ph) return;
    if (!initialPageHash) { initialPageHash = ph; return; }
    if (ph !== initialPageHash) showStaleBanner();
  }

  var bars = {};   // q -> {b, h, s, bar, v}: the live controls (pages may re-render textareas)
  var state = {};  // q -> {msg, busy}: survives re-renders
  var hintCount = {}; // q -> number of hints requested this visit
  // A box has a fixed number of prepared hints (owner, 2026-12-10: "hints ahead of time - and a limited number of
  // them"). The local server reports it per box ({max, used} in /__tutor/state); elsewhere the box says it with
  // data-hints="3". The button then reads "Hint 2 of 3" and is disabled after the last. Cold review boxes (rNNN /
  // Review) measure recall without cues, so they show no Hint button unless prepared hints exist for that box.
  var hintInfo = {};
  function isColdReview(q) { return /^(?:review\b|r\d{3,}\b)/i.test(String(q || '').trim()); }
  function noHintBox(t, q) {
    return !!(t.closest && t.closest('.ask')) || /^Ask\s*:/i.test(q) || t.hasAttribute('data-no-hint') ||
      /^(?:recollection|roleplay|retake|log)$/i.test(t.getAttribute('data-kind') || '');
  }
  function hintEntry(q) {
    if (hintInfo[q]) return hintInfo[q];
    var id = docId(q);
    for (var k in hintInfo) if (Object.prototype.hasOwnProperty.call(hintInfo, k) && docId(k) === id) return hintInfo[k];
    return null;
  }
  function wantsHintNow(t, q) {
    if (noHintBox(t, q)) return false;
    if (!isColdReview(q)) return true;
    var i = hintEntry(q);
    return t.hasAttribute('data-hints') || t.hasAttribute('data-with-hint') || !!(i && i.max > 0);
  }
  function hintMax(q) {
    var i = hintEntry(q), x = bars[q];
    if (i && i.max > 0) return i.max;
    var a = x && x.t ? parseInt(x.t.getAttribute('data-hints'), 10) : 0;
    return a > 0 ? a : 0;
  }
  function hintUsed(q) { var i = hintEntry(q); return Math.max(hintCount[q] || 0, i && i.used ? i.used : 0); }
  function paintHint(q) {
    var x = bars[q];
    if (!x) return;
    if (!x.h && x.t && wantsHintNow(x.t, q)) attachHintButton(q);
    if (!x.h) return;
    var max = hintMax(q), used = hintUsed(q);
    x.hDone = !!max && used >= max;
    if (!max) x.h.textContent = used ? 'Another hint' : 'Hint';
    else if (x.hDone) x.h.textContent = 'No hints left (' + max + ' of ' + max + ' shown)';
    else x.h.textContent = 'Hint ' + (used + 1) + ' of ' + max;
    if (x.hDone) x.h.disabled = true;
    else if (!(state[q] && state[q].busy)) x.h.disabled = false;
  }
  function say(q, msg, busy) {
    state[q] = { msg: msg, busy: !!busy };
    var x = bars[q];
    if (x) { x.s.textContent = msg; x.b.disabled = !!busy; if (x.h) x.h.disabled = !!busy || !!x.hDone; }
  }
  // Verdicts under the box, from the page's db (collection "verdicts", one doc per box).
  var verdicts = {}, hasDb = false, waiting = {};  // waiting[q]: a newer answer was sent after the shown verdict
  // The first substantive sentence of a verdict is shown in bold, so the point is seen before the detail (owner,
  // 2026-12-10, on a verdict whose point sat in its last paragraph: "i didn't notice it at first"). The tutor's own
  // bold in the opening line wins; a verdict that is one sentence gets none. leadEnd(line) is where that sentence
  // ends in a line: after the first full stop, question or exclamation mark outside maths that closes at least four
  // words (so "Right." is carried into the sentence after it); the whole line when there is no such mark.
  function leadEnd(line) {
    var inMath = false;
    for (var i = 0; i < line.length; i++) {
      var c = line.charAt(i), n = line.charAt(i + 1);
      if (c === '\\') { if (n === '(' || n === '[') inMath = true; else if (n === ')' || n === ']') inMath = false; i++; continue; }
      if (c === '$') { inMath = !inMath; continue; }
      if (inMath || (c !== '.' && c !== '!' && c !== '?') || (n && !/\s/.test(n))) continue;
      var head = line.slice(0, i + 1);
      if (/(?:^|[\s(])(?:e\.g|i\.e|vs|cf|etc|approx|Fig|Eq)\.$/i.test(head)) continue;
      if (head.trim().split(/\s+/).length >= 4) return i + 1;
    }
    return line.length;
  }
  function leadPlan(text) {  // {line index: characters to show in bold}; empty when the tutor marked the opening
    var lines = String(text).split(/\r?\n/), plan = {}, total = 0, shown = 0;
    for (var k = 0; k < lines.length; k++) total += lines[k].trim().length;
    for (var j = 0; j < lines.length; j++) {
      var line = lines[j];
      if (!line.trim()) continue;
      if (line.indexOf('**') >= 0) return j === 0 || !shown ? {} : plan;
      var end = leadEnd(line);
      plan[j] = end; shown += line.slice(0, end).trim().length;
      if (line.slice(0, end).trim().split(/\s+/).length >= 4) break;  // a short opening line ("Right.") carries on
    }
    return shown >= total ? {} : plan;
  }
  function fillText(parent, text, lead) {  // plain text; **bold** and line breaks kept; lead: bold the first sentence
    var plan = lead ? leadPlan(text) : {};
    String(text).split(/\r?\n/).forEach(function (line, idx) {
      var row = document.createElement('div');
      if (!line.trim()) { row.style.height = '.5em'; parent.appendChild(row); return; }
      if (plan[idx]) {
        var ld = document.createElement('strong'); ld.className = 'tutor-lead'; ld.textContent = line.slice(0, plan[idx]);
        row.appendChild(ld); line = line.slice(plan[idx]);
      }
      line.split(/(\*\*[^*]+\*\*)/).forEach(function (bit) {
        if (/^\*\*[^*]+\*\*$/.test(bit)) { var st = document.createElement('strong'); st.textContent = bit.slice(2, -2); row.appendChild(st); }
        else if (bit) row.appendChild(document.createTextNode(bit));
      });
      parent.appendChild(row);
    });
  }
  function typeset(el) {
    try { if (window.MathJax && window.MathJax.typesetPromise) window.MathJax.typesetPromise([el]).catch(function () {}); } catch (e) {}
  }
  function docId(q) { return String(q).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '') || 'q'; }
  function showVerdict(q) {
    var x = bars[q];
    if (!x || !x.bar || !x.bar.isConnected) return;
    var v = verdicts[q];
    if (!v || !v.text) { if (x.v) x.v.hidden = true; return; }
    if (!x.v) {
      x.v = document.createElement('div');
      x.v.className = 'tutor-verdict';
      x.v.setAttribute('role', 'status');
      x.v.style.cssText = 'margin:.6rem 0 .2rem;padding:.55rem .75rem;border-left:3px solid var(--accent,#3aa6a6);' +
        'background:rgba(127,127,127,.10);border-radius:4px;font-size:.95em;line-height:1.5;overflow-wrap:anywhere;';
      x.bar.insertAdjacentElement('afterend', x.v);
    }
    var stamp = v.text + '|' + (v.at || '') + '|' + (waiting[q] ? 1 : 0);
    if (x.v.__stamp === stamp) { x.v.hidden = false; return; }
    x.v.__stamp = stamp;
    x.v.hidden = false;
    var fold = x.v.closest ? x.v.closest('details') : null;
    if (fold && !fold.open) fold.open = true;  // a verdict inside a closed fold would not be seen
    x.v.textContent = '';
    var head = document.createElement('div');
    head.style.cssText = 'font-size:.8em;letter-spacing:.04em;text-transform:uppercase;opacity:.75;margin-bottom:.25rem;';
    head.textContent = 'Tutor' + (v.verdict ? ' \u00b7 ' + v.verdict : '') + (v.at ? ' \u00b7 ' + String(v.at).slice(0, 16).replace('T', ' ') : '') +
      (waiting[q] ? ' \u00b7 for your earlier answer; a new reply is coming' : '');
    x.v.appendChild(head);
    fillText(x.v, v.text, v.verdict !== 'hint');
    x.v.style.opacity = waiting[q] ? '.6' : '1';
    typeset(x.v);
  }
  function showAllVerdicts() { for (var q in bars) if (Object.prototype.hasOwnProperty.call(bars, q)) showVerdict(q); }
  function applyVerdictDocs(docs) {
    var next = {};
    (docs || []).forEach(function (x) {
      if (!x || !x.q || !x.text) return;
      if (verdicts[x.q] && (verdicts[x.q].at !== x.at || verdicts[x.q].text !== x.text)) delete waiting[x.q];
      next[x.q] = x;
    });
    verdicts = next;
    showAllVerdicts();
    syncReveals();
    renderComments();
  }
  function watchLocalVerdicts() {
    if (!localEndpointOk()) return;
    var pull = function () {
      return window.fetch('/__tutor/state', { cache: 'no-store' }).then(function (r) {
        if (!r || !r.ok) return null;
        return r.json();
      }).then(function (st) {
        if (!st || !st.ok) return;
        localApi = true;
        hasDb = true;
        checkPageHash(st.pageHash);
        applyVerdictDocs(st.verdicts || []);
        if (st.hints) { hintInfo = st.hints; Object.keys(bars).forEach(paintHint); }
        if (st.comments) mergeComments(st.comments);
      }).catch(function () {});
    };
    pull().then(function () {
      if (!localApi) return;
      if (typeof window.EventSource === 'function') {
        try {
          var es = new window.EventSource('/__tutor/events');
          es.onmessage = function (ev) {
            try {
              var d = JSON.parse(ev.data || '{}');
              if (d && d.pageHash) checkPageHash(d.pageHash);
              if (d && d.verdicts) applyVerdictDocs(d.verdicts);
            } catch (e) {}
          };
        } catch (e) {}
      }
      setInterval(pull, 2500);
    });
  }
  function watchVerdicts() {
    if (!(window.claude && window.claude.use)) { watchLocalVerdicts(); return; }
    Promise.resolve(window.claude.use('db')).then(function (db) {
      if (!db || !db.collection) return;
      hasDb = true;
      db.collection('verdicts').onSnapshot(function (snap) {
        var list = [];
        (snap && snap.docs || []).forEach(function (d) {
          if (d.exists === false) return;
          var x = d.data ? d.data() : null;
          if (x && x.q && x.text) list.push(x);
        });
        applyVerdictDocs(list);
      }, function () {});
    }).catch(function () {});
  }

  function liveBox(q, t) {
    if (t && t.isConnected) return t;
    var all = document.querySelectorAll('textarea[data-q]');
    for (var i = 0; i < all.length; i++) if (all[i].getAttribute('data-q') === q) return all[i];
    return t;
  }
  function copyFallback(q, t, answer, why) {
    var txt = q + ': ' + String(answer || '').trim();
    var sel = function () {
      var box = liveBox(q, t);
      if (box && box.isConnected) { box.focus(); box.select(); }
      say(q, why + ' The answer is selected: press Ctrl+C and paste it into the chat.');
    };
    try {
      navigator.clipboard.writeText(txt).then(function () { say(q, why + ' Copied instead: paste it into the chat.'); }, sel);
    } catch (e) { sel(); }
  }
  function fire(t, name, detail) {
    var target = t && t.isConnected ? t : document;
    target.dispatchEvent(new CustomEvent(name, { bubbles: true, detail: detail }));
  }

  function attachHintButton(q) {
    var x = bars[q];
    if (!x || x.h || !x.t) return;
    var t = x.t;
    var h = document.createElement('button');
    h.type = 'button';
    h.className = 'tutor-hint';
    h.textContent = 'Hint';
    h.style.cssText = 'background:transparent;color:var(--accent,#0f6e78);border:1px solid var(--line,rgba(127,127,127,.45));font-weight:500;';
    x.bar.insertBefore(h, x.s);
    x.h = h;
    if (state[q]) h.disabled = state[q].busy;
    h.addEventListener('click', function () {
      var n = hintUsed(q) + 1, max = hintMax(q);
      if (max && n > max) { paintHint(q); return; }
      var draft = clean(t.value);
      var reqText = 'Hint #' + n + (draft ? ' (draft so far: ' + draft + ')' : ' (blank - need a nudge)');
      say(q, 'Requesting hint...', true);
      send({ q: q, kind: 'hint', answer: reqText, question: questionText(t), el: anchorEl(t), newThread: t.getAttribute('data-thread') === 'new' })
        .then(function (r) {
          hintCount[q] = n;
          say(q, hasDb ? 'Hint ' + n + (max ? ' of ' + max : '') + ' requested. It will appear here, under this box.'
                       : 'Hint #' + n + ' requested in the comment thread on this box.');
          paintHint(q);
          if (verdicts[q]) { waiting[q] = true; showVerdict(q); }
          fire(t, 'tutor-hint-requested', { q: q, hintNumber: n, draft: draft, text: r.text, threadId: r.threadId, el: t });
        })
        .catch(function (err) {
          var code = err && err.code;
          if (code === 'stale_page') { showStaleBanner(); say(q, failMessage(code), false); return; }
          if (code === 'rate_limited') { say(q, 'Too many sends in a row: wait a minute, then press Hint again.'); return; }
          say(q, '', false);
          copyFallback(q, t, 'Hint #' + n + (draft ? ' (my draft: ' + draft + ')' : ' (please give me a nudge)'), failMessage(code));
        });
    });
  }

  function wire(t) {
    if (t.__tutorWired) return;
    var q = t.getAttribute('data-q');
    if (!q) return;
    t.__tutorWired = true;
    if (KEY) {
      if (!t.value && (saved[q] || (t.id && saved[t.id]))) t.value = saved[q] || saved[t.id];
      t.addEventListener('input', function () { saved[q] = t.value; persist(); });
    }
    var bar = document.createElement('div'); bar.className = 'bar tutor-bar';
    var b = document.createElement('button'); b.type = 'button'; b.className = 'tutor-submit'; b.textContent = 'Submit to tutor';
    var s = document.createElement('span'); s.className = 'status'; s.setAttribute('role', 'status');
    bar.appendChild(b); bar.appendChild(s);
    var afterId = t.getAttribute('data-submit-after');
    var ref = (afterId && document.getElementById(afterId)) || t;
    ref.insertAdjacentElement('afterend', bar);
    bars[q] = { b: b, h: null, s: s, bar: bar, v: null, t: t };
    if (wantsHintNow(t, q)) attachHintButton(q);
    if (state[q]) { s.textContent = state[q].msg; b.disabled = state[q].busy; if (bars[q].h) bars[q].h.disabled = state[q].busy; }
    paintHint(q);
    showVerdict(q);

    b.addEventListener('click', function () {
      if (!clean(t.value)) { say(q, 'Write an answer first.'); return; }
      var ev = new CustomEvent('tutor-before-submit', { bubbles: true, cancelable: true, detail: { q: q, answer: t.value } });
      if (!t.dispatchEvent(ev)) return;
      var answer = ev.detail.answer;
      say(q, 'Sending...', true);
      send({ q: q, answer: answer, question: questionText(t), el: anchorEl(t), newThread: t.getAttribute('data-thread') === 'new' })
        .then(function (r) {
          say(q, hasDb ? 'Sent to the tutor. The reply will appear here, under this box.'
                       : 'Sent to the tutor. The reply arrives in the comment thread on this box.');
          if (verdicts[q]) { waiting[q] = true; showVerdict(q); }
          if (t.hasAttribute('data-clear-on-send')) { t.value = ''; if (KEY) { delete saved[q]; persist(); } }
          markRevealed(q, 'answered', true);
          fire(t, 'tutor-submitted', { q: q, answer: answer, text: r.text, threadId: r.threadId, el: t });
        })
        .catch(function (err) {
          var code = err && err.code;
          if (code === 'stale_page') { showStaleBanner(); say(q, failMessage(code), false); return; }
          if (code === 'rate_limited') { say(q, 'Too many sends in a row: wait a minute, then press Submit again.'); return; }
          if (code === 'empty') { say(q, 'Write an answer first.'); return; }
          say(q, '', false);
          copyFallback(q, t, answer, failMessage(code));
        });
    });
  }

  // ---- Comments in the margin (data-comments="on"; see the header) ----
  var CMT_ON = !!me && me.getAttribute('data-comments') !== 'off';
  var CMT_KEY = 'tutor-comments:' + (draftsAttr && draftsAttr !== 'off' ? draftsAttr : (document.title || location.pathname));
  var CMT_SEL = '[data-explain], [data-comment]';
  var CARD = 'background:var(--surface,#fff);border:1px solid var(--line,rgba(127,127,127,.45));' +
    'border-left:3px solid var(--accent,#3aa6a6);border-radius:6px;padding:8px 10px;display:flex;' +
    'flex-direction:column;gap:6px;overflow-wrap:anywhere;';
  var GHOST = 'font-size:.78rem;font-weight:500;line-height:1.2;padding:4px 10px;background:var(--surface,transparent);' +
    'color:var(--muted,#667);border:1px solid var(--line,rgba(127,127,127,.45));border-radius:999px;cursor:pointer;align-self:flex-start;';
  var SMALL = 'font-size:.82rem;line-height:1.2;padding:6px 12px;';
  var HEAD = 'font-size:.72rem;letter-spacing:.04em;text-transform:uppercase;opacity:.75;';
  var cmts = [];    // {q, block, quote, frac, text, at, parent}
  var rails = [];   // {el, id, rail, btn, list, compose, dirty}
  var cmtStamp = null, cmtInit = false, chip = null, layQueued = false;
  if (CMT_ON) { try { cmts = JSON.parse(localStorage.getItem(CMT_KEY) || '[]') || []; } catch (e) { cmts = []; } }
  function cmtPersist() { try { localStorage.setItem(CMT_KEY, JSON.stringify(cmts)); } catch (e) {} }
  function cmtFind(q) { for (var i = 0; i < cmts.length; i++) if (cmts[i].q === q) return cmts[i]; return null; }
  function mergeComments(list) {
    if (!CMT_ON) return;
    var changed = false;
    (list || []).forEach(function (x) {
      if (!x || !x.q || cmtFind(x.q)) return;
      var m = x.meta || {};
      cmts.push({ q: x.q, block: m.block || '', quote: m.quote || '', frac: +m.frac || 0,
                  text: m.text || x.answer || '', at: x.at || '', parent: m.parent || '' });
      changed = true;
    });
    if (changed) { cmtPersist(); renderComments(); }
  }
  function blockId(el) {
    var a = el.getAttribute('data-explain') || el.getAttribute('data-comment');
    if (a) return a;
    if (!el.classList.contains('box') || el.classList.contains('ask')) return '';
    var t = el.querySelector('textarea[data-q]');
    return t ? t.getAttribute('data-q') : '';
  }
  var TEXT_SEL = 'p, li, h1, h2, h3, h4, h5, blockquote, figcaption, td, th, dd, dt, pre';
  function textHash(el) {  // stable id for a plain text block: FNV-1a over its words
    var t = clean(el.textContent || '').slice(0, 160), h = 2166136261;
    for (var i = 0; i < t.length; i++) { h ^= t.charCodeAt(i); h = Math.imul(h, 16777619) >>> 0; }
    return t ? 'text-' + h.toString(36) : '';
  }
  function textBlock(el) {
    if (!el || !el.closest || el.closest('button, nav, .tutor-cmt-chip')) return null;
    var b = el.closest(TEXT_SEL);
    if (!b) return null;
    var outer = b.parentElement && b.parentElement.closest('li, blockquote, td, th');  // the whole item, not its inner <p>
    if (outer) b = outer;
    if (!b.getAttribute('data-comment')) { var id = textHash(b); if (!id) return null; b.setAttribute('data-comment', id); }
    return b;
  }
  function blockOf(el) {
    if (!el || !el.closest || el.closest('.tutor-cmt-rail, .tutor-bar, .tutor-verdict, textarea')) return null;
    var b = el.closest(CMT_SEL) || el.closest('.box');
    if (b && blockId(b)) return b;
    return textBlock(el);
  }
  function relinkText() {  // after a reload: give each text block a stored note sits on its id back
    var want = {};
    cmts.forEach(function (c) { if (/^text-/.test(c.block || '')) want[c.block] = 1; });
    if (!Object.keys(want).length) return;
    var all = document.querySelectorAll(TEXT_SEL);
    for (var i = 0; i < all.length; i++) {
      var el = all[i];
      if (el.closest('.tutor-cmt-rail') || el.getAttribute('data-comment')) continue;
      var outer = el.parentElement && el.parentElement.closest('li, blockquote, td, th');
      if (outer) continue;
      var id = textHash(el);
      if (want[id]) { el.setAttribute('data-comment', id); delete want[id]; }
    }
  }
  function findBlock(id) {
    var all = document.querySelectorAll(CMT_SEL + ', .box');
    for (var i = 0; i < all.length; i++) if (!all[i].closest('.tutor-cmt-rail') && blockId(all[i]) === id) return all[i];
    return null;
  }
  function localIso() {  // local wall time, so a note's HH:MM matches the clock the reader sees
    var d = new Date(), p = function (n) { return (n < 10 ? '0' : '') + n; };
    return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()) + 'T' + p(d.getHours()) + ':' + p(d.getMinutes()) + ':' + p(d.getSeconds());
  }
  function hhmm(at) { var m = /T(\d\d:\d\d)/.exec(String(at || '')); return m ? m[1] : ''; }
  function mk(tag, css, text) {
    var e = document.createElement(tag);
    if (css) e.style.cssText = css;
    if (text != null) e.textContent = text;
    return e;
  }
  function railFor(block) {
    if (block.__cmtRail) return block.__cmtRail;
    var id = blockId(block);
    if (!id) return null;
    if (window.getComputedStyle(block).position === 'static') block.style.position = 'relative';
    var rail = mk('div'); rail.className = 'tutor-cmt-rail';
    var btn = mk('button', GHOST, 'Comment'); btn.type = 'button'; btn.className = 'tutor-cmt-add';
    btn.title = 'Ask or note something about this block. Select text first to quote it.';
    var list = mk('div', 'display:flex;flex-direction:column;'); list.className = 'tutor-cmt-list';
    rail.appendChild(btn); rail.appendChild(list);
    block.appendChild(rail);
    var r = { el: block, id: id, rail: rail, btn: btn, list: list, compose: null, dirty: false };
    block.__cmtRail = r;
    rails.push(r);
    btn.addEventListener('click', function () {
      var rect = block.getBoundingClientRect();  // open the box near what is on screen, not at the block's top
      var frac = rect.top < 0 && rect.height ? Math.min(0.95, (80 - rect.top) / rect.height) : 0;
      openComposer(r, { quote: '', frac: frac, parent: '' });
    });
    try { if (window.ResizeObserver) new window.ResizeObserver(queueLayout).observe(block); } catch (e) {}
    return r;
  }
  function layoutRail(r) {
    var b = r.el;
    if (!b.isConnected) return;
    b.style.minHeight = '';
    var rect = b.getBoundingClientRect();
    if (!rect.width) return;  // inside a closed fold
    var room = document.documentElement.clientWidth - rect.right - 28;
    var kids = Array.prototype.slice.call(r.list.children);
    if (room >= 220) {
      r.rail.style.cssText = 'position:absolute;top:0;left:calc(100% + 14px);width:' + Math.min(340, Math.floor(room)) +
        'px;display:flex;flex-direction:column;font-size:.86rem;line-height:1.45;text-align:left;';
      var h = b.offsetHeight, y = r.btn.offsetHeight;
      kids.forEach(function (n) {
        var mt = Math.max(8, Math.round((+n.getAttribute('data-frac') || 0) * h) - y);
        n.style.marginTop = mt + 'px';
        y += mt + n.offsetHeight;
      });
      if (y > h) b.style.minHeight = y + 'px';
    } else {
      r.rail.style.cssText = 'position:static;display:flex;flex-direction:column;font-size:.9rem;line-height:1.45;' +
        (kids.length ? 'border-top:1px dashed var(--line,rgba(127,127,127,.45));padding-top:8px;' : '');
      kids.forEach(function (n) { n.style.marginTop = '8px'; });
    }
  }
  function layoutAll() { layQueued = false; rails.forEach(layoutRail); }
  function queueLayout() {
    if (layQueued) return;
    layQueued = true;
    // a frame may never come (background tab, headless render): the timer is the fallback
    if (window.requestAnimationFrame) window.requestAnimationFrame(layoutAll);
    window.setTimeout(function () { if (layQueued) layoutAll(); }, 120);
  }
  function turn(card, c) {
    card.appendChild(mk('div', HEAD, 'You' + (hhmm(c.at) ? ' \u00b7 ' + hhmm(c.at) : '')));
    card.appendChild(mk('div', 'white-space:pre-wrap;', c.text));
    var v = verdicts[c.q];
    if (v && v.text) {
      var a = mk('div', 'background:rgba(127,127,127,.10);border-radius:4px;padding:6px 8px;display:flex;flex-direction:column;gap:2px;');
      a.className = 'tutor-cmt-reply';
      a.appendChild(mk('div', HEAD, 'Tutor' + (hhmm(v.at) ? ' \u00b7 ' + hhmm(v.at) : '')));
      fillText(a, v.text);
      card.appendChild(a);
      return true;
    }
    card.appendChild(mk('div', 'color:var(--muted,#667);font-size:.92em;', 'Sent. The reply will appear here.'));
    return false;
  }
  function noteCard(r, c, orphan) {
    var card = mk('div', CARD); card.className = 'tutor-cmt';
    card.setAttribute('data-frac', orphan ? 1 : (c.frac || 0));
    card.setAttribute('data-cq', c.q);
    if (orphan) card.appendChild(mk('div', HEAD, 'On ' + c.block + ' (an earlier version of this page)'));
    if (c.quote) card.appendChild(mk('div', 'color:var(--muted,#667);font-style:italic;border-left:2px solid var(--line,rgba(127,127,127,.45));padding-left:8px;', '\u201c' + c.quote + '\u201d'));
    var answered = turn(card, c);
    cmts.forEach(function (k) { if (k.parent === c.q) answered = turn(card, k); });
    if (answered) {
      var rb = mk('button', GHOST, 'Reply'); rb.type = 'button';
      rb.addEventListener('click', function () { openComposer(r, { quote: '', frac: c.frac || 0, parent: c.q }); });
      card.appendChild(rb);
    }
    return card;
  }
  function renderComments() {
    if (!CMT_ON) return;
    var stamp = JSON.stringify(cmts.map(function (c) { var v = verdicts[c.q] || {}; return [c.q, v.at || '', (v.text || '').length]; })) + '|' + rails.length;
    if (stamp === cmtStamp) return;
    cmtStamp = stamp;
    var roots = {};
    cmts.forEach(function (c) {
      if (c.parent) return;
      var el = findBlock(c.block), r = el ? railFor(el) : null, orphan = false;
      if (!r) { r = rails[rails.length - 1]; orphan = true; }
      if (!r) return;
      (roots[rails.indexOf(r)] = roots[rails.indexOf(r)] || []).push({ c: c, orphan: orphan });
    });
    rails.forEach(function (r, i) {
      if (r.compose) { r.dirty = true; return; }  // never redraw under an open box
      r.dirty = false;
      r.list.textContent = '';
      (roots[i] || []).sort(function (a, b) { return (a.c.frac - b.c.frac) || (a.c.at < b.c.at ? -1 : 1); })
        .forEach(function (x) { r.list.appendChild(noteCard(r, x.c, x.orphan)); });
      if (r.list.childNodes.length) typeset(r.list);
    });
    queueLayout();
  }
  function closeComposer(r) {
    if (r.compose && r.compose.parentNode) r.compose.parentNode.removeChild(r.compose);
    r.compose = null;
    if (r.dirty) { cmtStamp = null; renderComments(); } else queueLayout();
  }
  function openComposer(r, o) {
    if (r.compose) closeComposer(r);
    var box = mk('div', CARD); box.className = 'tutor-cmt-compose';
    box.setAttribute('data-frac', o.frac || 0);
    if (o.quote) box.appendChild(mk('div', 'color:var(--muted,#667);font-style:italic;border-left:2px solid var(--line,rgba(127,127,127,.45));padding-left:8px;', '\u201c' + o.quote + '\u201d'));
    var ta = mk('textarea', 'min-height:4.4rem;font-size:.9rem;');
    ta.setAttribute('aria-label', o.parent ? 'Reply to the tutor' : 'Comment on ' + r.id);
    ta.placeholder = o.parent ? 'Reply' : 'Question or comment';
    var row = mk('div', 'display:flex;flex-wrap:wrap;gap:8px;align-items:center;');
    var sb = mk('button', SMALL, 'Send'); sb.type = 'button'; sb.className = 'tutor-cmt-send';
    var cb = mk('button', GHOST + 'align-self:center;', 'Cancel'); cb.type = 'button';
    var st = mk('span', 'color:var(--muted,#667);font-size:.92em;'); st.setAttribute('role', 'status');
    row.appendChild(sb); row.appendChild(cb); row.appendChild(st);
    box.appendChild(ta); box.appendChild(row);
    var before = null;  // keep the box beside the passage it is about
    Array.prototype.some.call(r.list.children, function (n) {
      if ((+n.getAttribute('data-frac') || 0) > (o.frac || 0)) { before = n; return true; }
      return false;
    });
    r.list.insertBefore(box, before);
    r.compose = box;
    layoutRail(r);
    try { ta.focus({ preventScroll: true }); box.scrollIntoView({ block: 'nearest' }); } catch (e) { ta.focus(); }
    cb.addEventListener('click', function () { closeComposer(r); });
    var go = function () {
      var raw = String(ta.value || '').trim().slice(0, MAX_ANSWER);
      if (!clean(raw)) { st.textContent = 'Write something first.'; return; }
      var q, n = 1;
      if (o.parent) { while (cmtFind(o.parent + ' /' + n)) n++; q = o.parent + ' /' + n; }
      else { while (cmtFind('Comment: ' + r.id + ' #' + n)) n++; q = 'Comment: ' + r.id + ' #' + n; }
      sb.disabled = true; st.textContent = 'Sending...';
      send({ q: q, kind: 'comment', answer: raw + (o.quote ? ' [on: "' + o.quote + '"]' : ''), question: '', el: r.el, newThread: true,
             meta: { block: r.id, quote: o.quote || '', frac: o.frac || 0, parent: o.parent || '', text: raw } })
        .then(function () {
          cmts.push({ q: q, block: r.id, quote: o.quote || '', frac: o.frac || 0, text: raw, at: localIso(), parent: o.parent || '' });
          cmtPersist();
          r.dirty = true;
          closeComposer(r);
        })
        .catch(function (err) {
          sb.disabled = false;
          st.textContent = failMessage(err && err.code) + ' Your text is still in the box.';
        });
    };
    sb.addEventListener('click', go);
    ta.addEventListener('keydown', function (ev) { if (ev.key === 'Enter' && (ev.ctrlKey || ev.metaKey)) { ev.preventDefault(); go(); } });
  }
  function hideChip() { if (chip) chip.style.display = 'none'; }
  function onSelect() {
    var sel = window.getSelection ? window.getSelection() : null;
    if (!sel || sel.isCollapsed || !sel.rangeCount) { hideChip(); return; }
    var range = sel.getRangeAt(0);
    var node = range.commonAncestorContainer;
    var block = blockOf(node.nodeType === 1 ? node : node.parentElement);
    var quote = clean(sel.toString()).slice(0, 240);
    if (!block || !quote) { hideChip(); return; }
    var rects = range.getClientRects();
    var last = rects.length ? rects[rects.length - 1] : range.getBoundingClientRect();
    var br = block.getBoundingClientRect();
    if (!chip) {
      chip = mk('button', GHOST + 'position:absolute;z-index:50;box-shadow:0 1px 4px rgba(0,0,0,.25);color:var(--accent,#0f6e78);', 'Comment');
      chip.type = 'button'; chip.className = 'tutor-cmt-chip';
      chip.addEventListener('mousedown', function (ev) { ev.preventDefault(); });  // keep the selection
      chip.addEventListener('click', function () {
        var c = chip.__ctx, r = c && railFor(c.block);
        hideChip();
        try { window.getSelection().removeAllRanges(); } catch (e) {}
        if (r) openComposer(r, { quote: c.quote, frac: c.frac, parent: '' });
      });
      document.body.appendChild(chip);
    }
    chip.__ctx = { block: block, quote: quote,
                   frac: br.height ? Math.max(0, Math.min(0.97, (range.getBoundingClientRect().top - br.top) / br.height)) : 0 };
    chip.style.display = 'block';
    var sx = window.pageXOffset || 0, sy = window.pageYOffset || 0;
    chip.style.left = Math.min(sx + last.right + 6, sx + document.documentElement.clientWidth - 96) + 'px';
    chip.style.top = (sy + last.bottom + 4) + 'px';
  }
  function setupComments() {
    if (!CMT_ON) return;
    if (!cmtInit) {
      cmtInit = true;
      document.addEventListener('mouseup', function () { setTimeout(onSelect, 0); });
      document.addEventListener('keyup', function (ev) { if (ev.shiftKey || ev.key === 'Shift') setTimeout(onSelect, 0); });
      window.addEventListener('resize', queueLayout);
      window.addEventListener('load', queueLayout);
      document.addEventListener('toggle', queueLayout, true);
    }
    relinkText();
    var blocks = document.querySelectorAll(CMT_SEL), fresh = false;
    for (var i = 0; i < blocks.length; i++) {
      if (!blocks[i].__cmtRail && !blocks[i].closest('.tutor-cmt-rail') && railFor(blocks[i])) fresh = true;
    }
    if (fresh) { cmtStamp = null; renderComments(); }
  }

  function wireCopyAll(btn) {
    if (btn.__tutorWired) return;
    btn.__tutorWired = true;
    var s = document.createElement('span'); s.className = 'status'; s.setAttribute('role', 'status');
    btn.insertAdjacentElement('afterend', s);
    btn.addEventListener('click', function () {
      var all = Array.prototype.slice.call(document.querySelectorAll('textarea[data-q]'));
      var text = all.map(function (t) { return t.getAttribute('data-q') + ': ' + (t.value.trim() || '(blank)'); }).join('\n\n');
      var fallback = function () {
        var fb = document.getElementById('tutorCopyFallback');
        if (!fb) {
          fb = document.createElement('textarea'); fb.id = 'tutorCopyFallback'; fb.setAttribute('aria-label', 'Answers to copy');
          fb.style.minHeight = '10rem';
          s.insertAdjacentElement('afterend', fb);
        }
        fb.value = text; fb.hidden = false; fb.focus(); fb.select();
        s.textContent = 'Copy blocked here. The text is selected below; press Ctrl+C.';
      };
      try { navigator.clipboard.writeText(text).then(function () { s.textContent = 'Copied. Paste it into the chat.'; }, fallback); }
      catch (e) { fallback(); }
    });
  }

  // ---- Progressive reveal (data-reveal-after="A3[, A4]"; f161) ----
  var REVEAL_KEY = draftsAttr === 'off' ? null : ('tutor-revealed:' + (draftsAttr || (document.title || location.pathname)));
  var revealed = {};
  if (REVEAL_KEY) { try { revealed = JSON.parse(localStorage.getItem(REVEAL_KEY) || '{}') || {}; } catch (e) { revealed = {}; } }
  function revealPersist() { if (REVEAL_KEY) { try { localStorage.setItem(REVEAL_KEY, JSON.stringify(revealed)); } catch (e) {} } }
  function isRevealedFor(req) {
    var id = docId(req);
    if (revealed[id]) return true;
    for (var k in verdicts) {
      if (Object.prototype.hasOwnProperty.call(verdicts, k) && docId(k) === id && verdicts[k].text && verdicts[k].verdict !== 'hint') return true;
    }
    return false;
  }
  function markRevealed(q, why, save) {
    revealed[docId(q)] = why || 'answered';
    if (save) revealPersist();
    syncReveals();
  }
  function syncReveals() {
    var els = document.querySelectorAll('[data-reveal-after]');
    for (var i = 0; i < els.length; i++) {
      var el = els[i];
      var reqs = String(el.getAttribute('data-reveal-after') || '').split(',').map(clean).filter(Boolean);
      var missing = reqs.filter(function (r) { return !isRevealedFor(r); });
      if (missing.length) {
        el.__revealMissing = missing;
        if (!el.hidden) el.hidden = true;
        if (!el.hasAttribute('data-tutor-gated')) el.setAttribute('data-tutor-gated', '1');
        var labelText = 'Continues after ' + missing.join(', ') + (missing.length > 1 ? ' are' : ' is') + ' submitted.';
        if (!el.__revealGate) {
          var gate = mk('div', 'display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between;' +
            'padding:10px 14px;border:1px dashed var(--line,rgba(127,127,127,.45));border-radius:8px;color:var(--muted,#667);font-size:.9rem;');
          gate.className = 'tutor-reveal-gate';
          var lbl = mk('span', '', labelText);
          var skip = mk('button', GHOST, 'Show anyway');
          skip.type = 'button';
          skip.className = 'tutor-reveal-skip';
          (function (targetEl) {
            skip.addEventListener('click', function () {
              var cur = targetEl.__revealMissing || [];
              cur.forEach(function (r) {
                revealed[docId(r)] = 'skip';
                send({ q: r, kind: 'reveal', answer: '[revealed before answering]', el: targetEl, newThread: true }).catch(function () {});
              });
              revealPersist();
              syncReveals();
            });
          })(el);
          gate.appendChild(lbl);
          gate.appendChild(skip);
          gate.__label = lbl;
          el.__revealGate = gate;
        }
        if (el.__revealGate.__label.textContent !== labelText) el.__revealGate.__label.textContent = labelText;
        if (!el.__revealGate.isConnected) el.insertAdjacentElement('beforebegin', el.__revealGate);
      } else if (el.hidden || el.hasAttribute('data-tutor-gated') || (el.__revealGate && el.__revealGate.isConnected)) {
        el.hidden = false;
        el.removeAttribute('data-tutor-gated');
        if (el.__revealGate && el.__revealGate.parentNode) el.__revealGate.parentNode.removeChild(el.__revealGate);
        typeset(el);
        setupComments();
        queueLayout();
      }
    }
  }
  function revealAll() {
    var els = document.querySelectorAll('[data-reveal-after]');
    for (var i = 0; i < els.length; i++) {
      String(els[i].getAttribute('data-reveal-after') || '').split(',').map(clean).filter(Boolean).forEach(function (r) {
        revealed[docId(r)] = 'check';
      });
    }
    syncReveals();
    var legacy = document.querySelectorAll('[data-hidden]');
    for (var j = 0; j < legacy.length; j++) legacy[j].removeAttribute('data-hidden');
    setupComments();
    queueLayout();
  }

  function wireAll() {
    syncReveals();
    var boxes = document.querySelectorAll('textarea[data-q]');
    for (var i = 0; i < boxes.length; i++) wire(boxes[i]);
    var copies = document.querySelectorAll('button[data-tutor-copy-all]');
    for (var j = 0; j < copies.length; j++) wireCopyAll(copies[j]);
    setupComments();
  }

  var queued = false;
  function schedule() {
    if (queued) return;
    queued = true;
    Promise.resolve().then(function () { queued = false; wireAll(); });
  }

  window.TutorSubmit = { send: send, wire: wireAll, clean: clean, docId: docId, leadPlan: leadPlan, revealAll: revealAll, version: '2026-12-19' };
  comments();  // resolve the namespace early, so a click sends straight away
  watchVerdicts();
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', wireAll);
  else wireAll();
  try { new MutationObserver(schedule).observe(document.documentElement, { childList: true, subtree: true }); } catch (e) {}
})();
