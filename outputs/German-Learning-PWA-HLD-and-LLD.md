# German Learning PWA HLD and LLD Draft

Draft dated 27 November 2026. This design describes a personal German learning PWA for an advanced A1 learner with approximately A2 reading comprehension. The goal is practical independence in Germany, working toward B1 and eventually B2, with March 2027 treated as a planning milestone rather than a guaranteed proficiency deadline.

The HLD defines the experience and system boundaries. The LLD defines the records, rules, interfaces, and failure behaviour needed to implement them. All numeric learning thresholds below are proposed product defaults to evaluate, not validated measures of language acquisition.

# High level design

## Product goals and boundaries

The app should feel like a calm classroom: short explanations, useful exercises, constructive feedback, and visible evidence of learning. Each session must offer a meaningful stopping point after one small task. Speaking and listening receive at least as much emphasis as reading and writing when the learner is available for audio.

Initial audience: one account, used on an iPhone and Mac. Proposed baseline includes cloud progress sync and a local offline cache. This adds authentication and storage setup, but avoids maintaining two separate learning histories. The PWA teaches German; learning Swift remains a separate future activity.

| Requirement | Intended behaviour |
| --- | --- |
| Six sections | Four practice skills: reading, writing, speaking and listening. Grammar and vocabulary also have dedicated teaching and review sections. |
| Choice assistance | “Choose for me” selects a suitable small task using review needs, recent practice and current audio availability. |
| Bite sized sessions | Small defaults to about 5 minutes; normal to about 10; extended is open ended until the learner finishes. These are estimates, never countdowns or minimum commitments. |
| Audio emphasis | Recommend roughly 60% of practice time in listening and speaking when audio is possible; never enforce a daily obligation. |
| Progressive difficulty | Change challenge from demonstrated performance and prerequisites, separately by skill. |
| Spaced repetition | Revisit vocabulary and grammar through recognition, written recall, listening and spoken recall. |
| Progress | Show practical can do statements and provisional skill estimates, with the evidence behind them. |
| Low pressure | No lost streaks, lives, leaderboards, guilt messages, forced notifications or compulsory daily targets. |

## Experience and lesson formats

| Section | First complete experience |
| --- | --- |
| Reading | An original level appropriate passage or a verified sourced excerpt; 5–6 questions available, shown individually. Small selects a shorter passage and question subset suited to about 5 minutes; normal includes 5–6 questions. Extended offers further passages and questions in small batches. Optional read aloud. |
| Listening | A saved short announcement or dialogue; one question at a time, replay and slower version available. Transcript appears on request or after answering; its use is recorded as assistance. |
| Speaking | A practical scenario with short recorded turns, spoken replies and a clear task goal. Small plans 2 exchanges; normal plans 5–6; extended continues until the learner finishes. An exchange is one learner response and one tutor reply; an opening tutor prompt does not count. |
| Writing | A topic such as an appointment request or introduction; a few sentences in small mode and a short paragraph in normal mode. Extended offers revisions and further prompts. |
| Grammar | A concept library with Learn, Review and Practise in a skill actions. Explain one concept briefly, then apply it. Concepts learned elsewhere can be added to review without repeating the explanation. |
| Vocabulary | Learn and review words in context, including noun article, gender and plural. Track meaning, gender, plural and use separately where relevant; offer listening and spoken recall as well as text exercises. |

Home contains the six sections, “Choose for me”, and “Continue” when a lesson is unfinished. A compact control selects Small (~5 min), Normal (~10 min) or Extended (open ended), and whether listening and speaking are possible. It does not ask the learner to disclose a health condition or mood. Grammar and vocabulary expose concepts to learn and concepts ready for review without presenting an overdue debt.

Lesson controls are Hint, Make this smaller, Pause, and Finish here. Smaller preserves the learning objective and reduces the remaining work; it never automatically reveals the answer. Finishing one task is a valid completion. Feedback presents one useful correction with an English explanation, an optional deeper explanation, and a retry.

Reading material includes practical notices, messages, emails and short stories alongside literature. Generated passages are labelled original. Actual literature requires a verified title, author, source and usage basis; adaptations are labelled adaptations. A model must never invent an attribution.

## Taught concepts and practice across skills

