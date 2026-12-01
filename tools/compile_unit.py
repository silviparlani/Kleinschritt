"""Compile the reviewed-in-structure Unit 1 draft; no cloud or learner writes."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

from tools.curriculum import manifest, require, validate
from tools.curriculum_inventory import coverage_report, render_checklist
from tools.unit_spec import validate_spec

ROOT = Path(__file__).resolve().parents[1]
OUTCOMES = ['correct', 'partial', 'incorrect', 'uncertain', 'notObserved']
KINDS = {'reference': 'grammar', 'present-ich': 'grammar', 'present-other': 'grammar',
         'question': 'grammar', 'statement': 'grammar', 'noun': 'vocabulary',
         'letters': 'pronunciation', 'digits': 'vocabulary', 'sound': 'pronunciation',
         'repair': 'strategy'}


def item_id(group, item):
    # UTF-8 hex is reversible and distinguishes A/Ä, O/Ö, S/ß and case.
    return f'{group}-item-{item.encode("utf-8").hex()}'


def item_catalog(spec):
    banks = spec['referenceBanks']
    catalog = {t['id']: set() for t in spec['targets']}
    catalog['letters'].update(banks['letters'])
    catalog['digits'].update(banks['digits'])
    catalog['noun'].update(w['id'] for w in spec['lexicon'])
    catalog['sound'].update(s['id'] for s in banks['sounds'])
    # Preserve person/use distinctions even when surface verb forms coincide.
    for verb in banks['introductoryForms']:
        for person in ('ich', 'du', 'er', 'sie-singular', 'sie-plural', 'Sie-formal'):
            group = 'present-ich' if verb in {'heißen', 'wohnen'} and person == 'ich' else 'present-other'
            catalog[group].add(f'{verb}:{person}')
    catalog['reference'].update(('ich', 'du', 'er', 'sie-singular', 'sie-plural', 'Sie-formal'))
    for exercise in spec['exercises']:
        for rule in exercise['evidence']:
            if rule['itemKey'] is not None and not next(t for t in spec['targets'] if t['id'] == rule['targetId']).get('canonicalTargetId'):
                catalog[rule['targetId']].add(rule['itemKey'])
    return catalog


def compile_unit(spec, base, inventory):
    validate(base)
    validate_spec(spec, base, inventory)
    course, inv = copy.deepcopy(base), copy.deepcopy(inventory)
    unit = spec['id']
    local = {t['id']: t for t in spec['targets']}
    catalog = item_catalog(spec)
    targets = {t['id']: t for t in course['targets']}
    source_ids = [s['id'] for s in spec['sources']]
    for source in spec['sources']:
        if source['id'] not in {s['id'] for s in course['sources']}:
            course['sources'].append(dict(source, title='Goethe pronunciation: Ich/Ach', checkedAt='2026-11-29'))
    resolution = []
    leaves = {}
    for tid, definition in local.items():
        items = sorted(catalog[tid]) if catalog[tid] else [None]
        leaves[tid] = []
        for item in items:
            cid = definition.get('canonicalItemTargets', {}).get(item)
            if not cid:
                cid = definition.get('canonicalTargetId') if item is None else None
            cid = cid or (item_id(tid, item) if item is not None else f'{unit}-{tid}')
            facets = [definition.get('canonicalFacetMap', {}).get(f, f) for f in definition['facets']]
            if cid not in targets:
                targets[cid] = {'id': cid, 'kind': KINDS.get(tid, 'communication'), 'facets': facets,
                    'label': definition['label'] + (f' · {item}' if item else ''),
                    'scope': definition['scope'], 'sourceIds': source_ids,
                    'mappingType': 'editorial', 'mappingNote': definition['sourceMapping'],
                    'itemKey': item, 'authoringGroup': tid}
            else:
                require(set(facets) <= set(targets[cid]['facets']), 'Canonical facet conflict')
            leaves[tid].append(cid)
            resolution.append({'authoringTargetId': tid, 'itemKey': item, 'targetId': cid,
                'facetMap': {f: definition.get('canonicalFacetMap', {}).get(f, f) for f in definition['facets']},
                'historicalParentId': definition.get('canonicalTargetId') if item is not None else None,
                'inheritHistoricalEvidence': False})
    lookup = {(r['authoringTargetId'], r['itemKey']): r for r in resolution}

    def resolve(rule):
        tid = rule['targetId']
        key = rule.get('itemKey') if catalog[tid] else None
        require((tid, key) in lookup, 'Unknown evidence item')
        mapped = lookup[tid, key]
        return {'targetId': mapped['targetId'], 'facet': mapped['facetMap'][rule['facet']]}

    # Symbol prerequisites are introduction-only, never implied mastery of email.
    symbol_ids = {}
    for symbol in spec['referenceBanks']['emailSymbols']:
        cid = item_id('email-symbol', symbol)
        symbol_ids[symbol] = cid
        targets[cid] = {'id': cid, 'kind': 'vocabulary', 'facets': ['recognition', 'production'],
            'label': f'Email symbol {symbol}', 'sourceIds': source_ids, 'mappingType': 'editorial',
            'mappingNote': 'Prerequisite for contact-detail tasks; assessment variants pending.'}
    course['targets'] = list(targets.values())
    removed = {o['id'] for o in course['objectives'] if o['unitId'] == unit}
    course['objectives'] = [o for o in course['objectives'] if o['id'] not in removed]
    course['blueprints'] = [b for b in course['blueprints'] if b['objectiveId'] not in removed]
    bank_groups = {'letters': 'letters', 'digits': 'digits', 'sounds': 'sound', 'lexicon': 'noun'}
    for skill in ('reading', 'listening', 'writing', 'speaking'):
        objective_id = f'{unit}-spec-{skill}'
        blueprints = []
        for exercise in (e for e in spec['exercises'] if e['skill'] == skill):
            rules = []
            for rule in exercise['evidence']:
                definition = local[rule['targetId']]
                rules.append(dict(resolve(rule), criterion=definition['rubricByFacet'][rule['facet']]['correctWhen'],
                    anchors=definition['rubricByFacet'][rule['facet']], results=OUTCOMES,
                    authoringTargetId=rule['targetId'], itemKey=rule['itemKey']))
            content = copy.deepcopy(exercise)
            content['contractVersion'] = 2
            content['requiresIntroducedTargets'] = []
            for bank, items in exercise['requiredIntroducedItems'].items():
                for item in items:
                    cid = symbol_ids[item] if bank == 'emailSymbols' else lookup[bank_groups[bank], item]['targetId']
                    content['requiresIntroducedTargets'].append(cid)
            # Answer slots reference a declared target explicitly, never by position.
            content['questions'] = []
            if exercise['grading'] == 'deterministic':
                slots = exercise['serverOnly'].get('answerSlots')
                for n, rule in enumerate(rules):
                    slot = next((s for s in slots if s['slot'] == rule['authoringTargetId']), None) if slots else None
                    require(not slots or slot is not None, 'Answer slot missing target mapping')
                    group = slot['slot'] if slot else 'answer'
                    normalisation = 'phone' if rule['authoringTargetId'] in {'phone', 'digits'} else 'email' if rule['authoringTargetId'] == 'email' else 'text'
                    content['questions'].append({'id': f'q{n+1}', 'prompt': exercise['prompt'],
                        'targetId': rule['targetId'], 'facet': rule['facet'], 'responseKey': group,
                        'acceptedAnswers': slot['answers'] if slot else exercise['serverOnly']['acceptedAnswers'],
                        'normalisation': normalisation,
                        'unmatchedOutcome': 'incorrect' if rule['authoringTargetId'] in {'phone', 'email', 'noun'} else 'uncertain'})
            blueprints.append({'id': f'{unit}-{exercise["id"]}', 'objectiveId': objective_id,
                'skill': skill, 'kind': exercise['kind'], 'assessment': 'deterministic' if exercise['grading'] == 'deterministic' else 'model',
                'authorship': 'original', 'variantFamilyId': exercise['variantFamilyId'],
                'assistancePolicy': exercise['assistance'], 'estimatedMinutes': 5, 'sourceIds': source_ids,
                'targetRubrics': rules, 'content': content})
        course['objectives'].append({'id': objective_id, 'unitId': unit, 'level': 'A1', 'skill': skill,
            'canDo': f'Exchange basic personal details through {skill}; evidence applies only to assessed facets.',
            'rubricVersion': '1', 'sourceIds': source_ids, 'mappingType': 'editorial',
            'mappingNote': 'Original Unit 1 activities informed by the cited introductory scope.',
            'targetIds': sorted({r['targetId'] for b in blueprints for r in b['targetRubrics']}),
            'blueprintIds': [b['id'] for b in blueprints]})
        course['blueprints'].extend(blueprints)
    blocks = []
    for block in spec['blocks']:
        blocks.append(dict(copy.deepcopy(block),
            resolvedTargetIds=sorted({cid for tid in block['targetIds'] for cid in leaves[tid]}),
            blueprintIds=[f'{unit}-{eid}' for eid in block['exerciseIds']],
            introductionPolicy='Select at most three new items. Completion never introduces all resolved targets.'))
    teaching = [{'targetIds': b['resolvedTargetIds'], 'explanation': b['teaching'], 'examples': b['examples']}
                for b in blocks if b['examples']]
    course['teachingUnits'] = [t for t in course['teachingUnits'] if t['unitId'] != unit]
    course['teachingUnits'].append({'unitId': unit, 'teaching': teaching,
        'review': {'status': 'draft', 'independentLanguageReview': False}, 'blockTemplates': blocks,
        'targetResolution': resolution, 'lexicon': copy.deepcopy(spec['lexicon']),
        'referenceBanks': copy.deepcopy(spec['referenceBanks']), 'emailSymbolTargets': symbol_ids,
        'provenance': {'specVersion': spec['specVersion'], 'baseCourseVersion': base['version']},
        'evidenceMigration': 'Reuse exact canonical IDs only. Never fan out historical aggregate evidence to new leaves.'})
    mappings = {m['topicId']: m for m in spec['topicCoverage']}
    for topic in inv['topics']:
        if topic['id'] not in mappings:
            continue
        mapping = mappings[topic['id']]
        existing_sources = {m['sourceId'] for m in topic['sourceMappings']}
        for source in spec['sources']:
            if source['id'] in mapping['sourceIds'] and source['id'] not in existing_sources:
                topic['sourceMappings'].append({'sourceId': source['id'], 'locator': source['locator'],
                    'mappingType': 'editorial', 'rationale': source['role']})
        topic['targetIds'] = sorted({cid for tid in mapping['targetIds'] for cid in leaves[tid]})
        topic['authoringStatus'] = 'draft'
        topic['assessmentRequirements'] = []
        for cid in topic['targetIds']:
            # Reception vs production facets. Missing variants remain explicit gaps.
            for skill in topic['requiredSkills']:
                facets = targets[cid]['facets']
                receptive = {'meaning', 'recognition', 'discrimination'}
                selected = [f for f in facets if (f in receptive) == (skill in {'reading', 'listening'})]
                if not selected:
                    selected = facets
                topic['assessmentRequirements'].append({'targetId': cid, 'skill': skill, 'facets': selected})
    for audit in inv['sourceChecks']:
        used_sources = {m['sourceId'] for t in inv['topics'] if t['level'] == audit['level'] for m in t['sourceMappings']}
        audit['sourceIds'] = sorted(set(audit['sourceIds']) | used_sources)
    course['status'] = 'draft'
    # Content addressing prevents different generated bundles sharing a version path.
    digest = hashlib.sha256(json.dumps({'course': course, 'inventory': inv}, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    course['version'] = f'{base["version"]}-unit1-{digest}'
    inv['courseVersion'] = course['version']
    validate(course)
    coverage_report(inv, course)
    return course, inv


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'work/compiled')
    args = parser.parse_args()
    spec, base, inventory = [json.loads((ROOT / p).read_text()) for p in (
        'curriculum/units/a1-contact.spec.json', 'curriculum/course.v1.json', 'curriculum/inventory.v1.json')]
    course, inv = compile_unit(spec, base, inventory)
    args.output.mkdir(parents=True, exist_ok=True)
    for name, data in [('course.json', course), ('inventory.json', inv),
                       ('staging-manifest.json', manifest(course, inv)), ('coverage-report.json', coverage_report(inv, course))]:
        (args.output / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    (args.output / 'Checklist.md').write_text(render_checklist(inv, course))
    print(json.dumps({'compiled': True, 'version': course['version'], 'counts': validate(course),
                      'cloudWritesPerformed': False, 'publicationAllowed': False}))


if __name__ == '__main__':
    main()
