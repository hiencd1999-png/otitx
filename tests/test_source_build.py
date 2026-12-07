"""Offline regressions for dependency verification and source-only build gating."""
from pathlib import Path
import contextlib
import hashlib
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from source_readiness import readiness


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SourceBuildTests(unittest.TestCase):
    def test_desktop_and_rom_do_not_silently_fall_back_to_binary(self):
        builder = load('source_builder', ROOT / 'build.py')
        with patch.object(subprocess, 'run', side_effect=AssertionError('unexpected build/deploy process')), contextlib.redirect_stdout(io.StringIO()):
            for target in ('desktop', 'rom', 'all'):
                with self.subTest(target=target), self.assertRaises(SystemExit):
                    builder.main(['--target', target])

    def test_readiness_identifies_missing_desktop_entry_source(self):
        state = readiness(ROOT)
        self.assertTrue(state['core']['sourceBuild'])
        self.assertIn('com/example/fxproject/HelloApplication', state['desktop']['missingTypeDeclarations'])

    def test_bootstrap_validates_download_before_replacing_existing_file(self):
        module = load('bootstrap_test', ROOT / 'dependencies/bootstrap.py')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            expected = b'expected dependency'
            target = root / 'core/example.jar'; target.parent.mkdir()
            target.write_bytes(b'previous corrupt dependency')
            lock = {'files': {'core/example.jar': {'bytes': len(expected), 'sha256': hashlib.sha256(expected).hexdigest()}},
                    'bootstrapGroups': {'core': {'core/example.jar': {'url': 'https://repo.maven.apache.org/example.jar'}}}}
            (root / 'lock.json').write_text(json.dumps(lock))
            def wrong_download(url, path):
                path.write_bytes(b'wrong')
            with patch.object(module, 'download', side_effect=wrong_download), self.assertRaises(ValueError):
                module.bootstrap(root=root)
            self.assertEqual(target.read_bytes(), b'previous corrupt dependency')
            with patch.object(module, 'download', side_effect=AssertionError('offline download')), self.assertRaises(RuntimeError):
                module.bootstrap(root=root, offline=True)
            def valid_download(url, path):
                path.write_bytes(expected)
            with patch.object(module, 'download', side_effect=valid_download):
                module.bootstrap(root=root)
            self.assertEqual(target.read_bytes(), expected)

    def test_sdk_extracts_only_the_unique_verified_jar(self):
        module = load('sdk_bootstrap_test', ROOT / 'dependencies/bootstrap.py')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); expected = b'sdk fixture'
            relative = 'sdk/android.jar'
            (root / 'lock.json').write_text(json.dumps({'files': {relative: {'bytes': len(expected), 'sha256': hashlib.sha256(expected).hexdigest()}},
                'bootstrapGroups': {'core': {relative: {'url': 'https://dl.google.com/sdk.zip', 'memberSuffix': '/android.jar'}}}}))
            def archive(url, path):
                with zipfile.ZipFile(path, 'w') as z:
                    z.writestr('platform/android.jar', expected)
                    z.writestr('../unexpected.txt', b'never extract this')
            with patch.object(module, 'download', side_effect=archive):
                module.bootstrap(root=root)
            self.assertEqual((root / relative).read_bytes(), expected)
            self.assertFalse((root.parent / 'unexpected.txt').exists())


if __name__ == '__main__':
    unittest.main()