Teaching status and review timing are separate. A concept can be introduced and ready for review, or introduced with its next review scheduled for later. Completing an explanation records exposure, not mastery. The interface distinguishes Not introduced, Introduced and Practising; an additional Ready for review label comes from scheduled review dates. Evidence and strengths remain specific to the aspect and skill being assessed.

Grammar and vocabulary are shared learning libraries used by all four practice skills. “Dative” is a parent topic containing smaller targets such as singular definite articles, indirect objects and particular dative prepositions. Each exercise declares the target it actually tests. Merely encountering a word or case does not count as recalling it successfully.

For example, after learning dative articles, choose “I learned this elsewhere” in Grammar, select the relevant subtopics, and optionally try a short baseline exercise. The app records the source as external, introduces the selected targets and schedules an initial review for tomorrow. It does not mark them mastered. “Practise now” is always available.

| Practice skill | Example integration of a dative target | What the result establishes |
| --- | --- | --- |
| Reading | Read “Ich gebe dem Nachbarn den Schlüssel.” Identify the recipient and the phrase expressing that role. | Comprehension and, only with an explicit case question, recognition of the dative form. |
| Listening | Hear a short exchange using “mit dem Bus”; identify the transport, then recognise the article in a targeted question. | Listening comprehension and the tested form recognition; no credit for spoken production. |
| Speaking | Answer “Wem gibst du den Schlüssel?” using a supplied noun, such as “der Nachbar”. | Whether the learner independently produces “dem Nachbarn” in a meaningful response. |
| Writing | Complete a short travel message using “mit” and “der Bus”. | Written production of “mit dem Bus”, assessed separately from overall message meaning. |

Each example is eligible only after its own prerequisites are introduced: the speaking example also needs the inflection of “Nachbar”, and the transport examples need dative after “mit”. They are not interchangeable tests of every dative subtopic. Vocabulary stores “der Bus”, masculine gender and “die Busse”; the phrase “mit dem Bus” links to grammar without changing the noun's underlying gender. The skill sections offer both mixed practice and a selected concept filter.

## System structure

```mermaid
flowchart TD
  U[Phone or Mac PWA] --> L[Lesson controller and local cache]
  U --> A[Authenticated application API]
  A --> P[Lesson planner and review scheduler]
  A --> D[(Progress and curriculum database)]
  A --> G[AI provider adapter]
  G --> M[Gemini text and audio services]
  A --> S[Private generated audio storage]
  L --> C[(IndexedDB and downloaded lessons)]
  A -. later .-> T[Restricted short lived Live token]
  U -. later with token .-> V[Gemini Live]
```

| Component | Responsibility |
| --- | --- |
| PWA interface | Screens, local drafts, recording/playback, accessibility and offline status. |
| Lesson controller | Explicit task sequence, one question at a time, hints, stopping points and resume. |
| Curriculum and planner | Prerequisites, target difficulty, review selection and balanced recommendations. |
| Application API | Authentication, validation, quota controls, generation, grading and sync. |
| Progress store | Durable attempts, review dates, skill evidence and versioned learning rules. |
| AI adapter | Provider specific calls behind generateLesson, assessAnswer, generateSpeech and assessAudio interfaces. |
| Audio store | Reusable generated recordings, accessed only by their owner. |

