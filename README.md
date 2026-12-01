# Kleinschritt

A local German-learning PWA preview. React/TypeScript/Vite frontend, Python/FastAPI backend. See [plan.md](plan.md) for implementation status.

## Run locally

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
.venv/bin/python -m uvicorn backend.app.main:create_app --factory --host 127.0.0.1 --port 8765
```

Open <http://127.0.0.1:8765>. For frontend development, run `npm --prefix frontend run dev` alongside the backend; Vite forwards `/api` to port 8765.

The built interface is served by FastAPI. Rebuild and refresh after frontend changes; restart the server after backend changes. Dependency versions are recorded in `frontend/package-lock.json` and `backend/requirements.txt`.

## Working slice

- Six rounded cards with pastel icons and names only; Kleinschritt branding, green palette, and fixed Learn/Progress bottom navigation.
- Reading opens an original Gemini-generated A1–A2 passage, then a Practice button. Five passage-based comprehension questions follow, one at a time, with the passage available in an expandable panel. Hints, shorter blocks, Pause/Resume, Finish and repeated Continue are supported.
- One Gemini call generates a passage and its answer keys together. Python checks quoted short answers and stores scoped evidence and review state; unrecognised paraphrases are uncertain, not automatically incorrect. No model call is made for Practice, answering, refresh or resume. Continue generates a new passage.
- One Progress page combines the ordered learning path and topic checklist. Read-only circular markers show Not started (outline), In progress (introduced or practised; bottom half filled), and Mastered (solid green), with matching visible labels. Mastery ticks are calculated automatically from mastery evidence for every required target, facet and skill. Manual marks are ignored and the old write endpoint is removed.
- Every listed topic opens an introduction generated on demand, then saved permanently as text/JSON for reuse. It includes an introduction, usage, examples and key notes. Complete introduction marks only that topic In progress; viewing alone does not.
- Any questions? opens a tutor conversation grounded in the saved lesson; asking does not award assessment or mastery.
- Grammar and Vocabulary reference views; listening, speaking and writing remain unimplemented.
- App manifest and icons. No offline cache or service worker.

## Local storage boundary

The preview uses a SQLite document adapter solely to exercise transactional behaviour and persistence while Firebase is being connected. Production remains **Firebase Auth and Cloud Firestore in a separate project**. Hooked is untouched. This is not an authenticated or deployed app; the server rejects non-local hosts and remote deployment mode.

Default data file: `.local/preview.sqlite3`. Override with `GERMAN_PREVIEW_DB`. The already-open preview was started with `GERMAN_PREVIEW_DB=.local/browser-check.sqlite3`; that file is preserved because the user has interacted with it. Use the same value to retain that preview's state after restarting. Neither data file is committed.

Paused drafts and generated passages expire after 24 hours of inactivity and are cleared on later backend activity. Finish clears the generated payload; Continue clears it after the next passage is ready. Accepted answers are graded inside the transaction and not retained verbatim. Compact evidence persists. Requests are idempotent; stale versions cannot overwrite newer drafts. Same-day and not-yet-due practice do not advance review schedules. Full production retention, account operations, Firestore transactions and cross-device behaviour still need implementation.

The development planner selects five target rubrics from seven Unit 1 reading blueprints, prioritising due reviews and unpractised targets. The model writes a coherent passage with questions for those targets. It does not enable all draft units, bank prerequisites, fresh checkpoints, placement or audio preferences. Readiness is not inferred from completing those examples. The combined checklist can include topics whose exercises have not been authored yet.

## Checks

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m unittest discover -s backend/tests -v
npm --prefix frontend run build
```

Current result: 63 curriculum/provider-contract tests and 47 backend tests pass. Browser checks verified the generated passage with Practice and refresh persistence, the restored card styling and bottom navigation, reading feedback, saving/resuming a draft after reload, shortening a lesson, the simplified six-choice home, and the checklist view. Automatic mastery and persistence are covered by backend tests. Actual iPhone testing, account sync, offline handling and full provider usage remain open.

Reading generation reads GEMINI_API_KEY and GEMINI_MODEL from the server environment or `.env.local`. Missing configuration, provider errors or failed content validation produce a visible error, never a silent fixed-exercise fallback. There are no automatic provider retries or model substitutions. Never expose `.env.local` or use its API key in frontend code. Literary excerpt retrieval and automatic level placement are not implemented. The historical fixed-exercise endpoint remains for regression coverage; the home Reading button uses `/api/reading/plan`.

## Automatic topic mastery

A topic checks itself when every required target/facet/skill has at least four correct results among five qualifying independent attempts, across at least two study dates and three exercise families, plus two successful due reviews on distinct dates and review stage 1 or higher. Assisted/uncertain answers and repeated same-family practice on one day cannot manufacture mastery. A review becoming due does not remove a tick; a lapse or renewed reliable difficulty can require more practice, without deleting history. These are app heuristics, not CEFR certification.

The current reading-only exercise pool cannot establish mastery in other skills or provide three genuinely different exercise families for every target. Topics remain unchecked until their requirements have actually been assessed. More skill flows and varied exercise families remain implementation work; the thresholds are not reduced to make the preview look complete. The development-status Settings page and its header icon have been removed.

## Introduction storage and tutor

`introLessons` stores one generated lesson per topic, including its ID, content and creation time. Reopening or restarting does not call Gemini again. These teaching pages persist until explicitly revised or removed; they are distinct from the temporary reading-practice passages. `topicIntroductions` stores compact completion records. Completion neither invents assessment observations nor changes a review stage. The user shapes the curriculum; teaching pages are generated by the LLM rather than manually authored.

`introChats` retains the latest six question/reply pairs for 24 hours after the last question. The tutor receives the saved lesson, the new question and at most five prior pairs. `introTutorRequests` makes retries idempotent within that window. Questions and replies do not enter mastery evidence. A new introduction requires one provider call; a new tutor question requires one. Reopening lessons, opening the chat, completing introductions and retrying successful requests require none. Errors do not silently replace the lesson or award progress.

Routes: GET `/api/topics/{id}/introduction`; POST the same path with `/prepare`, `/complete`, or `/ask`. Introductions work for all 326 listed topics; this does not imply that assessed practice exists for every topic. Permanent storage is currently the local SQLite adapter; Firebase integration remains pending.
