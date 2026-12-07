# Curriculum authoring

Updated 29 November 2026. `course.v1.json` and `inventory.v1.json` form one unpublished draft (`2026-11-28-draft-2`). They contain 40 units, 326 topic entries, 27 source records and two initial teaching slices: 12 targets, 16 skill objectives and 48 original exercise blueprints. The inventory is broad but is **not yet an exhaustively reconciled or independently reviewed syllabus**.

## First complete unit specification

`units/a1-contact.spec.json` is a self-contained authoring specification linked to the current course version and all 19 first-unit checklist topics. It contains 20 scoped target definitions, 18 repeatable block templates, 49 sample exercises, 12 noun records, per-facet grading anchors and 17 expected model-evaluation cases. The readable version is [Unit 1 specification](../outputs/Unit-1-Specification.md).

It is **not included in the current staging manifest or imported into the runtime seed**. Import must reuse canonical target/facet mappings and expand item keys (individual letters, digits, words, verb/person forms and sound contrasts) into stable leaf target IDs. Never create one mastery state for an entire alphabet or noun bank. Additional item variants, audio validation and actual model evaluation remain pending.

Validate and regenerate its document with:

```sh
python3 -m tools.unit_spec --document outputs/Unit-1-Specification.md
```

The complete local test suite now has 63 tests. Passing structural checks does not establish teaching quality or model accuracy.

## Files and record contract

| File / collection | Required content |
| --- | --- |
| course / sources | Stable ID, title, HTTPS URL, locator, check date, role |
| course / units | Stable ID, level, title, order, goal, prerequisite unit IDs, authoring status, source mapping/rationale |
| course / targets | Kind, description, assessable facets, source IDs and mapping rationale; noun records also store gender/plural |
| course / objectives | Unit, skill, level, can-do, rubric version, target and blueprint references |
| course / blueprints | Original content, objective, skill, practice/checkpoint, variant family, rubrics, grading and assistance policy |
| course / teachingUnits | Small explanations/examples linked to target IDs, review status and independent-review disclosure |
| inventory / topics | Stable ID, unit, level, label, kind, scope, source mappings with locators, topic prerequisites, target references, intended skills, assessment requirements and authoring status |
| inventory / assessmentRequirements | For each linked target and intended skill, explicitly list required facets. Meaning cannot stand in for gender/plural or production |
| inventory / unitPlans | Original short task proposal for each of the four skills, checkpoint and review approach |
| inventory / sourceChecks | One level audit with sources, scope, partial/complete status, remaining work and review disclosure |
| inventory / decisions | Source reconciliation and scope decisions; no automatic curriculum ordering by the model |

Topic IDs stay stable when wording or order changes. Do not regenerate IDs from list position after publication. Material target changes require a new ID and an explicit evidence-migration decision. Nothing has been published, so the current draft can be edited. The two file versions must match; the combined staging hash covers both.

`planned` means content still needs authoring. `draft` means linked teaching/targets exist for at least part of the topic. `reviewed` requires structural teaching/practice/checkpoint coverage and editorial review; the script can check structure, not the truth of a review claim. Broad topics must be split into assessable subtargets before being marked reviewed. Source-level completion also requires a completed source audit; the current three audits remain partial.

A source listed beside an editorial topic is context for a proposed mapping, not proof that the exact target is prescribed at that level. `explicit` is reserved for content actually named at the cited locator. The selected course sequence is our own. Course examples are original, not copied examination passages or a reproduced vocabulary list.

## Local validation and readable outputs

Run from the project root, using Python's standard library only:

```sh
python3 -m tools.curriculum curriculum/course.v1.json
python3 -m tools.curriculum_inventory curriculum/course.v1.json curriculum/inventory.v1.json --report work/curriculum-coverage-report.json --checklist outputs/Curriculum-Checklist.md
python3 -m tools.curriculum curriculum/course.v1.json --inventory curriculum/inventory.v1.json --manifest work/curriculum-staging-manifest.json
python3 -m unittest discover -s tests -v
```

The report distinguishes listed topics, authored targets, missing teaching and missing target/facet/skill exercise families. Three family IDs are a structural requirement; human/content review must still determine whether the tasks genuinely differ. A structurally covered linked target can represent only a subset of a broader checklist topic. The report measures curriculum authoring, never learner mastery.

