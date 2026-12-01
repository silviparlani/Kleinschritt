# German Learning PWA — High Level Design

Design baseline dated 28 November 2026. Milestone 0 design review and reconciliation are complete; implementation and provider validation remain outstanding. This design describes a personal German learning PWA for an advanced A1 learner with approximately A2 reading comprehension. The goal is practical independence in Germany, working toward B1 and eventually B2, with March 2027 treated as a planning milestone rather than a guaranteed proficiency deadline.

This document defines the experience, architecture and system boundaries. The companion [Low Level Design](/Users/silviparlani/Documents/Codex/2026-11-06/so/outputs/German-Learning-PWA-LLD.md) now specifies the aligned implementation contracts, readiness rules and review scheduling. The two documents form the milestone 0 baseline. All numeric learning thresholds are proposed product defaults to evaluate, not validated measures of language acquisition.

## Product goals and boundaries

The app should feel like a calm classroom: short explanations, useful exercises, constructive feedback, and visible evidence of learning. Each session must offer a meaningful stopping point after one small task. Speaking and listening receive at least as much emphasis as reading and writing when the learner is available for audio.

Initial audience: one account, used on an iPhone and Mac. Version 1 requires an internet connection, with cloud progress shared between devices. Offline lessons, downloads and offline answer sync are deferred to a possible v2. The PWA teaches German; learning Swift remains a separate future activity.

| Requirement | Intended behaviour |
| --- | --- |
| Six sections | Four practice skills: reading, writing, speaking and listening. Grammar and vocabulary also have dedicated teaching and review sections. |
| Guided course | Selecting a section chooses a suitable activity from an ordered, source-backed curriculum and blends in scheduled reviews. The learner never needs to name a grammar topic or plan the syllabus. |
| Bite sized sessions | Every visit starts with one short block, about 5 minutes. At completion, offer “Finish” and “Continue” for another short block. Continue can be repeated indefinitely; no session-size picker, countdown or minimum commitment. |
| Audio emphasis | Recommend roughly 60% of recent practice blocks in listening and speaking when audio is possible; never enforce a daily obligation. |
| Progressive difficulty | Change challenge from demonstrated performance and prerequisites, separately by skill. |
| Spaced repetition | Revisit vocabulary and grammar through recognition, written recall, listening and spoken recall. |
| Progress | One combined topic checklist. Retain skill-specific evidence and review schedules internally; no separate dashboard in the current minimal UI. |
| Low pressure | No lost streaks, lives, leaderboards, guilt messages, forced notifications or compulsory daily targets. |

## Experience and lesson formats

| Section | First complete experience |
| --- | --- |
| Reading | An original level appropriate passage or a verified sourced excerpt; a short passage and question subset suited to about 5 minutes. A passage can have 5–6 questions available across blocks, shown individually. Continue resumes remaining questions or offers a new passage. Optional read aloud. |
| Listening | A saved short announcement or dialogue; one question at a time, replay and slower version available. Transcript appears on request or after answering; its use is recorded as assistance. |
| Speaking | A practical scenario with short recorded turns, spoken replies and a clear task goal. Start with 2 exchanges, then offer Finish or Continue. Continuing adds another short block and keeps the scenario coherent. An exchange is one learner response and one tutor reply; an opening tutor prompt does not count. |
| Writing | A curriculum-selected topic such as an appointment request or introduction; write a few sentences. Continue offers a revision, an extension or a related prompt. |
| Grammar | Automatically suggest the explanation or review needed for the current course objective. A browsable concept library and optional learned-elsewhere action support specific requests without being necessary for progression. |
| Vocabulary | Learn and review words in context, including noun article, gender and plural. Track meaning, gender, plural and use separately where relevant; offer listening and spoken recall as well as text exercises. |

