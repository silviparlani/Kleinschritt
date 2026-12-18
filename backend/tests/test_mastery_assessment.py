import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.app.assessment import grade_mastery_text_responses
from backend.app.main import create_app


class MasteryAssessmentTests(unittest.TestCase):
    def setUp(self):
        app = create_app(Path(tempfile.mkdtemp()) / 'assessment.sqlite3', testing=True)
        self.service = app.state.service
        self.blueprints = [bp for bp in self.service.bps.values()
                           if bp['assessment'] == 'model'][:2]

    def test_text_answers_use_one_validated_batch_request(self):
        response = {'results': [{
            'questionId': bp['id'], 'feedback': 'Good work.',
            'observations': [{'targetId': row['targetId'], 'facet': row['facet'], 'outcome': 'correct'}
                             for row in bp['targetRubrics']]
        } for bp in self.blueprints]}
        fake_api_response = {'candidates': [{'finishReason': 'STOP', 'content': {
            'parts': [{'text': json.dumps(response)}]}}],
            'usageMetadata': {'promptTokenCount': 10, 'candidatesTokenCount': 20}}
        with patch('backend.app.assessment.local_config', return_value={'GEMINI_API_KEY': 'key', 'GEMINI_MODEL': 'model'}), \
             patch('backend.app.assessment.send_request', return_value=fake_api_response) as send:
            result = grade_mastery_text_responses([
                {'blueprint': self.blueprints[0], 'answer': 'Guten Tag'},
                {'blueprint': self.blueprints[1], 'answer': 'Ich wohne in Berlin'},
            ])
        self.assertEqual(send.call_count, 1)
        self.assertEqual(set(result), {bp['id'] for bp in self.blueprints})
        request_body = send.call_args.args[2]
        payload = json.loads(request_body['contents'][0]['parts'][0]['text'])
        self.assertEqual({item['questionId'] for item in payload}, {bp['id'] for bp in self.blueprints})
        self.assertEqual(result[self.blueprints[0]['id']]['observations'][0]['outcome'], 'correct')


if __name__ == '__main__':
    unittest.main()
