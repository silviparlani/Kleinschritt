"""Offline curriculum validation and deterministic Firestore staging-manifest export.

No credentials, network calls or cloud writes. Backend Pydantic models will reuse
these record contracts when the application is scaffolded.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

if __package__ in {None, ''}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

LEVELS = {'A1', 'A2', 'B1', 'B2', 'C1', 'C2'}
SKILLS = {'reading', 'listening', 'writing', 'speaking'}
COLLECTIONS = ('sources', 'units', 'targets', 'objectives', 'blueprints')

class InvalidCurriculum(ValueError):
    pass

def require(condition, message):
    if not condition:
        raise InvalidCurriculum(message)

def validate(data, publish=False):
    require(isinstance(data, dict), 'Root must be an object')
    require(data.get('schemaVersion') == 1, 'Unsupported schemaVersion')
    require(isinstance(data.get('version'), str) and re.fullmatch(r'[a-zA-Z0-9_-]+', data['version']), 'Invalid version ID')
    require(data.get('status') in {'draft', 'reviewed'}, 'Invalid status')
    maps = {}
    for name in COLLECTIONS:
        records = data.get(name)
        require(isinstance(records, list) and records, f'{name} must be a nonempty list')
        maps[name] = {}
        for record in records:
            require(isinstance(record, dict), f'{name}: expected object')
            key = record.get('id')
            require(isinstance(key, str) and re.fullmatch(r'[a-z0-9_-]+', key), f'{name}: invalid ID')
            require(key not in maps[name], f'{name}: duplicate ID {key}')
            maps[name][key] = record
    def refs(record, field, collection, nonempty=True):
        values = record.get(field)
        require(isinstance(values, list), f'{record["id"]}: missing {field}')
        require(not nonempty or bool(values), f'{record["id"]}: empty {field}')
        require(all(isinstance(v, str) for v in values), f'{field}: IDs must be strings')
        require(len(values) == len(set(values)), f'{field}: duplicate reference')
        for value in values:
            require(value in maps[collection], f'{record["id"]}: unknown {field} {value}')
    for src in maps['sources'].values():
        for field in ('title', 'url', 'locator', 'checkedAt', 'role'):
            require(isinstance(src.get(field), str) and src[field].strip(), f'{src["id"]}: missing {field}')
        require(src['url'].startswith('https://'), 'Sources require HTTPS URLs')
    orders = set()
    for unit in maps['units'].values():
        require(bool(unit.get('title')) and bool(unit.get('goal')), 'Missing unit title/goal')
        require(unit.get('level') in LEVELS, f'{unit["id"]}: invalid level')
        require(type(unit.get('order')) is int and unit['order'] > 0, 'Invalid unit order')
        require(unit['order'] not in orders, 'Duplicate unit order')
        orders.add(unit['order'])
        require(unit.get('status') in {'outline', 'draft', 'reviewed'}, 'Invalid unit status')
        require(unit.get('mappingType') in {'explicit', 'editorial'}, 'Missing mapping classification')
        require(bool(unit.get('mappingNote')), 'Missing mapping rationale')
        refs(unit, 'prerequisites', 'units', False)
        refs(unit, 'sourceIds', 'sources')
    active, done = set(), set()
    def visit(key):
        require(key not in active, f'Prerequisite cycle at {key}')
        if key in done:
            return
        active.add(key)
        for pre in maps['units'][key]['prerequisites']:
            visit(pre)
        active.remove(key)
        done.add(key)
    for key in maps['units']:
        visit(key)
    for unit in maps['units'].values():
        for pre in unit['prerequisites']:
            require(maps['units'][pre]['order'] < unit['order'], 'Unit prerequisite appears later in course')
    for target in maps['targets'].values():
        require(target.get('kind') in {'communication','grammar','vocabulary','pronunciation','strategy'}, 'Invalid target kind')
        facets = target.get('facets')
        require(isinstance(facets, list) and facets and all(isinstance(x,str) for x in facets), 'Missing target facets')
        require(len(facets) == len(set(facets)), 'Duplicate target facet')
        refs(target, 'sourceIds', 'sources')
        require(target.get('mappingType') in {'explicit', 'editorial'} and bool(target.get('mappingNote')), 'Missing target source rationale')
    for obj in maps['objectives'].values():
        require(obj.get('unitId') in maps['units'], 'Unknown objective unit')
        require(obj.get('level') == maps['units'][obj['unitId']]['level'], 'Objective/unit level mismatch')
        require(obj.get('skill') in SKILLS, 'Invalid objective skill')
        require(obj.get('mappingType') in {'explicit','editorial'}, 'Missing objective mapping type')
        require(bool(obj.get('canDo')) and bool(obj.get('rubricVersion')), 'Missing objective rubric/canDo')
        refs(obj, 'sourceIds', 'sources')
        refs(obj, 'targetIds', 'targets')
        refs(obj, 'blueprintIds', 'blueprints')
        for bid in obj['blueprintIds']:
            require(maps['blueprints'][bid].get('objectiveId') == obj['id'], 'Blueprint backlink mismatch')
    for bp in maps['blueprints'].values():
        require(bp.get('objectiveId') in maps['objectives'], 'Unknown blueprint objective')
        obj = maps['objectives'][bp['objectiveId']]
        require(bp['id'] in obj['blueprintIds'], 'Orphan blueprint')
        require(bp.get('skill') == obj['skill'], 'Blueprint/objective skill mismatch')
        require(bp.get('kind') in {'practice','checkpoint'}, 'Invalid blueprint kind')
        require(bp.get('assessment') in {'deterministic','model'}, 'Invalid assessment kind')
        require(bp.get('authorship') == 'original', 'Only original seed exercises supported')
        require(bool(bp.get('variantFamilyId')) and bool(bp.get('assistancePolicy')), 'Missing variant/assistance')
        require(type(bp.get('estimatedMinutes')) is int and 0 < bp['estimatedMinutes'] <= 10, 'Invalid duration')
        refs(bp, 'sourceIds', 'sources')
        rubrics = bp.get('targetRubrics')
        require(isinstance(rubrics,list) and rubrics, 'Missing target rubrics')
        assessed = set()
        for rule in rubrics:
            require(isinstance(rule,dict), 'Invalid rubric')
            target = rule.get('targetId')
            require(target in obj['targetIds'], 'Rubric target outside objective')
            facet = rule.get('facet')
            require(facet in maps['targets'][target]['facets'], 'Unknown rubric facet')
            require(bool(rule.get('criterion')), 'Missing rubric criterion')
            require(rule.get('results') in (['correct','partial','incorrect','uncertain'],
                    ['correct','partial','incorrect','uncertain','notObserved']), 'Missing uncertainty result')
            require((target,facet) not in assessed, 'Duplicate rubric target/facet')
            assessed.add((target,facet))
        content = bp.get('content')
        require(isinstance(content,dict) and content, 'Missing exercise content')
        require(all(t in maps['targets'] for t in content.get('requiresIntroducedTargets', [])), 'Unknown exercise prerequisite target')
        if bp['skill'] == 'speaking':
            require(content.get('exchanges') == 2, 'Speaking must plan two exchanges')
        if bp['assessment'] == 'deterministic':
            require(isinstance(content.get('questions'),list) and content['questions'], 'Missing deterministic questions')
            qids = set()
            for question in content['questions']:
                require(isinstance(question,dict) and isinstance(question.get('id'),str), 'Invalid question')
                require(question['id'] not in qids, 'Duplicate question ID')
                qids.add(question['id'])
                answers = question.get('acceptedAnswers')
                require(isinstance(answers,list) and answers and all(isinstance(x,str) and x for x in answers), 'Missing deterministic answer key')
                require((question.get('targetId'),question.get('facet')) in assessed, 'Question has undeclared target')
    teaching = data.get('teachingUnits')
    require(isinstance(teaching,list) and teaching, 'Missing teaching units')
    taught = set()
    for record in teaching:
        unit_id = record.get('unitId')
        require(unit_id in maps['units'] and unit_id not in taught, 'Unknown/duplicate teaching unit')
        taught.add(unit_id)
        review = record.get('review',{})
        require(review.get('status') in {'draft','reviewed'}, 'Missing editorial review state')
        require(type(review.get('independentLanguageReview')) is bool, 'Missing independent review disclosure')
        require(isinstance(record.get('teaching'),list) and record['teaching'], 'Missing teaching content')
        for lesson in record['teaching']:
            require(bool(lesson.get('explanation')) and bool(lesson.get('examples')), 'Missing explanation/examples')
            require(all(x in maps['targets'] for x in lesson.get('targetIds',[])) and lesson.get('targetIds'), 'Invalid teaching targets')
        skills = {o['skill'] for o in maps['objectives'].values() if o['unitId']==unit_id}
        require(skills == SKILLS, f'{unit_id}: incomplete four-skill coverage')
        for obj in maps['objectives'].values():
            if obj['unitId']==unit_id:
                kinds={maps['blueprints'][b]['kind'] for b in obj['blueprintIds']}
                require(kinds=={'practice','checkpoint'}, 'Missing practice/checkpoint pair')
    if publish:
        require(data['status']=='reviewed', 'Draft curriculum cannot be published')
        for unit in maps['units'].values():
            require(unit['status']=='reviewed' and unit['id'] in taught, 'Outline/draft unit cannot be published')
        for record in teaching:
            require(record['review']['status']=='reviewed', 'Teaching unit is unreviewed')
        for obj in maps['objectives'].values():
            blueprints = [maps['blueprints'][bid] for bid in obj['blueprintIds']]
            require(len({b['variantFamilyId'] for b in blueprints}) >= 3, 'Publication needs three task families per objective')
            # IDs and names alone cannot prove pedagogical variation; identical
            # content under different family labels is at least rejected here.
            contents = [json.dumps(b['content'], sort_keys=True, ensure_ascii=False) for b in blueprints]
            require(len(set(contents)) >= 3, 'Publication needs distinct exercise content')
    return {name:len(records) for name,records in maps.items()}

def manifest(data, inventory=None):
    counts=validate(data)
    canonical=json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
    prefix=f'apps/germanLearning/curriculumVersions/{data["version"]}'
    documents=[]
    for collection in COLLECTIONS:
        for record in sorted(data[collection],key=lambda x:x['id']):
            documents.append({'path':f'{prefix}/{collection}/{record["id"]}','data':record})
    for record in sorted(data['teachingUnits'],key=lambda x:x['unitId']):
        documents.append({'path':f'{prefix}/teachingUnits/{record["unitId"]}','data':record})
    if inventory is not None:
        from tools.curriculum_inventory import coverage_report
        report = coverage_report(inventory, data)
        canonical=json.dumps({'course': data, 'inventory': inventory},ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
        for collection, key in [('topics','id'), ('unitPlans','unitId'), ('sourceChecks','id')]:
            for record in sorted(inventory[collection], key=lambda r:r[key]):
                documents.append({'path':f'{prefix}/{collection}/{record[key]}','data':record})
        documents.append({'path':f'{prefix}/metadata/inventory','data':{
            'schemaVersion':inventory['schemaVersion'], 'courseVersion':inventory['courseVersion'],
            'status':inventory['status'], 'decisions':inventory['decisions'], 'levels':report['levels']}})
        counts.update(report['counts'])
    return {'version':data['version'],'sha256':hashlib.sha256(canonical).hexdigest(),'status':'staging-only','counts':counts,'documents':documents,'publicationAllowed':False,'cloudWritesPerformed':False}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input',type=Path)
    parser.add_argument('--manifest',type=Path)
    parser.add_argument('--inventory',type=Path)
    parser.add_argument('--check-publishable',action='store_true')
    args=parser.parse_args()
    try:
        data=json.loads(args.input.read_text())
        counts=validate(data,publish=args.check_publishable)
        inventory=json.loads(args.inventory.read_text()) if args.inventory else None
        if inventory is not None:
            from tools.curriculum_inventory import coverage_report
            coverage_report(inventory, data)
        if args.manifest:
            require(args.input.resolve()!=args.manifest.resolve(), 'Manifest cannot overwrite its input')
            require(not args.inventory or args.inventory.resolve()!=args.manifest.resolve(), 'Manifest cannot overwrite inventory')
            args.manifest.write_text(json.dumps(manifest(data, inventory),ensure_ascii=False,indent=2)+'\n')
        print(json.dumps({'valid':True,'counts':counts,'cloudWritesPerformed':False}))
    except (ValueError,OSError) as error:
        parser.exit(1,f'Validation failed: {error}\n')

if __name__=='__main__':
    main()