UI revision, 30 November 2026: keep Kleinschritt and the green theme. Home contains six choices with icons and names only: Reading, Listening, Speaking, Writing, Grammar and Vocabulary. Remove the recommendation hero, slogans, subtitles, decorative elements and footer. Selecting a section lets the app choose the next activity; an unfinished reading block resumes through Reading. Combine Path and Progress into one simple level/unit/topic checklist with topic names and checkboxes. Checkbox ticks automatically reflect mastery across all required topic facets and skills, including spaced reviews; they cannot be set manually. Use functional labels and necessary lesson content, without motivational filler.

At each block boundary, save the result and show a brief completion message with Finish and Continue equally available. Continue offers another short block, retaining the current activity when useful; it never silently starts more work. There is no total study-duration limit, although service quotas still apply. Stopping after any block is a complete and successful visit.

Lesson controls are Hint, Make this smaller, Pause, and Finish here. Smaller preserves the learning objective and reduces the remaining work; it never automatically reveals the answer. Finishing one task is a valid completion. Feedback presents one useful correction with an English explanation, an optional deeper explanation, and a retry.

Reading material includes practical notices, messages, emails and short stories alongside literature. Generated passages are labelled original. Actual literature requires a verified title, author, source and usage basis; adaptations are labelled adaptations. A model must never invent an attribution.

## Guided curriculum and CEFR alignment

The learner chooses to practise; the app takes responsibility for deciding what to teach next. The curriculum is prepared and reviewed in advance, with a progression from A1 foundations through A2 and B1, and a later B2 expansion. An LLM does not invent the syllabus during a lesson. Manual topic selection is an optional extra for someone with a particular question or something learned elsewhere.

