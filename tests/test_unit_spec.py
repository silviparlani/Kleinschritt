import copy
import json
import unittest
from pathlib import Path
from tools.curriculum import InvalidCurriculum
from tools.unit_spec import validate_spec, render_spec
ROOT=Path(__file__).resolve().parents[1]

class UnitSpecificationTests(unittest.TestCase):
    def setUp(self):
        self.spec=json.loads((ROOT/'curriculum/units/a1-contact.spec.json').read_text())
        self.course=json.loads((ROOT/'curriculum/course.v1.json').read_text())
        self.inventory=json.loads((ROOT/'curriculum/inventory.v1.json').read_text())
    def validate(self):
        return validate_spec(self.spec,self.course,self.inventory)
    def test_complete_checklist_design(self):
        result=self.validate()
        self.assertEqual(result['topicCoverage'],19)
        self.assertEqual(result['exercises'],49)
        self.assertEqual(self.spec['implementationStatus'],'compiled-local-draft')
    def test_missing_topic_rejected(self):
        self.spec['topicCoverage'].pop()
        with self.assertRaisesRegex(InvalidCurriculum,'coverage incomplete'):self.validate()
    def test_duplicate_topic_rejected(self):
        self.spec['topicCoverage'][-1]=copy.deepcopy(self.spec['topicCoverage'][0])
        with self.assertRaisesRegex(InvalidCurriculum,'coverage incomplete'):self.validate()
    def test_canonical_progress_cannot_change_facet_silently(self):
        next(t for t in self.spec['targets'] if t['id']=='greet')['canonicalFacetMap']={}
        with self.assertRaisesRegex(InvalidCurriculum,'Canonical facet mismatch'):self.validate()
    def test_per_word_evidence_requires_item_identity(self):
        e=next(e for e in self.spec['exercises'] if e['id']=='noun-gender')
        e['evidence'][0]['itemKey']=None
        with self.assertRaisesRegex(InvalidCurriculum,'needs itemKey'):self.validate()
    def test_unknown_letter_prerequisite_rejected(self):
        e=next(e for e in self.spec['exercises'] if e['id']=='alphabet-listen')
        e['requiredIntroducedItems']['letters']=['AA']
        with self.assertRaisesRegex(InvalidCurriculum,'introduced item'):self.validate()
    def test_no_answer_key_in_learner_payload(self):
        self.spec['exercises'][0]['learnerVisibleFields'].append('serverOnly')
        with self.assertRaisesRegex(InvalidCurriculum,'Private answer'):self.validate()
    def test_listening_transcript_not_shown_by_default(self):
        e=next(e for e in self.spec['exercises'] if e['skill']=='listening')
        e['learnerVisibleFields'].append('stimulus')
        with self.assertRaisesRegex(InvalidCurriculum,'transcript exposed'):self.validate()
    def test_bite_sized_budget(self):
        self.spec['blocks'][0]['newVocabularyItems'].append('new word')
        with self.assertRaisesRegex(InvalidCurriculum,'teaching budget'):self.validate()
    def test_speaking_two_exchanges(self):
        e=next(e for e in self.spec['exercises'] if e['skill']=='speaking')
        e['tutorPrompts'].append('Another turn')
        with self.assertRaisesRegex(InvalidCurriculum,'two exchanges'):self.validate()
    def test_prerequisite_cycle(self):
        self.spec['blocks'][0]['prerequisiteBlockIds']=['your-name']
        with self.assertRaisesRegex(InvalidCurriculum,'cycle'):self.validate()
    def test_sound_not_scored_from_reading(self):
        e=next(e for e in self.spec['exercises'] if e['id']=='sound-listen')
        e['skill']='reading'
        with self.assertRaisesRegex(InvalidCurriculum,'requires audio'):self.validate()
    def test_no_false_model_evaluation_claim(self):
        self.spec['gradingCases'][0]['status']='passed'
        with self.assertRaisesRegex(InvalidCurriculum,'unverified model'):self.validate()
    def test_document_contains_all_sample_exercises(self):
        doc=render_spec(self.spec,self.course,self.inventory)
        for e in self.spec['exercises']:self.assertIn(f'### {e["id"]} ·',doc)
        self.assertIn('local compiled draft',doc)

if __name__=='__main__':unittest.main()
