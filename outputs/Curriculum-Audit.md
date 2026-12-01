# Curriculum coverage audit

Updated 29 November 2026. This audit distinguishes a source-informed checklist from authored lessons and demonstrated learner ability. **Milestone 1 remains in progress.** The [Unit 1 specification](Unit-1-Specification.md) now covers all 19 first-unit topics. Its 49 sample exercises and 12 noun entries are separate from the runtime seed; they have not been evaluated through Gemini or real audio.

## Current evidence

| Item | Evidence |
| --- | --- |
| Course structure | 40 units, 326 topic entries; original grouping |
| Source records | 27 references, with locators and explicit/editorial mapping distinctions |
| Authored seed | 2 partial units; 12 assessable targets; 16 skill objectives; 48 original blueprints |
| Local checks | 41 tests; references, prerequisite cycles/order, skill/facet isolation, report integrity and deterministic staging |
| Language review | Assistant review only; no independent teacher review |
| Audio/model validation | Not performed for these exercise packs |
| Cloud publishing | No writes; staging manifest only; draft publication blocked |

## Coverage by level

| Level | Topic entries | With draft target links | Reviewed topics | Source audit |
| --- | ---: | ---: | ---: | --- |
| A1 | 160 | 14 | 0 | partial |
| A2 | 85 | 0 | 0 | partial |
| B1 | 81 | 0 | 0 | partial |

Most entries are planned. A linked target may cover only a portion of a broader topic. No percentage here should be interpreted as course readiness or learner proficiency.

## Source reconciliation decisions

| Question | Decision and evidence |
| --- | --- |
| Is dative only A2? | No fixed universal boundary. [Goethe A1 chapter 10](https://lernen.goethe.de/deutschonline/A1/PDF/DE/deutschonline_Redemittel_und_Grammatik_10.pdf), pp. 4–5, introduces it. Begin with limited A1 forms, then consolidate. |
| Should perfect tense wait until A2? | [Goethe A1 chapter 14](https://lernen.goethe.de/deutschonline/A1/PDF/DE/deutschonline_Redemittel_und_Grammatik_14.pdf), pp. 4–5, introduces it. Include an A1 introduction and later narrative practice. |
| Where do relative clauses/passive begin? | [DVV A2](https://www.vhs-lernportal.de/wws/bin/4007530-4015506-2-dvv_grammatiklisten_a2.pdf), lesson 11, includes both. Our A2 plan introduces small forms and B1 revisits them. Provider sequencing is evidence, not a universal CEFR mandate. |
| How should pronunciation and repair fit? | Original cross-unit requirements, flagged editorial. Detailed sound/skill mappings and audio assessment remain pending. |
| What does a level label mean? | Proposed teaching/assessment range; introduction, comprehension and independent production remain separate. |

## Gaps to close before claiming comprehensive coverage

1. **Source reconciliation:** enumerate source sections and reconcile their requirements against specific topics, including unmet requirements. The present audit is partial; linking broad references is not proof of exhaustiveness.
2. **Vocabulary:** expand category labels into original word records and useful phrases; check meanings, noun articles/plurals and receptive/productive expectations. No complete lexical inventory is imported or authored.
3. **First unit:** full design now exists for wellbeing, contact details, alphabet/spelling, grammar, nouns and sound targets. Import the specification, resolve item identities and author/review additional actual variants. The earlier runtime seed still covers only part of the unit.
4. **Second unit:** complete numbers, opening-hour ranges, broader times and contrasts. Existing appointment packs start with a few weekdays and whole/half-hours.
5. **Prerequisites:** unit dependencies exist, but topic-level dependencies are only a starting set. Separate useful memorised phrases from systematic grammar requirements.
6. **Review:** assess example correctness, acceptable alternatives, difficulty, genuine task variation and whether each rubric elicits its declared facets. Record independent review separately when available.
7. **Speech:** evaluate generated audio and grading; text blueprints cannot establish listening/speaking quality.
8. **Import:** implement staging upload, read-back/hash verification and atomic publication against the selected Firebase project/emulator. No cloud import adapter is implemented.

## Publication and progress safeguards

- Every level currently reports `complete: false`; no source audit is marked complete.
- Planned topics are visible in the course outline but are not ready lessons.
- Exercise evidence is scoped to target, facet and skill. Recognising meaning cannot establish noun gender/plural or spoken production.
- Unassessed facets remain gaps. Hinted work and uncertain audio cannot establish independent readiness.
- Three task families and checkpoints are necessary structural coverage; they do not guarantee semantic quality or actual learning.
- Runtime progress aggregation, server-only answer filtering, scheduling and Firebase publication remain to be implemented.

## Next implementation batch

Integrate and evaluate the complete first-unit specification, expand lexical records beyond its 12 seed nouns and continue section-level source reconciliation. Keep the current original exercise packs as draft fixtures while verifying API/audio feasibility in milestone 2.
