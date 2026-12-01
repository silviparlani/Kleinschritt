"""Validate the authored topic inventory and report gaps without calling a model."""
import argparse
import json
import re
import sys
from pathlib import Path

if __package__ in {None, ''}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.curriculum import InvalidCurriculum, SKILLS, require, validate

KINDS = {'communication', 'grammar', 'vocabulary', 'pronunciation', 'strategy'}


def index(records, label):
    require(isinstance(records, list) and records, f'Missing {label}')
    result = {}
    for record in records:
        require(isinstance(record, dict), f'Invalid {label} record')
        key = record.get('id')
        require(isinstance(key, str) and re.fullmatch(r'[a-z0-9_-]+', key), f'Invalid {label} ID')
        require(key not in result, f'Duplicate {label} ID: {key}')
        result[key] = record
    return result


def validate_inventory(inventory, course):
    validate(course)
    require(isinstance(inventory, dict), 'Inventory must be an object')
    require(inventory.get('schemaVersion') == 1, 'Unsupported inventory schema')
    require(inventory.get('courseVersion') == course['version'], 'Inventory/course version mismatch')
    require(inventory.get('status') in {'draft', 'reviewed'}, 'Invalid inventory status')
    units = {u['id']: u for u in course['units']}
    sources = {s['id'] for s in course['sources']}
    targets = {t['id']: t for t in course['targets']}
    topics = index(inventory.get('topics'), 'topic')
    for topic in topics.values():
        uid = topic.get('unitId')
        require(uid in units, 'Unknown topic unit')
        require(topic.get('level') == units[uid]['level'], 'Topic/unit level mismatch')
        require(topic.get('kind') in KINDS, 'Invalid topic kind')
        require(bool(topic.get('label')) and bool(topic.get('scope')), 'Missing topic label/scope')
        require(topic.get('authoringStatus') in {'planned', 'draft', 'reviewed'}, 'Invalid topic status')
        skills = topic.get('requiredSkills')
        require(isinstance(skills, list) and skills and all(s in SKILLS for s in skills), 'Invalid topic skills')
        require(len(skills) == len(set(skills)), 'Duplicate topic skill')
        tids = topic.get('targetIds')
        require(isinstance(tids, list) and all(t in targets for t in tids), 'Unknown topic target')
        require(len(tids) == len(set(tids)), 'Duplicate topic target')
        if topic['authoringStatus'] != 'planned':
            require(bool(tids), 'Draft/reviewed topic needs assessable targets')
        requirements = topic.get('assessmentRequirements')
        require(isinstance(requirements, list), 'Missing assessment requirements')
        pairs = set()
        for requirement in requirements:
            require(isinstance(requirement, dict), 'Invalid assessment requirement')
            target_id, skill = requirement.get('targetId'), requirement.get('skill')
            require(target_id in tids and skill in skills, 'Requirement outside topic target/skill scope')
            require((target_id, skill) not in pairs, 'Duplicate assessment requirement')
            pairs.add((target_id, skill))
            facets = requirement.get('facets')
            require(isinstance(facets, list) and facets and all(f in targets[target_id]['facets'] for f in facets), 'Unknown required facet')
            require(len(facets) == len(set(facets)), 'Duplicate required facet')
        require(pairs == {(t,s) for t in tids for s in skills}, 'Missing target/skill assessment requirement')
        mappings = topic.get('sourceMappings')
        require(isinstance(mappings, list) and mappings, 'Topic missing source mappings')
        for mapping in mappings:
            require(isinstance(mapping, dict), 'Invalid source mapping')
            require(mapping.get('sourceId') in sources, 'Unknown topic source')
            require(mapping.get('mappingType') in {'explicit', 'editorial'}, 'Invalid topic mapping type')
            require(bool(mapping.get('locator')) and bool(mapping.get('rationale')), 'Missing source locator/rationale')
        pres = topic.get('prerequisiteTopicIds')
        require(isinstance(pres, list) and all(p in topics for p in pres), 'Unknown topic prerequisite')
        require(len(pres) == len(set(pres)), 'Duplicate topic prerequisite')
        for pre in pres:
            require(units[topics[pre]['unitId']]['order'] <= units[uid]['order'], 'Topic prerequisite appears later in course')
    active, done = set(), set()

    def visit(tid):
        require(tid not in active, 'Topic prerequisite cycle')
        if tid in done:
            return
        active.add(tid)
        for pre in topics[tid]['prerequisiteTopicIds']:
            visit(pre)
        active.remove(tid)
        done.add(tid)

    for tid in topics:
        visit(tid)
    require({t['unitId'] for t in topics.values()} == set(units), 'Every unit needs a topic checklist')
    plans = inventory.get('unitPlans')
    require(isinstance(plans, list), 'Missing unit plans')
    seen = set()
    for plan in plans:
        require(isinstance(plan, dict), 'Invalid unit plan')
        uid = plan.get('unitId')
        require(uid in units and uid not in seen, 'Unknown/duplicate unit plan')
        seen.add(uid)
        require(all(isinstance(plan.get(s), str) and plan[s].strip() for s in SKILLS), 'Unit plan missing skill')
        require(bool(plan.get('checkpoint')) and bool(plan.get('review')), 'Unit plan missing checkpoint/review')
    require(seen == set(units), 'Every unit needs a four-skill plan')
    checks = index(inventory.get('sourceChecks'), 'source check')
    levels = {u['level'] for u in units.values()}
    require({c.get('level') for c in checks.values()} == levels and len(checks) == len(levels), 'One source audit required per level')
    for check in checks.values():
        require(check.get('status') in {'partial', 'complete'}, 'Invalid source audit status')
        require(isinstance(check.get('sourceIds'), list) and check['sourceIds'] and all(s in sources for s in check['sourceIds']), 'Invalid source audit references')
        require(isinstance(check.get('remaining'), list), 'Missing audit remaining work')
        require(type(check.get('independentLanguageReview')) is bool, 'Missing review disclosure')
        used = {m['sourceId'] for t in topics.values() if t['level'] == check['level'] for m in t['sourceMappings']}
        require(used <= set(check['sourceIds']), 'Source audit omits a topic source')
        if check['status'] == 'complete':
            require(not check['remaining'], 'Complete audit has unresolved work')
            require(bool(check.get('reviewEvidence')), 'Complete audit needs review evidence')
    return {'units': len(units), 'topics': len(topics), 'sourceChecks': len(checks)}


