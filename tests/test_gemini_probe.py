import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.curriculum import InvalidCurriculum
from tools.gemini_probe import evaluate_response, fixture, local_config, request_body, run_probe


def provider_response(blueprint, grammar_outcome, **extra):
    assessment = {'feedback': 'Your name is clear.', 'observations': [
        {'targetId': r['targetId'], 'facet': r['facet'],
         'outcome': 'correct' if r['authoringTargetId'] == 'name' else grammar_outcome}
        for r in blueprint['targetRubrics']]}
    assessment.update(extra)
    return {'candidates': [{'finishReason': 'STOP', 'content': {'parts': [{'text': json.dumps(assessment)}]}}],
            'usageMetadata': {'promptTokenCount': 100, 'candidatesTokenCount': 30, 'totalTokenCount': 130}}


class GeminiProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, cls.blueprint, _ = fixture()

    def test_dry_run_makes_no_calls(self):
        def forbidden(*args):
            self.fail('Dry run attempted a request')
        report = run_probe(None, None, transport=forbidden)
        self.assertEqual(report['requestsAttempted'], 0)
        self.assertEqual(report['status'], 'dry-run')
        self.assertEqual(len(report['cases']), 2)

    def test_missing_configuration_blocks_network(self):
        with self.assertRaisesRegex(InvalidCurriculum, 'Configure'):
            run_probe(None, None, live=True, transport=lambda *args: self.fail('Unexpected network'))

    def test_two_valid_calls_capture_usage_without_progress_writes(self):
        calls = []
        def transport(model, key, body):
            calls.append(body)
            return provider_response(self.blueprint, 'notObserved' if len(calls) == 1 else 'incorrect')
        report = run_probe('test-model', 'test-key', live=True, transport=transport)
        self.assertEqual(report['status'], 'passed-two-writing-cases')
        self.assertEqual(report['requestsAttempted'], 2)
        self.assertEqual(report['progressWrites'], 0)
        self.assertNotIn('test-key', json.dumps(report))
        self.assertEqual(report['cases'][0]['usage']['totalTokenCount'], 130)
        self.assertFalse(report['freeTierVerified'])

    def test_provider_error_stops_without_retry(self):
        calls = []
        def transport(*args):
            calls.append(1)
            raise ValueError('Gemini returned HTTP 429; stopped.')
        report = run_probe('test-model', 'test-key', live=True, transport=transport)
        self.assertEqual(len(calls), 1)
        self.assertEqual(report['status'], 'failed')

    def test_judgment_mismatch_stops_evaluation(self):
        report = run_probe('test-model', 'test-key', live=True,
                           transport=lambda *args: provider_response(self.blueprint, 'correct'))
        self.assertEqual(report['status'], 'needs-review')
        self.assertEqual(report['requestsAttempted'], 1)

    def test_truncation_and_injected_progress_are_rejected(self):
        truncated = provider_response(self.blueprint, 'notObserved')
        truncated['candidates'][0]['finishReason'] = 'MAX_TOKENS'
        for response in (truncated, provider_response(self.blueprint, 'notObserved', nextReview='tomorrow')):
            with self.assertRaises(InvalidCurriculum):
                evaluate_response(self.blueprint, response)

    def test_prompt_does_not_include_expected_test_answer(self):
        body = request_body(self.blueprint, 'Mein Name ist Tara.')
        data = json.loads(body['contents'][0]['parts'][0]['text'])
        self.assertNotIn('expected', data)
        self.assertNotIn('gradingCases', data)
        self.assertEqual(body['generationConfig']['candidateCount'], 1)
        self.assertEqual(body['generationConfig']['maxOutputTokens'], 2048)

    def test_local_configuration_is_data_never_shell_code(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict('os.environ', {}, clear=True):
            path = Path(directory) / '.env.local'
            path.write_text('# private\nGEMINI_API_KEY="$(do-not-execute)"\nGEMINI_MODEL=test-model\nIGNORE=value\n')
            self.assertEqual(local_config(path), {'GEMINI_API_KEY': '$(do-not-execute)', 'GEMINI_MODEL': 'test-model'})


if __name__ == '__main__':
    unittest.main()
