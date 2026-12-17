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
from backend.app.reading import ReadingUnavailable, validate_reading

PASSAGE = '''Am Montag geht Nila in einen Deutschkurs. Vor der Tür trifft sie Alex. Er wartet auch auf den Kurs. „Hallo! Ich heiße Alex. Wie heißt du?“, fragt er. „Ich heiße Nila. Nila wohnt in Bonn. Ich komme aus Indien“, antwortet Nila. Sie spricht Hindi und ein bisschen Deutsch.

Alex fragt: „Wie geht es dir?“ Nila sagt: „Gut, danke.“ Dann kommt die Lehrerin. Sie fragt Alex: „Wie heißen Sie?“ Alex antwortet leise. Die Lehrerin spricht sehr schnell. Nila sagt: „Bitte langsamer.“ Jetzt versteht Nila die Frage. Auf dem Blatt steht der Name. Die Nummer ist null, eins, zwei, zwei, eins, null. Die Adresse ist mila Punkt rao at example Punkt com. Nach dem Kurs trinken Nila und Alex einen Tee. Sie sprechen über die nächste Stunde. Dann sagt Alex: „Tschüs!“'''
PAIRS = {
    'greet-read': ('Which expression ends the exchange?', 'Tschüs', 'Dann sagt Alex: „Tschüs!“'),
    'residence-read': ('Where does Nila live?', 'Bonn', 'Nila wohnt in Bonn.'),
    'language-read': ('Which language does Nila speak a little?', 'Deutsch', 'Sie spricht Hindi und ein bisschen Deutsch.'),
    'wellbeing-read': ('How does Nila say she feels?', 'Gut', 'Nila sagt: „Gut, danke.“'),
    'register-read': ('Which question addresses Alex formally?', 'Wie heißen Sie?', 'Sie fragt Alex: „Wie heißen Sie?“'),
    'reference-read': ('Who does sie refer to in the second sentence?', 'Nila', 'Vor der Tür trifft sie Alex.'),
    'repair-read': ('What does Nila say to ask for slower speech?', 'Bitte langsamer', 'Nila sagt: „Bitte langsamer.“'),
    'phone-read': ('Which number appears?', 'null, eins, zwei, zwei, eins, null', 'Die Nummer ist null, eins, zwei, zwei, eins, null.'),
    'email-read': ('Which address appears?', 'mila Punkt rao at example Punkt com', 'Die Adresse ist mila Punkt rao at example Punkt com.'),
    'labels-read': ('Which label appears?', 'der Name', 'Auf dem Blatt steht der Name.'),
}


def fixture(bps):
    questions = []
    for b in bps:
        prompt, answer, evidence = PAIRS[b['content']['id']]
        if b['content']['id'] == 'reference-read':
            evidence = 'Am Montag geht Nila in einen Deutschkurs. Vor der Tür trifft sie Alex.'
        if b['content']['id'] == 'language-read':
            evidence = 'Nila wohnt in Bonn. Ich komme aus Indien“, antwortet Nila. Sie spricht Hindi und ein bisschen Deutsch.'
        questions.append(dict(blueprintId=b['id'], person='Nila' if b['content']['id'] in {'residence-read', 'language-read', 'wellbeing-read'} else '', answer=answer, evidence=evidence))
    return dict(title='Im Deutschkurs', passage=PASSAGE, questions=questions)


class ReadingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / 'test.sqlite3'
        self.now = datetime(2026, 11, 30, tzinfo=timezone.utc)
        self.app = create_app(self.path, now=lambda: self.now, testing=True)
        self.service = self.app.state.service
        self.generator = Mock(side_effect=lambda bps: validate_reading(fixture(bps), bps))
        self.service.reading_generator = self.generator
        self.client = TestClient(self.app)

    def tearDown(self):
        self.client.close()
        self.tmp.cleanup()

    def post(self, path, body):
        return self.client.post('/api'+path, json=body, headers={'X-Learning-Request': '1'})

    def start(self, request=None):
        result = self.post('/reading/plan', request or {'requestId': str(uuid4())})
        self.assertEqual(result.status_code, 200, result.text)
        return result.json()

    def change(self, b, action, **kw):
        response = self.post(f'/blocks/{b["id"]}/{action}', dict(requestId=str(uuid4()), expectedVersion=b['version'], **kw))
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def complete(self, block):
        block = self.change(block, 'advance')
        while block['phase'] != 'complete':
            with self.service.store.transaction() as tx:
                raw = tx.get('blocks', block['id'])
                answer = self.service.blueprint(raw)['content']['questions'][0]['acceptedAnswers'][0]
            block = self.change(block, 'submit', opportunityId=block['opportunityId'], answers={'answer': answer})
            self.assertEqual(block['feedback']['tone'], 'success')
            block = self.change(block, 'advance')
        return block

    def test_passage_first_no_answers_questions_or_progress_until_practice(self):
        block = self.start()
        self.assertEqual(block['phase'], 'reading')
        self.assertEqual(block['total'], 5)
        self.assertEqual(block['reading']['passage'], PASSAGE)
        self.assertNotIn('task', block)
        self.assertNotIn('blueprints', json.dumps(block))
        self.assertNotIn('acceptedAnswers', json.dumps(block))
        self.assertEqual(self.service.progress()['targets'], [])
        question = self.change(block, 'advance')
        self.assertEqual(question['phase'], 'answering')
        self.assertIn('Copy a short word', question['task']['prompt'])
        self.assertEqual(question['reading']['passage'], PASSAGE)

    def test_resume_replay_and_restart_do_not_generate(self):
        body = {'requestId': str(uuid4())}
        block = self.start(body)
        self.assertEqual(self.start(body)['id'], block['id'])
        self.change(block, 'pause')
        self.assertEqual(self.start()['id'], block['id'])
        restarted = create_app(self.path, now=lambda: self.now, testing=True).state.service
        restarted.reading_generator = Mock(side_effect=AssertionError('Unexpected generation'))
        self.assertEqual(restarted.mutate('plan-reading', {'requestId': str(uuid4())})['id'], block['id'])
        self.assertEqual(self.generator.call_count, 1)

    def test_all_five_questions_grade_without_more_model_calls_then_finish_cleans_payload(self):
        block = self.complete(self.start())
        self.assertEqual(self.service.home()['practiced'], 5)
        self.assertEqual(self.generator.call_count, 1)
        finished = self.change(block, 'finish')
        self.assertNotIn('reading', finished)
        with self.service.store.transaction() as tx:
            saved = tx.get('blocks', block['id'])['generatedContent']
            self.assertEqual(saved['kind'], 'reading-passage')
            self.assertEqual(saved['passage'], PASSAGE)
            self.assertEqual(len(saved['exercises']), 1)
            self.assertEqual(saved['exercises'][0]['exerciseType'], 'generalized')
            self.assertTrue(saved['exercises'][0]['questions'])
            self.assertTrue(saved['exercises'][0]['correctAnswers'])
            self.assertTrue(saved['exercises'][0]['userAnswers'])
            self.assertTrue(saved['exercises'][0]['evaluationResults'])
            self.assertNotIn(PASSAGE, json.dumps(tx.all('attempts')))

    def test_continue_generates_once_and_replay_does_not(self):
        block = self.complete(self.start())
        body = {'requestId': str(uuid4()), 'expectedVersion': block['version']}
        path = f'/blocks/{block["id"]}/continue'
        next_block = self.post(path, body).json()
        self.assertEqual(next_block['phase'], 'reading')
        self.assertEqual(next_block['sessionId'], block['sessionId'])
        self.assertEqual(self.post(path, body).json()['id'], next_block['id'])
        self.assertEqual(self.generator.call_count, 2)

    def test_generation_failure_preserves_old_lesson_and_records(self):
        old = self.post('/lessons/plan', {'requestId': str(uuid4())}).json()
        self.generator.side_effect = ReadingUnavailable('Unavailable')
        response = self.post('/reading/plan', {'requestId': str(uuid4())})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.service.home()['resume']['id'], old['id'])
        self.assertEqual(self.service.progress()['targets'], [])

    def test_network_does_not_hold_database_lock_or_generate_twice(self):
        started, finish = Event(), Event()
        def slow(bps):
            started.set()
            finish.wait(timeout=3)
            return validate_reading(fixture(bps), bps)
        self.generator.side_effect = slow
        with ThreadPoolExecutor(max_workers=2) as executor:
            future = executor.submit(self.start)
            self.assertTrue(started.wait(timeout=2))
            try:
                self.assertIsNone(self.service.home()['resume'])
                self.assertEqual(self.post('/reading/plan', {'requestId': str(uuid4())}).status_code, 409)
            finally:
                finish.set()
            self.assertEqual(future.result()['phase'], 'reading')
        self.assertEqual(self.generator.call_count, 1)

    def test_expiry_deletes_generated_content_but_retains_progress(self):
        block = self.change(self.start(), 'advance')
        block = self.change(block, 'submit', opportunityId=block['opportunityId'], answers={'answer': 'Tschüs'})
        self.now += timedelta(hours=25)
        self.assertIsNone(self.service.home()['resume'])
        with self.service.store.transaction() as tx:
            self.assertNotIn('reading', tx.get('blocks', block['id']))
        self.assertEqual(self.service.home()['practiced'], 1)

    def test_validation_rejects_unsupported_answers_targets_and_short_text(self):
        bps = self.service.pool[:5]
        for mutate in (lambda d: d['questions'][0].update(answer='invented'),
                       lambda d: d['questions'][0].update(blueprintId='unapproved'),
                       lambda d: d.update(passage='Hallo!'),
                       lambda d: d.update(passage=d['passage'] + ' 550e8400-e29b-41d4-a716-446655440000'),
                       lambda d: d['questions'].pop(),
                       lambda d: d.update(mastery='B2')):
            data = fixture(bps)
            mutate(data)
            with self.assertRaises(ValueError):
                validate_reading(data, bps)

    def test_wrong_or_paraphrased_answer_is_uncertain_not_incorrect(self):
        b = self.change(self.start(), 'advance')
        b = self.change(b, 'submit', opportunityId=b['opportunityId'], answers={'answer': 'an unrecognised paraphrase'})
        with self.service.store.transaction() as tx:
            row = tx.all('attempts')[0]['observations'][0]
            self.assertEqual(row['outcome'], 'uncertain')
        self.assertEqual(b['feedback']['tone'], 'support')

    def test_residence_requires_living_fact_and_questions_use_server_wording(self):
        bps = self.service.pool[:5]
        data = fixture(bps)
        residence = next(q for q in data['questions'] if q['blueprintId'].endswith('residence-read'))
        data['passage'] = data['passage'].replace('Nila wohnt in Bonn.', 'Nila geht in Bonn spazieren.')
        residence['evidence'] = 'Nila geht in Bonn spazieren.'
        with self.assertRaises(ValueError):
            validate_reading(data, bps)
        result = validate_reading(fixture(bps), bps)
        self.assertTrue(result['blueprints']['a1-contact-residence-read']['content']['prompt'].startswith('In which city does Nila live?'))
        self.assertTrue(result['blueprints']['a1-contact-wellbeing-read']['content']['prompt'].startswith('How does Nila say they feel?'))

    def test_live_generator_has_bounded_config_and_does_not_leak_provider_errors(self):
        from backend.app.reading import generate_reading
        bps = self.service.pool[:5]
        response = {'candidates': [{'finishReason': 'STOP', 'content': {'parts': [{'text': json.dumps(fixture(bps))}]}}]}
        with patch('backend.app.reading.local_config', return_value={'GEMINI_MODEL': 'test-model', 'GEMINI_API_KEY': 'fake-key'}), patch('backend.app.reading.send_request', return_value=response) as send:
            self.assertEqual(generate_reading(bps)['source'], 'generated')
            self.assertEqual(send.call_args.args[2]['generationConfig']['maxOutputTokens'], 4096)
            send.side_effect = ValueError('secret response')
            with self.assertRaises(ReadingUnavailable) as error:
                generate_reading(bps)
            self.assertNotIn('secret', str(error.exception))
