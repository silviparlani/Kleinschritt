import copy
import json
import unittest
from pathlib import Path
from tools.curriculum import InvalidCurriculum, manifest, validate

SEED=Path(__file__).resolve().parents[1]/'curriculum/course.v1.json'
class CurriculumValidationTests(unittest.TestCase):
    def setUp(self):
        self.data=json.loads(SEED.read_text())
    def test_seed_and_repeatable_manifest(self):
        self.assertGreaterEqual(validate(self.data)['objectives'], 8)
        self.assertEqual(manifest(self.data),manifest(copy.deepcopy(self.data)))
        self.assertFalse(manifest(self.data)['cloudWritesPerformed'])
    def test_duplicate_ids_rejected(self):
        self.data['targets'].append(copy.deepcopy(self.data['targets'][0]))
        with self.assertRaisesRegex(InvalidCurriculum,'duplicate ID'): validate(self.data)
    def test_missing_source_rejected(self):
        self.data['units'][0]['sourceIds']=['missing']
        with self.assertRaisesRegex(InvalidCurriculum,'unknown sourceIds'): validate(self.data)
    def test_cycle_rejected(self):
        self.data['units'][0]['prerequisites']=['a1-time']
        with self.assertRaisesRegex(InvalidCurriculum,'cycle'): validate(self.data)
    def test_invalid_level_rejected(self):
        self.data['units'][0]['level']='A7'
        with self.assertRaisesRegex(InvalidCurriculum,'invalid level'): validate(self.data)
    def test_cross_skill_evidence_rejected(self):
        self.data['blueprints'][0]['skill']='speaking'
        with self.assertRaisesRegex(InvalidCurriculum,'skill mismatch'): validate(self.data)
    def test_undeclared_facet_rejected(self):
        self.data['blueprints'][0]['targetRubrics'][0]['facet']='gender'
        with self.assertRaisesRegex(InvalidCurriculum,'Unknown rubric facet'): validate(self.data)
    def test_missing_answer_rejected(self):
        self.data['blueprints'][0]['content']['questions'][0]['acceptedAnswers']=[]
        with self.assertRaisesRegex(InvalidCurriculum,'answer key'): validate(self.data)
    def test_draft_publication_blocked(self):
        with self.assertRaisesRegex(InvalidCurriculum,'cannot be published'): validate(self.data,publish=True)
    def test_blueprint_wrong_backlink(self):
        self.data['blueprints'][0]['objectiveId']='a1-contact-listening'
        with self.assertRaisesRegex(InvalidCurriculum,'backlink'): validate(self.data)
    def test_target_mapping_required(self):
        self.data['targets'][0]['sourceIds']=['invented-source']
        with self.assertRaisesRegex(InvalidCurriculum,'unknown sourceIds'): validate(self.data)
    def test_later_prerequisite_rejected(self):
        self.data['units'][1]['prerequisites']=['a1-family']
        with self.assertRaisesRegex(InvalidCurriculum,'appears later'): validate(self.data)
    def test_unknown_exercise_prerequisite(self):
        self.data['blueprints'][0]['content']['requiresIntroducedTargets']=['invented-target']
        with self.assertRaisesRegex(InvalidCurriculum,'prerequisite target'): validate(self.data)

if __name__=='__main__':unittest.main()
