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
 *   directly under the box whose data-q equals q (plain text; **bold** and line breaks kept; MathJax typeset when
 *   loaded). The tutor writes one doc per box (id = TutorSubmit.docId(q)) with the same text it posts in the thread.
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
    var stem = outer ? (outer.querySelector('[data-stem]') || outer.querySelector('p')) : null;
    if (stem && part && part.contains(stem) && outer !== part) stem = null;
    var own = part ? part.querySelector('p') : null;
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
        threadKey: key, threadId: tid || null, newThread: !!o.newThread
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
    if (code === 'no_comments') return 'Sending is not available in this view.';
    if (code === 'claude_unavailable') return 'No tutor session is listening right now.';
    if (code === 'consent_required') return 'Not sent: commenting from this page was not allowed.';
    if (code === 'forbidden') return 'Commenting from this page is off here.';
    return 'Sending failed (' + (code || 'error') + ').';
  }

  var bars = {};   // q -> {b, h, s, bar, v}: the live controls (pages may re-render textareas)
  var state = {};  // q -> {msg, busy}: survives re-renders
  var hintCount = {}; // q -> number of hints requested this visit
  function say(q, msg, busy) {
    state[q] = { msg: msg, busy: !!busy };
    var x = bars[q];
    if (x) { x.s.textContent = msg; x.b.disabled = !!busy; if (x.h) x.h.disabled = !!busy; }
  }
  // Verdicts under the box, from the page's db (collection "verdicts", one doc per box).
  var verdicts = {}, hasDb = false, waiting = {};  // waiting[q]: a newer answer was sent after the shown verdict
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
    String(v.text).split(/\r?\n/).forEach(function (line) {
      var row = document.createElement('div');
      if (!line.trim()) { row.style.height = '.5em'; x.v.appendChild(row); return; }
      line.split(/(\*\*[^*]+\*\*)/).forEach(function (bit) {
        if (/^\*\*[^*]+\*\*$/.test(bit)) { var st = document.createElement('strong'); st.textContent = bit.slice(2, -2); row.appendChild(st); }
        else if (bit) row.appendChild(document.createTextNode(bit));
      });
      x.v.appendChild(row);
    });
    x.v.style.opacity = waiting[q] ? '.6' : '1';
    try { if (window.MathJax && window.MathJax.typesetPromise) window.MathJax.typesetPromise([x.v]).catch(function () {}); } catch (e) {}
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
        applyVerdictDocs(st.verdicts || []);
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
    var isAsk = !!(t.closest && t.closest('.ask')) || /^Ask\s*:/i.test(q) || t.hasAttribute('data-no-hint');
    var h = null;
    if (!isAsk) {
      h = document.createElement('button');
      h.type = 'button';
      h.className = 'tutor-hint';
      h.textContent = hintCount[q] ? 'Another hint' : 'Hint';
      h.style.cssText = 'background:transparent;color:var(--accent,#0f6e78);border:1px solid var(--line,rgba(127,127,127,.45));font-weight:500;';
    }
    var s = document.createElement('span'); s.className = 'status'; s.setAttribute('role', 'status');
    bar.appendChild(b); if (h) bar.appendChild(h); bar.appendChild(s);
    var afterId = t.getAttribute('data-submit-after');
    var ref = (afterId && document.getElementById(afterId)) || t;
    ref.insertAdjacentElement('afterend', bar);
    bars[q] = { b: b, h: h, s: s, bar: bar, v: null };
    if (state[q]) { s.textContent = state[q].msg; b.disabled = state[q].busy; if (h) h.disabled = state[q].busy; }
    showVerdict(q);

    if (h) {
      h.addEventListener('click', function () {
        var n = (hintCount[q] || 0) + 1;
        var draft = clean(t.value);
        var reqText = 'Hint #' + n + (draft ? ' (draft so far: ' + draft + ')' : ' (blank - need a nudge)');
        say(q, 'Requesting hint...', true);
        send({ q: q, kind: 'hint', answer: reqText, question: questionText(t), el: anchorEl(t), newThread: t.getAttribute('data-thread') === 'new' })
          .then(function (r) {
            hintCount[q] = n;
            h.textContent = 'Another hint';
            say(q, hasDb ? 'Hint #' + n + ' requested. It will appear here, under this box.'
                         : 'Hint #' + n + ' requested in the comment thread on this box.');
            if (verdicts[q]) { waiting[q] = true; showVerdict(q); }
            fire(t, 'tutor-hint-requested', { q: q, hintNumber: n, draft: draft, text: r.text, threadId: r.threadId, el: t });
          })
          .catch(function (err) {
            var code = err && err.code;
            if (code === 'rate_limited') { say(q, 'Too many sends in a row: wait a minute, then press Hint again.'); return; }
            say(q, '', false);
            copyFallback(q, t, 'Hint #' + n + (draft ? ' (my draft: ' + draft + ')' : ' (please give me a nudge)'), failMessage(code));
          });
      });
    }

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
          fire(t, 'tutor-submitted', { q: q, answer: answer, text: r.text, threadId: r.threadId, el: t });
        })
        .catch(function (err) {
          var code = err && err.code;
          if (code === 'rate_limited') { say(q, 'Too many sends in a row: wait a minute, then press Submit again.'); return; }
          if (code === 'empty') { say(q, 'Write an answer first.'); return; }
          say(q, '', false);
          copyFallback(q, t, answer, failMessage(code));
        });
    });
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

  function wireAll() {
    var boxes = document.querySelectorAll('textarea[data-q]');
    for (var i = 0; i < boxes.length; i++) wire(boxes[i]);
    var copies = document.querySelectorAll('button[data-tutor-copy-all]');
    for (var j = 0; j < copies.length; j++) wireCopyAll(copies[j]);
  }

  var queued = false;
  function schedule() {
    if (queued) return;
    queued = true;
    Promise.resolve().then(function () { queued = false; wireAll(); });
  }

  window.TutorSubmit = { send: send, wire: wireAll, clean: clean, docId: docId, version: '2026-11-14' };
  comments();  // resolve the namespace early, so a click sends straight away
  watchVerdicts();
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', wireAll);
  else wireAll();
  try { new MutationObserver(schedule).observe(document.documentElement, { childList: true, subtree: true }); } catch (e) {}
})();
