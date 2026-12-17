import json
import unittest
from unittest.mock import patch

from backend.app.practice_generation import PracticeGenerationUnavailable, generate_practice
from backend.app.reading import ReadingUnavailable, generate_reading


def blueprint(skill='writing'):
    return {'id': 'exercise-1', 'skill': skill, 'assessment': 'model',
            'targetRubrics': [{'targetId': 'target-1', 'facet': 'production', 'criterion': 'Use the target.'}],
            'content': {'prompt': 'Existing prompt', 'stimulus': None, 'questions': [], 'serverOnly': {}}}


class GenerationContractTests(unittest.TestCase):
    def setUp(self):
        self.config = {'GEMINI_MODEL': 'test-model', 'GEMINI_API_KEY': 'fake-key'}
        self.context = {'mode': 'topic', 'level': 'A1', 'topicId': 'topic-1', 'topicTitle': 'Introductions'}

    def response(self, payload):
        return {'candidates': [{'finishReason': 'STOP', 'content': {'parts': [{'text': json.dumps(payload)}]}}]}

    def test_writing_requires_one_generated_item(self):
        payload = {'title': 'Writing', 'items': [{'blueprintId': 'exercise-1', 'prompt': 'Write two sentences.',
            'stimulus': None, 'audioText': None, 'acceptedAnswer': None}]}
        with patch('backend.app.practice_generation.local_config', return_value=self.config), \
             patch('backend.app.practice_generation.send_request', return_value=self.response(payload)):
            result = generate_practice([blueprint()], 'writing', self.context)
        self.assertEqual(len(result['blueprints']), 1)
        self.assertEqual(result['source'], 'generated')

    def test_malformed_practice_response_is_an_error_not_a_lesson(self):
        with patch('backend.app.practice_generation.local_config', return_value=self.config), \
             patch('backend.app.practice_generation.send_request', side_effect=ValueError('provider failed')):
            with self.assertRaisesRegex(PracticeGenerationUnavailable, 'Please try again'):
                generate_practice([blueprint('listening')], 'listening', self.context)

    def test_reading_provider_failure_has_no_fallback(self):
        with patch('backend.app.reading.local_config', return_value=self.config), \
             patch('backend.app.reading.send_request', side_effect=ValueError('provider failed')):
            with self.assertRaisesRegex(ReadingUnavailable, 'Please try again'):
                generate_reading([blueprint('reading')], self.context)


if __name__ == '__main__':
    unittest.main()