Proposed implementation stack: Python with [FastAPI](https://fastapi.tiangolo.com/) for the application API, lesson planner, review scheduler, assessments and Gemini integration. The browser interface uses HTML/CSS and JavaScript or TypeScript for interaction, recording and offline behaviour. Python can implement the backend; this design retains a small browser layer for the PWA. See [MDN's PWA overview](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps). FastAPI can serve the compiled interface and API from one origin, keeping this one application rather than a microservice system.

PostgreSQL stores curriculum and progress; private object storage holds generated audio. Supabase is a provisional managed provider for these services and sign-in, not a requirement. Hosting and plan choices remain conditional on verified allowances and deployment tests; no free hosting or storage promise is assumed.

Why sign-in: a private hosted app needs to identify the learner to sync the same progress between Mac and iPhone and prevent other people from consuming its AI allowance. [Supabase Auth](https://supabase.com/docs/guides/auth) is one way to supply managed accounts and sessions without writing a login system. Another authentication provider could replace it. A local, non-public prototype can defer sign-in; the hosted personal deployment requires authenticated access. A login does not expose or replace the Gemini API key. Database ownership policies should use [row level security](https://supabase.com/docs/guides/database/postgres/row-level-security), and the Python API must enforce ownership even when using privileged database credentials.

Why IndexedDB: it is a [browser-local store](https://developer.mozilla.org/en-US/docs/Web/API/IndexedDB_API) for drafts, downloaded lessons and answers waiting to sync. For example, losing connectivity on a train should not erase a written answer. It is not another hosted database or subscription. Keep it for the proposed on-the-go/offline experience; an online-only prototype can omit it at the cost of those guarantees. It is not a backup and never stores the permanent Gemini credential. A service worker separately caches the app shell.

## What the model controls

The app chooses the target concept, allowed vocabulary, skill, session size and due reviews using the explicit rules in “Lesson planning and selection” below. The learner's selected concept takes priority; automatic selection uses due reviews, demonstrated needs, prerequisites and skill balance. The planner passes exact target IDs to the model. The model generates a constrained lesson candidate and feedback. A structural validator checks its schema, batch size, question count and references before it is shown. Structural checks do not establish factual or pedagogical correctness; reviewed examples and human evaluation remain necessary.

The model cannot change review dates, award CEFR levels, unlock arbitrary curriculum units or write directly to the database. Fixed answer exercises use deterministic grading when suitable; open answers use a rubric and permit “uncertain” instead of forcing a verdict.

## Delivery stages

1. Design and technical checks: review this draft, sketch the lesson flow, verify a direct free API request, inspect quotas, and test audio capture/playback on the actual iPhone.

2. First end to end slice: sign in, choose a small reading or listening lesson, answer, receive feedback, save progress, schedule a review, and resume on the other device. Include one reviewed offline lesson.

3. Complete the six sections: writing, grammar, vocabulary, optional read aloud and turn based speaking. Add concept introduction tracking, targeted reviews across skills and a small curriculum covering everyday situations.

4. Live conversation: add only after latency, interruption handling, authorization and quota tests pass. Keep turn based speaking as a fallback.

March priorities are appointments, transport, shopping, housing, introductions and asking for clarification. B2 content can be added as prerequisites are demonstrated; full B2 curriculum coverage is not a prerequisite for launching the first useful version.

# Low level design

## Routes and interface modules

| Route | Main modules |
| --- | --- |
| / | Home, SessionSizePicker, AudioAvailability, ContinueLesson, SectionGrid |
| /learn/[section] | TopicSelector, SuggestedTask, prerequisite explanation |
| /concepts | Grammar/Vocabulary library, introduction status, review readiness, LearnedElsewhere action and PractiseInSkill selector |
| /lesson/[id] | LessonRunner, QuestionCard, AudioPlayer, Recorder, HintPanel, FeedbackCard |
| /review | ReviewQueue and the same LessonRunner |
| /progress | SkillProfile, CanDoEvidence, recent practice |
| /settings | Audio preferences, data export/delete, account and privacy controls |

Shared Python domain modules: curriculum, planner, scheduler, assessment, progress, sync and provider. Business rules have no dependency on UI components or a particular model. The browser handles presentation, media capture and local persistence; server rules are authoritative.

## Core records

All private records have an owner user ID and timestamps. IDs are UUIDs. Persist schema versions and configuration versions so old attempts remain interpretable after changes.

| Record | Important fields |
| --- | --- |
| LearnerProfile | userId, timezone, explanationLanguage, defaultSessionSize, audioPreferences, initialSelfReportedLevels |
| CurriculumNode | id, skill, CEFR target, canDoDescriptor, prerequisites, vocabularyIds, grammarIds, curriculumVersion |
| LearningItem | id, kind, parentTopicId, prerequisiteItemIds, German form, meaning, noun article/gender/plural or specific grammar rule, assessableFacets, source |
| LearnerItem | userId, itemId, introductionStatus (notIntroduced/introduced/practising), introducedAt, learningSource (app/external), paused, version |
| ReviewState | userId, itemId, facet, modality, stage, dueAt, lastReviewedAt, lapses, version |
| Lesson | id, ownerId, nodeId, section, targetLevel, size (small/normal/extended), targetItemIds, content, questions with assessed targets/facets/modalities, sourceMetadata, contentVersion, modelId, promptVersion |
| LessonSession | id, ownerId, lessonId, status, batchIndex, completedExchangeCount, nextQuestionId, draft, hintsUsed, version |
| SessionBatch | id, sessionId, batchIndex, lessonId, plannedTaskCount, status; bounded content for each continuation of an extended session |
| Attempt | id, ownerId, sessionId, questionId, answerText, modality, assisted, rubricResult, gradingState, occurredAt, receivedAt |
| ReviewEvent | id, attemptId, reviewStateId, rating, effectiveAt, schedulerVersion, applied |
| SkillEvidence | userId, descriptorId, attemptId, modality, rubricVersion, independentSuccess, source |
| AudioAsset | id, ownerId, contentHash, modelId, voice, speed, storagePath, duration, expiresAt |
| AIRequest | requestId, ownerId, purpose, modelId, status, reservedBudget, tokenUsage, latency, errorCode |

Unique constraints: LearnerItem(userId, itemId), ReviewState(userId, itemId, facet, modality), SessionBatch(sessionId, batchIndex), Attempt(ownerId, id), ReviewEvent(attemptId, reviewStateId), SkillEvidence(attemptId, descriptorId), and AIRequest(ownerId, requestId). Index userId with dueAt on ReviewState and each record's owner field with updatedAt for sync. Private audio objects follow the same ownership boundary.

Teaching completion or marking an externally learned item creates LearnerItem and one initial ReviewState for the appropriate facet and modality, at stage -1 and due tomorrow. This action is idempotent and never resets an existing review schedule. Other skill/facet states are created as they are introduced in practice, not all at once. Untested combinations remain visibly untested. Attempts update only explicitly assessed targets; incidental appearances create no success evidence. An item becomes practising after an assessed attempt, without implying competence in untested skills.

## Lesson state and flow

```mermaid
stateDiagram-v2
  [*] --> Planning
  Planning --> Ready: valid saved or generated lesson
  Planning --> OfflineChoice: unavailable or quota limited
  OfflineChoice --> Ready: choose downloaded lesson
  Ready --> Answering
  Answering --> Assessing: submit
  Assessing --> Feedback: assessment available
  Assessing --> Pending: network or service failure
  Pending --> Feedback: assessment later arrives
  Feedback --> Answering: retry or next task
  Feedback --> Completed: finish here
  Answering --> Paused: leave or pause
  Paused --> Answering: resume
  Completed --> [*]
```

On each local input change, save the draft after a short debounce and immediately on pause. Record an answer locally before sending it. Submission carries an attempt UUID; retrying that request returns the existing result. The database transaction commits the attempt, review event and derived progress together so retries cannot double count.

The first question and asset are presented only after lesson validation. The server sends one question at a time and keeps answer keys out of the normal online payload. Downloaded offline exercises necessarily include their local grading data; they are practice, not secure examinations. Do not treat merely revealing an answer or playing an audio clip as successful recall.

## Lesson planning and selection

Plan input: section or chooseForMe, mode (learn/review/mixed), optional targetItemIds, size (small/normal/extended), canListen, canSpeak, curriculumVersion, and an optional existing session. The server retrieves the actual learner state; client supplied mastery or unlocked nodes are never trusted.

Selection runs in Python, independently of the LLM:

1. Respect explicit choices. A selected concept such as dative after “mit” is the target even if something else is due. Check prerequisites; if missing, offer a short primer or a suitable subtopic. Unintroduced targets enter Learn mode rather than being silently treated as reviews.
2. Offer an unfinished lesson when relevant, without requiring it. Filter candidates by chosen skill, introduction status, prerequisites, audio availability, available offline content and quota. If the requested activity is unavailable, explain and offer an alternative; do not silently change the chosen target.
3. In Review mode, select introduced items with due review states compatible with the chosen skill. Rank by longest overdue, then recent unsuccessful independent attempts, then least recent practice. Practise now may select an item before its due date; label it extra practice.
4. In Learn mode, select the next unintroduced curriculum target whose prerequisites are met and whose difficulty suits the selected skill. Use curriculum order, prioritising practical situations for Germany. The curriculum supplies the progression; the model does not invent it.
5. In Mixed mode, aim for two review tasks per new task when both pools exist. Carry the mix across sessions too short to contain both, so overdue reviews cannot indefinitely exclude new learning. With no eligible new target, offer review or consolidation; with no due reviews, offer eligible new learning or optional practice.
6. For Choose for me, first choose an available skill furthest below its desired share across the last ten completed sessions, using planned audio emphasis (speaking 30%, listening 30%, reading 20%, writing 20%) when all are available. Renormalise across available skills. Then apply the preceding target rules. Grammar/vocabulary learning is introduced as needed inside that plan and remains directly selectable. Randomise only ties; store the chosen plan and explain it in plain language, such as “Dative after mit is ready for listening practice.” These weights are adjustable product defaults.

Plan output includes selected section, mode, target IDs, review state IDs, reasonCode, size, batch task count and canContinue. A listening task that assesses article recognition updates the relevant listening state; it does not clear a due spoken-recall review of the same concept. If no suitable listening review exists, choose an eligible listening target or explain the gap.

Small and normal task counts are estimated from activity templates to fit about 5 and 10 minutes, with speaking explicitly fixed at 2 and 5–6 exchanges respectively. Do not stop on a timer or make the learner fill time. Normal reading offers 5–6 questions; small offers a shorter subset. Finishing early remains valid for every size. Introduce at most one new grammar target and three new vocabulary items per normal-sized batch as a provisional load limit, with fewer in small mode.

Extended has no overall time, task or exchange limit. Generate bounded batches (at most six tasks or exchanges per batch), save after each answer, and request the next batch only as the learner continues. Recheck targets and quota between batches. The per-batch cap controls generation cost and response size; it never marks an extended session complete automatically. Stop when the learner chooses Finish, with Pause/resume available throughout. Provider quotas and individual request/recording limits still apply.

## Spaced repetition rules

Version 1 uses a transparent interval ladder so scheduling can be tested independently of Gemini. Intervals are 1, 3, 7, 14, 30 and 60 days, calculated from the accepted review event. Stage is initially -1. Each item has separate states for its assessed facet (for example meaning, gender, plural or article inflection) and modality (text recognition, written recall, listening recognition or spoken recall). Success in reading must not imply success in speaking, and remembering meaning must not imply knowing gender. This is a proposed simple scheduler, not a claim of optimally timed learning.

Proposed rating rules:

- Again: wrong answer, answer revealed, or substantial help. Reset to stage -1, schedule tomorrow, and optionally offer one same-session retry. A retry after revealing the answer does not count as independent mastery.

- Hard: correct after a hint or learner reports considerable effort. Keep the stage and schedule after max(1, floor(current interval / 2)) days; new items use 1 day.

- Good: independently correct. Advance one stage, capped at the final stage.

- Easy: independently correct and explicitly marked easy by the learner. Advance two stages, capped at the final stage; new items advance only to the first stage.

An uncertain AI grade produces no scheduling change until clarified or self-rated. Generic model confidence and microphone recognition quality cannot automatically turn a response into Easy. Automatic ratings default to Good only when independent correctness is established.

Small and normal sessions end at their planned stopping point; extended continues in batches until the learner finishes. Overdue items are queued quietly, without resetting progress. Same-session retries can reinforce learning but do not advance the same review state again, including across extended-session batches. Extra practice before a review is due records evidence but leaves dueAt and stage unchanged. Use UTC instants for scheduling and the profile timezone for display. A timezone change alone does not move dueAt. Scheduler replacements must be versioned and preserve review events.

## Progressive difficulty and CEFR evidence

Initial levels are labelled self reported: advanced A1 overall and approximately A2 reading. Speaking, listening and writing remain provisional until sampled. Grammar is a supporting competency, not a separate certified CEFR level.

Track difficulty dimensions independently: vocabulary familiarity, grammar targets, passage length, listening speed, sentence complexity and amount of support. A shorter session changes the number of tasks, not the learner's stored level. Raise at most one challenge dimension at a time.

Proposed local progression gate: at least four independent successes among the last five relevant tasks, across at least two sessions on different days, with prerequisites met. Offer the next challenge rather than locking the learner into it. Two recent unsuccessful tasks trigger support or an easier next task, not a visible loss of level. These are product heuristics, not CEFR equivalence rules.

Use official CEFR can do descriptors to group evidence. After a curriculum unit, offer a fresh assessment task that does not reuse memorised wording. Display descriptor coverage, recent independent evidence and uncertainty by skill; never infer overall B1 from a percentage of cards completed. Add external practice assessments or teacher feedback to strengthen level estimates. [Council of Europe CEFR grid](https://www.coe.int/en/web/common-european-framework-reference-languages/table-2-cefr-3.3-common-reference-levels-self-assessment-grid).

## AI contracts and memory

generateLesson input contains target node, exact item/facet/modality targets, learn/review/mixed mode, skill, level, session size, bounded batch task budget, selected review items, allowed new material, source text when applicable and promptVersion. Its output contains schemaVersion, passage or dialogue, questions with stable IDs, server-only answer specifications, explanations, assessed targets and rubrics, incidental item references and source metadata. Assessment can emit evidence only for targets the task actually elicits.

assessAnswer returns correctness as correct, partial, incorrect or uncertain; comprehension and grammar judgments separately; oneCorrection; explanationEnglish; retryPrompt; and evidence item IDs. Audio assessment adds heardText and audioQuality. Poor audio or uncertainty prompts a repeat and does not lower mastery. Do not display numerical pronunciation accuracy until a separate validation establishes that it is meaningful.

Memory consists of database facts plus selected context for each request. A generation request receives relevant due items, target prerequisites and a short verified summary of recent mistakes. A conversation receives the current scenario, target phrases, the last six turns and a compact rolling summary. Summaries may omit conversational detail, but never replace attempts or review records. No vector database or fine tuning is needed for the initial scope.

Validate model output against a strict schema and permitted IDs. Reject excess tasks, missing answer specifications, invented source references and unsupported markup. Retry malformed content once, then use a reviewed fallback. Keep model IDs configurable separately for text, speech and Live. Record actual model and prompt versions with every generated lesson. Untrusted source text and learner answers are treated as data; neither can alter system instructions or request database actions.

## Application API

All endpoints require a verified user session and an allowlisted account for the personal deployment. The server derives ownerId from the session and rejects unknown object IDs or objects owned by another user. Write requests include a client generated request ID; the same ID and same payload returns the original result, while a changed payload under that ID is rejected.

| Endpoint | Request and response |
| --- | --- |
| POST /api/lessons/plan | section, mode, optional targetItemIds, size, audioAvailability, requestId → lessonId, sessionId, firstTask, selectedTargets, reasonCode, batchRemainingCount, canContinue |
| POST /api/sessions/[id]/next-batch | expectedVersion, requestId → next bounded batch and updated plan; extended only, with quota checked |
| GET /api/concepts | kind, skill, status → grammar/vocabulary items, introduction status, due facets/modalities and available practice actions |
| POST /api/concepts/[id]/introduce | source (app/external), optional baselineAttemptId, requestId → introduction status and initial review; no mastery award |
| POST /api/attempts | attemptId, sessionId, questionId, answer, assistance → gradingState, feedback, nextTask; pending work returns a pollable ID |
| GET /api/attempts/[id] | → pending, graded or failed, with feedback when ready |
| PATCH /api/sessions/[id] | expectedVersion, status, draft, nextQuestionId → newVersion or conflict |
| GET /api/reviews | size, modalityAvailability → bounded review task list |
| GET /api/progress | → skill estimates, evidence, can do descriptors and provisional labels |
| POST /api/audio/generate | lessonId, segmentId, supported voice/speed, requestId → existing asset or job ID |
| GET /api/audio/jobs/[id] | → pending, ready with expiring playback URL, or failed |
| POST /api/speaking/turn | sessionId, turnId, audio upload and assistance → heardText, replyText, replyAudio, feedback |
| POST /api/sync | lastServerCursor, bounded batch of queued attempts → acknowledgements, canonical updates, new cursor |
| POST /api/live/token | later phase only: approved scenario and requestId → restricted short lived token |

Common error envelope: code, safeMessage, retryable, retryAfterSeconds and requestId. Expected codes include AUTH_REQUIRED, QUOTA_EXHAUSTED, AUDIO_UNSUPPORTED, AUDIO_UNCLEAR, CONTENT_INVALID, CONFLICT and PROVIDER_UNAVAILABLE. Never include keys or raw provider headers.

## Audio implementation

Request microphone access only when Record is tapped and explain that submitted recordings go to the AI provider. Use HTTPS and browser media capture; access requires a secure context and user permission. [Media capture requirements](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia).

For turn based speaking, detect supported recording formats at runtime, cap a turn at 45 seconds and 5 MB as initial limits, allow preview/delete before submission, and stop all microphone tracks on cancel, navigation or completion. Validate actual content type and size on the server, converting to a provider-supported format when necessary. Playback begins through a user gesture. Pause and preserve the task when the app is backgrounded; do not assume background recording works on iPhone.

Generated listening audio is cached by hash of text, voice, speed, provider and model version. Store assets privately, with a proposed 30-day inactivity expiry and a per-account storage limit. Already downloaded assets can be replayed offline. Keep source text and generation settings to allow regeneration.

Raw learner audio is transient: discard the local blob after successful assessment, release server buffers after processing, and expire any unavoidable temporary upload within one hour. Save transcripts only when the learner enables that preference; retain rubric results and correction tags for progress. Application retention rules cannot override the AI provider's own data handling.

For later live conversation, authenticate to the backend before issuing a short lived, restricted Gemini token. The permanent key never enters browser code. [Gemini ephemeral tokens](https://ai.google.dev/gemini-api/docs/ephemeral-tokens) are specific to Live API. Token expiry must not be assumed to impose an exact session duration or hard spending cap; verify those behaviours before enabling paid live sessions.

## Offline behaviour and sync

Cache the app shell, selected lesson content and downloaded audio. Offline learners can read, replay audio, answer fixed exercises and save writing drafts. Open writing and speaking assessment remain pending until online. Do not fabricate AI feedback or promise offline conversation.

IndexedDB stores a session draft and an outbox of immutable attempt events. Sync on foreground, reconnect and explicit refresh; background sync is optional. Server uniqueness prevents duplicate event application. A session version conflict preserves both drafts and offers the most recent server session to resume; it never overwrites an unsent answer silently.

Serialize review updates per user, item, facet and modality. On that same review state, a late offline event older than the last accepted review is saved as history but does not rewind the current schedule. Return canonical ReviewState to all devices. This intentionally conservative version 1 policy avoids claiming exact reconstruction of simultaneous offline study. Validate timestamps for impossible future values.

Browser storage can be cleared or evicted. Synced progress is durable in the server store; unsynced drafts are labelled local only. Export includes profile, curriculum references, attempts and review history. Signing out clears private local caches after handling unsynced work.

## Cost controls and reliability

Default configuration permits only explicitly approved free-tier model routes. No automatic upgrade, paid model fallback or billing activation. Server-side reservations count in-flight requests before provider calls, enforce user and global daily allowances, cap output size and audio length, and release or reconcile reservations on completion. Do not rely on provider dashboard alerts as a hard spending limit.

Set actual quota values only after the project dashboard or API establishes them; unknown quota means restricted testing, not unlimited access. Use cached lessons and audio to reduce calls. Record request counts, tokens, generated audio duration, failures and latency without logging answer text, recordings or credentials.

On rate limits, respect retry-after and offer saved practice. Retry transient network errors at most once with backoff when duplication is safe. Generation jobs use request IDs and bounded polling; do not repeat an uncertain completed generation just because the UI timed out. Initial timeouts: 30 seconds for text and 60 seconds for audio, with a visible option to continue a saved task. Adjust after measurement.

Database writes and review application are transactional. Public deployment requires account authentication, ownership checks, origin/CSRF protections where applicable, payload limits and server-side secrets. External content is rendered as escaped text or a restricted formatting subset. Generated content never executes code.

## Acceptance checks

| Area | Required evidence before release |
| --- | --- |
| Learning flow | One task can be completed and stopped; a later visit resumes without losing drafts or counting twice. |
| Smaller mode | Reduces remaining work without revealing an answer or changing the stored skill level. |
| Session sizes | Small targets about 5 minutes and 2 speaking exchanges; normal about 10 minutes and 5–6 exchanges. Extended continues beyond six exchanges with saved checkpoints, no automatic session end and enforced request quotas. |
| Concept tracking | Teaching or external introduction schedules a first review without awarding mastery; repeated introduction never resets progress. Only the actual tested facet and modality receive evidence. |
| Target selection | Manual targets take priority; automatic plans respect prerequisites, due dates, skill availability and the mixed practice policy, with a recorded selection reason. |
| Vocabulary | Meaning, noun gender, plural and contextual inflection remain distinguishable; “dem Bus” does not change the stored article “der”. |
| Feedback | Known correct paraphrases accepted; grammar and comprehension distinguished; English explanations honoured; uncertainty allowed. |
| Scheduling | Each rating has deterministic expected dates; hints and revealed answers cannot advance independent mastery; duplicates and timezones handled. |
| Skill separation | Reading success cannot promote listening or speaking; noisy audio produces no incorrect grade. |
| Cross device | A completed iPhone task appears on Mac; concurrent and offline events do not double advance reviews. |
| Audio | Actual iPhone PWA records, plays, replays, handles denied permission and interruptions, and releases the microphone. |
| API access | A direct authenticated request succeeds; text, TTS and voice quotas and applicable billing are established separately. |
| Failure handling | Offline, quota exhausted, malformed AI output and interrupted generation all preserve learner work and offer a useful next step. |
| Privacy and cost | No secret in browser assets, no access to another account's data, no unapproved paid fallback, export/delete verified. |

Use a small reviewed German evaluation set spanning A1–A2, with correct alternatives, deliberate errors, ambiguous answers and poor audio. Check naturalness and curriculum fit with a competent German speaker or teacher where possible. An LLM grading its own lesson is not independent validation.

# Open decisions and evidence

Confirmed by the current conversation: personal German PWA; four practice skills plus grammar and vocabulary; small about 5 minutes, normal about 10, extended open ended; speaking 2 exchanges, 5–6 exchanges and open ended respectively; distinction between introduced concepts and reviews; audio emphasis; spaced repetition; CEFR-aligned progression; advanced A1 with stronger reading; application from India; intended arrival in Germany in March, assumed March 2027.

Observed in AI Studio on 27 November: project labelled Free tier; an existing key; a reading passage and turn-by-turn questions worked; grammar versus comprehension correction worked; English explanation instructions were missed; smaller revealed the answer; speech generation returned a playable 12-second asset. Audio naturalness, pronunciation assessment and live conversation were not evaluated.

Direct API authentication is still unverified: local connection attempts failed before a Google API response was obtained. The quota dashboard returned permission denied. Playground success cannot establish deployable API capacity.

| Decision or gate | Draft position |
| --- | --- |
| Cloud sync or one-device-only first | Propose cloud sync because both Mac and iPhone are intended; confirm before provisioning infrastructure. |
| Implementation language | Propose Python/FastAPI for the backend in response to the Python preference; browser interaction still uses HTML/CSS and JavaScript or TypeScript. |
| Sign-in provider | Supabase Auth is provisional and replaceable; authenticated access is required for the private hosted deployment. |
| Local storage | Keep IndexedDB for drafts and offline practice; optional if the first prototype is explicitly online only. |
| Provider and cost | Gemini first behind an adapter; proceed with design, but require direct API and quota verification before live integration. |
| Hosting and storage | Choose after measuring needs and checking current allowances; zero ongoing cost is a target, not a confirmed property. |
| Voice interaction | Turn based first; live mode conditional on device, quality and quota tests. |
| CEFR estimates | Evidence backed and provisional; no guaranteed B1/B2 date. |
| Content | Reviewed practical A1–A2 core plus generated variants; literature added with verified provenance. |
| Germany deployment | Recheck provider region and billing requirements before use after the move. Google's current terms restrict API clients made available in the EEA to Paid Services. |

[Gemini API terms](https://ai.google.dev/gemini-api/docs/terms) and [rate limit documentation](https://ai.google.dev/gemini-api/docs/rate-limits) govern the provider checks. Exact models, hosting plans, quotas and payment terms must be confirmed at implementation time.

Next design step: review the proposed session flow and cloud-sync assumption, then produce a clickable home-to-lesson-to-feedback prototype. Implementation should begin with the first end to end slice only after the API and iPhone checks establish a workable integration.

