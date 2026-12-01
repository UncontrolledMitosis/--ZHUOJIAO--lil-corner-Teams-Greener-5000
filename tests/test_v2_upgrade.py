import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from core.v2_instance import V2Instance, BUILD


class UpgradeTests(unittest.TestCase):
    def test_legacy_process_is_detected_before_opening_new_store(self):
        with tempfile.TemporaryDirectory() as d:
            guard=V2Instance(Path(d)/'lock',Path(d)/'new')
            guard.lock_path.write_text(json.dumps({'pid':123,'time':1}),encoding='utf-8')
            with patch('core.v2_instance._pid_alive',return_value=True):
                self.assertTrue(guard.previous_build_running())

    def test_same_build_different_folder_is_not_silently_reused(self):
        with tempfile.TemporaryDirectory() as d:
            guard=V2Instance(Path(d)/'lock',Path(d)/'new')
            guard.lock_path.write_text(json.dumps({'pid':123,'build':BUILD,'root':'old'}),encoding='utf-8')
            with patch('core.v2_instance._pid_alive',return_value=True):
                self.assertTrue(guard.previous_build_running())
            guard._write()
            with patch('core.v2_instance._pid_alive',return_value=True):
                self.assertFalse(guard.previous_build_running())

    def test_dead_legacy_process_does_not_block(self):
        with tempfile.TemporaryDirectory() as d:
            guard=V2Instance(Path(d)/'lock',Path(d)/'new')
            guard.lock_path.write_text(json.dumps({'pid':123}),encoding='utf-8')
            with patch('core.v2_instance._pid_alive',return_value=False):
                self.assertFalse(guard.previous_build_running())