The manifest contains deterministic Firestore paths for curriculum, topic checklists, skill plans and source audits. It performs **no network requests or cloud writes** and never changes an active-version pointer. It always reports `publicationAllowed: false`. `--check-publishable` rejects this draft. Firestore upload/read-back/publication, immutable-version enforcement and Firebase emulator integration are not implemented; they remain separate milestone tasks.

## Content delivery and grading

Blueprint reference answers, rubrics, example responses and deterministic answer keys are server-only. `tools.lesson_runtime.learner_payload` enforces an allowlist for the compiled Unit 1 contract (`content.contractVersion: 2`); legacy seed payload delivery is intentionally unsupported by that helper. The future HTTP routes must use the serializer, never send raw curriculum documents. For listening, a transcript requires an explicit assistance flow, not implemented yet. TTS should interpret speaker labels as dialogue metadata, not pronounce them as lesson content. Speech quality and intelligibility require actual audio evaluation.

Fixed-answer grading accepts the listed short answers after normalisation. Other plausible answers become uncertain, not automatically incorrect. Model assessment returns no evidence for a facet that the task did not elicit. Do not count unclear recordings as language errors. Generated session content remains temporary; these original authored examples are reusable curriculum assets.

## Remaining work

- Finish section-level source reconciliation, including requirements not yet represented and differences in receptive/productive expectations.
- Expand vocabulary groups into original individual entries with meaning, article/gender/plural and review targets; no complete lexical inventory exists yet.
- Unit 1 local compilation is implemented; author/review remaining item variants and complete the appointment unit. Two live writing cases passed scoped grading; broader grading and actual audio performance remain unverified.
- Add finer prerequisite links and task difficulty constraints; existing unit prerequisites are coarse and the topic graph is partial.
- Complete semantic/language review. Current content has assistant review only; independent language review is not claimed.
- Verify audio and model assessment. Text scripts do not demonstrate iPhone or speech feasibility.
- Seed the verified Firestore project with the compiled shared curriculum using `python3 scripts/seed_firestore.py` (dry run) and `python3 scripts/seed_firestore.py --apply` (write). The command uses Admin SDK credentials and is intentionally separate from learner progress writes.

## Unit 1 compiled draft

Run `python3 -m tools.compile_unit` to combine the authoring seed, inventory and Unit 1 specification into `work/compiled/course.json`, `inventory.json`, `staging-manifest.json`, `coverage-report.json` and `Checklist.md`. This is the current integrated draft; the earlier `work/curriculum-staging-manifest.json` remains a baseline seed export. The compiler preserves authoring inputs and generates a content-addressed version suffix.

The compiled draft replaces the earlier partial contact-unit objectives/blueprints with four skill objectives and 49 sample exercises. It retains the 12 appointment blueprints. Broad skill objectives do not imply all their targets were assessed by a checkpoint: the coverage report evaluates each target/facet/skill separately. Template variations are not counted as authored task families.

`teachingUnits` includes block prerequisites, per-item prerequisite mappings, reference banks, lexicon and target-resolution records. Every item ID uses reversible UTF-8 encoding, avoiding collisions between letters such as A and Ä. Existing canonical target/facet IDs are reused only for equivalent scopes. The aggregate `present-ich` target is retained for historical records but new evidence uses verb/person leaves; no aggregate evidence is inherited. Canonical communication targets may retain contextual item labels without splitting their already-equivalent communication scope.

Compiling a reference bank creates targets, not learner introduction or mastery events. A planner must select the actual small batch and satisfy each exercise's `requiresIntroducedTargets`. It must never introduce all `resolvedTargetIds` when one block completes. Full planner execution remains future work.

Fixed questions use explicit `responseKey` values, so separate checkpoint fields cannot credit each other. A sequence answer may refer to several leaf targets; exact success can credit each, but an ambiguous mismatch stays uncertain for those leaves. Rubrics now accept `notObserved` in addition to the original four outcomes. Unknown model targets, duplicate/missing facets and model-supplied progress fields are rejected. Correct/unobserved-only results use a deterministic success message to avoid unnecessary corrections.

See [integration and API results](../outputs/Integration-and-API-Checks.md) for verification and open gates.
