# German Learning PWA — Implementation Plan

Last updated: 30 November 2026 (Asia/Kolkata).

## Current status

**Milestone 0 complete. Milestones 1 and 5 are in progress. The local React/FastAPI app now has functional first versions of reading, listening, writing, speaking and vocabulary practice, with saved drafts, scoped grading, automatic progress evidence and scheduled reviews. Firebase project setup and deployment are pending.**

The HLD and LLD now agree on curriculum import, placement, skill-specific evidence, readiness, review scheduling, short-block continuation and online-only behaviour. The implementation stack and first slice are selected. Direct Gemini API access now works: two fictional writing cases passed, then passed again after a feedback-prompt revision. An app-side feedback rule handles unnecessary corrections. Account quotas, auth/deployment setup and actual iPhone audio behaviour remain unverified. Design completion records the implementation baseline, not a claim of user acceptance testing or provider feasibility.

**Next action:** deepen the first skill versions: make speaking genuinely multi-turn, validate microphone behaviour on iPhone, add topic-scoped practice across skills, and expand beyond the current Unit 1 exercise bank. Connect the separate Firebase project for sign-in and Firestore persistence when it is created. Preserve the latest UI direction: green rounded cards, compact iPhone layout, a visually grouped four-skill Practice area, and one combined Lessons/progress screen.

## How to use this tracker

- `[x]` means completed with evidence; `[ ]` means outstanding. Milestone status distinguishes active work from work not started.
- Update this file as work is completed in this project, and record material decisions, blockers and validation results.
- Keep completed design work separate from implemented and tested functionality.
- Record actual files, checks and outcomes when completing implementation tasks. Do not mark a feature complete because its design or scaffolding exists.
- This is the working tracker. The HLD defines product behaviour; the LLD defines implementation details. Keep all three aligned as decisions change.

## Design documents

- [High Level Design](outputs/German-Learning-PWA-HLD.md)
- [Low Level Design](outputs/German-Learning-PWA-LLD.md) — aligned implementation baseline.
- [Curriculum foundation](outputs/Curriculum-Foundation.md) — current course map and review limits.
- [Detailed topic checklist](outputs/Curriculum-Checklist.md) — 40 units / 326 topics, with proposed four-skill tasks.
- [Curriculum audit](outputs/Curriculum-Audit.md) — gaps and source reconciliation decisions.
- [Unit 1 specification](outputs/Unit-1-Specification.md) — complete first-unit design, sample tasks, rubrics and review contract.
- [Initial lesson specifications](outputs/Initial-Lessons.md) — earlier runtime seed content; Unit 1 design is superseded by the dedicated specification.
- [Integration and API checks](outputs/Integration-and-API-Checks.md) — local compilation, live writing results and remaining gates.
- [Curriculum record contract](curriculum/README.md) — data format and validation instructions.
- [Original combined draft](outputs/German-Learning-PWA-HLD-and-LLD.md) — historical reference, superseded by the separate documents and subsequent decisions.

## Agreed scope

- Personal German-learning PWA for iPhone and Mac; initial learner profile is advanced A1 with approximately A2 reading comprehension.
- Practical independence in Germany is the priority. Work toward B1, then B2; March 2027 is the assumed arrival milestone, not a guaranteed proficiency date.
- A guided, source-backed curriculum chooses what to teach next. No requirement for the learner to know grammar topics or design their own course.
- Four practice skills: reading, listening, writing and speaking. Grammar and Vocabulary provide supporting instruction and review, with dedicated entry points.
- Start with a short block of about five minutes. Speaking begins with two exchanges. Offer Finish or Continue after each block; continuation can repeat without a total session limit, subject to service quotas.
- No Small/Normal/Extended picker. Resume refers to unfinished work; Continue follows a completed block.
- Minimal green UI with Kleinschritt branding. Home contains six icons and section names only. No hero, slogans, subtitles, decorative illustrations or footer. One Progress page combines the learning path and a topic checklist. No streak penalties, guilt messages, leaderboards or compulsory daily targets.
- Give listening and speaking extra emphasis when available; allow quiet practice when audio is unsuitable.
- Track introduction, demonstrated ability and review timing separately. Track evidence by objective, target aspect and skill.
- Spaced repetition schedules targeted practice within the four skills. Completing a chapter or recognising a word does not establish overall CEFR proficiency.
- Online-only v1 with progress shared between devices. Offline lessons, IndexedDB and offline answer sync are deferred to a possible v2.
- Selected stack: React/TypeScript/Vite interface; Python/FastAPI backend; Firebase Auth with verified email/password sign-in and Cloud Firestore; one Docker deployment. Render remains the pilot candidate. Use Firebase emulators, index definitions and versioned document migration scripts. Generated audio is transient: backend response → browser Blob → release after use. Keep script/questions/raw answers only for active grading/resume; retain compact assessments, progress and review state after completion. No cloud object store is required in v1; Cloudinary remains an optional later cache.
- Gemini returns feedback and structured assessment in one call; Python handles fixed-answer grading, scheduling, readiness and progress aggregation. A prose report is optional on demand.
- Gemini is the initial AI-provider candidate, behind a replaceable adapter. Zero ongoing cost is a target that still needs verification; no automatic paid fallback.
- Turn-based speaking first. Live conversation is a later capability. Swift learning/native iOS development is outside this PWA implementation.

