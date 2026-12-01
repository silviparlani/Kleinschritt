"""Validate and render a self-contained unit specification; no provider calls."""
import argparse
import json
import re
import sys
from pathlib import Path
if __package__ in {None, ''}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.curriculum import SKILLS, require


def keyed(records, label):
    require(isinstance(records, list) and records, f'Missing {label}')
    out = {}
    for record in records:
        require(isinstance(record, dict), f'Invalid {label}')
        key = record.get('id')
        require(isinstance(key, str) and re.fullmatch(r'[a-z0-9-]+', key), f'Invalid {label} ID')
        require(key not in out, f'Duplicate {label} ID')
        out[key] = record
    return out


def validate_spec(spec, course, inventory):
    require(isinstance(spec, dict) and spec.get('schemaVersion') == 1, 'Unsupported unit specification')
    require(spec.get('courseVersion') == course['version'] == inventory['courseVersion'], 'Unit specification version mismatch')
    require(spec.get('id') in {u['id'] for u in course['units']}, 'Unknown unit')
    require(spec.get('status') == 'specification-draft', 'Only draft specifications supported')
    targets = keyed(spec.get('targets'), 'target')
    blocks = keyed(spec.get('blocks'), 'block')
    exercises = keyed(spec.get('exercises'), 'exercise')
    lexicon = keyed(spec.get('lexicon'), 'lexeme')
    sources = keyed(spec.get('sources'), 'source')
    canonical = {t['id']: t for t in course['targets']}
    for target in targets.values():
        facets = target.get('facets')
        require(isinstance(facets, list) and facets and len(facets) == len(set(facets)), 'Invalid facets')
        require(set(target.get('rubricByFacet', {})) == set(facets), 'Every facet requires a rubric')
        for rubric in target['rubricByFacet'].values():
            require(all(rubric.get(k) for k in ('correctWhen','partialWhen','incorrectWhen','uncertainWhen','notObservedWhen')), 'Incomplete rubric outcomes')
        cid = target.get('canonicalTargetId')
        if cid:
            require(cid in canonical, 'Unknown canonical target')
            mapping = target.get('canonicalFacetMap', {})
            require(all(mapping.get(f,f) in canonical[cid]['facets'] for f in facets), 'Canonical facet mismatch')
        for item, cid in target.get('canonicalItemTargets', {}).items():
            require(item in lexicon and cid in canonical, 'Unknown canonical item target')
            require(set(facets) <= set(canonical[cid]['facets']), 'Canonical item facet mismatch')
    for lexeme in lexicon.values():
        require(all(lexeme.get(k) for k in ('form','meaning','gender','plural')), 'Incomplete noun entry')
        require(lexeme['gender'] in {'masculine','feminine','neuter'}, 'Invalid noun gender')
    for block in blocks.values():
        require(all(t in targets for t in block['targetIds']), 'Unknown block target')
        require(all(t in block['targetIds'] for t in block['newGrammarTargetIds']), 'Grammar target outside block')
        require(len(block['newGrammarTargetIds']) <= 1 and len(block['newVocabularyItems']) <= 3, 'Block exceeds teaching budget')
        require(block['estimatedMinutes'] == 5, 'Unexpected block estimate')
        require(all(p in blocks for p in block['prerequisiteBlockIds']), 'Unknown block prerequisite')
        require(block['exerciseIds'] and all(e in exercises for e in block['exerciseIds']), 'Missing block exercise')
        require(all(exercises[e]['blockId'] == block['id'] for e in block['exerciseIds']), 'Exercise backlink mismatch')
    active, done = set(), set()
    def visit(bid):
        require(bid not in active, 'Block prerequisite cycle')
        if bid in done: return
        active.add(bid)
        for pre in blocks[bid]['prerequisiteBlockIds']: visit(pre)
        active.remove(bid); done.add(bid)
    for bid in blocks: visit(bid)
    banks = spec['referenceBanks']
    allowed_items = {'letters': set(banks['letters']), 'digits': set(banks['digits']),
                     'emailSymbols': set(banks['emailSymbols']), 'sounds': {s['id'] for s in banks['sounds']}, 'lexicon': set(lexicon)}
    for exercise in exercises.values():
        require(exercise.get('blockId') in blocks, 'Unknown exercise block')
        require(exercise['id'] in blocks[exercise['blockId']]['exerciseIds'], 'Orphan exercise')
        require(exercise.get('skill') in SKILLS, 'Invalid exercise skill')
        require(exercise.get('kind') in {'practice','checkpoint'}, 'Invalid exercise kind')
        require(exercise.get('prompt') and exercise.get('variantFamilyId'), 'Missing exercise prompt/family')
        require(isinstance(exercise.get('evidence'), list) and exercise['evidence'], 'Missing evidence requirements')
        for rule in exercise['evidence']:
            tid = rule.get('targetId')
            require(tid in targets and rule.get('facet') in targets[tid]['facets'], 'Invalid evidence target/facet')
            if tid in spec['evidenceContract']['requiredItemKeys']:
                require(bool(rule.get('itemKey')), 'Item-specific evidence needs itemKey')
            if tid == 'noun': require(rule['itemKey'] in lexicon, 'Unknown noun item')
            if tid == 'sound': require(exercise['skill'] in {'listening','speaking'}, 'Sound assessment requires audio skill')
        visible = exercise.get('learnerVisibleFields', [])
        require(set(visible) <= {'prompt','stimulus','audioAsset'}, 'Private answer field exposed')
        require('serverOnly' in exercise and exercise['serverOnly'].get('criteria'), 'Missing private rubric')
        if exercise['skill'] == 'listening':
            require('stimulus' not in visible and exercise.get('audioStatus'), 'Listening transcript exposed')
        if exercise['skill'] == 'speaking':
            require(exercise.get('exchanges') == 2 and len(exercise.get('tutorPrompts',[])) == 2, 'Speaking requires two exchanges')
        if exercise['grading'] == 'deterministic':
            require(exercise['serverOnly'].get('acceptedAnswers') or exercise['serverOnly'].get('answerSlots'), 'Missing deterministic key')
        for bank, items in exercise.get('requiredIntroducedItems',{}).items():
            require(bank in allowed_items and set(items) <= allowed_items[bank], 'Unknown required introduced item')
    expected = {t['id'] for t in inventory['topics'] if t['unitId'] == spec['id']}
    coverage = spec.get('topicCoverage', [])
    require(len(coverage) == len(expected) and {m['topicId'] for m in coverage} == expected, 'Unit checklist coverage incomplete/duplicated')
    for mapping in coverage:
        require(mapping['targetIds'] and all(t in targets for t in mapping['targetIds']), 'Unknown coverage target')
        require(mapping['blockIds'] and all(b in blocks for b in mapping['blockIds']), 'Unknown coverage block')
        require(mapping['sourceIds'] and all(s in sources for s in mapping['sourceIds']), 'Unknown coverage source')
        require(mapping['exerciseIds'] and all(e in exercises for e in mapping['exerciseIds']), 'Unknown coverage exercise')
        for tid in mapping['targetIds']:
            require(any(tid in blocks[b]['targetIds'] for b in mapping['blockIds']), 'Topic target has no teaching block')
            require(any(any(r['targetId']==tid for r in exercises[e]['evidence']) for e in mapping['exerciseIds']), 'Topic target has no sample assessment')
    require({e['skill'] for e in exercises.values() if e['kind']=='checkpoint'} == SKILLS, 'Missing skill checkpoint')
    for case in keyed(spec.get('gradingCases'), 'grading case').values():
        require(case.get('exerciseId') in exercises and case.get('expected'), 'Invalid grading case')
        require(case.get('status') in {'not-run-against-model', 'evaluated-in-separate-report'}, 'Do not claim unverified model evaluation')
        if case['status'] == 'evaluated-in-separate-report':
            require(bool(case.get('evaluationReport')), 'Model evaluation needs a report reference')
    return {k:len(spec[k]) for k in ('targets','lexicon','blocks','exercises','topicCoverage','gradingCases')}