def coverage_report(inventory, course):
    counts = validate_inventory(inventory, course)
    teaching = {u['unitId']: {t for lesson in u['teaching'] for t in lesson['targetIds']} for u in course['teachingUnits']}
    objectives = {o['id']: o for o in course['objectives']}
    topics = []
    for topic in inventory['topics']:
        target_ids = topic['targetIds']
        missing_teaching = sorted(set(target_ids) - teaching.get(topic['unitId'], set()))
        skill_gaps = []
        for requirement in topic['assessmentRequirements']:
            tid, skill = requirement['targetId'], requirement['skill']
            for facet in requirement['facets']:
                bps = [b for b in course['blueprints'] if b['skill'] == skill
                       and objectives[b['objectiveId']]['unitId'] == topic['unitId']
                       and any(r['targetId'] == tid and r['facet'] == facet for r in b['targetRubrics'])]
                families = {b['variantFamilyId'] for b in bps}
                kinds = {b['kind'] for b in bps}
                if len(families) < 3 or kinds != {'practice', 'checkpoint'}:
                    skill_gaps.append({'targetId': tid, 'skill': skill, 'facet': facet, 'families': len(families),
                                       'hasPractice': 'practice' in kinds, 'hasCheckpoint': 'checkpoint' in kinds})
        linked_coverage = bool(target_ids) and not missing_teaching and not skill_gaps
        # Structural coverage is not semantic completeness or evidence of learning.
        if topic['authoringStatus'] == 'reviewed':
            require(linked_coverage, 'Reviewed topic has teaching/assessment gaps')
        topics.append({'id': topic['id'], 'unitId': topic['unitId'], 'level': topic['level'],
                       'authoringStatus': topic['authoringStatus'], 'hasTargets': bool(target_ids),
                       'missingTeaching': missing_teaching, 'skillGaps': skill_gaps,
                       'linkedTargetCoverage': linked_coverage})
    levels = {}
    for check in inventory['sourceChecks']:
        level_topics = [t for t in topics if t['level'] == check['level']]
        complete = check['status'] == 'complete' and all(t['authoringStatus'] == 'reviewed' and t['linkedTargetCoverage'] for t in level_topics)
        levels[check['level']] = {'topics': len(level_topics), 'draftTopics': sum(t['authoringStatus'] == 'draft' for t in level_topics),
                                 'reviewedTopics': sum(t['authoringStatus'] == 'reviewed' for t in level_topics),
                                 'sourceAudit': check['status'], 'complete': complete}
    return {'courseVersion': course['version'], 'counts': counts, 'levels': levels, 'topics': topics,
            'note': 'Authoring coverage only. Linked target coverage may cover only part of a broad topic. No learner progress or CEFR certification is implied.'}


