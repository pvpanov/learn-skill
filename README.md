# learn: an AI tutor skill for coding agents

A skill for Claude Code (and other agent harnesses that read `SKILL.md`) that tutors one learner
through research papers, concepts and practical skills. It explains before it tests. It has the learner
reason and predict, gives immediate feedback on the core idea, and brings recent material back with
spaced review (FSRS-style). A small stdlib script owns the state, so ids, due dates and schedules are
not invented by the agent.

It grew out of daily use. Most rules carry a dated note of the learner feedback that produced them,
and `references/recurring-feedback.md` records which rules are now enforced by a script rather than prose.

## Layout

| Path | What |
| --- | --- |
| `skill/learn/SKILL.md` | The live-session tutor contract: session start, rules, explain-and-verify, traps, close. |
| `skill/learn/references/` | Phase & type playbooks (`prepare.md`, `authoring.md`, `pages.md`, `maintenance.md`, `paper.md`, `concept.md`, `practical.md`), `evidence.md`, `teaching-practice.md` (teaching research checked against the learner's complaints), design notes and the recurring-feedback ledger. |
| `skill/learn/scripts/learn.py` | State CLI: topics, booked sessions, FSRS-6 review scheduling, coverage ledgers (`coverage.md`), feedback repeat detection and drain queue, `prep-check` and `ready-check` gates. Stdlib only; `python learn.py selftest`. |
| `skill/learn/scripts/anki_bridge.py`, `references/anki.md` | Optional, per topic: hand single-word recall to Anki through its own Python API, and bring the hard words back into sessions. |
| `skill/learn/scripts/check_page.py`, `check_explanations.py`, `render_check.py`, `check_cards.py` | Pre-publish and live-session gates for HTML study pages: script & control-char sanity, one Submit and Hint button per question box, inline verdict rendering, factual block audits, and drill-card state checks. |
| `skill/learn/scripts/test_student.py` | Blind cold-reader and answer-key comparison gate (`DECODE`, `EFFORT`, `IMPORTED-GIVENS`), plus calibration fixtures: development pages built from rejected material, and held-out pages with one planted defect and one clean control per failure type. |
| `skill/learn/scripts/serve_page.py` | Local `127.0.0.1` HTTP study-page server, reactive submission/hint waiter, and live SSE inline-verdict writer for non-Claude agent harnesses (Codex, Antigravity CLI, pi). |
| `skill/learn/scripts/midi_compare.py`, `midi_capture.py` | Piano practice: compare a MIDI take with a reference (wrong, missed and extra notes, hesitations, tempo drift). |
| `skill/learn/assets/` | Study-page skeleton and the shared per-answer **Submit to tutor** + **Hint** + inline-verdict client (`submit-to-tutor.js`, supporting both hosted Claude artifacts and local `serve_page.py`). |
| `labs/kaggle/` | Blind-baseline bench (XGBoost vs TabPFN v2) from a spec written before the run; OpenML finder; dataset shortlist. |
| `labs/tabpfn/` | Small TabPFN experiments: smoke tests, row-order invariance, random vs time split, scaling past 10k rows, fine-tuning smoke. |
| `labs/stateful-nets/` | How far back a tanh RNN's gradient reaches, against the spectral radius. |

## Install

```powershell
git clone https://github.com/pvpanov/learn-skill
Copy-Item -Recurse learn-skill/skill/learn "$HOME/.claude/skills/learn"
$env:LEARN_HOME = "$HOME/learning"   # state folder; this is also the default
python "$HOME/.claude/skills/learn/scripts/learn.py" init
```

Then ask the agent to "learn <topic>". State (profile, topics, reviews, feedback) lives in `$LEARN_HOME`
as small JSON, JSONL and Markdown files. None of it is in this repo.

## Requirements and what is tied to the original setup

- `learn.py`, `check_page.py`, `check_explanations.py`, `test_student.py`, `check_cards.py`, `serve_page.py`
  and `midi_compare.py` need only Python 3.10+. `check_page.py` also uses Node (`node --check`), and
  `render_check.py` uses headless Chrome or Edge (`LEARN_CHROME` overrides the path).
- Study pages work either as hosted Claude artifacts (using `comments` and `db`) or locally in any browser via
  `python serve_page.py serve <page.html>` (which streams inline verdicts over `127.0.0.1` SSE for Codex,
  Antigravity CLI, pi, or standalone use). Example course built with this workflow:
  <https://github.com/pvpanov/nn-course>. Dutch grammar, themes and study pages for the same workflow:
  <https://github.com/pvpanov/dutch-course>. Speaking practice:
  <https://github.com/pvpanov/speaking-playbook>.
- `check_explanations.py --review` and the prep gate's outside teaching review call a second model through a
  local `ai ask` front door that is not included. Use another reviewer, or skip it with
  `learn.py topic prep ... --override "<why>"`.
- Calendar sync through the Google Calendar connector is present but switched off in `SKILL.md`.
- The guard scripts named in the docs (`gpu-guard.mjs`, `cpu-guard.mjs`) belong to a separate skill. Any
  check that keeps CPU and VRAM headroom will do.
- References to `profile.md`, `feedback.jsonl`, `tutor-reviews/` and topic files point into the learner's own
  state folder. They are not published.
- Labs need `torch`, `tabpfn`, `xgboost`, `catboost`, `openml`, `pandas`, `scikit-learn` and `scipy`. TabPFN v2
  weights are used deliberately: later versions carry a non-commercial licence.

## Licence

MIT, for the code and text in this repository. Third-party models and datasets keep their own licences.
