import copy
import json
import unittest

from tools.compile_unit import ROOT, compile_unit, item_id
from tools.curriculum import InvalidCurriculum, manifest, validate
from tools.curriculum_inventory import coverage_report
from tools.lesson_runtime import grade_fixed, learner_payload, validate_model_assessment


class UnitCompilerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec, cls.base, cls.inventory = [json.loads((ROOT / p).read_text()) for p in (
            'curriculum/units/a1-contact.spec.json', 'curriculum/course.v1.json', 'curriculum/inventory.v1.json')]
        cls.course, cls.inv = compile_unit(cls.spec, cls.base, cls.inventory)
        cls.unit = next(t for t in cls.course['teachingUnits'] if t['unitId'] == 'a1-contact')
        cls.bps = {b['content'].get('id'): b for b in cls.course['blueprints'] if b['content'].get('contractVersion') == 2}

    def test_all_exercises_and_topics_compiled_without_altering_source(self):
        self.assertEqual(len(self.bps), 49)
        self.assertEqual(len(self.unit['blockTemplates']), 18)
        self.assertEqual(len([t for t in self.inv['topics'] if t['unitId'] == 'a1-contact' and t['targetIds']]), 19)
        self.assertEqual(self.base, json.loads((ROOT / 'curriculum/course.v1.json').read_text()))
        self.assertEqual((self.course, self.inv), compile_unit(self.spec, self.base, self.inventory))
        validate(self.course)

    def test_preserves_canonical_noun_and_communication(self):
        self.assertEqual(self.bps['noun-plural']['targetRubrics'][0]['targetId'], 'name-noun')
        self.assertEqual(self.bps['name-write']['targetRubrics'][0]['targetId'], 'name-introduction')
        self.assertEqual(self.bps['register-speak']['targetRubrics'][0]['facet'], 'production')

    def test_verb_leaves_never_inherit_aggregate_mastery(self):
        rules = self.bps['name-write']['targetRubrics']
        self.assertEqual(rules[1]['targetId'], item_id('present-ich', 'heißen:ich'))
        self.assertTrue(all(not r['inheritHistoricalEvidence'] for r in self.unit['targetResolution']))
        self.assertIn('present-ich', {t['id'] for t in self.course['targets']})

    def test_all_bank_items_exist_and_unicode_is_distinct(self):
        self.assertEqual(len({item_id('letters', x) for x in self.spec['referenceBanks']['letters']}), 30)
        targets = {t['id'] for t in self.course['targets']}
        for letter in self.spec['referenceBanks']['letters']:
            self.assertIn(item_id('letters', letter), targets)
        self.assertNotEqual(item_id('letters', 'A'), item_id('letters', 'Ä'))
        self.assertNotEqual(item_id('reference', 'sie-plural'), item_id('reference', 'Sie-formal'))

    def test_listening_prerequisites_are_per_item(self):
        bp = self.bps['alphabet-listen']
        self.assertEqual(set(bp['content']['requiresIntroducedTargets']), {item_id('letters', x) for x in 'MILA'})

    def test_staging_does_not_claim_publication_or_full_coverage(self):
        staged = manifest(self.course, self.inv)
        self.assertFalse(staged['cloudWritesPerformed'])
        self.assertFalse(staged['publicationAllowed'])
        self.assertTrue(any(d['data'].get('targetResolution') for d in staged['documents']))
        self.assertFalse(coverage_report(self.inv, self.course)['levels']['A1']['complete'])
        with self.assertRaises(InvalidCurriculum):
            validate(self.course, publish=True)

    def test_version_changes_with_content(self):
        changed = copy.deepcopy(self.spec)
        changed['exercises'][0]['prompt'] += ' Please choose one.'
        self.assertNotEqual(compile_unit(changed, self.base, self.inventory)[0]['version'], self.course['version'])

    def test_listening_and_answer_keys_are_private(self):
        for bp in self.bps.values():
            payload = learner_payload(bp)
            self.assertFalse({'serverOnly', 'targetRubrics', 'evidence', 'acceptedAnswers', 'questions'} & payload.keys())
            if bp['skill'] == 'listening':
                self.assertNotIn('stimulus', payload)
        self.assertNotIn('tutorPrompts', learner_payload(self.bps['name-speak']))
        self.assertNotEqual(learner_payload(self.bps['name-speak'], 0)['tutorPrompt'], learner_payload(self.bps['name-speak'], 1)['tutorPrompt'])

    def test_phone_preserves_leading_zero_and_accepts_separators(self):
        bp = self.bps['phone-listen']
        self.assertEqual(grade_fixed(bp, {'answer': '0 1 2-2 1 0'})[0]['outcome'], 'correct')
        self.assertEqual(grade_fixed(bp, {'answer': '12210'})[0]['outcome'], 'incorrect')

    def test_email_preserves_local_part_and_punctuation(self):
        bp = self.bps['email-read']
        self.assertEqual(grade_fixed(bp, {'answer': 'mila.rao@EXAMPLE.COM'})[0]['outcome'], 'correct')
        for value in ('milaRao@example.com', 'milar ao@example.com', 'Mila.rao@example.com'):
            self.assertEqual(grade_fixed(bp, {'answer': value})[0]['outcome'], 'incorrect')

    def test_ambiguous_spelling_does_not_fail_every_letter(self):
        bp = self.bps['alphabet-listen']
        self.assertEqual({r['outcome'] for r in grade_fixed(bp, {'answer': 'MLA'})}, {'uncertain'})
        correct = grade_fixed(bp, {'answer': 'MILA'})
        self.assertEqual(len({r['targetId'] for r in correct}), 4)
        self.assertEqual({r['outcome'] for r in correct}, {'correct'})

    def test_checkpoint_slots_are_independent_and_blank_is_unobserved(self):
        rows = grade_fixed(self.bps['checkpoint-read'], {'residence': 'Mainz'}, assisted=True)
        self.assertEqual([(r['targetId'], r['outcome']) for r in rows], [('residence', 'correct'), ('languages', 'notObserved')])
        self.assertTrue(all(r['assisted'] for r in rows))

    def test_model_cannot_award_other_targets_or_progress(self):
        bp = self.bps['name-write']
        result = {'feedback': 'Your name is clear.', 'observations': [dict(targetId=r['targetId'], facet=r['facet'], outcome='correct') for r in bp['targetRubrics']]}
        self.assertEqual(validate_model_assessment(bp, result)['observations'][0]['skill'], 'writing')
        for alteration in ('extra', 'missing', 'duplicate', 'progress'):
            bad = copy.deepcopy(result)
            if alteration == 'extra': bad['observations'][0]['targetId'] = 'invented'
            if alteration == 'missing': bad['observations'].pop()
            if alteration == 'duplicate': bad['observations'].append(bad['observations'][0])
            if alteration == 'progress': bad['cefrLevel'] = 'B2'
            with self.subTest(alteration=alteration), self.assertRaises(InvalidCurriculum):
                validate_model_assessment(bp, bad)

    def test_valid_alternative_does_not_get_an_unrequested_correction(self):
        bp = self.bps['name-write']
        response = {'feedback': 'Use the requested verb instead.', 'observations': [
            {'targetId': r['targetId'], 'facet': r['facet'],
             'outcome': 'correct' if r['authoringTargetId'] == 'name' else 'notObserved'}
            for r in bp['targetRubrics']]}
        assessment = validate_model_assessment(bp, response)
        self.assertEqual(assessment['feedbackSource'], 'success-template')
        self.assertNotIn('verb', assessment['feedback'])
        self.assertEqual(assessment['observations'][1]['outcome'], 'notObserved')


if __name__ == '__main__':
    unittest.main()