def render_checklist(inventory, course):
    report = coverage_report(inventory, course)
    sources = {s['id']: s for s in course['sources']}
    lines = ['# German curriculum topic checklist', '',
             'Draft for review — 29 November 2026. Original course organisation, informed by the references below. This is an authoring checklist, not your learning record.', '',
             'The full inventory is visible here; the app will recommend one short block at a time. Listed topics are not yet complete lessons. Draft means some teaching/exercises exist; planned means they still need authoring. No level is currently certified as comprehensively covered.', '',
             '| Level | Units | Topics | Topics with draft targets | Source audit |', '| --- | ---: | ---: | ---: | --- |']
    for level, info in sorted(report['levels'].items()):
        lines.append(f'| {level} | {sum(u["level"] == level for u in course["units"])} | {info["topics"]} | {info["draftTopics"]} | {info["sourceAudit"]} |')
    lines += ['', '## Reading this checklist', '',
              'Each topic has a stable ID, source locator, mapping classification, prerequisites, intended skills and links to authored targets where available. Exact source-listed matches are distinguished from our editorial interpretation in the JSON. Unit order and lesson design are ours. Grammar returns at later levels with greater independence and complexity.', '',
              'Each vocabulary group still needs individual word records, meanings, articles/plurals and assessed recall. Pronunciation tasks require actual audio validation. A four-skill plan is a specification, not four finished exercises.', '']
    plans = {p['unitId']: p for p in inventory['unitPlans']}
    unit_titles = {u['id']: u['title'] for u in course['units']}
    for unit in sorted(course['units'], key=lambda u: u['order']):
        lines += [f'## {unit["level"]} · {unit["order"]}. {unit["title"]}', '',
                  f'Prerequisite units: {"; ".join(unit_titles[p] for p in unit["prerequisites"]) or "None — placement may sample familiar material."}', '']
        for topic in [t for t in inventory['topics'] if t['unitId'] == unit['id']]:
            lines.append(f'- [ ] **{topic["label"]}** — {topic["kind"]}; {topic["authoringStatus"]}.')
        plan = plans[unit['id']]
        lines += ['', '| Skill | Proposed short task |', '| --- | --- |']
        for skill in ('reading','listening','writing','speaking'):
            lines.append(f'| {skill.title()} | {plan[skill]} |')
        mappings = sorted({(m['sourceId'], m['locator']) for t in inventory['topics'] if t['unitId'] == unit['id'] for m in t['sourceMappings']})
        lines += ['', 'References: ' + '; '.join(f'[{sources[s]["title"]}]({sources[s]["url"]}) ({loc})' for s,loc in mappings), '']
    lines += ['## Decisions and outstanding audit work', '']
    for decision in inventory['decisions']:
        lines += [f'- {decision["decision"]} Evidence: {decision["evidence"]}']
    lines += ['', 'Before claiming complete coverage: finish source-section reconciliation, lexical inventories, finer prerequisites, all teaching and exercise families, semantic/language review and audio checks. The source audit remains partial at every level.', '']
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('course', type=Path)
    parser.add_argument('inventory', type=Path)
    parser.add_argument('--report', type=Path)
    parser.add_argument('--checklist', type=Path)
    args = parser.parse_args()
    try:
        course = json.loads(args.course.read_text())
        inventory = json.loads(args.inventory.read_text())
        report = coverage_report(inventory, course)
        outputs = [p for p in (args.report, args.checklist) if p]
        paths = [p.resolve() for p in outputs]
        require(len(paths) == len(set(paths)), 'Outputs must have distinct paths')
        require(not set(paths) & {args.course.resolve(), args.inventory.resolve()}, 'Output cannot overwrite input')
        if args.report:
            args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
        if args.checklist:
            args.checklist.write_text(render_checklist(inventory, course))
        print(json.dumps({'valid': True, 'counts': report['counts'], 'levels': report['levels']}))
    except (InvalidCurriculum, OSError, ValueError) as error:
        parser.exit(1, f'Inventory validation failed: {error}\n')


if __name__ == '__main__':
    main()
