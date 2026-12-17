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

            topic = next(topic for topic in service.inventory['topics'] if topic['level'] == 'A1')
            with service.store.transaction() as tx:
                reading = service.topic_reading_blueprints(topic)
                listening, _ = service.pick_skill(tx, 'listening', 10, topic['id'])
                speaking, _ = service.pick_skill(tx, 'speaking', 10, topic['id'])
                writing, _ = service.pick_skill(tx, 'writing', 10, topic['id'])
                vocabulary, _ = service.pick_skill(tx, 'vocabulary', 10, topic['id'])
            self.assertEqual(len(reading), 10)
            self.assertEqual(len(listening), 10)
            self.assertEqual(len(speaking), 10)
            self.assertEqual(len(writing), 1)
            self.assertEqual(len(vocabulary), 10)
            self.assertTrue(all(topic['id'] in blueprint['id'] for blueprint in reading))
            self.assertTrue(all(topic['id'] in blueprint_id for blueprint_id in listening))
            self.assertTrue(all(topic['id'] in blueprint_id for blueprint_id in speaking))
            self.assertTrue(all(topic['id'] in blueprint_id for blueprint_id in writing))
            self.assertTrue(all(topic['id'] in blueprint_id for blueprint_id in vocabulary))


if __name__ == '__main__':
    unittest.main()
