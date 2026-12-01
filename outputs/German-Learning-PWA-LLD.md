# German Learning PWA — Low Level Design

Design baseline: 28 November 2026. Milestone 0 design reconciliation is complete. This is an implementation specification, not evidence that the application has been built or its providers validated.

Companion: [High Level Design](German-Learning-PWA-HLD.md). Tracker: [Implementation plan](../plan.md). Scope: one learner, Mac and iPhone, online-only v1, guided curriculum, approximately five-minute blocks and repeatable Continue. Numeric learning rules are configurable product heuristics, not validated proficiency measurements.

## Implementation and deployment decisions

| Layer | Selected baseline | Reason |
| --- | --- | --- |
| Interface | React, TypeScript, Vite and CSS | Reusable lesson components and typed API contracts; no server-rendered frontend needed |
| Backend | Python, FastAPI, Pydantic | Curriculum validation, planning, scheduling, assessment and provider integration in Python |
| Database | Cloud Firestore through the Python server SDK | Document records, transactional progress updates and versioned import scripts |
| Identity | Firebase Authentication with verified email/password, restricted to the learner | Match the observed Hooked implementation; Google sign-in is optional, not an already-verified setup |
| Audio lifecycle | Transient backend response and browser Blob for the current listening activity | No persistent object store in v1; keep text/questions/progress in Firestore |
| Deployment | One Docker image serving the compiled frontend and FastAPI on one HTTPS origin; Render free web service is the initial pilot candidate | Simple deployable boundary; hosting remains replaceable |
| AI | Configurable Gemini adapter for text, audio input and generated speech | Model choices and account allowances are verified in milestone 2 |

