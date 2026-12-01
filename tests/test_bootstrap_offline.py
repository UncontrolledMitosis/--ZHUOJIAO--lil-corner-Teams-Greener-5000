import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import zipfile
import bootstrap


class OfflineRuntimeTests(unittest.TestCase):
    def test_cache_uses_matching_wheel_and_refreshes_content(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            wheels = root / 'wheels'
            wheels.mkdir()
            name = 'cffi-1-cp314-cp314-win_amd64.whl'
            def write(value):
                with zipfile.ZipFile(wheels/name, 'w') as z:
                    z.writestr('marker.txt', value)
            write('first')
            with patch.object(bootstrap, 'WHEELS', wheels), patch.object(bootstrap.sys, 'version_info', (3,14)), patch.object(bootstrap.sys, 'maxsize', 2**63), patch.object(bootstrap.platform, 'architecture', return_value=('64bit','')), patch.object(bootstrap, 'local_runtime_dir', return_value=root/'cache'):
                first = bootstrap.prepare_runtime()
                self.assertEqual((first/'marker.txt').read_text(), 'first')
                self.assertEqual(first, bootstrap.prepare_runtime())
                write('second')
                second = bootstrap.prepare_runtime()
                self.assertNotEqual(first, second)
                self.assertEqual((second/'marker.txt').read_text(), 'second')

    def test_unsupported_abi_rejected_before_import(self):
        with tempfile.TemporaryDirectory() as d, patch.object(bootstrap, 'WHEELS', Path(d)):
            with self.assertRaisesRegex(RuntimeError, 'Offline dependency files missing'):
                bootstrap.prepare_runtime()

    def test_shipped_wheels_prepare_python312_without_network(self):
        with tempfile.TemporaryDirectory() as d, patch.object(bootstrap.sys, 'version_info', (3,12)), patch.object(bootstrap.sys, 'maxsize', 2**63), patch.object(bootstrap.platform, 'architecture', return_value=('64bit','')), patch.object(bootstrap, 'local_runtime_dir', return_value=Path(d)):
            runtime = bootstrap.prepare_runtime()
            self.assertTrue((runtime/'_cffi_backend.cp312-win_amd64.pyd').is_file())
            self.assertFalse((runtime/'_cffi_backend.cp314-win_amd64.pyd').exists())
            self.assertTrue((runtime/'pythonnet/runtime/Python.Runtime.dll').is_file())
            self.assertTrue((runtime/'webview/__init__.py').is_file())

    def test_failed_check_has_nonzero_exit(self):
        with patch.object(bootstrap, 'ensure_vendor', return_value=False), patch.object(bootstrap, 'diagnostics', return_value={}), patch.object(bootstrap, 'print_check', return_value=False):
            self.assertEqual(bootstrap.main(['--check']), 1)
