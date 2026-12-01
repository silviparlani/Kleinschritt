import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from backend.app.main import create_app
from backend.app.learning import introduced, readiness, schedule


class AppTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / 'preview.sqlite3'
        self.now = datetime(2026, 11, 29, 8, 0, tzinfo=timezone.utc)
        self.app = create_app(self.path, now=lambda: self.now, testing=True)
        self.client = TestClient(self.app)
        self.headers = {'X-Learning-Request': '1'}

    def tearDown(self):
        self.client.close()
        self.directory.cleanup()

    def post(self, path, body):
        return self.client.post(path, json=body, headers=self.headers)

    def start(self):
        response = self.post('/api/lessons/plan', {'requestId': str(uuid4())})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def change(self, block, action, **kwargs):
        response = self.post(f'/api/blocks/{block["id"]}/{action}',
                             dict(requestId=str(uuid4()), expectedVersion=block['version'], **kwargs))
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def answer(self, block, text):
        return self.change(block, 'submit', opportunityId=block['opportunityId'], answers={'answer': text})

    def complete(self, block):
        while block['phase'] != 'complete':
            if block['phase'] == 'teaching':
                block = self.change(block, 'advance')
            elif block['phase'] == 'answering':
                # Exercise a realistic fixed answer; later questions are permitted
                # to be uncertain without a negative scheduling event.
                block = self.answer(block, 'Tschüs')
            else:
                block = self.change(block, 'advance')
        return block

    def test_complete_reading_finish_and_four_continuations(self):
        block = self.start()
        for _ in range(4):
            block = self.complete(block)
            self.assertEqual(block['completed'], 3)
            block = self.change(block, 'continue')
        block = self.complete(block)
        finished = self.change(block, 'finish')
        self.assertEqual(finished['status'], 'finished')
        self.assertIsNone(self.client.get('/api/home').json()['resume'])
        progress = self.client.get('/api/progress').json()
        self.assertEqual(progress['skills'][0]['attempts'], 15)
        self.assertTrue(all(s['attempts'] == 0 for s in progress['skills'][1:]))
        self.assertFalse(any(t['state'] == 'secure-for-now' for t in progress['targets']))

    def test_pause_resume_and_restart_keep_draft(self):
        block = self.change(self.start(), 'advance')
        block = self.change(block, 'pause', draft='Tsch')
        restarted = TestClient(create_app(self.path, now=lambda: self.now, testing=True))
        self.assertEqual(restarted.get('/api/home').json()['resume']['draft'], 'Tsch')
        restarted.close()
        resumed = self.start()
        self.assertEqual(resumed['id'], block['id'])
        self.assertEqual(resumed['draft'], 'Tsch')
        self.assertEqual(resumed['status'], 'active')

    def test_smaller_changes_workload_not_credit(self):
        block = self.change(self.start(), 'smaller')
        self.assertEqual(block['total'], 1)
        self.assertEqual(self.client.get('/api/home').json()['practiced'], 0)
        self.complete(block)
        self.assertEqual(self.client.get('/api/home').json()['practiced'], 1)

    def test_no_answer_or_rubric_leak_before_submission(self):
        block = self.change(self.start(), 'advance')
        serialised = json.dumps(block)
        for private in ('acceptedAnswers', 'serverOnly', 'targetRubrics', 'criterion'):
            self.assertNotIn(private, serialised)
        self.assertIsNone(block['teaching'])

    def test_hints_are_server_recorded_assistance(self):
        block = self.change(self.start(), 'advance')
        block = self.change(block, 'hint')
        block = self.answer(block, 'Tschüs')
        self.assertTrue(block['feedback']['assisted'])
        with self.app.state.service.store.transaction() as tx:
            self.assertTrue(tx.all('attempts')[0]['observations'][0]['assisted'])

    def test_duplicate_submit_counts_once_and_changed_payload_conflicts(self):
        block = self.change(self.start(), 'advance')
        payload = {'requestId': str(uuid4()), 'expectedVersion': block['version'], 'opportunityId': block['opportunityId'], 'answers': {'answer': 'Tschüs'}}
        path = f'/api/blocks/{block["id"]}/submit'
        for _ in range(2):
            self.assertEqual(self.post(path, payload).status_code, 200)
        self.assertEqual(self.client.get('/api/home').json()['practiced'], 1)
        payload['answers'] = {'answer': 'Hallo'}
        self.assertEqual(self.post(path, payload).status_code, 409)
        payload['requestId'] = str(uuid4())
        self.assertEqual(self.post(path, payload).status_code, 409)

    def test_concurrent_start_returns_one_block(self):
        def start(_):
            return self.app.state.service.mutate('plan', {'requestId': str(uuid4())})['id']
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(len(set(pool.map(start, range(4)))), 1)

    def test_stale_draft_does_not_overwrite_newer_state(self):
        block = self.change(self.start(), 'advance')
        current = self.change(block, 'pause', draft='saved')
        response = self.post(f'/api/blocks/{block["id"]}/pause', {'requestId': str(uuid4()), 'expectedVersion': block['version'], 'draft': 'stale'})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.client.get(f'/api/blocks/{current["id"]}').json()['draft'], 'saved')

    def test_expiry_removes_draft_not_compact_progress(self):
        block = self.change(self.start(), 'advance')
        block = self.answer(block, 'Tschüs')
        block = self.change(block, 'advance')
        block = self.change(block, 'advance')
        block = self.change(block, 'pause', draft='private text')
        self.now += timedelta(hours=25)
        self.assertIsNone(self.client.get('/api/home').json()['resume'])
        saved = self.client.get(f'/api/blocks/{block["id"]}').json()
        self.assertEqual(saved['status'], 'expired')
        self.assertEqual(saved['draft'], '')
        self.assertEqual(self.client.get('/api/progress').json()['skills'][0]['attempts'], 1)

    def test_raw_answers_not_retained_in_attempts(self):
        block = self.change(self.start(), 'advance')
        self.answer(block, 'a private unsupported answer')
        with self.app.state.service.store.transaction() as tx:
            self.assertNotIn('a private unsupported answer', json.dumps(tx.all('attempts')))
            self.assertNotIn('a private unsupported answer', json.dumps(tx.all('requests')))
            self.assertNotIn('a private unsupported answer', json.dumps(tx.all('blocks')))

    def test_origin_host_and_mutation_header_protection(self):
        self.assertEqual(self.client.post('/api/lessons/plan', json={'requestId': str(uuid4())}).status_code, 403)
        self.assertEqual(self.client.get('/api/home', headers={'Host': 'evil.example'}).status_code, 403)
        self.assertEqual(self.client.get('/api/home', headers={'Origin': 'https://evil.example'}).status_code, 403)
        self.assertEqual(self.client.get('/api/home', headers={'Sec-Fetch-Site': 'cross-site'}).status_code, 403)

    def test_client_cannot_set_owner_or_skill(self):
        response = self.post('/api/lessons/plan', {'requestId': str(uuid4()), 'ownerId': 'another-person'})
        self.assertEqual(response.status_code, 422)
        self.assertNotIn('another-person', response.text)

    def test_manual_topic_check_is_rejected_and_old_marks_do_not_count(self):
        topic = self.client.get('/api/course').json()['units'][0]['topics'][0]['id']
        with self.app.state.service.store.transaction() as tx:
            tx.put('topicChecks', topic, {'topicId': topic, 'checked': True, 'source': 'self-reported'})
        response = self.post(f'/api/topics/{topic}/check', {'requestId': str(uuid4()), 'checked': True})
        self.assertIn(response.status_code, (404, 405))
        self.assertFalse(self.client.get('/api/course').json()['units'][0]['topics'][0]['checked'])
        self.assertEqual(self.client.get('/api/progress').json()['targets'], [])

    def test_submission_records_whether_a_scheduled_review_was_applied(self):
        block = self.change(self.start(), 'advance')
        self.now += timedelta(hours=12)
        block = self.change(block, 'pause')
        self.now += timedelta(hours=12)
        self.answer(block, 'Tschüs')
        with self.app.state.service.store.transaction() as tx:
            state = next(s for s in tx.all('targets') if s['evidence'])
            self.assertTrue(state['evidence'][-1]['reviewApplied'])
            self.assertEqual(state['review']['stage'], 0)
            self.assertEqual(state['state'], 'practising')


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 29, 8, 0, tzinfo=timezone.utc)

    def test_early_practice_does_not_change_schedule(self):
        state = introduced(self.now)
        after, reason = schedule(state, 'correct', False, self.now)
        self.assertEqual(after, state)
        self.assertEqual(reason, 'not-due')

    def test_due_review_good_easy_and_daily_guard(self):
        state = introduced(self.now)
        due = self.now + timedelta(days=1)
        after, _ = schedule(state, 'correct', False, due)
        self.assertEqual(after['stage'], 0)
        unchanged, reason = schedule(after, 'correct', False, due+timedelta(hours=1))
        self.assertEqual(reason, 'already-reviewed-today')
        self.assertEqual(unchanged, after)
        later, _ = schedule(after, 'correct', False, due+timedelta(days=1), rating='easy')
        self.assertEqual(later['stage'], 2)

    def test_uncertain_preserves_schedule_and_help_resets_due_review(self):
        state = introduced(self.now)
        due = self.now+timedelta(days=1)
        self.assertEqual(schedule(state, 'uncertain', False, due)[0], state)
        helped, _ = schedule(state, 'correct', True, due)
        self.assertEqual(helped['stage'], -1)
        self.assertEqual(helped['lapses'], 1)

    def test_readiness_needs_five_observations_dates_and_families(self):
        rows = [{'outcome': 'correct', 'assisted': False, 'studyDay': f'2026-11-{24+i}',
                 'variantFamilyId': str(i%3), 'createdAt': str(i)} for i in range(5)]
        self.assertFalse(readiness(rows[:4]))
        self.assertTrue(readiness(rows))
        self.assertFalse(readiness([dict(r, variantFamilyId='same') for r in rows]))
        self.assertFalse(readiness([dict(r, assisted=True) for r in rows]))


if __name__ == '__main__':
    unittest.main()
