import copy
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from backend.app.learning import mastered_target, topic_mastery
from backend.app.main import create_app
from backend.app.service import identity


def secure_state(target='test', facet='meaning', skill='reading'):
    start = datetime(2026, 11, 1, tzinfo=timezone.utc)
    evidence = [{'createdAt': (start + timedelta(days=i)).isoformat(), 'studyDay': f'2026-11-0{i+1}',
                 'variantFamilyId': f'family-{i%3}', 'outcome': 'correct', 'assisted': False,
                 'reviewApplied': i in {3, 4}} for i in range(5)]
    return {'id': identity(target, facet, skill), 'ownerId': 'local-preview', 'targetId': target,
            'facet': facet, 'skill': skill, 'state': 'practising', 'evidence': evidence,
            'review': {'stage': 1, 'dueAt': '2026-11-08T00:00:00+00:00'}}


class MasteryTests(unittest.TestCase):
    def test_varied_independent_success_and_two_spaced_reviews_are_required(self):
        state = secure_state()
        self.assertTrue(mastered_target(state))
        for change in (
            lambda s: s.update(evidence=s['evidence'][:4]),
            lambda s: s['review'].update(stage=0),
            lambda s: s['evidence'][-1].update(reviewApplied=False),
            lambda s: [e.update(studyDay='2026-11-01') for e in s['evidence']],
            lambda s: [e.update(variantFamilyId='same') for e in s['evidence']],
            lambda s: s['evidence'][-1].update(assisted=True),
            lambda s: s['evidence'][-1].update(outcome='uncertain'),
        ):
            altered = copy.deepcopy(state)
            change(altered)
            self.assertFalse(mastered_target(altered))

    def test_explicit_review_evidence_required_not_an_old_secure_flag(self):
        state = secure_state()
        state['state'] = 'secure-for-now'
        for row in state['evidence']:
            row.pop('reviewApplied')
        self.assertFalse(mastered_target(state))

    def test_due_date_alone_does_not_uncheck_a_topic(self):
        state = secure_state()
        state['review']['dueAt'] = '2020-01-01T00:00:00+00:00'
        self.assertTrue(mastered_target(state))

    def test_lapse_or_recent_failures_require_practice_again(self):
        state = secure_state()
        state['review']['stage'] = -1
        self.assertFalse(mastered_target(state))
        state = secure_state()
        state['evidence'][-1]['outcome'] = 'incorrect'
        state['evidence'][-2]['outcome'] = 'partial'
        self.assertFalse(mastered_target(state))

    def test_each_required_facet_and_skill_must_be_mastered(self):
        topic = {'targetIds': ['word'], 'requiredSkills': ['reading', 'speaking'],
                 'assessmentRequirements': [{'targetId': 'word', 'skill': skill, 'facets': ['meaning', 'gender']}
                                            for skill in ('reading', 'speaking')]}
        states = {(r['targetId'], facet, r['skill']): secure_state(r['targetId'], facet, r['skill'])
                  for r in topic['assessmentRequirements'] for facet in r['facets']}
        self.assertTrue(topic_mastery(topic, states))
        for key in states:
            partial = dict(states)
            partial.pop(key)
            self.assertFalse(topic_mastery(topic, partial))

    def test_empty_or_incomplete_curriculum_requirements_never_count_as_mastery(self):
        for topic in ({}, {'targetIds': [], 'requiredSkills': [], 'assessmentRequirements': []},
                      {'targetIds': ['word'], 'requiredSkills': ['reading', 'speaking'],
                       'assessmentRequirements': [{'targetId': 'word', 'skill': 'reading', 'facets': ['meaning']}]},
                      {'targetIds': ['word'], 'requiredSkills': ['reading'],
                       'assessmentRequirements': [{'targetId': 'word', 'skill': 'reading', 'facets': []}]}):
            self.assertFalse(topic_mastery(topic, {('word', 'meaning', 'reading'): secure_state('word')}))

    def test_checklist_automatically_tracks_evidence_across_restart_and_lapse(self):
        with tempfile.TemporaryDirectory() as folder:
            path = folder + '/test.sqlite3'
            app = create_app(path, testing=True)
            service = app.state.service
            topic = service.inventory['topics'][0]
            def checked():
                return service.course_view()['units'][0]['topics'][0]['checked']
            self.assertFalse(checked())
            requirements = [(r['targetId'], facet, r['skill']) for r in topic['assessmentRequirements'] for facet in r['facets']]
            with service.store.transaction() as tx:
                for target, facet, skill in requirements:
                    if skill == 'reading':
                        state = secure_state(target, facet, skill)
                        tx.put('targets', state['id'], state)
            self.assertFalse(checked())
            with service.store.transaction() as tx:
                for target, facet, skill in requirements:
                    state = secure_state(target, facet, skill)
                    tx.put('targets', state['id'], state)
            self.assertTrue(checked())
            with TestClient(create_app(path, testing=True)) as restarted:
                self.assertTrue(restarted.get('/api/course').json()['units'][0]['topics'][0]['checked'])
            with service.store.transaction() as tx:
                state = tx.get('targets', identity(*requirements[-1]))
                state['review']['stage'] = -1
                tx.put('targets', state['id'], state)
            self.assertFalse(checked())
            with service.store.transaction() as tx:
                self.assertEqual(len(tx.get('targets', state['id'])['evidence']), 5)

    def test_maintenance_topic_is_checked_after_mastery_progress_is_compacted(self):
        with tempfile.TemporaryDirectory() as folder:
            service = create_app(folder + '/test.sqlite3', testing=True).state.service
            topic = service.inventory['topics'][0]
            with service.store.transaction() as tx:
                tx.put('profiles', service.owner_id, {'ownerId': service.owner_id,
                      'completedTasks': 0, 'maintenanceTopics': [topic['id']]})
            row = next(item for item in service.course_view()['units'][0]['topics'] if item['id'] == topic['id'])
            self.assertTrue(row['checked'])
            self.assertEqual(row['state'], 'mastered')

    def test_generated_topic_listening_evidence_updates_listening_meter(self):
        with tempfile.TemporaryDirectory() as folder:
            service = create_app(folder + '/test.sqlite3', testing=True).state.service
            topic = next(item for item in service.inventory['topics'] if item['id'] == 'a1-contact-grammar-01')
            target = topic['targetIds'][0]
            self.assertTrue(any(bp['id'].startswith(f'a1-generated-{topic["id"]}-listening-')
                                for bp in service.bps.values()))
            state = secure_state(target, 'meaning', 'listening')
            with service.store.transaction() as tx:
                tx.put('targets', state['id'], state)
            listening = next(item for item in service.introduction(topic['id'])['progress'] if item['skill'] == 'listening')
            self.assertEqual(listening['percent'], 100)
            self.assertEqual(listening['state'], 'in-progress')