[Vite](https://vite.dev/guide/) builds static frontend assets. [FastAPI container guidance](https://fastapi.tiangolo.com/deployment/docker/) informs deployment. [Firebase session cookies](https://firebase.google.com/docs/auth/admin/manage-cookies) support the Python authentication boundary. [Render free-service restrictions](https://render.com/docs/free) make this a pilot candidate, not a reliability or permanent-free-cost promise: check cold starts, suspension, usage limits and request behaviour before adopting it. Use Firestore for persistent progress, independent of the application container. No infrastructure is provisioned by this design decision.

Local development uses Firebase Auth/Firestore emulators, the same document schemas, index definitions and provider interfaces; fixtures/mock adapters allow development without API charges. Pin compatible dependency versions when scaffolding. Directory boundaries: frontend/, backend/app/{api,auth,curriculum,planner,scheduler,assessment,progress,provider}, curriculum/, firebase/, migrations/, tests/. Do not add Redis, a vector database or a separate worker service for the first slice.

## Authentication and ownership

Use the Firebase Web Auth SDK for email/password sign-in, verified email and password reset, following the observed Hooked pattern. Use in-memory auth persistence during login; Firebase handles credentials, not our Python database. Send the resulting ID token over HTTPS to a CSRF-protected session-login endpoint. The Python Firebase Admin SDK verifies project, expiry, recent auth_time, email_verified and the learner allowlist, then issues a Secure, HttpOnly, SameSite Firebase session cookie. Clear browser authentication state after the exchange; do not retain a provider refresh token in an application document. Verify the session cookie and revocation on authenticated requests. A small AppSession document stores the cookie hash/expiry for application-specific logout; revoke that entry and clear the cookie on logout, rather than revoking all Hooked sessions if identity is shared. Never put Gemini or service-account credentials in browser code.

Bind access to a Firebase UID. Only login/session bootstrap and minimal health endpoints are unauthenticated. Every API operation checks the allowlist and owner. Derive ownerId from the verified identity, never a client field. The frontend accesses application records through FastAPI, not directly through Firestore. Deny direct browser access to this app's Firestore namespace; grant backend IAM only as required. Server SDKs bypass Firestore Security Rules, so Python ownership checks are mandatory. [Firestore authorization guidance](https://firebase.google.com/docs/firestore/security/rules-conditions).

Read-only inspection on 28 November 2026 found Hooked's local project at /Users/silviparlani/Documents/Hooked and its matching ChatGPT project. app/lib/firebase/client.ts uses email/password auth, email verification, password reset and configurable persistence; Firestore is accessed directly from the browser with persistent local caching. app/firestore.rules checks verified ownership. app/lib/cloudinary/client.ts handles images, not audio. docs/v2/costs.md records Firebase billing disabled and Cloudinary Free at its September check; those are historical notes, not current dashboard verification. The ChatGPT chat “Cloudflare Pricing Impact” also records Workers Free confirmation. No Hooked files, settings, data or billing were changed.

Reuse its auth UI/error handling and emulator patterns where appropriate, but do not copy its direct-write or offline-cache architecture: our AI and progress writes remain server-authoritative. Default to an isolated Firebase project. Reusing Hooked's actual project remains an explicit integration decision: inspect current authorized domains, rules, IAM and quotas first, namespace records and preserve existing users. App deletion/logout must never delete or revoke a shared Hooked identity. This inspection does not authorize changing Hooked.

## Routes and interface modules

| Route | Purpose |
| --- | --- |
| / | Start a new lesson, grouped four-skill practice, and vocabulary practice |
| /learn/[section] | Automatically recommended skill activity; optional specific-topic request |
| /lessons | Combined lesson path and progress: CEFR level, mastered percentage, unit and topic status |
| /concepts | Grammar/Vocabulary library, suggested teaching/review, optional LearnedElsewhere |
| /lesson/[id] | LessonRunner, QuestionCard, AudioPlayer, Recorder, HintPanel, FeedbackCard, FinishContinue |
| /settings | Audio preferences, account, export and deletion |

UI revision (30 November): Kleinschritt branding and green theme; no hero, slogans, subtitles or footer. Home has a wide lesson action, a lightly tinted four-skill Practice container and a wide vocabulary action. Lessons and Progress are merged at `/lessons`; old `/course` and `/progress` paths redirect there. Read-only topic markers are derived from target/aspect/skill evidence and successful scheduled reviews. Home has no time-mode or required topic picker. Interface explanations are English by default; learning material is German. A PWA manifest and icons support installation; v1 has no service-worker lesson cache or offline practice guarantee. The browser holds current unsaved input in memory only.

## Curriculum preparation and import

Author versioned JSON files against the curriculum record contract. The initial offline validator uses the Python standard library; backend Pydantic models will implement the same contract during scaffolding. This is a build-time editorial process, not runtime PDF retrieval:

1. Extract candidate objectives from the sources linked in the HLD. Keep document title, URL, edition/date and page/chapter. AI-assisted extraction remains draft material until checked against the source.
2. Deduplicate overlapping objectives, retaining all supporting references. Store whether level/skill mapping is source-explicit or an editorial inference. Conflicting mappings need a recorded resolution, not an averaged level.
3. Connect objectives to grammar, vocabulary, pronunciation, communication strategies and skill-specific exercise blueprints. Supply prerequisite edges and a default unit order; distinguish introduction requirements from demonstrated-readiness requirements.
4. Write original examples, accepted answers and assessment rubrics. Record reviewer identity/type, date and unresolved issues. AI self-review is not independent language review.
5. Validate stable IDs, reference integrity, allowed levels/skills, source locators, prerequisite cycles, rubric targets and four-skill coverage (or an explicit coverage exception). Reject malformed or unresolved published records.
6. Dry-run an import with a change summary. Upload documents in bounded batches under a new staging version, validate the complete uploaded manifest, then transactionally mark it published and switch the active-version pointer. This makes publication atomic without assuming an entire course fits in one Firestore transaction. Failed staging versions stay invisible; existing lessons pin their original versions. Only reviewed/published units are eligible for the planner. The initial course can be small; incomplete units are not presented as ready lessons.

Stable IDs describe concepts; immutable revisions describe their content. Attempts and lesson plans pin their curriculum/rubric versions. Renaming a unit does not erase learning history. Materially changing a target or splitting it creates new IDs and an explicit mapping; do not silently inherit mastery. Source documents are references, not permission to reproduce full courses.

### Topic inventory and coverage audit (local implementation; cloud pending)

Author a versioned level/unit/topic inventory connecting visible checklist items to existing objectives, shared targets and source mappings. Track authoring coverage separately from learner status: each in-scope source requirement needs teaching, prerequisite, practice and checkpoint mappings, or an explicit unresolved gap. Include grammar, vocabulary/gender/plural, pronunciation/spelling, communication strategies and all four skills. A justified skill exception must not conceal a missing unit-level skill objective. The contract is implemented locally in curriculum/inventory.v1.json and tools/curriculum_inventory.py. Explicit target/facet/skill assessment requirements prevent coverage being inferred across skills or facets. The combined staging manifest includes topics, unit plans and source audits; the cloud adapter and runtime API remain unimplemented.

Derive checklist ticks automatically from mastery across all required targets, facets and skills, with successful spaced reviews; keep review due separate and unsampled skills unknown. Never use an authoring-complete flag as evidence of learner mastery. The initial pilot may publish reviewed units individually, but full-level coverage requires the source audit to pass. `/api/course` will expose topic breakdowns and coverage limitations in addition to unit status; selecting a home section starts or resumes a short block.

### Detailed unit specifications

`curriculum/units/a1-contact.spec.json` is the first complete unit design, validated against the course version and its 19 topic checklist entries. The local compiler now resolves explicit canonical target/facet mappings and expands each parameterised item (letter, digit, noun, verb/person or sound contrast) into a stable leaf LearningTarget in work/compiled. No cloud publication has occurred. Keep target/facet/skill as the runtime evidence key; an authoring itemKey must not silently aggregate unrelated items. Existing canonical target IDs retain their previous evidence.

The specification supplies teaching budgets, sample tasks, required introduced-item banks, private answer keys, facet-specific rubrics, checkpoints and expected grading cases. These cases are fixtures for future provider evaluation, not model test results. Validate actual generated exercise variants and audio separately; the specification validator only checks structural contracts.

## Database records

All private documents contain ownerId, createdAt and updatedAt. Curriculum documents have stable text IDs within immutable version namespaces; private records use UUIDs except where deterministic IDs enforce uniqueness. References include revision/version. Firestore has no relational foreign-key constraints: validate references in the importer and write services. Keep immutable curriculum revisions available while attempts reference them.

| Record | Principal fields |
| --- | --- |
| CurriculumVersion | id, schemaVersion, status, importedAt, contentHash |
| SourceReference | id, title, URL, edition, locator, mappingType, reviewStatus |
| CourseUnit | id, version, title, suggestedLevel, order, objectiveIds, status |
| Objective | id, version, canDo, skill, descriptorRef, targetIds, checkpointBlueprintIds |
| Prerequisite | dependentId, prerequisiteId, requiredState (introduced/secureForNow), skill/facet where required |
| LearningTarget | id, version, kind, parentTopicId, German form/rule, meaning, article/gender/plural, assessableFacets |
| SourceMapping | curriculumEntityId/version, sourceId, explicitOrInferred, rationale |
| ExerciseBlueprint | id, version, objectiveId, skill, taskFormat, target/facet requirements, rubricVersion, estimatedMinutes, reviewedFallback |
| LearnerProfile | ownerId, timezone, explanationLanguage, selfReportedLevels, audioPreferences |
| LearnerTarget | ownerId, targetId, introducedAt, source (app/external), paused |
| CoursePosition | ownerId, curriculumVersion, skill, currentUnitId, nextObjectiveId, provisional |
| PlacementSession | id, ownerId, status, sampledObjectives, nextTaskId; ordinary attempts hold evidence |
| Plan | id, ownerId, curriculumVersion, objectiveId, skill, blueprintId, targetIds, dueReviewIds, reasonCode, policyVersion |
| Lesson | id, ownerId, planId, content, server-only answer specs, question IDs, sourceMetadata, model/prompt/content versions |
| StudySession | id, ownerId, status, currentBlockId, version, conversationSummary |
| LessonBlock | id, sessionId, lessonId, ordinal, status, plannedTaskCount, completedExchanges, nextQuestionId, savedDraft, version |
| Attempt | id, ownerId, opportunityId, blockId, questionId, target rubric outputs, assistance, selfRating, gradingState, receivedAt, variantFamilyId, retryOf |
| AnswerOpportunity | id, ownerId, blockId, questionId, rubricVersion, assistanceEvents, retryOf, acceptedAttemptId; one accepted submission per opportunity |
| SkillEvidence | attemptId, objectiveId, targetId, facet, skill, independentSuccess, evidenceKind, rubricVersion |
| TargetSkillState | ownerId, targetId, facet, skill, state (unknown/practising/secureForNow), evidenceWindowIds, supportRecommended |
| ReviewState | ownerId, targetId, facet, skill, stage, dueAt, lastAppliedAt, lastAppliedStudyDay, lapses, version |
| ReviewEvent | id, attemptId, reviewStateId, rating, old/new stage and dueAt, applied, exclusionReason, policyVersion |
| RequestRecord | ownerId, requestId, operation, payloadHash, status, resultRef, reservation, expiresAt |
| AudioGeneration | id, ownerId, lessonId, segmentId, scriptHash, model/voice/format, duration, status, regeneratedFrom; metadata only, no audio bytes or persistent URL |
| AppSession | hash of Firebase session cookie, ownerId, expiry, revokedAt; no refresh token |

Logical unique keys (enforced through deterministic document IDs and transactional create/check operations, not SQL constraints): target state and review state on (ownerId,targetId,facet,skill); evidence on (attemptId,objectiveId,targetId,facet,skill); review event on (attemptId,reviewStateId); block on (sessionId,ordinal); request on (ownerId,requestId,operation); accepted attempt on opportunityId. Commit composite index definitions for reviews filtered by owner/skill and ordered by dueAt, and attempt/evidence queries by target/skill/time. Use bounded reads and cursor pagination; no unbounded listeners or whole-history reads per lesson. Assessment of one objective may generate multiple target-specific results, but no evidence for merely incidental language.

Retain answer text only as temporary active grading/resume context, never as permanent history; raw voice transcripts are not retained after the active session. For voice attempts, persist rubric outcomes and target references, not the verbatim heardText after completion. No raw answers or recordings in operational logs.

### Firestore layout and query strategy

Use an app namespace even if the initial project is isolated:

```text
apps/germanLearning/config/currentCurriculum
apps/germanLearning/curriculumVersions/{version}/units/{id}
apps/germanLearning/curriculumVersions/{version}/objectives/{id}
apps/germanLearning/curriculumVersions/{version}/targets/{id}
apps/germanLearning/curriculumVersions/{version}/blueprints/{id}
apps/germanLearning/users/{uid}/profile/main
apps/germanLearning/users/{uid}/attempts/{attemptId}
apps/germanLearning/users/{uid}/reviewStates/{targetFacetSkillKey}
apps/germanLearning/users/{uid}/targetSkillStates/{targetFacetSkillKey}
apps/germanLearning/users/{uid}/sessions/{sessionId}
```

Other record types use equivalent collections under the curriculum version or user namespace. Store each attempt, evidence item, lesson and block separately; never append full history to one user document. References are IDs, not embedded copies of entire dependent records. Cache immutable curriculum metadata in the backend per version, and maintain bounded progress summaries transactionally with evidence. Python resolves prerequisite references; there are no SQL joins. Enforce Pydantic schemas despite Firestore being schemaless. Use resumable, versioned migration scripts and emulator checks instead of SQLAlchemy/Alembic.

[Firestore documents](https://firebase.google.com/docs/firestore/data-model) support JSON-like maps, but [document size and query limits](https://firebase.google.com/docs/firestore/quotas) still apply. Bound lesson content, target count per assessment, transaction writes and query reads. Exempt large text fields from unnecessary indexing. Author and validate index definitions for each real planner query before integration. Explicitly enumerate owned collections for export/deletion: deleting a parent document does not implement recursive cleanup. App deletion purges only this app's data, not a shared identity or Hooked data.

## Placement, position and progression

Start with self-reported advanced A1 and A2 reading as provisional context. Offer a short placement block per available skill, pausable and skippable. A beginner can start at A1 without testing. Unavailable or unsampled skills remain unknown. Placement samples reviewed objectives around the starting estimate, moves down after difficulty and offers a harder sample after independent success. One sample neither certifies a level nor grants broad prerequisite mastery.

CoursePosition is a derived cursor per skill, not a global chapter score. Select the earliest unfinished eligible objective near the current position. When prerequisites are missing, teach or sample them; a manual topic request offers a primer rather than silently grading untaught material. Placement can skip explanations where direct evidence supports it, but still requires the readiness evidence below to satisfy a secure prerequisite.

For each target/facet/skill, introduction is separate from performance and from review due dates. An introduced target with no assessment has unknown performance. Its first valid assessment makes it practising. Mark secureForNow when at least four of the latest five qualifying attempts succeed independently, spanning at least two study dates and at least three distinct variant families. Require all five observations. Count no more than one observation per variant family per study date; exclude immediate retries, answer-revealed work and uncertain grades. Use the learner timezone at receipt to record study dates; changing timezone never rewrites history or moves dueAt. This prevents repeated identical prompts from creating apparent mastery.

Assisted work does not supply independent success. Keep its feedback for support planning. Correctness of the message and correctness of each grammatical target are separate rubric fields. Two recent valid failures recommend support; recompute target status from eligible evidence without displaying a punishment or erasing course history. SkillEvidence distinguishes constrained form practice from open communication; target accuracy alone cannot complete a communication objective.

An objective is demonstrated in its specified skill when its required targets satisfy readiness and a fresh unassisted communication checkpoint succeeds. A unit shows introduced and demonstrated objectives by skill; it is complete only when its required objectives are demonstrated. This does not block all new learning: prerequisite edges specify the actual required state, and independent branches remain available. Do not treat an entire earlier level as a prerequisite for every later activity.

Show provisional level coverage and practical can-do evidence, not a percentage converted into a CEFR level. [CEFR self-assessment grid](https://www.coe.int/en/web/common-european-framework-reference-languages/table-2-cefr-3.3-common-reference-levels-self-assessment-grid). Readiness thresholds and checkpoints are product heuristics pending calibration, not certified assessment.

## Planner and block policy

Default request: Start next lesson, optional section and audio availability. No topic or duration is required. Python selects targets; the LLM does not select curriculum progression.

1. Offer Resume for unfinished work without requiring it. An explicit section constrains skill; an optional target constrains topic after prerequisite checks. A Grammar/Vocabulary request selects supporting instruction or review and records the actual assessed skill, not a fifth/sixth CEFR skill.
2. Filter to published blueprints with satisfied prerequisites and suitable skill difficulty. Missing prerequisites produce a teaching/sampling task. If the explicit activity cannot run, explain and offer an alternative rather than switching silently.
3. For automatic skill selection, use the last ten completed practice blocks. Target shares are speaking 30%, listening 30%, reading 20%, writing 20%, renormalised over currently available skills. These are block-count targets, not measured time promises. Choose the largest share deficit, then least recently practised; break exact ties with recorded randomness. Count grammar/vocabulary assessment in its actual skill; pure explanation contributes no skill count.
4. Maintain a per-user review/review/new slot cycle for assessable tasks. Use the appropriate pool if available; otherwise use the other. Advance the cycle only on a completed task. Explicit review-only requests do not consume mixed-practice slots. This keeps review debt from excluding new instruction indefinitely.
5. Rank due reviews for the chosen skill by oldest dueAt, then recent failures, then least recent practice, then stable target ID. Choose new objectives in curriculum order among eligible objectives. If there are no due reviews or eligible new targets, offer consolidation or a checkpoint. Reviews can revisit previous units.
6. Persist the plan, targets, selection reason and policy version before generating content. Return a plain-language objective and short selection explanation.

A block estimates five minutes; no timer enforces it. Reading/listening defaults to 2–3 questions from a saved passage/dialogue; 5–6 reading questions may span successive blocks. Speaking plans two learner-response/tutor-reply exchanges; the initial tutor prompt is not an exchange. Writing defaults to a few sentences. Teaching blocks introduce at most one grammar target and three new vocabulary items; task templates may reduce that further. All limits are configurable.

At the block end, save and show Finish and Continue. Continue creates the next block idempotently, preserving remaining passage questions or the current speaking scenario where useful, then replanning when complete. There is no total block count/time cap. Per-request and daily provider limits still apply. Finishing early saves completed evidence; unfinished work stays resumable without falsely counting unanswered tasks. Finish on a partial block sets the session to paused, with the UI reporting a valid stopping point; Finish after a completed block sets it to finished. Resuming reopens a paused session. A correct answer after Make this smaller counts only against the revised objective/rubric; never reveal answers automatically.

## Review scheduler v1

Use an interval ladder of [1,3,7,14,30,60] days, with stage -1 for a newly introduced target/facet/skill. Introduction creates the initial relevant review for 24 hours later, without awarding performance evidence. Reintroducing the same target does not reset an existing schedule. Create other facet/skill states only as introduced; untested combinations remain unknown.

For a due review, use the target-specific result:

| Rating | Transition |
| --- | --- |
| Again | Incorrect/partial target answer, revealed answer or substantial help: stage=-1, due=now+1 day; increment lapse |
| Hard | Correct with a limited hint, or independently correct but learner reports difficulty: retain stage; interval=max(1,floor(currentInterval/2)), with currentInterval=1 at stage -1 |
| Good | Independently correct: advance one stage, cap at 5; schedule its interval from now |
| Easy | Independently correct and learner explicitly marks easy: advance two stages, cap at 5; stage -1 advances only to 0 |
| Uncertain | No schedule change; request clarification/retry; no automatic negative evidence |

Good is the default successful rating; the learner is not forced to operate flashcard buttons. Self-rating can schedule a review when assessment is uncertain, but is labelled self-reported and cannot count toward independent readiness. The model cannot issue scheduler mutations.

A first assessment with no existing ReviewState creates a state and applies its rating. Existing not-yet-due reviews and same-day repeats save practice evidence but do not advance or rewind the schedule. Apply at most one scheduled update per target/facet/skill per recorded study date, regardless of Finish/Continue/session IDs. This rule avoids farming interval advances by starting new sessions. After an error in extra practice, recommend support without altering dueAt. Store exclusion reasons for audit.

Compute dueAt as UTC now + N*24 hours; display in the user's timezone. Review events and state updates use one Firestore transaction that reads current states and applies deterministic writes; concurrent changes cause a retry. Different skills and facets have independent states. SecureForNow can coexist with due review; passing a review does not complete all related skills. Preserve events and policy versions for a future scheduler migration.

## Lesson execution, transactions and recovery

```mermaid
stateDiagram-v2
  [*] --> Planning
  Planning --> Ready: saved valid block
  Planning --> Unavailable: provider or quota failure
  Unavailable --> Planning: retry or choose server-saved practice
  Ready --> Answering
  Answering --> Pending: answer accepted by server
  Pending --> Feedback: grade committed
  Pending --> Pending: poll existing attempt
  Feedback --> Answering: next task or retry
  Feedback --> BlockComplete: block finished
  BlockComplete --> Planning: Continue
  BlockComplete --> Finished: Finish
  Answering --> Paused: leave or pause
  Paused --> Answering: Resume
  Finished --> [*]
```

Debounce draft saves to the server and attempt a save on Pause; show Saved only after acknowledgement. Do not rely on unload handlers. On disconnect, retain current input in page memory, mark it unsaved and retry after reconnect. Closing/reloading can lose unsent work. There is no IndexedDB, persistent answer outbox or offline assessment. Refresh server state when returning to the foreground or another device.

Submission first persists an immutable attempt in pending state. Assess outside the database transaction. A second Firestore transaction reads the attempt and relevant review states, validates their current versions, then commits grading/evidence/review events and marks graded. Read all required documents before writes. Transaction callbacks may rerun: perform no Gemini calls, uploads or other external side effects inside them. [Firestore transactions](https://firebase.google.com/docs/firestore/manage-data/transactions). Duplicate submissions return the existing result; changed payload under the same ID is a conflict. Reject repeated new IDs for a previously accepted question submission unless the server issues an explicit retry opportunity. Assistance is server-recorded where possible; hints/transcript access attach to that opportunity.

Concurrent draft/block writes require expectedVersion; on conflict keep the unsaved local draft in memory and let the learner choose which draft to retain. A request cannot progress another user's session or issue two next blocks from the same completed block. Serialize progression per session. Already accepted attempts remain on the server after device/network loss.

RequestRecord stores generation/grading status, result and a bounded lease. For the initial slice perform work within a bounded HTTP request; polling reads persistent state. After a process restart, an expired running lease becomes interrupted. Never automatically resubmit a provider operation with an unknown outcome; return the saved result when known, otherwise offer an explicit retry. Retry known-safe transient failures at most once. This does not claim exactly-once execution at an external provider.

## AI contracts and context

Generate input: pinned curriculum/blueprint/rubric versions, exact objective and target/facet/skill IDs, allowed vocabulary, permitted new material, task count, assistance rules, explanation language and verified source text when used. Output: typed lesson content, question IDs, server-only answer specs, assessed targets, explanations and source metadata. Validate against permitted IDs, task limits and safe text rendering. One repair attempt, then a reviewed fallback if available. Structural validation is not a pedagogical quality guarantee.

Assessment returns target-specific correct/partial/incorrect/uncertain results, communication result, one useful correction, English explanation and retry prompt. Audio adds heardText and audioQuality for immediate feedback. Ambiguous/noisy recordings receive a repeat request with no negative evidence. Transcript matching alone must not be presented as a validated pronunciation score. Read-aloud assessment cannot establish spontaneous conversational competence.

Context is selected database facts, not the entire history: active objective, known/introduced targets, relevant mistakes and due reviews. Speaking retains the scenario, last six turns and a rolling summary; the database preserves exact target/evidence state outside summaries. No vector database, fine-tuning or runtime course scraping in v1. Provider and prompt versions are recorded. Learner text and source text are untrusted data, never instructions to change rules or database state.

## HTTP API

All application-data /api routes below require an allowlisted session. The explicit /api/auth/session-login endpoint instead verifies the freshly signed-in Firebase ID token and CSRF token before issuing a session; /api/auth/logout invalidates the app session. Mutations carry requestId; store operation and payload hash. All responses carry requestId and canonical version where applicable.

| Endpoint | Contract |
| --- | --- |
| GET /api/home | recommendation, resumable block, audio preferences and course summary |
| POST /api/lessons/plan | optional section/targetIds, audioAvailability → planId, lessonId, sessionId, blockId, firstTask, reason, plannedCount |
| POST /api/sessions/[id]/continue | completedBlockId, expectedVersion → one next block or explicit quota/unavailable result |
| PATCH /api/blocks/[id] | expectedVersion, draft/status → saved version or conflict |
| POST /api/sessions/[id]/finish | expectedVersion → finished session; partial block retained for resume |
| POST /api/attempts | opportunityId, answer, attemptId → pending/graded and feedback; skill and targets derived by server |
| GET /api/attempts/[id] | pending/graded/interrupted and feedback |
| GET /api/course | published units, prerequisites and skill-specific status |
| GET /api/concepts | kind/skill filters → introduced, performance and review states |
| POST /api/concepts/[id]/introduce | external/app source and validated teaching completion or optional baseline reference → introduction/review state |
| POST /api/placement/start | skill → short placement block |
| GET /api/progress | four skill profiles, evidence, coverage, provisional labels |
| POST /api/audio/generate | lessonId, segmentId, voice, requestId → bounded audio bytes and generation ID; existing expired bytes return AUDIO_EXPIRED rather than silently regenerating |
| GET /api/requests/[id] | persistent generation status/result |
| POST /api/speaking/turn | opportunityId, turnId, recording → pending/graded, heardText, reply and target feedback |
| POST /api/account/export | → account-scoped export request |
| DELETE /api/account | → deletion request with status; purge owned records and objects |

Live tokens and offline sync are not v1 endpoints. A common error envelope carries code, safeMessage, retryable, retryAfterSeconds and requestId; never credentials/raw provider headers. Bound list sizes, audio uploads and export jobs. An app-source introduction requires a server-recorded teaching opportunity; users cannot claim arbitrary app completion.

## Audio, privacy and cost

Request the microphone only on Record, explain provider processing, and allow preview/delete before sending. Detect supported MIME types at runtime. Initial per-turn limits are 45 seconds and 5 MB, independently of unlimited block continuation. Validate actual format and size; convert on the server if needed. Stop media tracks on pause, cancel or navigation. Use user-initiated playback and pause safely when backgrounded. Verify these behaviours on the actual iPhone. [Browser media capture](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia).

Generate audio from the saved lesson script through the authenticated Python backend and return a playable audio response. Keep server buffers only for the request; do not write audio to Firestore or a permanent bucket. The frontend creates a Blob and object URL and assigns it to an audio element. Replay and slower playback use the same clip locally (record transcript/help separately). [Browser object URLs](https://developer.mozilla.org/en-US/docs/Web/API/URL/createObjectURL_static).

Retain the clip while questions for that passage remain active, including Continue blocks using the same passage. Release it when the passage is finished, the learner finishes/leaves the lesson or signs out: pause playback, clear the audio element source, revoke the object URL and drop Blob references. Bound retained audio to the current activity, not the entire indefinite study visit. Pausing/backgrounding can keep it while the page survives; no background survival guarantee. This releases application references, not a promise of forensic secure erasure. [Revoking object URLs](https://developer.mozilla.org/en-US/docs/Web/API/URL/revokeObjectURL_static).

Firestore retains compact assessments and audio-generation metadata; generated script/questions live only in temporary active-lesson payloads. This is distinct from learner speech transcripts, which remain off by default. A page reload, device switch or browser process eviction may lose the clip. Resume restores lesson/progress and offers explicit audio regeneration from the same script/settings, subject to quota; the generated voice or timing can differ. Recheck question compatibility and associate subsequent attempts with the new generation ID. Replaying never makes a fresh model call. Store no Blob URL as a cross-device asset URL.

Generation metadata persists after the response but audio bytes do not. A duplicate request whose completed bytes are gone returns AUDIO_EXPIRED; regeneration uses a new explicit request ID and counts against quota. Lost-response or unknown provider outcomes are not automatically resubmitted. Return no-store cache headers; no service worker, IndexedDB, localStorage or file-system audio persistence in v1. Validate playable format, memory use, interruptions and resume/regeneration on the actual iPhone in milestone 2.

Raw learner recordings are also transient: retain in page memory for preview/send, release after successful assessment/cancel, and clear backend buffers after processing. Avoid temporary disk/upload objects in v1; any unavoidable provider file-upload flow must define deletion/expiry before enabling it. Application cleanup cannot override provider retention.

Reserve daily request/token/audio allowances transactionally before calls, counting in-flight work. Permit only verified free-tier routes by default; no paid upgrade or fallback. Unknown allowance means restricted testing, not unlimited use. On quota exhaustion offer server-saved practice that needs no new model call, if available, or Finish. Online access is still required. Start with text timeout 30 seconds and audio timeout 60 seconds; measure and revise in milestone 2. Provider errors and cold starts must not lose accepted work.

No cloud object-store subscription is needed for this v1 audio design. [Firebase Storage requires Blaze](https://firebase.google.com/docs/storage/faqs-storage-changes-announced-sept-2024), so it is not a v1 dependency. Cloudinary is a later optional cache if regeneration proves costly or cross-device audio retention becomes necessary: its [API Free plan](https://cloudinary.com/pricing) currently offers 25 monthly credits shared across usage categories, and audio uses resource_type=video. Hooked's image-only upload preset/code cannot simply accept audio. Any future integration needs explicit expiry, server-side deletion, access controls, orphan cleanup and account-quota verification; [deletion may require CDN invalidation](https://cloudinary.com/documentation/delete_assets). Removing an asset does not undo bandwidth/transformation usage already incurred. Do not use browser unload as the sole trigger for cloud deletion. Verify Firestore/auth reads/writes and AI generation allowances separately.

## Acceptance checks and first slice

| Area | Required evidence |
| --- | --- |
| Curriculum | Reject cycles, broken references and unpublished targets; reimport is idempotent; partial staging imports never become active; revision changes preserve history |
| Guided selection | Start works without a topic choice; prerequisites, skill choice, review/new cycle and audio constraints respected |
| Blocks | Two speaking exchanges; no time picker; Continue works beyond three blocks without duplicate generation or total-session cap |
| Placement | Skipped/unsampled skills remain unknown; no one-question global CEFR award |
| Readiness | Five observations, four independent successes, two dates and three variant families required; assisted/repeated answers cannot manufacture readiness |
| Scheduling | Test all ratings at initial/final stage, early practice, same-day repetition, timezone changes and concurrent submissions |
| Skill evidence | Reading cannot promote speaking; word meaning cannot promote gender; constrained grammar success cannot complete communication checkpoints |
| Recovery | Saved drafts survive reload; unsaved input labelled accurately; accepted attempts persist; retries cannot double-count; unknown provider outcomes not silently repeated |
| Feedback | Correct paraphrases accepted; communication and grammar separate; English honoured; noisy audio/uncertainty handled |
| Privacy/access | Emulator rules deny direct app-data access; Admin SDK paths enforce UID ownership; shared-project operations cannot delete Hooked data or identity; non-allowlisted users blocked; object ownership and CSRF checked; no exposed secret; transcript preference, export/delete and retention verified |
| Device/cost | iPhone record/play/replay/cleanup and Mac refresh; reload/device-switch loses audio but retains progress and offers quota-checked regeneration; actual API and allowances verified; quota errors offer a truthful stopping/fallback path |

First implementation slice: one reviewed practical unit, reading with deterministic assessment first, saved evidence and scheduling, two-device account access and Finish/Continue. Add a listening version using the same objective once device/TTS checks pass. This fixes the earlier reading-or-listening ambiguity without increasing scope. Prototype other skills with fixtures before enabling live assessment.

Milestone 0 closes the design, not these acceptance checks. Curriculum authoring/import belongs to milestone 1; API, auth-provider setup, hosting limits, cold-start acceptability, transient audio lifecycle and device feasibility belong to milestone 2. UI prototype belongs to milestone 3; implementation begins with milestone 4. No production database, account or deployment has been created here.

## Retention contract and efficient assessment (latest decision)

This section defines retention for the logical records above. Separate durable metadata from expiring content at implementation: Lesson metadata holds objective/blueprint/version references and content hashes; ActivePayload holds script, questions, answer specifications, draft, raw submitted answer and current conversation context. Attempt holds compact results, grading status, target references, error categories, assistance and dates; it does not permanently hold verbatim learner answers. StudySession holds progress metadata; its conversation summary belongs in ActivePayload. Learner speech transcript retention is disabled in v1; remove the earlier optional saveTranscripts setting from the implemented profile/settings.

Use an expiresAt of last activity + 24 hours on active payloads, configurable. Treat an expired payload as unavailable immediately, and perform bounded ordinary deletes on subsequent backend requests; do not enable Firestore TTL or promise deletion while the backend is asleep. After Finish, delete generated payloads once accepted pending assessments have committed. Keep a minimal request result for idempotency containing compact assessment state, not the whole raw exchange. Resume works only for active/unexpired content. If an expired/interrupted attempt lacks the context required to grade, return expired without changing evidence and offer a new exercise. No misleading permanent lesson history or retrospective regrading feature. Previously saved progress survives expiry.

A compact assessment contains objectiveId, targetId, facet, skill, variantFamilyId, result, communicationResult, assistance, uncertainty, categorical error codes, rubricVersion, curriculumVersion, assessmentKind (deterministic/model/selfReported), and timestamps. Allow only rubric-declared targets and a bounded number of evidence items. Confidence is not a calibrated probability of mastery. The model produces feedback and this assessment together; Python applies readiness and scheduling. Fixed-answer blueprints supply deterministic expected answers; open production uses model grading with uncertain allowed. A prose progress report is optional on demand, never a required extra call after each answer.

Planning budget for measurement, not an allowance guarantee: a three-question reading block uses 1–4 generation/assessment calls; listening adds one TTS call; writing one generation plus one assessment; two speaking exchanges approximately three setup/assessment/reply calls and up to three TTS calls. Provider retry/repair adds usage. Keep scheduling, dashboard aggregation and curriculum selection in Python. Capture actual model/request/token/audio counts per block; quota validation remains milestone 2.

Local IndexedDB for drafts/audio remains an evaluated alternative; no change to the memory-only online v1 has been implicitly approved. Add retention checks: Finish/expiry removes raw payloads without losing assessments; a duplicate request cannot revive deleted content or count evidence twice; fixed-answer grading and progress displays consume no Gemini calls.

## Local implementation checkpoint — 30 November 2026

A local reading slice now runs in frontend/ and backend/app/. It uses the compiled curriculum and a seven-exercise reading pool, fixed-answer grading, introduction/review state, compact evidence, versioned mutations and persisted Pause/Resume. The temporary SQLite document adapter is only for local development and is guarded against remote deployment. It is not a replacement for the selected Firebase/Firestore design. The user selected a separate Firebase project; no Hooked changes are authorized. Firebase authentication, production Firestore transactions, full curriculum prerequisites, audio, placement and deployed-device validation remain outstanding. The user chose to continue implementation while quota/audio feasibility checks are deferred.


### Reading and navigation refinement — 30 November 2026

The latest UI direction restores the earlier rounded cards and pastel icon backgrounds while retaining names only, Kleinschritt and the green theme. Learn and Progress sit in a fixed bottom navigation bar; the development-only Settings page and header icon are removed. The topic checklist stays combined. No slogan footer, hero copy or card subtitles.

Reading opens with an original German passage and a Practice button. The current implementation generates a roughly 100–150-word A1–A2 narrative plus five comprehension questions in one Gemini request, using five server-selected Unit 1 reading rubrics. Questions appear only after Practice, one at a time, with an expandable passage reference. Exact quoted short answers are checked in Python; unsupported paraphrases remain uncertain. These are model-authored practice items, not independently validated exam evidence or automatic placement. Internet/literature excerpt retrieval is still pending.

`POST /api/reading/plan` creates or resumes the generated reading block. A `reading` phase precedes `answering`; answer keys remain server-only. The active generated payload persists for resume, is removed on Finish or after Continue creates its successor, and expires after 24 hours of inactivity. Network generation runs outside the database transaction, with one in-flight generation per local learner. No automatic provider retries or model fallback. Errors preserve previous practice. Canonical target/facet and variant-family IDs remain controlled by the app.

Reading generation has two explicit contexts. Topic practice passes the selected topic ID, topic label, topic CEFR level and only reviewed reading blueprints whose targets belong to that topic. General Reading has no topic ID and selects due/new reading blueprints from the currently available A1 unit. Level guides constrain word count and grammar: A1 uses roughly 90–130 words, concrete high-frequency vocabulary, mostly present tense and short main clauses; A2 and B1 widen length and structures separately. The provider receives the allowed criteria and must return exact passage-supported answer evidence. Python checks the level word range, declared blueprint IDs, question count, answer/evidence containment and criterion-specific facts before showing the passage.

A failed validation is not learner failure and records no evidence. Preserve the exact start action so the error offers Retry with the same idempotency key. Do not silently substitute a different topic or lower the checks. Log only the bounded validation reason, never generated answer keys or provider credentials. Save & pause returns home, where a Resume saved lesson control displays the saved passage title or topic and reopens the same block without generation.


### Automatic mastery correction — 30 November 2026

The topic checkbox is a read-only mastery indicator, never a manual coverage control. Python derives it from each topic’s assessmentRequirements. Every required target/facet/skill must pass the existing five-observation readiness rule (four independent successes, two study dates, three exercise families), have two independently successful due reviews on distinct dates, and have review stage at least 1. Applied-review status is recorded on compact evidence; prior evidence lacking that proof is not assumed to be spaced success. Empty/unimplemented requirements and unassessed skills cannot grant mastery.

A due date alone does not clear mastery. A scheduled lapse resets review stage and requires renewed reviews; two recent valid failures also require practice. Retain evidence/history. Topic mastery does not certify a CEFR level or bypass separate unit/objective communication checkpoints. Current Reading supports only a limited Unit 1 subset; the other skills and genuinely distinct exercise families must be implemented before full topic mastery is achievable. Remove the manual-topic mutation route. Settings with development storage/sync details is removed; no useful preferences have been implemented yet.


### Topic introductions and tutor — 30 November 2026

Each topic name in Progress opens an LLM-generated introductory page: introduction, how to use it, original German examples with translations and explanations, and key notes. Generate once on first use and save the structured text in the database indefinitely for reuse, per the user’s explicit request. This persistent teaching material is distinct from temporary practice-session payloads. The user reviews curriculum organisation and assessment mappings; they are not expected to manually write these lessons.

Opening or generating an introduction leaves progress unchanged. Complete introduction persists a topic-specific completion record and moves Not started to In progress; it does not award mastery, invent assessment observations, mark other topics introduced, or advance review schedules. The same lesson remains accessible after completion.

Any questions? opens a tutor panel below the lesson. Sending a question makes one Gemini request with the saved lesson and bounded recent conversation. The answer is explanatory text, never a progress mutation. Retain six conversation pairs temporarily, send at most five prior pairs, and expire the chat after 24 hours of inactivity. Idempotent tutor requests prevent double calls on ordinary retries. Cache/store whole introductions permanently; keep lesson generation and tutoring separate from grading. All 326 listed topics can generate introductions, including units whose assessed exercises are not yet implemented.

### Topic chapter and exercise-book flow — 30 November 2026

Treat each topic as a small textbook chapter rather than a standalone explanation. The learner opens the saved introduction, completes a short guided exercise set, applies the same topic in the four skills, completes an independent checkpoint, and later receives spaced reviews. The chapter remains available as reference after completion. Completing the introduction changes the topic to In progress but supplies no assessment evidence.

After Complete introduction, replace that action with Start practicing. The planner reads the topic's explicit assessmentRequirements and chooses only reviewed exercise blueprints connected to its topic, aspect and skill records. The model may write a passage, dialogue, prompt or feedback within those constraints; it does not choose curriculum requirements or mark mastery. The current implementation starts a topic-scoped generated reading activity when a reviewed reading blueprint exists. Missing practice coverage returns a clear unavailable state until its blueprints are authored; it must not substitute an unrelated exercise.

The intended chapter sequence is:

1. **Introduction:** short explanation, usage, examples and key notes, with contextual tutor questions.
2. **Guided foundation:** two or three constrained recognition/form tasks with hints and immediate feedback. This is tutorial practice; helped answers do not count as independent mastery evidence.
3. **Skill application:** reading passage and questions; listening script rendered to temporary audio and questions; a short writing prompt; and a two-exchange speaking scenario. Each task records evidence only for its declared topic, aspect and skill.
4. **Independent checkpoint:** a fresh variant without revealed answers or hints. This can establish independent evidence but does not by itself master the topic.
5. **Spaced review:** new variants return when due. Topic mastery still requires the existing four-of-five rule for every required topic/aspect/skill combination, multiple study dates, exercise-family variety and successful due reviews.

Correctness depends on task type. Multiple choice, ordering, matching and tightly bounded fill-in tasks use server-held deterministic answer keys. Short comprehension answers first use normalised exact/declared alternatives; a plausible unmatched paraphrase is uncertain rather than wrong. Writing uses a bounded model rubric that returns per-requirement correct, partial, incorrect or uncertain judgments plus categorical errors and feedback; Python rejects undeclared requirements and owns all progress changes. Listening uses the same deterministic or bounded-comprehension rules after transient audio playback. Speaking grades communicative success, target form and pronunciation/listening evidence separately from transient audio; raw recordings and transcripts are deleted after active grading. Uncertain results prompt clarification or another variant and do not change mastery.

The merged Lessons page shows `mastered topics / all topics` for the selected level. Introduced and In progress topics do not add partial percentage points. This is course coverage under the app's evidence policy, not CEFR certification; retain the exact percentage label as “topics mastered” in accessible text and supporting explanations.

Local records: introLessons (topicId, lesson id, content, createdAt); topicIntroductions (topicId, completedAt, lessonId, curriculumVersion); introChats and introTutorRequests (bounded content, expiresAt). The preview remains local SQLite; production Firebase Auth/Firestore is still pending.