## Milestone 0 — Product and technical design

Status: **Complete — 28 November 2026**

- [x] Capture the learner's goals, initial level, four skills and low-pressure experience.
- [x] Create separate HLD and LLD documents.
- [x] Revise HLD for guided progression, short blocks with Continue, and online-only v1.
- [x] Research initial Goethe/CEFR sources and record their roles and limitations in the HLD.
- [x] Explain and agree in principle on curriculum records, learner evidence, skill-specific progress and review scheduling.
- [x] Incorporate the latest curriculum-import, placement, progress and readiness discussion into the design documents.
- [x] Finish HLD review.
- [x] Reconcile LLD: remove session-size modes and offline flows; add guided course selection, continuation, curriculum provenance and skill-specific evidence.
- [x] Resolve initial readiness rules and scheduler behaviour, clearly labelled as product heuristics rather than CEFR certification rules.
- [x] Review LLD and select the initial frontend, database, authentication and deployment approach.

Completion evidence: reconciled HLD and rewritten LLD; explicit importer/versioning contract, readiness and scheduler rules, authenticated single-container deployment baseline and a reading-first slice. Reviewed document consistency, internal links and required decision coverage. No blocking product questions remain. No app code, curriculum import, cloud provisioning or live integration was performed for this milestone.

## Milestone 1 — Curriculum foundation

Status: **In progress**. The compiled draft contains 40 units / 326 topics, 28 sources, 120 targets, 8 skill objectives and 61 sample blueprints. Unit 1 now includes its 18 block templates and 49 exercises with stable item identities; 12 appointment exercises are retained. All 19 Unit 1 topics link to draft targets. 63 local tests pass. Source audits, additional item variants, independent language review and Firestore import remain incomplete.

- [x] Define initial structured curriculum files and record contracts — curriculum/course.v1.json and curriculum/README.md; backend Pydantic models remain part of scaffolding.
- [x] Extract initial candidate objectives with source URL/locator, level and skill; four seed objectives are explicitly editorial adaptations, not verbatim source mappings.
- [ ] Complete reconciliation of overlapping objectives and finer prerequisites. Initial provider-level differences and introduction/consolidation decisions are recorded; exact mappings remain incomplete.
- [x] Draft level → unit → topic checklists across A1/A2/B1: 40 units / 326 entries with communication, grammar, vocabulary, pronunciation and repair strategies, plus a specific four-skill plan per unit. Draft coverage is not exhaustive source reconciliation.
- [ ] Audit every in-scope source requirement against teaching, prerequisites, practice, checkpoints and review targets; record gaps/conflicts explicitly before describing any level as fully covered.
- [x] Complete the first-unit specification against all 19 checklist topics: teaching sequence, scoped targets, 49 sample exercises, vocabulary/forms, per-facet rubrics, placement, review and 17 expected grading cases. See outputs/Unit-1-Specification.md and curriculum/units/a1-contact.spec.json.
- [x] Integrate the first-unit specification into a local compiled runtime draft with canonical target/facet mappings and per-item identities — tools/compile_unit.py and work/compiled. Original authoring seed preserved; no historical aggregate evidence copied into leaf targets.
- [ ] Author/review remaining item variants, checkpoints and bank coverage; compilation does not make the curriculum publishable.
- [x] Draft the ordered A1 foundation/bridge and A2 course map, plus the B1 route outline — 40 proposed units in outputs/Curriculum-Foundation.md, with the granular inventory in outputs/Curriculum-Checklist.md; not exhaustive level coverage.
- [ ] Prepare and review an initial set of usable units — two initial slices exist (16 objectives, 48 blueprints, 12 targets). Three families per objective now exist, but semantic/language review, full-unit authoring and live skill validation remain.
- [ ] Review prerequisite order, German examples and assessment criteria; record what has and has not received independent language review.
- [x] Define versioned bundles, stable IDs and canonical content hashes; staged-publication requirements documented in curriculum/README.md.
- [x] Implement local course/inventory validators, target/facet/skill coverage reporting and combined deterministic staging-manifest export; unit-specification validation adds checklist coverage, teaching-budget and private-answer checks. 63 tests pass overall, including compiler, lesson-boundary and API-helper tests.
- [ ] Implement and verify the Firestore staging/import/publication adapter; local manifest generation is not a cloud import.

