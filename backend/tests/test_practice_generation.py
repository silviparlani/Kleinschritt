import tempfile
import unittest
from pathlib import Path

from backend.app.main import create_app
from backend.app.practice_generation import _validate


class PracticeGenerationTests(unittest.TestCase):
    def setUp(self):
        app = create_app(Path(tempfile.mkdtemp()) / 'practice.sqlite3', testing=True)
        self.blueprint = next(bp for bp in app.state.service.skill_pools['listening'])
        self.context = {'mode': 'general', 'level': 'A1', 'topicTitle': 'Everyday German'}

    def item(self, prompt):
        return {'blueprintId': self.blueprint['id'], 'prompt': prompt, 'stimulus': None,
                'audioText': 'Tom ist in der Schule.', 'acceptedAnswer': 'in der Schule'}

    def test_listening_keeps_transcript_out_of_learner_question(self):
        result = _validate({'title': 'Listening', 'items': [self.item('Where is Tom?')]},
                           [self.blueprint], 'listening', self.context)
        generated = result['blueprints'][0]
        self.assertEqual(generated['content']['prompt'], 'Where is Tom?')
        self.assertEqual(generated['content']['serverOnly']['generatedAudioText'], 'Tom ist in der Schule.')

    def test_listening_rejects_prompt_that_reveals_transcript(self):
        with self.assertRaises(ValueError):
            _validate({'title': 'Listening', 'items': [self.item(
                'Where is Tom? Tom ist in der Schule.') ]},
                [self.blueprint], 'listening', self.context)


if __name__ == '__main__':
    unittest.main()
