import copy
import json
import unittest
from pathlib import Path

from tools.curriculum import InvalidCurriculum, manifest
from tools.curriculum_inventory import coverage_report, render_checklist, validate_inventory

ROOT = Path(__file__).resolve().parents[1]


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.course = json.loads((ROOT/'curriculum/course.v1.json').read_text())
        self.inventory = json.loads((ROOT/'curriculum/inventory.v1.json').read_text())

    def test_seed_reports_gaps_without_claiming_completion(self):
        report = coverage_report(self.inventory, self.course)
        self.assertEqual(report['counts']['units'], len(self.course['units']))
        self.assertTrue(all(not l['complete'] for l in report['levels'].values()))
        self.assertTrue(any(t['hasTargets'] for t in report['topics']))
        self.assertTrue(any(not t['hasTargets'] for t in report['topics']))

    def test_wrong_root_and_unsafe_topic_id_rejected(self):
        with self.assertRaisesRegex(InvalidCurriculum, 'must be an object'):
            validate_inventory([], self.course)
        self.inventory['topics'][0]['id']='unsafe/path'
        with self.assertRaisesRegex(InvalidCurriculum, 'Invalid topic ID'):
            validate_inventory(self.inventory, self.course)

    def test_unassessed_facet_cannot_inherit_coverage(self):
        topic = next(t for t in self.inventory['topics'] if t['label']=='Names')
        target = next(t for t in self.course['targets'] if t['id']=='name-introduction')
        target['facets'].append('spelling')
        requirement = next(r for r in topic['assessmentRequirements'] if r['skill']=='writing')
        requirement['facets'].append('spelling')
        row = next(t for t in coverage_report(self.inventory,self.course)['topics'] if t['id']==topic['id'])
        self.assertFalse(row['linkedTargetCoverage'])
        self.assertTrue(any(g['facet']=='spelling' and g['families']==0 for g in row['skillGaps']))

    def test_assessment_requirement_cannot_silently_drop_skill(self):
        topic = next(t for t in self.inventory['topics'] if t['label']=='Names')
        topic['assessmentRequirements'].pop()
        with self.assertRaisesRegex(InvalidCurriculum,'Missing target/skill'):
            validate_inventory(self.inventory, self.course)

    def test_missing_target_and_wrong_source_rejected(self):
        for field, value, message in [('targetIds', ['absent'], 'Unknown topic target'),
                                      ('sourceMappings', [{'sourceId':'absent'}], 'Unknown topic source')]:
            with self.subTest(field=field):
                data = copy.deepcopy(self.inventory)
                data['topics'][0][field] = value
                with self.assertRaisesRegex(InvalidCurriculum, message):
                    validate_inventory(data, self.course)

    def test_cross_level_mapping_rejected(self):
        self.inventory['topics'][0]['level']='B1'
        with self.assertRaisesRegex(InvalidCurriculum, 'level mismatch'):
            validate_inventory(self.inventory, self.course)

    def test_version_mismatch_rejected(self):
        self.inventory['courseVersion']='old-version'
        with self.assertRaisesRegex(InvalidCurriculum, 'version mismatch'):
            validate_inventory(self.inventory, self.course)

    def test_topic_cycle_rejected(self):
        a,b = self.inventory['topics'][:2]
        a['prerequisiteTopicIds']=[b['id']]
        b['prerequisiteTopicIds']=[a['id']]
        with self.assertRaisesRegex(InvalidCurriculum, 'cycle'):
            validate_inventory(self.inventory, self.course)

    def test_skill_omission_rejected(self):
        del self.inventory['unitPlans'][0]['listening']
        with self.assertRaisesRegex(InvalidCurriculum, 'missing skill'):
            validate_inventory(self.inventory, self.course)

    def test_reviewed_topic_cannot_have_no_assessments(self):
        t = next(t for t in self.inventory['topics'] if t['label']=='Noun gender and plural learning routine')
        t['authoringStatus']='reviewed'
        with self.assertRaisesRegex(InvalidCurriculum, 'assessment gaps'):
            coverage_report(self.inventory, self.course)

    def test_assessment_does_not_transfer_between_skills(self):
        tid = next(t['id'] for t in self.inventory['topics'] if t['label']=='Names')
        speaking = [b for b in self.course['blueprints'] if b['skill']=='speaking']
        for bp in speaking:
            bp['targetRubrics']=[r for r in bp['targetRubrics'] if r['targetId']!='name-introduction']
        row = next(t for t in coverage_report(self.inventory, self.course)['topics'] if t['id']==tid)
        self.assertTrue(any(g['skill']=='speaking' for g in row['skillGaps']))
        self.assertFalse(row['linkedTargetCoverage'])

    def test_audit_cannot_hide_unresolved_work(self):
        self.inventory['sourceChecks'][0]['status']='complete'
        with self.assertRaisesRegex(InvalidCurriculum, 'unresolved work'):
            validate_inventory(self.inventory, self.course)

    def test_manifest_includes_inventory_and_hash_changes(self):
        initial = manifest(self.course, self.inventory)
        self.assertEqual(initial, manifest(copy.deepcopy(self.course), copy.deepcopy(self.inventory)))
        paths=[d['path'] for d in initial['documents']]
        self.assertEqual(len(paths), len(set(paths)))
        self.assertTrue(any('/topics/' in p for p in paths))
        self.assertTrue(any('/metadata/inventory' in p for p in paths))
        self.inventory['topics'][0]['scope']+=' An editorial clarification.'
        self.assertNotEqual(initial['sha256'], manifest(self.course, self.inventory)['sha256'])
        self.assertFalse(initial['publicationAllowed'])

    def test_checklist_includes_every_topic_and_unit_once(self):
        text=render_checklist(self.inventory, self.course)
        self.assertEqual(text.count('- [ ] **'), len(self.inventory['topics']))
        self.assertEqual(text.count('| Skill | Proposed short task |'), len(self.course['units']))


if __name__ == '__main__':
    unittest.main()