Completion evidence: reviewed initial units with traceable sources, valid prerequisite links and assessable targets. The full course remains expandable; do not label an outline as complete lesson coverage.

## Milestone 2 — API, cost and iPhone feasibility

Status: **Direct text API verified locally; audio, account quotas and device gates remain open**

- [x] Observe Gemini AI Studio generation of a reading exercise and a playable listening asset.
- [x] Identify prompt-quality issues in playground testing: English explanations were not always honoured, and a smaller-task request revealed an answer.
- [x] Verify direct Gemini API access from the local Python environment: gemini-3.5-flash-lite passed two writing judgments in two runs. Deployment-host access remains to be checked.
- [ ] Establish actual text, audio-generation and audio-input quotas and applicable costs for the user's project.
- [ ] Test iPhone browser/PWA recording, upload, playback, permission denial, interruptions and background/resume behaviour.
- [ ] Evaluate German speech naturalness and whether audio assessment produces useful, reliable feedback.
- [x] Inspect Hooked read-only: Firebase email/password auth, verification/reset, owner-scoped Firestore, Cloudinary image uploads and historical free-plan notes confirmed in source.
- [ ] Verify Firebase project choice (isolated by default versus deliberate Hooked reuse), live authorized domains, Firestore indexes/rules/IAM and current allowances.
- [ ] Validate hosting and transient iPhone audio playback/replay/cleanup, reload and device-switch regeneration against the zero-cost target. No cloud object store in v1. Do not alter Hooked or enable billing without authorization.
- [ ] Measure one complete block per skill: calls, tokens, audio usage and latency against actual project quotas.
- [x] Implement a bounded feasibility probe: up to two calls, 45-second timeout, 2,048 output-token limit, local secret file, verified TLS, no automatic retries or model fallback.
- [ ] Add production request budgets and the learner-facing quota-exhausted experience.

Completion evidence: recorded API/device test outcomes and a viable deployment/cost approach. Playground success alone does not close this milestone.

## Milestone 3 — Experience prototype

Status: **Local prototype implemented; user-directed simplification applied 30 November.** Browser checked at the available narrow viewport; actual iPhone and wider desktop review remain outstanding.

- [x] Implement the revised home: six icons and names only, Kleinschritt branding and green theme. Reading resumes an existing block automatically. No separate recommendation card or footer.
- [ ] Design one-question-at-a-time reading/listening, short writing and two-exchange speaking flows.
- [x] Implement reading explanations, hints, feedback, Pause/Resume, shorter blocks and Finish/Continue; simplify labels and remove decorative copy.
- [x] Combine Path and Progress into one level → unit → topic checklist with names and checkboxes. Ticks are read-only and derived automatically from all required target/facet/skill evidence and successful spaced reviews. Manual coverage was superseded by the user’s correction.
- [ ] Create and review a clickable prototype on phone and desktop layouts.
- [ ] Check readability, contrast, touch targets, keyboard access and low-pressure wording.

Completion evidence: a reviewed home-to-lesson-to-feedback-to-Continue flow, including loading, error and connection-loss states.

## Milestone 4 — First complete implementation slice

Status: **Local reading slice running.** React/Vite frontend and FastAPI endpoints use a temporary local SQLite document adapter. This allows implementation and persistence tests without provisioning cloud services. It does not replace the agreed Firebase architecture. Separate Firebase project selected by the user; identity, Firestore and deployment remain outstanding.

