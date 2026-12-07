"""Offline regressions for release selection and explicit PC deployment."""
from pathlib import Path
import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from release_support import release_plan
import build_support
spec = importlib.util.spec_from_file_location('deploy_jar', Path(__file__).resolve().parents[1] / 'tools/deploy-jar.py')
deploy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deploy)


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'apk/audit').mkdir(parents=True)
        (self.root / 'apk/app.apk').write_bytes(b'approved fixture')
        (self.root / 'apk/audit/token-jadx.log').write_bytes(b'never package')
        self.manifest = {'schemaVersion': 1, 'toolFiles': ['apk/app.apk'], 'romFiles': [],
                         'apkSha256': {'apk/app.apk': hashlib.sha256(b'approved fixture').hexdigest()}}

    def plan(self):
        (self.root / 'release-inputs.json').write_text(json.dumps(self.manifest))
        return release_plan(self.root)

    def test_unlisted_audit_files_never_enter_release(self):
        self.assertEqual([name for name, _ in self.plan()['toolFiles']], ['apk/app.apk'])

    def test_changed_apk_is_rejected(self):
        (self.root / 'apk/app.apk').write_bytes(b'different app')
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            self.plan()

    def test_private_paths_traversal_and_duplicates_are_rejected(self):
        for paths in (['../cookies.txt'], ['apk/audit/token-jadx.log'], ['apk/app.apk', 'APK/APP.APK']):
            with self.subTest(paths=paths), self.assertRaises(ValueError):
                self.manifest['toolFiles'] = paths
                self.plan()

    def test_missing_input_is_reported_before_packaging(self):
        self.manifest['toolFiles'] = ['apk/missing.apk']
        with self.assertRaises(FileNotFoundError):
            self.plan()

    def test_source_scripts_and_external_runtime_are_combined_explicitly(self):
        code = self.root / 'source'; local = self.root / 'local'
        (code / 'tools').mkdir(parents=True)
        (local / 'data/app').mkdir(parents=True)
        (code / 'tools/launcher.ps1').write_bytes(b'script fixture')
        (local / 'data/app/app.jar').write_bytes(b'payload fixture')
        manifest = code / 'release-inputs.json'
        manifest.write_text(json.dumps({'schemaVersion': 1, 'toolFiles': ['tools/launcher.ps1', 'data/app/app.jar'], 'romFiles': [], 'apkSha256': {}}))
        plan = release_plan(local, manifest, code_root=code)
        self.assertEqual([path for _, path in plan['toolFiles']], [code / 'tools/launcher.ps1', local / 'data/app/app.jar'])


class DeployTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.output = self.root / 'tools/change-fix/dist'
        self.output.mkdir(parents=True)
        self.runtime = self.root / 'runtime'
        self.app = self.runtime / 'data/app/OtisTX-changer.jar'
        self.app.parent.mkdir(parents=True)
        self.app.write_bytes(b'old fixture')
        self.artifact = self.output / 'new.jar'
        with zipfile.ZipFile(self.artifact, 'w') as archive:
            archive.writestr('fixture.txt', b'new fixture')
        self.report = self.output / 'BUILD.json'
        self.report.write_text(json.dumps({'jarArtifact': str(self.artifact), 'sourceSha256': deploy.digest(self.app),
                                          'jarSha256': deploy.digest(self.artifact), 'deployed': False}))
        self.manifest = self.runtime / 'SHA256SUMS.json'
        self.manifest.write_text(json.dumps({'pcJarSha256': deploy.digest(self.app), 'files': [
            {'path': 'data/app/OtisTX-changer.jar', 'bytes': self.app.stat().st_size, 'sha256': deploy.digest(self.app)}]}))
        self.before = (self.app.read_bytes(), self.manifest.read_bytes(), self.report.read_bytes())
        self.root_patch = patch.object(deploy, 'ROOT', self.root)
        self.root_patch.start()
        self.addCleanup(self.root_patch.stop)

    def unchanged(self):
        self.assertEqual(self.before, (self.app.read_bytes(), self.manifest.read_bytes(), self.report.read_bytes()))

    def test_preview_has_no_writes_or_process_calls(self):
        with patch.object(deploy.subprocess, 'check_output', side_effect=AssertionError('unexpected process call')):
            self.assertFalse(deploy.deploy(self.report, self.runtime)['apply'])
        self.unchanged()
        self.assertFalse((self.app.parent / 'backups').exists())

    def test_corrupt_artifact_preserves_runtime(self):
        self.artifact.write_bytes(b'corrupt')
        with self.assertRaises(ValueError):
            deploy.deploy(self.report, self.runtime, True)
        self.unchanged()

    def test_wrong_baseline_is_rejected(self):
        self.app.write_bytes(b'unrecognized runtime')
        before = self.app.read_bytes()
        with self.assertRaisesRegex(ValueError, 'baseline mismatch'):
            deploy.deploy(self.report, self.runtime, True)
        self.assertEqual(self.app.read_bytes(), before)
        self.assertEqual(self.manifest.read_bytes(), self.before[1])

    def test_running_tool_blocks_deployment(self):
        with patch.object(deploy.subprocess, 'check_output', return_value='1'), self.assertRaises(RuntimeError):
            deploy.deploy(self.report, self.runtime, True)
        self.unchanged()

    def test_explicit_deployment_verifies_backup_and_updates_manifest(self):
        with patch.object(deploy.subprocess, 'check_output', return_value='0'):
            deploy.deploy(self.report, self.runtime, True)
        self.assertEqual(self.app.read_bytes(), self.artifact.read_bytes())
        self.assertTrue(json.loads(self.report.read_text())['deployed'])
        self.assertEqual(json.loads(self.manifest.read_text())['pcJarSha256'], deploy.digest(self.app))
        backups = list((self.app.parent / 'backups').glob('*.jar'))
        self.assertEqual([p.read_bytes() for p in backups], [self.before[0]])

    def test_manifest_failure_rolls_runtime_back(self):
        real_write = deploy.atomic_write
        def fail_manifest(path, data):
            if path == self.manifest and data != self.before[1]:
                raise OSError('simulated disk failure')
            real_write(path, data)
        with patch.object(deploy.subprocess, 'check_output', return_value='0'), patch.object(deploy, 'atomic_write', side_effect=fail_manifest), self.assertRaises(OSError):
            deploy.deploy(self.report, self.runtime, True)
        self.unchanged()


class DependencyTests(unittest.TestCase):
    def test_tampered_or_missing_dependency_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            file = root / 'example.jar'
            file.write_bytes(b'reviewed fixture')
            (root / 'lock.json').write_text(json.dumps({'files': {'example.jar': {'sha256': build_support.digest(file)}}}))
            with patch.object(build_support, 'DEPENDENCIES', root):
                self.assertEqual(build_support.dependency('example.jar'), file)
                file.write_bytes(b'tampered')
                with self.assertRaises(RuntimeError):
                    build_support.dependency('example.jar')
                file.unlink()
                with self.assertRaises(RuntimeError):
                    build_support.dependency('example.jar')


if __name__ == '__main__':
    unittest.main()
