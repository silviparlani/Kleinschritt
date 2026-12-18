import tempfile
import unittest
from unittest.mock import Mock
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from backend.app.main import create_app


class MasteryCompletionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = create_app(Path(self.tmp.name) / 'mastery.sqlite3', testing=True)
        self.service = self.app.state.service
        self.client = TestClient(self.app)
        self.headers = {'X-Learning-Request': '1'}

        def assessment(blueprint, *_):
            return {'feedback': 'Good work.', 'observations': [
                {'targetId': row['targetId'], 'facet': row['facet'], 'skill': blueprint['skill'],
                 'outcome': 'correct', 'assisted': False}
                for row in blueprint['targetRubrics']]}

        self.service.assessment_generator = assessment
        self.service.audio_assessment_generator = assessment
        def batch(items):
            return {item['blueprint']['id']: assessment(item['blueprint']) for item in items}
        self.service.mastery_assessment_generator = Mock(side_effect=batch)

    def tearDown(self):
        self.client.close()
        self.tmp.cleanup()

    def post(self, path, body):
        return self.client.post('/api' + path, json=body, headers=self.headers)

    def test_final_mastery_answer_completes_and_persists_topic_score(self):
        topic_id = self.client.get('/api/course').json()['units'][0]['topics'][0]['id']
        block = self.post(f'/topics/{topic_id}/mastery-test/plan', {'requestId': str(uuid4())}).json()

        while block['phase'] != 'complete':
            self.assertEqual(block['phase'], 'answering')
            with self.service.store.transaction() as tx:
                stored = tx.get('blocks', block['id'])
                blueprint = self.service.blueprint(stored)
                answer = (blueprint['content']['questions'][0]['acceptedAnswers'][0]
                          if blueprint['assessment'] == 'deterministic' else 'Hallo')
            response = self.post(f"/blocks/{block['id']}/submit", {
                'requestId': str(uuid4()), 'expectedVersion': block['version'],
                'opportunityId': block['opportunityId'], 'answers': {'answer': answer}})
            self.assertEqual(response.status_code, 200, response.text)
            block = response.json()
            if block['phase'] == 'feedback':
                block = self.post(f"/blocks/{block['id']}/advance", {
                    'requestId': str(uuid4()), 'expectedVersion': block['version']}).json()

        self.assertEqual(block['completed'], block['total'])
        self.assertGreater(block['total'], 4)
        self.assertEqual(self.service.mastery_assessment_generator.call_count, 1)
        with self.service.store.transaction() as tx:
            progress = tx.get('topicProgress', topic_id)
            if progress:
                self.assertEqual(set(progress['testScores']), {'reading', 'listening', 'writing', 'speaking'})
                self.assertEqual(progress['masteredPercent'], 100)
            else:
                profile = tx.get('profiles', self.service.owner_id)
                self.assertIn(topic_id, profile.get('maintenanceTopics', []))


if __name__ == '__main__':
    unittest.main()