- [x] Create React/TypeScript/Vite frontend and Python/FastAPI backend, pinned dependencies, PWA manifest/icons and build/run instructions in README.md.
- [ ] Add Firestore schemas, index definitions, emulator checks and document migration scripts; stage/import and atomically publish the initial curriculum.
- [ ] Implement private account access and shared server-side progress for Mac/iPhone.
- [ ] Implement a planner that selects an eligible objective and review targets from real learner state.
- [ ] Implement the Gemini adapter, bounded generation requests, response validation and temporary active-lesson payloads.
- [ ] Deliver the first complete reading block with deterministic assessment; add listening after TTS/device validation: recommendation → exercise → answer → feedback → saved evidence → scheduled review.
  Local preview evidence: seven Unit 1 reading tasks, three-question blocks, scoped fixed-answer grading, persisted assessments and deterministic review policy. Draft curriculum and local-only storage prevent marking the deployed first slice complete.
- [x] Implement Finish, repeatable Continue and locally server-saved Pause/Resume; cloud/cross-device verification remains pending.
- [x] Implement transactional local submissions, idempotent request IDs, opportunity guards and version conflicts; test repeated/concurrent requests without duplicate credit. Firestore equivalent and broader network-recovery checks remain pending.
- [ ] Verify the complete flow on iPhone and Mac, including quota and connection errors.

Completion evidence: a usable deployed slice with at least one reviewed unit, saved progress, repeatable continuation and meaningful integration checks.

## Milestone 5 — Four skills, teaching and adaptive practice

Status: **In progress — functional local first versions added 30 November.** Reading uses generated A1 passages; listening uses transient device speech playback over authored German stimuli; writing and speaking transcripts use bounded Gemini rubric assessment; vocabulary uses deterministic article/plural recall. All save evidence through the common scheduler. Topic-scoped multi-skill practice, real multi-turn speaking, pronunciation assessment, reviewed audio quality and broader curriculum coverage remain outstanding.

- [ ] Complete reading with level-appropriate passages, questions and optional read-aloud practice.
- [ ] Complete listening with generated/reused audio, replay, transcript assistance and comprehension assessment.
- [ ] Complete writing with curriculum-selected prompts and separate communication/grammar feedback.
- [ ] Complete turn-based speaking with recording preview, short replies, uncertainty handling and coherent continuation.
- [ ] Add guided Grammar and Vocabulary teaching, noun gender/plural practice and optional learned-elsewhere entry. Local noun article/plural practice is connected; broader teaching/reference integration remains.
- [ ] Implement optional, pausable placement; keep unsampled skills unknown.
- [ ] Implement target/aspect/skill evidence and introduced/practising/secure-for-now status without permanent mastery claims.
- [ ] Implement deterministic review scheduling and ensure hints, repeats and early extra practice are handled consistently.
- [ ] Implement balanced selection of reviews and new learning, with audio preference constrained by availability.
- [ ] Add fresh unit checkpoints and practical can-do progress summaries; avoid presenting completion percentages as CEFR certification.

Completion evidence: the same curriculum supports all four skills, and progress updates only the abilities each exercise actually assesses.

Local implementation evidence (30 November): all five home practice entries create real activities; listening playback and deterministic comprehension grading were exercised; one live Gemini writing answer was assessed and saved; speaking renders a German tutor prompt, playback, microphone transcription control and editable transcript fallback; vocabulary article grading was exercised; Pause/Resume restored a speaking draft. Frontend production build and Python syntax compilation passed. This is a baseline, not completion of Milestone 5.

Audio/input refinement (30 November): listening now advances through three authored length/complexity stages after 0, 4 and 10 completed listening exercises while keeping the declared assessment target stable. Listening and speaking expose Normal (1×) and deliberately slower (0.65×) playback. Speaking records up to 30 seconds of browser audio, offers local playback, sends that audio only for bounded assessment, then discards it; typed notes remain an optional fallback. All exercise answer fields include ä, ö, ü, ß and uppercase character keys. Actual microphone behaviour still requires an iPhone Safari/PWA device check.

## Milestone 6 — Personal-use readiness

Status: **Not started**

- [ ] Evaluate correctness and helpfulness using reviewed German examples, acceptable paraphrases, deliberate errors, ambiguous answers and poor recordings.
- [ ] Test scheduling dates, prerequisite selection, independent skill evidence, duplicate submissions and cross-device resume.
- [ ] Confirm model output cannot change curriculum rules, review dates or database ownership.
- [ ] Verify authentication, server-only credentials, account restrictions, request budgets and safe rendering of generated content.
- [ ] Verify active lesson/raw-answer cleanup, compact-assessment retention, audio release, export/delete and provider-data notices.
- [ ] Measure latency and actual usage cost during representative short and continued sessions.
- [ ] Complete iPhone PWA installation/usability checks and accessible desktop checks.
- [ ] Record launch limitations, operational setup and recovery instructions.
- [ ] Run a personal pilot, collect friction/learning-quality issues and fix material failures.

