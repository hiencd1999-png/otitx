"""Offline checks only: never authorize or execute a real device operation."""
from pathlib import Path
import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import device_support
import runtime_support


def load(relative):
    spec = importlib.util.spec_from_file_location('isolated_' + Path(relative).stem, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DeviceBoundaryTests(unittest.TestCase):
    def test_all_cases_preview_without_commands_or_writes(self):
        with patch.object(subprocess, 'run', side_effect=AssertionError('device command')), patch.object(Path, 'mkdir', side_effect=AssertionError('filesystem write')), contextlib.redirect_stdout(io.StringIO()):
            for case in device_support.CASES:
                self.assertIsNone(device_support.authorize(case))

    def test_explicit_serial_and_contact_reset_consent_are_required(self):
        for kwargs in ({'run': True}, {'run': True, 'serial': 'fixture'},
                       {'run': True, 'serial': 'fixture', 'allow_changes': True}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                device_support.authorize('contacts-reset', **kwargs)
        with tempfile.TemporaryDirectory() as directory:
            ctx = device_support.authorize('contacts-reset', 'fixture', True, True, True, Path(directory))
            self.assertEqual(ctx.serial, 'fixture')
            self.assertFalse(ctx.output.exists())

    def test_invalid_serial_is_rejected_before_subprocess(self):
        with patch.object(subprocess, 'run', side_effect=AssertionError('device command')):
            for serial in ('', 'device;other', 'device with spaces'):
                with self.assertRaises(ValueError):
                    device_support.authorize('view-inspect', serial, True)

    def test_live_check_imports_have_no_device_or_report_side_effects(self):
        files = ['tests/device/contacts_reset.py', 'tests/device/contacts_labels.py',
                 'tests/device/observe_launch.py', 'tests/device/view_inspect.py',
                 'tests/device/view_record.py', 'tools/shopee-audit/measure_profile.py',
                 'tools/random-contacts/test_device.py', 'tools/random-contacts/migrate_labels.py',
                 'tools/Inspect-View.py', 'tools/Compare-ViewEncoders.py']
        with patch.object(subprocess, 'run', side_effect=AssertionError('device command')), patch.object(subprocess, 'Popen', side_effect=AssertionError('device process')), patch.object(Path, 'mkdir', side_effect=AssertionError('report directory')):
            for relative in files:
                with self.subTest(file=relative):
                    load(relative)

    def test_runner_preview_and_missing_consent_never_dispatch(self):
        runner = load('tests/device/run-device.py')
        with patch.object(subprocess, 'run', side_effect=AssertionError('device dispatch')), contextlib.redirect_stdout(io.StringIO()):
            runner.main(['contacts-reset'])
            with self.assertRaises(ValueError):
                runner.main(['contacts-reset', '--serial', 'fixture', '--run'])


class RuntimePathTests(unittest.TestCase):
    def test_configured_external_runtime_and_reject_nested_runtime(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {}, clear=True):
            base = Path(directory)
            code = base / 'source'; code.mkdir()
            outside = base / 'local'
            config = code / 'runtime.local.json'
            config.write_text(json.dumps({'runtimeRoot': str(outside)}))
            self.assertEqual(runtime_support.runtime_root(code), outside)
            config.write_text(json.dumps({'runtimeRoot': str(code / 'data')}))
            with self.assertRaises(ValueError):
                runtime_support.runtime_root(code)

    def test_fresh_checkout_does_not_create_private_directories(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {'LOCALAPPDATA': str(Path(directory).parent / 'fixture-user-local')}, clear=True):
            code = Path(directory)
            result = runtime_support.runtime_root(code)
            self.assertFalse(result.is_relative_to(code))
            self.assertEqual(list(code.iterdir()), [])


class MigrationTests(unittest.TestCase):
    @unittest.skipUnless(os.name == 'nt' and shutil.which('pwsh'), 'Windows PowerShell fixture test')
    def test_move_verify_and_launcher_paths_with_fixture_data(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory); code = base / 'source'; local = base / 'local'
            (code / 'tools').mkdir(parents=True)
            for name in ('RuntimePaths.ps1', 'Start-OtisTX-changer.ps1'):
                shutil.copyfile(ROOT / 'tools' / name, code / 'tools' / name)
            files = {'data/app/OtisTX-changer.jar': b'jar fixture', 'data/extended/wifi/fixture.json': b'private fixture',
                     'backup/remove/fixture': b'backup fixture', 'cookies.txt': b'cookie fixture',
                     'data/natives/x64/cryptoutils64.dll': b'fixture', 'data/natives/x64/libcrypto-3-x64.dll': b'fixture',
                     'data/natives/x64/libwinpthread-1.dll': b'fixture'}
            for name, value in files.items():
                file = code / name; file.parent.mkdir(parents=True, exist_ok=True); file.write_bytes(value)
            (code / 'SHA256SUMS.json').write_text('{}')
            command = [shutil.which('pwsh'), '-NoProfile', '-File', str(ROOT / 'tools/Migrate-LocalData.ps1'),
                       '-CodeRoot', str(code), '-RuntimeRoot', str(local)]
            preview = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(preview.returncode, 0, preview.stderr)
            self.assertFalse(local.exists())
            applied = subprocess.run(command + ['-Apply'], capture_output=True, text=True)
            self.assertEqual(applied.returncode, 0, applied.stderr)
            for name, value in files.items():
                self.assertEqual((local / name).read_bytes(), value)
                self.assertFalse((code / name).exists())
            self.assertEqual(json.loads((local / 'migration.json').read_text('utf-8-sig'))['status'], 'verified')
            java = local / 'runtime/java/bin/java.exe'; java.parent.mkdir(parents=True); java.write_bytes(b'fixture')
            verified = subprocess.run([shutil.which('pwsh'), '-NoProfile', '-File', str(code / 'tools/Start-OtisTX-changer.ps1'), '-VerifyOnly'], capture_output=True, text=True)
            self.assertEqual(verified.returncode, 0, verified.stderr)
            self.assertIn(str(local), verified.stdout)
            self.assertFalse((code / 'data').exists())


if __name__ == '__main__':
    unittest.main()
