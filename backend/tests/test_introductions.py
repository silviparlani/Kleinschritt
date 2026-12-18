import copy
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Event
from unittest.mock import Mock, patch
from uuid import uuid4

from fastapi.testclient import TestClient
from backend.app.main import create_app
from backend.app.introductions import IntroductionUnavailable, validate_introduction, generate_introduction, answer_introduction_question

CONTENT = {
    'introduction': 'Greetings begin a conversation. Choose a greeting for the setting.',
    'usage': ['Use Hallo in informal settings.', 'Use Guten Tag in a more formal setting.'],
    'examples': [{'german': 'Hallo, Anna!', 'english': 'Hello, Anna!', 'note': 'An informal greeting.'},
                 {'german': 'Guten Tag, Frau Weber.', 'english': 'Hello, Ms Weber.', 'note': 'A more formal greeting.'}],
    'notes': ['Use Guten Morgen in the morning.'],
}


class IntroductionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / 'test.sqlite3'
        self.now = datetime(2026, 11, 30, tzinfo=timezone.utc)
        self.app = create_app(self.path, now=lambda: self.now, testing=True)
        self.service = self.app.state.service
        self.client = TestClient(self.app)
        self.service.introduction_generator = Mock(side_effect=lambda topic, unit: copy.deepcopy(CONTENT))
        self.service.tutor_generator = Mock(return_value='Use Guten Morgen in the morning; Guten Tag works during the day.')
        self.topic = self.service.inventory['topics'][0]['id']

    def tearDown(self):
        self.client.close()
        self.tmp.cleanup()

    def route(self, topic=None):
        return '/api/topics/' + (topic or self.topic) + '/introduction'

    def post(self, suffix, body, topic=None):
        return self.client.post(self.route(topic) + suffix, json=body, headers={'X-Learning-Request': '1'})

    def prepare(self, topic=None, body=None):
        response = self.post('/prepare', body or {'requestId': str(uuid4())}, topic)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def course_topic(self):
        return self.service.course_view()['units'][0]['topics'][0]

    def question(self, lesson, text='When do I use Guten Morgen?', request=None):
        return self.post('/ask', request or {'requestId': str(uuid4()), 'lessonId': lesson['id'], 'question': text})

    def test_all_topics_have_an_entry_and_generation_works_across_levels(self):
        for topic in self.service.inventory['topics']:
            view = self.service.introduction(topic['id'])
            self.assertEqual(view['topicId'], topic['id'])
            self.assertIsNone(view['lesson'])
        for level in ('A1', 'A2', 'B1'):
            topic = next(t for t in self.service.inventory['topics'] if t['level'] == level)
            self.assertEqual(self.prepare(topic['id'])['level'], level)

    def test_generation_and_viewing_do_not_start_topic_or_award_assessment(self):
        self.assertIsNone(self.client.get(self.route()).json()['lesson'])
        self.prepare()
        self.assertEqual(self.course_topic()['state'], 'not-started')
        with self.service.store.transaction() as tx:
            self.assertEqual(tx.all('targets'), [])
            self.assertEqual(tx.all('attempts'), [])
            self.assertEqual(tx.all('topicIntroductions'), [])

    def test_saved_lesson_survives_restart_time_and_duplicate_requests_without_generation(self):
        body = {'requestId': str(uuid4())}
        initial = self.prepare(body=body)
        self.assertEqual(self.prepare(body=body)['lesson']['id'], initial['lesson']['id'])
        self.now += timedelta(days=30)
        restarted = create_app(self.path, now=lambda: self.now, testing=True).state.service
        restarted.introduction_generator = Mock(side_effect=AssertionError('Unexpected generation'))
        saved = restarted.prepare_introduction(self.topic, {'requestId': str(uuid4())})
        self.assertEqual(saved['lesson'], initial['lesson'])
        self.assertEqual(self.service.introduction_generator.call_count, 1)

    def test_completion_changes_only_this_topic_to_introduced_and_is_idempotent(self):
        lesson = self.prepare()['lesson']
        body = {'requestId': str(uuid4()), 'lessonId': lesson['id']}
        for _ in range(2):
            self.assertTrue(self.post('/complete', body).json()['completed'])
        topic = self.course_topic()
        self.assertEqual(topic['state'], 'introduced')
        self.assertFalse(topic['checked'])
        self.assertEqual(self.service.course_view()['units'][0]['topics'][1]['state'], 'not-started')
        with self.service.store.transaction() as tx:
            self.assertEqual(len(tx.all('topicIntroductions')), 1)
            self.assertEqual(tx.all('targets'), [])
            self.assertEqual(tx.all('attempts'), [])
        restarted = create_app(self.path, testing=True).state.service
        self.assertTrue(restarted.introduction(self.topic)['completed'])
        self.assertEqual(self.service.introduction_generator.call_count, 1)

    def test_unknown_topics_stale_completion_and_changed_request_are_rejected(self):
        self.assertEqual(self.client.get(self.route('missing')).status_code, 404)
        body = {'requestId': str(uuid4())}
        self.prepare(body=body)
        self.assertEqual(self.post('/prepare', body, self.service.inventory['topics'][1]['id']).status_code, 409)
        self.assertEqual(self.post('/complete', {'requestId': str(uuid4()), 'lessonId': str(uuid4())}).status_code, 409)
        self.assertFalse(self.client.get(self.route()).json()['completed'])

    def test_generation_failure_does_not_save_content_or_progress(self):
        self.service.introduction_generator.side_effect = IntroductionUnavailable('Try again')
        self.assertEqual(self.post('/prepare', {'requestId': str(uuid4())}).status_code, 503)
        self.assertIsNone(self.service.introduction(self.topic)['lesson'])
        self.assertEqual(self.course_topic()['state'], 'not-started')

    def test_generation_releases_database_lock_and_concurrent_calls_are_bounded(self):
        started, release = Event(), Event()
        def slow(topic, unit):
            started.set(); release.wait(timeout=3)
            return copy.deepcopy(CONTENT)
        self.service.introduction_generator.side_effect = slow
        with ThreadPoolExecutor(max_workers=2) as executor:
            future = executor.submit(self.prepare)
            self.assertTrue(started.wait(timeout=2))
            try:
                self.assertIsNone(self.service.introduction(self.topic)['lesson'])
                self.assertEqual(self.post('/prepare', {'requestId': str(uuid4())}).status_code, 409)
            finally:
                release.set()
            self.assertIsNotNone(future.result()['lesson'])
        self.assertEqual(self.service.introduction_generator.call_count, 1)

    def test_tutor_uses_lesson_and_history_retries_once_and_does_not_award_progress(self):
        lesson = self.prepare()['lesson']
        body = {'requestId': str(uuid4()), 'lessonId': lesson['id'], 'question': 'When do I use Guten Morgen?'}
        first = self.question(lesson, request=body)
        self.assertEqual(first.status_code, 200, first.text)
        self.assertEqual(self.question(lesson, request=body).json(), first.json())
        self.assertEqual(self.service.tutor_generator.call_count, 1)
        args = self.service.tutor_generator.call_args.args
        self.assertEqual(args[1]['introduction'], CONTENT['introduction'])
        self.assertEqual(args[2], [])
        self.question(lesson, 'Give me another example.')
        self.assertEqual(len(self.service.tutor_generator.call_args.args[2]), 2)
        self.assertEqual(self.course_topic()['state'], 'not-started')
        body['question'] = 'Changed question'
        self.assertEqual(self.question(lesson, request=body).status_code, 409)

    def test_tutor_history_is_bounded_and_expires_but_lesson_and_completion_remain(self):
        lesson = self.prepare()['lesson']
        self.post('/complete', {'requestId': str(uuid4()), 'lessonId': lesson['id']})
        for i in range(8):
            self.question(lesson, f'Example {i}?')
        self.assertEqual(len(self.service.introduction(self.topic)['messages']), 12)
        self.now += timedelta(hours=25)
        view = self.service.introduction(self.topic)
        self.assertEqual(view['messages'], [])
        self.assertTrue(view['completed'])
        self.assertEqual(view['lesson']['id'], lesson['id'])
        with self.service.store.transaction() as tx:
            self.assertEqual(tx.all('introTutorRequests'), [])

    def test_invalid_or_failed_tutor_requests_do_not_save_messages(self):
        lesson = self.prepare()['lesson']
        self.assertEqual(self.question(lesson, '   ').status_code, 422)
        self.assertEqual(self.question(lesson, 'x'*1201).status_code, 422)
        self.service.tutor_generator.side_effect = IntroductionUnavailable('Unavailable')
        self.assertEqual(self.question(lesson).status_code, 503)
        self.assertEqual(self.service.introduction(self.topic)['messages'], [])
        self.assertEqual(self.service.progress()['targets'], [])

    def test_provider_contract_validation_and_safe_errors(self):
        topic, unit = self.service.introduction_topic(self.topic)
        response = lambda data: {'candidates': [{'finishReason': 'STOP', 'content': {'parts': [{'text': json.dumps(data)}]}}]}
        with patch('backend.app.introductions.local_config', return_value={'GEMINI_MODEL': 'test', 'GEMINI_API_KEY': 'fake'}), patch('backend.app.introductions.send_request', return_value=response(CONTENT)) as send:
            self.assertEqual(generate_introduction(topic, unit), CONTENT)
            prompt = send.call_args.args[2]['systemInstruction']['parts'][0]['text']
            self.assertIn('genuinely explanatory introduction', prompt)
            self.assertIn('260–420 English words', prompt)
            self.assertIn('false friend', prompt)
            send.return_value = response({'answer': 'A short explanation.'})
            self.assertEqual(answer_introduction_question(topic, CONTENT, [], 'Why?'), 'A short explanation.')
            send.side_effect = ValueError('secret provider detail')
            with self.assertRaises(IntroductionUnavailable) as error:
                generate_introduction(topic, unit)
            self.assertNotIn('secret', str(error.exception))
        for invalid in ({}, dict(CONTENT, mastered=True), dict(CONTENT, examples=[]), dict(CONTENT, introduction='')):
            with self.assertRaises(ValueError):
                validate_introduction(invalid)