Completion evidence: a useful personal app whose learning, device, privacy and cost behaviour matches the documented scope.

## Later work

- [ ] Expand reviewed curriculum coverage through B1 and B2.
- [ ] Add literature with verified provenance and appropriate usage rights.
- [ ] Evaluate FSRS against the initial simple scheduler, preserving review history if migrating.
- [ ] Evaluate Live conversation after latency, authorization, quality and quota tests.
- [ ] Consider offline practice and durable local drafts for v2 only if needed.
- [ ] Recheck provider regional terms and billing requirements before use after moving to Germany.

## Open issues and dependencies

| Issue | Current evidence | What resolves it |
| --- | --- | --- |
| Direct API integration | Verified locally with gemini-3.5-flash-lite; two writing cases passed twice | Extend to broader tasks/audio and verify deployed-host access |
| Actual quotas and zero-cost feasibility | AI Studio showed a free-tier project; quota dashboard access failed | Verified account limits and measured representative usage |
| iPhone speech experience | Generated audio exists; actual capture and assessment remain unverified | Device testing and German-language feedback evaluation |
| Course completeness | 40 units / 326 topics; Unit 1 compiled locally plus appointment seed; source audits partial; 63 tests pass | Finish source/lexical reconciliation and reviewed lesson coverage; validate Firestore publication |
| Design consistency | Resolved in milestone 0: HLD and LLD aligned | Recheck when requirements change |
| Assessment calibration | Readiness thresholds and intervals are proposed heuristics | Evaluation against varied tasks and independent feedback where available |
| Hosting and managed services | Separate Firebase project selected 30 November; local preview uses an isolated SQLite adapter; Hooked untouched | Create/connect Firebase, implement auth/Firestore adapter and verify deployment/device behaviour |

## Progress log

| Date | Change | Evidence / next step |
| --- | --- | --- |
| 2026-11-27 | Initial design and Gemini playground investigation; HLD/LLD split | Documents and playground screenshots in outputs; direct API/device gates remain open |
| 2026-11-28 | Created implementation tracker using the latest agreed scope | Initial tracker baseline |
| 2026-11-28 | Completed milestone 0: reconciled HLD/LLD, specified curriculum/evidence/scheduler contracts, selected stack and reading-first slice | Document consistency and links checked; next is curriculum authoring plus API/device feasibility |
| 2026-11-28 | Switched design to Firebase Auth and Firestore at user request; replaced relational assumptions with document/index/transaction rules | HLD/LLD/tracker updated; no cloud changes; Hooked reuse and audio-storage billing remain milestone 2 checks |
| 2026-11-28 | Inspected Hooked code and project history read-only; corrected assumed Google auth to observed email/password pattern; simplified audio to session-only browser memory | No Hooked changes; HLD/LLD aligned; current account quotas and iPhone behaviour still need verification |
| 2026-11-28 | Recorded compact-assessment retention and model-call budget; began milestone 1 | Raw session content is temporary; no automatic progress-report call or provider billing |
| 2026-11-28 | Started milestone 1: 18-unit outline, 4 objectives/8 blueprints/5 targets for first unit, source records and local manifest exporter | 10 tests pass; no network/cloud writes; draft publication rejected; independent review/import adapter outstanding |
| 2026-11-28 | Clarified comprehensive topic checklists and level coverage audit as curriculum requirements; expanded the documented first-unit checklist from Goethe chapter 1 | Documentation updated; full inventory, structured seed expansion and audit remain outstanding |
| 2026-11-29 | Expanded milestone 1 to 40 units / 326 topics, 27 references, two teaching slices and 48 original blueprints; implemented facet-aware coverage checks and combined staging export | 27 tests pass; partial source audits and remaining lexical/content work are explicit; no cloud writes or live speech validation |
| 2026-11-29 | Completed Unit 1 specification: 19 topics, 18 repeatable block templates, 49 examples, 12 noun entries, facet-specific rubrics and 17 expected grading cases | 41 tests pass overall; no Gemini/audio evaluation performed; specification not yet imported into runtime seed; milestone 1 remains in progress |