CEFR describes communicative abilities rather than prescribing a universal German topic sequence. The Council of Europe explains that language-specific reference descriptions supply the vocabulary and grammatical detail. We therefore need both level descriptors and German course sources. [Council of Europe: reference level descriptions](https://www.coe.int/en/web/common-european-framework-reference-languages/reference-level-descriptions).

### Sources and their roles

| Source checked | How it informs this app | Boundary |
| --- | --- | --- |
| [Goethe level descriptions, A1–C2](https://www.goethe.de/en/spr/kur/stu.html) | Define expected communication abilities and the level attached to each learning objective. | A level description is not an ordered lesson plan. |
| [Goethe/BAMF integration curriculum](https://www.goethe.de/resources/files/pdf315/rahmencurriculum-integrationskurs_20171.pdf) | Supplies everyday domains and objectives labelled by skill and level, including housing, transport, shopping, health and dealings with authorities. | The framework explicitly does not prescribe within-level ordering or grammar progression (printed page 5). We must design that sequence. |
| [Goethe Deutsch Online A1, chapter 9](https://lernen.goethe.de/deutschonline/A1/PDF/DE/deutschonline_Redemittel_und_Grammatik_9.pdf) | A verified example connecting communicative tasks, grammar and revision: short personal emails, past forms of sein/haben, and review of accusative possessive articles. | One chapter establishes a concrete mapping, not a complete A1–B2 syllabus. Further chapter mapping remains necessary. |
| [Goethe training course examples](https://www.goethe.de/ins/gb/de/spr/kur/onl/dto.html) | Public examples place greetings and food shopping at A1, and restaurant ordering/payment at A2. These show how practical tasks develop across levels. | Sample chapters are partial course evidence, not the complete course contents. |
| [Goethe A2 vocabulary list](https://www.goethe.de/pro/relaunch/prf/de/Goethe-Zertifikat_A2_Wortliste.pdf) and [B1 vocabulary list](https://www.goethe.de/pro/relaunch/prf/de/Goethe-Zertifikat_B1_Wortliste.pdf) | Check vocabulary scope for those exam levels and inform word selection in lessons. | Vocabulary lists do not determine teaching order or establish overall proficiency. |

Use these as references for an original curriculum and original exercises; do not copy a course wholesale or imply Goethe endorsement. Store the source URL and page/chapter beside each mapped objective, distinguishing an explicit source mapping from our proposed teaching order. Review the grammar prerequisites and lesson examples before enabling a unit.

### What changes across levels

The same everyday topic can recur at several levels. The required communication becomes more demanding; a topic such as housing is not exclusively “an A2 topic”. The following is a proposed product interpretation of [Goethe's level descriptions](https://www.goethe.de/en/spr/kur/stu.html), not an official Goethe course sequence.

| Level | Intended progression in the app |
| --- | --- |
| A1 | Exchange basic personal details, understand simple requests and manage highly supported everyday interactions. |
| A2 | Handle routine exchanges, describe immediate needs and communicate simple everyday information with greater independence. |
| B1 | Explain experiences and problems, give reasons and manage less predictable familiar situations. |
| B2 | Discuss alternatives, support a viewpoint and sustain more detailed, spontaneous interaction. |

A concrete source-backed example is the health domain: the integration curriculum places finding a doctor's contact details at A1 reading (printed page 130), simple exchanges about pain at A2 interaction, and discussing feelings or concerns about health at B1 interaction (printed page 132). Our lessons would turn those objectives into short language exercises. This illustrates progression within one domain without asking the learner to identify grammatical prerequisites. [Goethe/BAMF curriculum](https://www.goethe.de/resources/files/pdf315/rahmencurriculum-integrationskurs_20171.pdf).

### Topic checklist and coverage requirement

Provide a browsable level → practical unit → concrete topic checklist, covering communication, grammar, vocabulary (including gender/plural), pronunciation/spelling and interaction strategies. Each item connects to relevant four-skill evidence, with introduction/practice/readiness separate from review due. A shared concept can recur across units without duplicating progress. Home shows the six skill and reference choices; viewing the whole checklist is optional.

Comprehensive A1–B1 foundations are a curriculum requirement, with B2 expanded later. Audit a declared, versioned source inventory against teaching, prerequisites, practice and checkpoints; record missing or disputed requirements. The current 40-unit/326-topic draft and two initial teaching slices do not establish complete coverage. A local topic validator and coverage report now expose missing teaching and target/facet/skill assessments. Reviewed units may support a pilot, but do not label a level fully covered until its audit is complete. Completing content is distinct from demonstrating proficiency. See [Curriculum foundation](Curriculum-Foundation.md) for the first expanded checklist and outstanding work.

### How the learner moves through the course

1. Establish a starting point. A complete beginner can start at the beginning without a test. For this learner, use advanced A1/A2 reading as a provisional starting point and offer short, pausable placement activities. Sample listening and speaking separately; do not assume reading level applies to them. Skipping placement starts conservatively and adapts from normal practice.
2. Follow an ordered path. Organise the course as level → practical unit → communication objective → short lesson blocks. Each objective links to the vocabulary, grammar, pronunciation and prerequisite skills it needs. A proposed early path might move from introductions to numbers/time, everyday routines, shopping and transport; its exact order must be checked against the source mapping before implementation.
3. Recommend one next action. Select a due review or the next suitable lesson in the current unit. Introduce unfamiliar material before expecting independent use. Reviews return in new contexts, and a backlog never prevents all new learning. Choose an available skill with extra attention to listening and speaking over time.
4. Let section choices change the exercise format. Tapping Reading or Speaking supplies an appropriate task from the same curriculum and review pool. Grammar and Vocabulary suggest supporting instruction or review automatically. The learner need not know terms such as “dative prepositions”.
5. Advance from evidence. Successful independent use across separate visits supports moving on; difficulties trigger another explanation or simpler practice. Track skills separately, use fresh checkpoint tasks, and show what the learner can do. Completing a unit does not certify a CEFR level.

For example, the home recommendation could be “Getting around: say how you travel”. If the learner needs “mit dem Bus”, the course introduces the relevant phrase and article pattern, provides two short speaking exchanges, then offers Finish or Continue. A later listening exercise revisits that target when appropriate. The learner's job is to attempt the activity; selecting and sequencing its language targets is the app's job.

Before lesson-generation implementation, prepare the source-mapped A1 foundation/bridge and A2 course outline, plus the B1 route outline, and fully specify the initial usable units. Each unit needs its objective, level, prerequisite units, vocabulary/grammar targets, practice across the four skills and a checkpoint. The sources above establish the design approach; they are not yet a completed curriculum inventory. Detailed B2 mapping can follow. This curriculum work belongs before generating a large library of AI lessons.

## Taught concepts and practice across skills

Teaching status and review timing are separate. A concept can be introduced and ready for review, or introduced with its next review scheduled for later. Completing an explanation records exposure, not mastery. The interface distinguishes introduction from Unknown, Practising and Secure for now performance in each assessed skill/aspect; an additional Ready for review label comes from scheduled review dates. Evidence and strengths remain specific to the aspect and skill being assessed.

Grammar and vocabulary are shared learning libraries used by all four practice skills. “Dative” is a parent topic containing smaller targets such as singular definite articles, indirect objects and particular dative prepositions. Each exercise declares the target it actually tests. Merely encountering a word or case does not count as recalling it successfully.

Teaching within the guided course automatically records the introduced targets and schedules review. No manual enrolment is required. As an optional shortcut, a learner who has studied dative elsewhere can choose “I learned this elsewhere” in Grammar, select or describe what they covered, and optionally try a short baseline exercise. The app records the source as external, introduces the identified targets and schedules an initial review for tomorrow. It does not mark them mastered. “Practise now” is always available.

| Practice skill | Example integration of a dative target | What the result establishes |
| --- | --- | --- |
| Reading | Read “Ich gebe dem Nachbarn den Schlüssel.” Identify the recipient and the phrase expressing that role. | Comprehension and, only with an explicit case question, recognition of the dative form. |
| Listening | Hear a short exchange using “mit dem Bus”; identify the transport, then recognise the article in a targeted question. | Listening comprehension and the tested form recognition; no credit for spoken production. |
| Speaking | Answer “Wem gibst du den Schlüssel?” using a supplied noun, such as “der Nachbar”. | Whether the learner independently produces “dem Nachbarn” in a meaningful response. |
| Writing | Complete a short travel message using “mit” and “der Bus”. | Written production of “mit dem Bus”, assessed separately from overall message meaning. |

Each example is eligible only after its own prerequisites are introduced: the speaking example also needs the inflection of “Nachbar”, and the transport examples need dative after “mit”. They are not interchangeable tests of every dative subtopic. Vocabulary stores “der Bus”, masculine gender and “die Busse”; the phrase “mit dem Bus” links to grammar without changing the noun's underlying gender. The skill sections offer both mixed practice and a selected concept filter.

## Curriculum data and learning-state decisions

Prepare versioned JSON curriculum files from the sources above: extract objectives with source locators; reconcile overlap/conflicting mappings; attach vocabulary, grammar, pronunciation and skill-specific blueprints; define prerequisites; review original examples/rubrics; validate and upload a staged Firestore curriculum version, then atomically publish its active-version pointer. Stable IDs and immutable revisions keep source changes from overwriting earlier learner evidence. Only published/reviewed units can drive lessons. The importer is specified here and built in milestone 1; a draft topic inventory and local staging manifest exist; source completeness, full lesson authoring and cloud publication remain outstanding.

One database contains curriculum and learner records separately. Position is a per-skill course cursor plus prerequisite evidence, not one global chapter number. Optional short placement samples each available skill; skipped or unsampled skills remain unknown. Self-reported A1/A2 estimates select a starting range but never award mastery. Normal practice continues to refine the profile.

Each exercise declares its objective, target aspect, skill and rubric before assessment. Store attempts with assistance, variant identity and grading certainty. Keep message success separate from grammatical accuracy; a reading exercise cannot award spoken-production evidence, and knowing meaning cannot establish noun gender. Read-aloud work does not establish spontaneous speaking. Pure explanations record introduction only.

Initial readiness rule: four independent successes among five qualifying observations, across two study dates and three distinct task variants. Repeated identical work, hinted/revealed answers and uncertain grades cannot establish independent readiness. Show Secure for now per target/aspect/skill, never permanent mastery. Communication objectives additionally need a fresh unassisted checkpoint. These are configurable product rules pending calibration, not CEFR certification criteria. Actual prerequisite edges determine where learning can proceed; a weak skill does not lock the entire course.

Keep review scheduling separate: use the initial 1/3/7/14/30/60-day ladder, advance after independent recall, shorten after difficulty and revisit after an error. Newly introduced targets get an initial review after 24 hours. Early extra practice and same-day repeats do not move an existing schedule. Unknown grades make no automatic change. The LLD defines exact transitions, uniqueness and concurrent-update rules. A secure target can still be due for review.

The default planner alternates two review opportunities with one new-learning opportunity when both pools exist, carrying this balance across blocks. Choose an available skill according to recent practice coverage; select due reviews or the next eligible course objective for that skill. Continue preserves the current passage/scenario where useful, with two speaking exchanges in each block. There is no user-visible scheduling administration or required topic choice.

## System structure

```mermaid
flowchart TD
  U[Phone or Mac PWA] --> L[Lesson controller]
  U --> A[Authenticated application API]
  A --> P[Lesson planner and review scheduler]
  A --> D[(Progress and curriculum database)]
  A --> G[AI provider adapter]
  G --> M[Gemini text and audio services]
  A --> S[Transient audio response]
  S --> B[Current clip in browser memory]
  L --> A
  A -. later .-> T[Restricted short lived Live token]
  U -. later with token .-> V[Gemini Live]
```

| Component | Responsibility |
| --- | --- |
| PWA interface | Screens, current in-memory answers, recording/playback, accessibility and connection status. |
| Lesson controller | Explicit task sequence, one question at a time, hints, stopping points and resume. |
| Curriculum and planner | Source-mapped ordered units, prerequisites, placement, target difficulty, review selection and balanced recommendations. |
| Application API | Authentication, validation, quota controls, generation, grading and sync. |
| Progress store | Durable attempts, review dates, skill evidence and versioned learning rules. |
| AI adapter | Provider specific calls behind generateLesson, assessAnswer, generateSpeech and assessAudio interfaces. |
| Audio lifecycle | Generate and deliver the clip, replay it from browser memory, then release it; save only the lesson script and progress. |

Selected implementation baseline: React and TypeScript, built with [Vite](https://vite.dev/guide/), for the interface; Python with [FastAPI](https://fastapi.tiangolo.com/) for the application API, lesson planner, review scheduler, assessments and Gemini integration. The browser interface uses HTML/CSS and TypeScript for interaction and recording. Python can implement the backend; this design retains a small browser layer for the PWA. See [MDN's PWA overview](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps). FastAPI can serve the compiled interface and API from one origin, keeping this one application rather than a microservice system.

Select Firebase Authentication with verified email/password sign-in and Cloud Firestore for curriculum, lesson and progress records, using the user's familiarity with Firebase from Hooked. JSON curriculum files remain the authoring format; the Python importer validates them before publishing versioned documents. Firestore is a document database, not a replacement for schema validation or explicit prerequisite relationships. Python handles those relationships and performs transactional progress updates. [Firestore data model](https://firebase.google.com/docs/firestore/data-model).

The browser signs in through Firebase; FastAPI verifies the identity and establishes a secure session. All app-data operations go through Python, which enforces learner ownership. Backend SDK access bypasses Firestore Security Rules, so rules alone cannot protect these operations. Use Firebase emulators and versioned document migrations instead of SQL migrations. Deploy the React/FastAPI app as one container; Render remains the initial pilot candidate, subject to milestone 2 checks. [Firebase session cookies](https://firebase.google.com/docs/auth/admin/manage-cookies), [Firestore server-access rules](https://firebase.google.com/docs/firestore/security/rules-conditions).

Read-only Hooked inspection on 28 November found email/password Firebase Auth with verification/reset, Firestore owner-scoped records and Cloudinary image uploads. The local costs notes record Firebase billing disabled and Cloudinary Free at a previous check; live account settings were not reverified. Hooked's direct browser Firestore writes and offline cache are not copied into this server-authoritative, online-only app. No Hooked files, settings or data were changed. Its setup pattern is reusable; sharing its actual Firebase project still requires checking isolation and current configuration before integration.

Generated audio does not need indefinite storage. For v1, generate a clip from the saved lesson script, deliver it through Python, and retain it in browser memory for playback/replay. Continue retains that clip only while the same passage remains active; Finish or moving on releases it. Keep script and questions only as temporary active-lesson context; retain compact assessments and learning evidence permanently, not audio bytes or completed lesson content. A reload, device switch or iOS discarding the page can lose the clip; resume within the active-lesson retention window restores progress and offers regeneration, which consumes additional API allowance; after expiry start a new exercise without losing learning progress. No persistent audio store is required. [Browser Blob/object URLs](https://developer.mozilla.org/en-US/docs/Web/API/URL/createObjectURL_static).

Cloudinary is an optional later cache, not a v1 dependency. Its [API Free plan](https://cloudinary.com/pricing) provides a finite shared credit allowance; it supports audio, but Hooked's current uploader is image-only. Choose it only if cross-device clip retention or reducing regeneration becomes valuable. Firebase Storage billing is therefore not a blocker for the selected session-only approach.

Version 1 has no IndexedDB lesson store, downloaded practice or offline answer queue. Save progress and drafts to the server while connected. If the connection drops, show the unsaved state, retain the current input in the open page where possible and offer retry after reconnection. Do not claim that unsent input survives closing or reloading the app. A later v2 can add offline storage and sync if needed. Reuse saved lesson text/questions and replay the current clip without additional generation; audio regeneration after loss remains subject to quotas.

## What the model controls

The prepared curriculum defines what can be taught and its prerequisite order. The app selects the next suitable objective, allowed vocabulary, skill, short block and due reviews from that curriculum and the learner's evidence. It explains the recommendation in everyday language. The learner can start immediately, choose a skill or optionally request a specific topic; none requires designing their own course. The planner passes exact target IDs to the model. The model generates a constrained lesson candidate and feedback. A structural validator checks its schema, batch size, question count and references before it is shown. Structural checks do not establish factual or pedagogical correctness; reviewed examples and human evaluation remain necessary. The LLD now defines selection and continuation rules for this guided default.

The model cannot change review dates, award CEFR levels, unlock arbitrary curriculum units or write directly to the database. Fixed answer exercises use deterministic grading when suitable; open answers use a rubric and permit “uncertain” instead of forcing a verdict.

## Delivery stages

1. Curriculum, design and technical checks: review this draft; map and review the initial ordered curriculum from the cited sources; sketch the guided short-block flow; verify a direct free API request, inspect quotas, and test audio capture/playback on the actual iPhone.

2. First end to end slice: sign in, start a recommended reading block from one reviewed practical unit, answer with deterministic assessment, receive feedback, save progress, schedule a review, and choose Finish or Continue. Resume saved progress on the other device while online. Add a listening version of the same objective after TTS/device validation.

3. Complete the six sections: writing, grammar, vocabulary, optional read aloud and turn based speaking. Add concept introduction tracking, targeted reviews across skills and a small curriculum covering everyday situations.

4. Live conversation: add only after latency, interruption handling, authorization and quota tests pass. Keep turn based speaking as a fallback.

5. Possible v2: offline lessons, durable local drafts and answer sync, only if the online experience demonstrates a need.

March priorities are appointments, transport, shopping, housing, introductions and asking for clarification. B2 content can be added as prerequisites are demonstrated; full B2 curriculum coverage is not a prerequisite for launching the first useful version.

## Decisions and remaining validation gates

Confirmed by the current conversation: personal German PWA; four practice skills plus grammar and vocabulary; guided progression without required topic selection; short blocks of about 5 minutes with a repeatable Continue option; an initial 2 speaking exchanges; no size picker; online-only v1, with offline access deferred to possible v2; distinction between introduced concepts and reviews; audio emphasis; spaced repetition; source-backed CEFR alignment; advanced A1 with stronger reading; application from India; intended arrival in Germany in March, assumed March 2027.

Observed in AI Studio on 27 November: project labelled Free tier; an existing key; a reading passage and turn-by-turn questions worked; grammar versus comprehension correction worked; English explanation instructions were missed; smaller revealed the answer; speech generation returned a playable 12-second asset. Audio naturalness, pronunciation assessment and live conversation were not evaluated.

Direct API authentication is still unverified: local connection attempts failed before a Google API response was obtained. The quota dashboard returned permission denied. Playground success cannot establish deployable API capacity.

| Decision or gate | Draft position |
| --- | --- |
| Shared progress | Selected: server-side progress shared between Mac and iPhone, with authenticated online access. |
| Implementation | Selected: React/TypeScript/Vite interface and Python/FastAPI backend, deployed together. |
| Sign-in and database | Selected: Firebase Auth with verified email/password sign-in and Cloud Firestore; project isolation, existing setup, quotas and session integration checked in milestone 2. |
| Offline access | Deferred to possible v2. No IndexedDB lesson store or offline sync in v1. |
| Session flow | One short block by default, followed by Finish or Continue; no Small/Normal/Extended selection. |
| Guided curriculum | Required. Prepare a source-mapped progression; users can follow it without selecting topics. Detailed unit ordering remains to be authored and reviewed. |
| Provider and cost | Gemini first behind an adapter; proceed with design, but require direct API and quota verification before live integration. |
| Hosting and storage | One container plus Firestore. Render remains the pilot host candidate. Generated audio lives only in request/browser memory; no object store in v1. Validate iPhone replay, cleanup and regeneration in milestone 2. |
| Voice interaction | Turn based first; live mode conditional on device, quality and quota tests. |
| CEFR estimates | Evidence backed and provisional; no guaranteed B1/B2 date. |
| Content | Source-mapped A1 foundation/bridge and A2 core, with a B1 route outline, reviewed examples and generated variants; later B2 expansion and verified literature. |
| Germany deployment | Recheck provider region and billing requirements before use after the move. The earlier terms review identified an EEA Paid Services constraint; verify the then-current terms before relying on access after the move. |

[Gemini API terms](https://ai.google.dev/gemini-api/docs/terms) and [rate limit documentation](https://ai.google.dev/gemini-api/docs/rate-limits) govern the provider checks. Exact models, hosting plans, quotas and payment terms must be confirmed at implementation time.

Milestone 0 is complete as a design baseline. Next: author and validate initial source-mapped units (milestone 1), verify provider/device feasibility (milestone 2), and create the clickable prototype (milestone 3). Live integration begins with the defined first slice after its required checks pass. Completing design does not claim those checks or the app are complete.

## Assessment retention and model-call budget

The lasting learner database contains compact rubric assessments, target/aspect/skill evidence, progress and review schedules. Generated lesson text, questions, raw answers and conversational context are temporary. Retain active grading context server-side only until completion, or mark it expired after 24 hours of inactivity; application cleanup removes expired payloads when the backend next runs. Expired payloads are never used for resume. This is not a guaranteed wall-clock purge service and does not use Firestore's billing-required TTL feature. Finish removes completed payloads after all accepted assessments have committed; pending work finishes first. Keep hashes/IDs, rubric/curriculum versions, assistance, result, error categories and dates for audit, but do not imply the original answer can be reopened or regraded. Source curriculum examples are reusable authored teaching material, not private learner session history.

Gemini returns feedback and structured target results in the same assessment response. Python validates permitted targets and updates state. Fixed-answer tasks use deterministic grading. Scheduling, readiness, progress displays and next-objective selection require no model call; a prose progress report is optional and generated only on request. Combine a speaking turn's assessment and next reply where suitable. Send relevant exercise/rubric context rather than full learning history. Replay uses existing audio. Measure request, token and audio usage for each skill before claiming free-tier capacity.

Bounded local draft/audio persistence was discussed as an option, not made a v1 requirement: keep the current memory-only default until actual iPhone testing shows a need. The online-only scope remains intact.


### Reading and navigation refinement — 30 November 2026

The latest UI direction restores the earlier rounded cards and pastel icon backgrounds while retaining names only, Kleinschritt and the green theme. Learn and Progress sit in a fixed bottom navigation bar; the development-only Settings page and header icon are removed. The topic checklist stays combined. No slogan footer, hero copy or card subtitles.

Reading opens with an original German passage and a Practice button. The current implementation generates a roughly 100–150-word A1–A2 narrative plus five comprehension questions in one Gemini request, using five server-selected Unit 1 reading rubrics. Questions appear only after Practice, one at a time, with an expandable passage reference. Exact quoted short answers are checked in Python; unsupported paraphrases remain uncertain. These are model-authored practice items, not independently validated exam evidence or automatic placement. Internet/literature excerpt retrieval is still pending.

`POST /api/reading/plan` creates or resumes the generated reading block. A `reading` phase precedes `answering`; answer keys remain server-only. The active generated payload persists for resume, is removed on Finish or after Continue creates its successor, and expires after 24 hours of inactivity. Network generation runs outside the database transaction, with one in-flight generation per local learner. No automatic provider retries or model fallback. Errors preserve previous practice. Canonical target/facet and variant-family IDs remain controlled by the app.


### Automatic mastery correction — 30 November 2026

The topic checkbox is a read-only mastery indicator, never a manual coverage control. Python derives it from each topic’s assessmentRequirements. Every required target/facet/skill must pass the existing five-observation readiness rule (four independent successes, two study dates, three exercise families), have two independently successful due reviews on distinct dates, and have review stage at least 1. Applied-review status is recorded on compact evidence; prior evidence lacking that proof is not assumed to be spaced success. Empty/unimplemented requirements and unassessed skills cannot grant mastery.

A due date alone does not clear mastery. A scheduled lapse resets review stage and requires renewed reviews; two recent valid failures also require practice. Retain evidence/history. Topic mastery does not certify a CEFR level or bypass separate unit/objective communication checkpoints. Current Reading supports only a limited Unit 1 subset; the other skills and genuinely distinct exercise families must be implemented before full topic mastery is achievable. Remove the manual-topic mutation route. Settings with development storage/sync details is removed; no useful preferences have been implemented yet.


### Topic introductions and tutor — 30 November 2026

Each topic name in Progress opens an LLM-generated introductory page: introduction, how to use it, original German examples with translations and explanations, and key notes. Generate once on first use and save the structured text in the database indefinitely for reuse, per the user’s explicit request. This persistent teaching material is distinct from temporary practice-session payloads. The user reviews curriculum organisation and assessment mappings; they are not expected to manually write these lessons.

Opening or generating an introduction leaves progress unchanged. Complete introduction persists a topic-specific completion record and moves Not started to In progress; it does not award mastery, invent assessment observations, mark other topics introduced, or advance review schedules. The same lesson remains accessible after completion.

Any questions? opens a tutor panel below the lesson. Sending a question makes one Gemini request with the saved lesson and bounded recent conversation. The answer is explanatory text, never a progress mutation. Retain six conversation pairs temporarily, send at most five prior pairs, and expire the chat after 24 hours of inactivity. Idempotent tutor requests prevent double calls on ordinary retries. Cache/store whole introductions permanently; keep lesson generation and tutoring separate from grading. All 326 listed topics can generate introductions, including units whose assessed exercises are not yet implemented.

Local records: introLessons (topicId, lesson id, content, createdAt); topicIntroductions (topicId, completedAt, lessonId, curriculumVersion); introChats and introTutorRequests (bounded content, expiresAt). The preview remains local SQLite; production Firebase Auth/Firestore is still pending.
