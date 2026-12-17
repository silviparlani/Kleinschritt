import base64
from copy import deepcopy
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.main import create_app


class SkillFlowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / 'skills.sqlite3'
        self.app = create_app(self.path, now=lambda: datetime(2026, 11, 30, tzinfo=timezone.utc), testing=True)
        self.service = self.app.state.service
        self.client = TestClient(self.app)
        self.headers = {'X-Learning-Request': '1'}

        def assessment(blueprint, *_):
            return {'feedback': 'Good work.', 'observations': [
                {'targetId': row['targetId'], 'facet': row['facet'], 'skill': blueprint['skill'],
                 'outcome': 'correct', 'assisted': False}
                for row in blueprint['targetRubrics']]}
        self.service.assessment_generator = Mock(side_effect=assessment)
        self.service.audio_assessment_generator = Mock(side_effect=assessment)
        def practice(blueprints, skill, context):
            generated = []
            for index, source in enumerate(blueprints):
                bp = deepcopy(source)
                bp['content']['prompt'] = f'Generated {skill} prompt {index}'
                if skill in {'listening', 'vocabulary'}:
                    bp['content']['questions'][0]['acceptedAnswers'] = ['generated answer']
                bp['content']['serverOnly'] = {'generatedAudioText': 'Generated German audio.'}
                if skill == 'speaking':
                    bp['content']['tutorPrompts'] = ['Generated tutor audio.']
                generated.append(bp)
            return {'title': f'Generated {skill}', 'blueprints': generated, 'level': context['level']}
        self.service.practice_generator = Mock(side_effect=practice)

    def tearDown(self):
        self.client.close()
        self.tmp.cleanup()

    def post(self, path, body):
        return self.client.post('/api' + path, json=body, headers=self.headers)

    def plan(self, skill):
        response = self.post(f'/practice/{skill}/plan', {'requestId': str(uuid4())})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def submit(self, block, answer='', **extra):
        body = dict(requestId=str(uuid4()), expectedVersion=block['version'],
                    opportunityId=block['opportunityId'], answers={'answer': answer}, **extra)
        response = self.post(f'/blocks/{block["id"]}/submit', body)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_every_home_practice_skill_creates_a_real_activity(self):
        for skill in ('listening', 'writing', 'speaking', 'vocabulary'):
            block = self.plan(skill)
            self.assertEqual(block['skill'], skill)
            self.assertEqual(block['phase'], 'answering')
            self.assertTrue(block['task']['prompt'])
            self.assertEqual(self.client.get('/api/home').json()['resume']['id'], block['id'])

    def test_listening_and_vocabulary_grade_and_advance(self):
        listening = self.plan('listening')
        self.assertGreaterEqual(len(listening['task']['audioText'].split()), 2)
        with self.service.store.transaction() as tx:
            saved = tx.get('blocks', listening['id'])['generatedContent']
            self.assertEqual(saved['kind'], 'listening-transcripts')
            self.assertTrue(saved['transcripts'][0]['transcript'])
            self.assertEqual(len(saved['exercises']), 10)
            self.assertEqual(saved['exercises'][0]['exerciseType'], 'generalized')
            self.assertTrue(saved['exercises'][0]['questions'])
            self.assertTrue(saved['exercises'][0]['correctAnswers'])
        listening = self.submit(listening, 'goodbye')
        self.assertEqual(listening['phase'], 'feedback')
        with self.service.store.transaction() as tx:
            saved = tx.get('blocks', listening['id'])['generatedContent']
            self.assertTrue(saved['exercises'][0]['userAnswers'])
            self.assertTrue(saved['exercises'][0]['evaluationResults'])

        vocabulary = self.plan('vocabulary')
        vocabulary = self.submit(vocabulary, 'generated answer')
        self.assertEqual(vocabulary['feedback']['tone'], 'success')
        self.assertGreaterEqual(self.client.get('/api/home').json()['practiced'], 2)

    def test_writing_assessment_is_idempotent(self):
        block = self.plan('writing')
        request = dict(requestId=str(uuid4()), expectedVersion=block['version'], opportunityId=block['opportunityId'],
                       answers={'answer': 'Guten Tag! Auf Wiedersehen!'})
        path = f'/blocks/{block["id"]}/submit'
        for _ in range(2):
            response = self.post(path, request)
            self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.service.assessment_generator.call_count, 1)

    def test_speaking_accepts_audio_without_a_transcript_and_does_not_store_it(self):
        block = self.plan('speaking')
        encoded = base64.b64encode(b'voice-data' * 40).decode()
        result = self.submit(block, '', audioBase64=encoded, audioMimeType='audio/webm')
        self.assertEqual(result['phase'], 'feedback')
        self.assertEqual(self.service.audio_assessment_generator.call_count, 1)
        with self.service.store.transaction() as tx:
            attempt = tx.all('attempts')[0]
        self.assertNotIn(encoded, str(attempt))

    def test_audio_payload_is_rejected_outside_the_bounded_contract(self):
        block = self.plan('speaking')
        body = dict(requestId=str(uuid4()), expectedVersion=block['version'], opportunityId=block['opportunityId'],
                    answers={}, audioBase64=base64.b64encode(b'x' * 300).decode(), audioMimeType='audio/flac')
        response = self.post(f'/blocks/{block["id"]}/submit', body)
        self.assertEqual(response.status_code, 422)


if __name__ == '__main__':
    unittest.main()