| 2026-11-29 | Compiled Unit 1 and implemented scoped lesson delivery/grading helpers | work/compiled contains 49 Unit 1 exercises, canonical/per-item target mappings and explicit coverage gaps; no cloud writes; 63 local tests pass |
| 2026-11-29 | Verified direct Gemini text API and evaluated two writing cases twice | gemini-3.5-flash-lite; 4 successful calls / 3,022 reported tokens; structured judgments passed, unnecessary correction required a deterministic feedback rule. Audio, actual quotas and iPhone remain untested; see outputs/Integration-and-API-Checks.md |
| 2026-11-30 | Implemented the local React/FastAPI reading slice, persistence, review policy and reference views | 63 existing + 18 backend tests pass; frontend production build passes. Browser verified pause/reload/resume, feedback, lesson shortening and checklist persistence. Firebase/cloud/iPhone remain pending |
| 2026-11-30 | Applied user UI correction | Kept Kleinschritt and green. Home has six icon/name choices; removed slogans, hero, subtitles and footer. Combined path/progress into saved topic checkboxes. Minimal style is the baseline for future screens |

| 2026-11-30 | Restored earlier card styling without filler; moved Learn and Progress to bottom navigation; implemented generated passage → Practice → five comprehension questions | 63 curriculum + 29 backend checks and frontend build pass. Generation is bounded to one call per new passage; resume and replay of successful requests reuse saved content. Browser verified passage before Practice, refresh persistence and bottom navigation. Original literary excerpts, full adaptive placement and open-ended grading remain outstanding. |

| 2026-11-30 | Removed development-only Settings and corrected checklist to automatic mastery | 36 backend tests + frontend build pass. Read-only ticks require independent varied evidence and two due-review successes for every required facet/skill; old manual ticks are ignored, write endpoint removed. Reading-only and single-family coverage gaps stay explicit. |

| 2026-11-30 | Restored circular automatic progress markers | Outline = unpractised/introduced; light green = practising; dark green with tick = mastered. Kept the compact topic-only list. Local database works; Firebase Auth, Firestore and cross-device sync remain pending. |

| 2026-11-30 | Refined automatic progress markers | Empty = not yet practised, half-filled = practising, solid green = mastered. Removed the tick inside mastered circles. |

| 2026-11-30 | Added automatic topic status labels | Not started (empty), In progress (half-filled; introduced or practised), Mastered (solid). Labels and circles share the same state. Mastery remains based on independent assessments and spaced recall, not self-marking. |

| 2026-11-30 | Added generated introductions and lesson tutor for every listed topic | One saved introduction per topic; explicit completion marks In progress without assessment credit. Any questions? sends the lesson and bounded conversation to Gemini. 47 backend + 63 curriculum tests and frontend build pass. Live browser verified introduction generation, contextual tutor reply and reuse after refresh (2 Gemini calls). Firebase remains pending. |

| 2026-11-30 | Reorganized Learn and merged Lessons with Progress | Home now has a wide Start a new lesson action, a four-skill Practice grid and wide Vocabulary practice action. Lessons now loads the CEFR topic list correctly and shows an automatic mastered percentage for A1/A2/B1. The bottom destination is Lessons; the old course/progress routes redirect there. Frontend production build and live browser preview verified. |

| 2026-11-30 | Drafted the topic chapter/exercise-book sequence and added its first handoff | Introduction completion now reveals Start practicing. Reviewed topic-linked reading blueprints can create the first targeted exercise; unsupported topics fail clearly instead of receiving unrelated work. The LLD now specifies guided foundation, four-skill application, independent checkpoint, task-specific grading and spaced review. Home and introduction layouts are tightened for the iPhone 16 Pro width, and Practice has its own green-tinted container. |

| 2026-11-30 | Clarified topic/general reading and restored saved-lesson discovery | Home now shows Resume saved lesson with the saved title/topic. Topic introductions label the implemented action Start reading practice. Topic generation carries topic ID/title/CEFR plus linked blueprints; general Reading uses due/new A1 Unit 1 blueprints. Level-specific length/grammar guides replace the earlier fixed A1–A2 prompt. Validation failures retain a Retry action and record no evidence. |

| 2026-12-01 | Completed a local practice-flow bug bash and repaired discovered blockers | Frontend build passes; 63 root tests and 52 backend tests pass. Fixed saved-practice type/build breakage, reading failure no longer locks all practice controls, mock-compatible reading generation, tolerant reading-length validation, paused-lesson resumption, and unavailable-topic messaging. Speaking now uses recorded audio rather than fragile speech-to-text, retains no raw audio after assessment, and exposes 1×/0.65× controls. Local browser verified reachable speaking controls and saved-practice UI; physical iPhone microphone permission/recording still needs device verification. |

Append a concise entry after each completed milestone or material change, including validation results and remaining limitations.
