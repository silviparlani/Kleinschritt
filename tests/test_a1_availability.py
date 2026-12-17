import tempfile
import unittest
from pathlib import Path

from backend.app.main import create_app


class A1AvailabilityTests(unittest.TestCase):
    def test_all_a1_units_are_available_and_each_topic_has_practice_declarations(self):
        with tempfile.TemporaryDirectory() as directory:
            service = create_app(Path(directory) / 'a1.sqlite3', testing=True).state.service
            view = service.course_view()
            a1_units = [unit for unit in view['units'] if unit['level'] == 'A1']
            self.assertTrue(a1_units)
            self.assertTrue(all(unit['available'] for unit in a1_units))
            self.assertTrue(all(not unit['available'] for unit in view['units'] if unit['level'] != 'A1'))
            for topic in (topic for topic in service.inventory['topics'] if topic['level'] == 'A1'):
                self.assertTrue(topic['targetIds'])
                self.assertTrue(any(bp['id'] for bp in service.topic_reading_blueprints(topic)
                                    if any(rule['targetId'] in topic['targetIds'] for rule in bp['targetRubrics'])))


if __name__ == '__main__':
    unittest.main()