def render_spec(spec, course, inventory):
    counts=validate_spec(spec,course,inventory)
    blocks={b['id']:b for b in spec['blocks']}
    lines=['# Unit 1 — Introductions and contact details','','Specification draft · A1 · 29 November 2026','','This is the complete first-unit design for review: all 19 checklist topics have a teaching location and sample assessment. It is not a finished app or a claim of verified audio/model grading. It contains 18 repeatable block templates, 49 sample exercises, 12 noun records and 17 grading-evaluation cases.','','## Learning outcome','','Exchange basic personal details, ask relevant questions and request clarification in a brief everyday encounter. Learn useful noun forms and sound patterns alongside communication. Invented details are always acceptable.','','## What one session feels like','','1. See one practical goal and an estimate of about five minutes.','2. Get a short explanation or skip a familiar explanation after an optional skill-specific check.','3. Try a small task: usually two questions, a few written sentences or two spoken exchanges.','4. Receive brief feedback with at most one main correction.','5. Choose **Finish** or **Continue**. A continuation is another small block; there is no countdown or obligation to finish the unit.','','The default planner favours listening and speaking when available. Quiet mode changes the available activity, not your recorded audio ability. A failed or unclear recording never means you must restart a lesson.','','## Teaching sequence','','These are block templates, not a compulsory 18-session course. Alphabet, digits, word forms and sound patterns repeat in small batches. The full reference banks are optional reference material; completing one batch never completes the entire bank.','','| Block | Goal | New vocabulary budget | Prerequisites |','| --- | --- | --- | --- |']
    for n,b in enumerate(spec['blocks'],1):
        lines.append(f'| {n}. {b["title"]} | {b["teaching"]} | {", ".join(b["newVocabularyItems"]) or "Use introduced items; selected banks add at most 3"} | {", ".join(blocks[p]["title"] for p in b["prerequisiteBlockIds"]) or "None"} |')
    lines += ['', 'At most one new grammar target and three new vocabulary items/symbols are taught in a block. Examples can be revisited with more independent recall; an unfamiliar prerequisite triggers a short primer. Practice is allowed before mastery. The capstone is offered one skill at a time.', '', '## Vocabulary and form references','','Each noun is tracked by meaning, gender and plural, separately for relevant skills. These are original seed entries; the complete A1 vocabulary inventory remains separate work.','','| Noun | Meaning | Gender | Plural |','| --- | --- | --- | --- |']
    for w in spec['lexicon']: lines.append(f'| {w["form"]} | {w["meaning"]} | {w["gender"]} | {w["plural"]} |')
    lines += ['', 'The letter bank contains A–Z plus Ä, Ö, Ü and ß. Teach only a few needed letters per block, with validated German audio. Digits are 0–9, spoken individually for synthetic contact strings. Numbers 10–100 and clock times belong to the next unit.', '', '**Introductory verb reference — a reference bank, not one lesson:**','','| Verb | ich | du | er/sie | sie (plural)/Sie |','| --- | --- | --- | --- | --- |']
    for v,forms in spec['referenceBanks']['introductoryForms'].items(): lines.append(f'| {v} | {forms["ich"]} | {forms["du"]} | {forms["er/sie"]} | {forms["sie-plural/Sie"]} |')
    lines += ['', 'Use country names without articles initially. Full case systems, wir/ihr, all country-article patterns and all plural patterns return in later units. This is a defined foundational scope, not every grammatical use of each word.', '', '## Sample exercises and private grading notes','','These are authoring examples. The app must not display answer keys, reference responses or listening transcripts alongside independent tasks. Required letters/digits are introduced in earlier batches before the sample is attempted.', '']
    for e in spec['exercises']:
        lines += [f'### {e["id"]} · {e["skill"]} · {e["kind"]}', '',e['prompt'],'']
        if e['stimulus']:lines += [('Private audio script: ' if e['skill']=='listening' else 'Stimulus: ')+e['stimulus'],'']
        if e['skill']=='speaking':lines += ['Tutor prompts:']+[f'- {t}' for t in e['tutorPrompts']]+['']
        lines += ['Assesses: '+ '; '.join(f'{r["targetId"]} / {r["facet"]}'+(f' / {r["itemKey"]}' if r['itemKey'] else '') for r in e['evidence'])+'.','']
        if e['serverOnly'].get('acceptedAnswers'):lines+=['Private accepted answer(s): '+ ' / '.join(e['serverOnly']['acceptedAnswers'])+'.','']
        if e['serverOnly'].get('answerSlots'):
            lines += ['Private answer slots: '+ '; '.join(slot['slot']+' = '+' / '.join(slot['answers']) for slot in e['serverOnly']['answerSlots'])+'.','']
    lines += ['## Grading rubric','','| Target | Correctness criterion by facet |','| --- | --- |']
    for t in spec['targets']:
        lines.append(f'| {t["label"]} | '+ ' '.join(f'**{f}:** {r["correctWhen"]}' for f,r in t['rubricByFacet'].items())+' |')
    lines += ['', 'Common outcomes: **correct**, **partial**, **incorrect**, **uncertain**, or **not observed**. Partial means part of the requested content is missing, not merely that unrelated grammar is imperfect. Unclear audio is uncertain. A natural alternative can communicate correctly while leaving the specific grammatical form unobserved.', '', '**Example:** “Ich heißen Tara” communicates the name correctly but has the wrong verb form. Feedback: “Your name is clear. With ich, use heiße: Ich heiße Tara.” A response such as “Mein Name ist Tara” is valid communication; it supplies no evidence for conjugating heißen.', '', '## Progress and spaced repetition','','Keep meaning, gender, plural, grammar and pronunciation separate. Each letter, digit, noun and verb/person form resolves to its own stable learning target before runtime import. Reuse existing canonical target IDs where applicable; do not duplicate earlier evidence.', '', 'Follow the existing deterministic review ladder: 1, 3, 7, 14, 30 and 60 days. Introduction schedules an initial review without awarding mastery. Early practice and same-day repeats do not advance an existing schedule. Uncertain assessments leave the schedule unchanged.', '', '“Secure for now” requires four independent successes in the latest five qualifying observations, across two study dates and three substantively different task families. Require all five observations. Communication objectives also need a fresh unassisted checkpoint. These remain product heuristics pending calibration, not CEFR certification rules.', '', 'Help affects only the relevant evidence. Requesting clarification without a prompt can demonstrate a useful strategy; the listening answer obtained through that help remains assisted. A prompted repair exercise is supported practice.', '', 'The reception checkpoint does not test every noun, spelling item or sound. The progress view keeps those components visible, and untested skills remain unknown.', '', '## Model grading evaluation cases','','These are expected judgments. Two writing cases have now been evaluated through the API; remaining cases and audio are unverified. See [integration and API checks](Integration-and-API-Checks.md) for results and the feedback correction.','','| Case | Response or condition | Expected judgment |','| --- | --- | --- |']
    for case in spec['gradingCases']:lines.append(f'| {case["id"]} | {case["response"]} | {case["expected"]} |')
    lines += ['', '## Generation and implementation contract','','Python selects a reviewed block, targets, item keys and permitted vocabulary. Gemini generates a bounded variation and returns feedback plus structured observations. Python validates the response, saves compact evidence and computes progress/review dates. The model does not choose syllabus order or award a CEFR level.', '', 'A variation needs a genuine change in the task—matching two profiles, correcting information, answering a message or handling clarification. Changing only names is not a new task family. New vocabulary and grammar budgets still apply.', '', 'The machine-readable companion is [a1-contact.spec.json](../curriculum/units/a1-contact.spec.json). It remains the authoring input for the existing course version and checklist. The local compiled draft in `work/compiled` integrates its targets, item identities and exercises into the runtime record format and staging manifest. No Firestore import or live app publication has occurred. See [integration and API checks](Integration-and-API-Checks.md).', '', '## Source mapping and remaining verification','','The grouping, exercises, lexicon and rubrics are original. Source content informs the unit scope; the sequence is editorial.', '']
    lines += [f'- [{s["id"]}]({s["url"]}) — {s["locator"]}. {s["role"]}' for s in spec['sources']]
    lines += ['', 'Before a live lesson is enabled:', '']+[f'- [ ] {gate}' for gate in spec['releaseGates']]+['', 'Specification coverage of all 19 checklist items is complete. Additional item variants, independent language review, actual pronunciation/audio quality, broader model calibration and live app behaviour remain unverified.','']
    return '\n'.join(lines)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--spec',type=Path,default=Path('curriculum/units/a1-contact.spec.json'))
    parser.add_argument('--course',type=Path,default=Path('curriculum/course.v1.json'))
    parser.add_argument('--inventory',type=Path,default=Path('curriculum/inventory.v1.json'))
    parser.add_argument('--document',type=Path)
    args=parser.parse_args()
    try:
        spec,course,inventory=[json.loads(p.read_text()) for p in (args.spec,args.course,args.inventory)]
        counts=validate_spec(spec,course,inventory)
        if args.document:
            require(args.document.resolve() not in {p.resolve() for p in (args.spec,args.course,args.inventory)},'Output cannot overwrite input')
            args.document.write_text(render_spec(spec,course,inventory))
        print(json.dumps({'valid':True,'counts':counts,'cloudImported':False,
            'localCompilationAvailable':spec.get('implementationStatus')=='compiled-local-draft',
            'evaluatedCaseCount':sum(c['status']=='evaluated-in-separate-report' for c in spec['gradingCases'])}))
    except (ValueError,OSError) as error:
        parser.exit(1,f'Unit specification validation failed: {error}\n')

if __name__=='__main__':main()
