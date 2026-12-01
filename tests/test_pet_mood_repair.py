import tempfile
import unittest
from pathlib import Path
from backend.actions import Actions, ActionError
from core.store import Store


class PetMoodRepairTests(unittest.TestCase):
    def test_mood_persists_and_overwrites_one_record(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'data.json'
            actions = Actions(Store(path))
            for value in ('calm', 'happy', ''):
                result = actions.set_daily_mood(value)
                self.assertEqual(result['state']['settings']['daily_mood']['value'], value)
                self.assertEqual(Store(path).settings['daily_mood']['value'], value)
            with self.assertRaises(ActionError):
                actions.set_daily_mood('invalid')

    def test_yesterdays_mood_is_not_shown_today(self):
        with tempfile.TemporaryDirectory() as d:
            actions = Actions(Store(Path(d) / 'data.json'))
            actions.store.settings['daily_mood'] = {'day': '2000-01-01', 'value': 'low'}
            self.assertEqual(actions.state()['settings']['daily_mood'], {})

    def test_recover_restores_hidden_pet_and_clears_old_position(self):
        with tempfile.TemporaryDirectory() as d:
            actions = Actions(Store(Path(d) / 'data.json'))
            actions.pet_move(99999,99999)
            actions.pet_hide()
            actions.pet_recover()
            self.assertFalse(actions.pet_state()['hidden'])
            self.assertIsNone(actions.pet_state()['pos'])
            self.assertTrue(actions.pet_state()['stay_on_top'])
