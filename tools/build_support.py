"""Shared local build configuration. Importing this module never deploys anything."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
from runtime_support import runtime_root

ROOT = Path(__file__).resolve().parent.parent
DEPENDENCIES = ROOT / 'dependencies'


def digest(path):
    with Path(path).open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def config():
    path = DEPENDENCIES / 'local.json'
    return json.loads(path.read_text('utf-8-sig')) if path.exists() else {}


def java_bin():
    home = os.environ.get('JAVA_HOME') or config().get('javaHome')
    if home:
        return Path(home) / 'bin'
    executable = shutil.which('javac')
    if executable:
        return Path(executable).resolve().parent
    raise RuntimeError('Set JAVA_HOME to a JDK, or configure dependencies/local.json (javaHome).')


def java_tool(name):
    path = java_bin() / (name + ('.exe' if os.name == 'nt' else ''))
    if not path.is_file():
        raise RuntimeError('JDK tool missing: ' + str(path))
    return path


def dependency(relative):
    """Resolve and verify a dependency against the checked-in SHA-256 lock."""
    lock = json.loads((DEPENDENCIES / 'lock.json').read_text('utf-8'))
    if relative not in lock['files']:
        raise ValueError('Unregistered dependency: ' + relative)
    path = DEPENDENCIES / relative
    if not path.is_file() or digest(path) != lock['files'][relative]['sha256']:
        raise RuntimeError('Missing or changed dependency: ' + relative + '. Run dependencies/import-local.py.')
    return path


def runtime_libs():
    lock = json.loads((DEPENDENCIES / 'lock.json').read_text('utf-8'))
    for name in lock['files']:
        if name.startswith('runtime-lib/'):
            dependency(name)
    return DEPENDENCIES / 'runtime-lib' / '*'


def build_tools():
    lock = json.loads((DEPENDENCIES / 'lock.json').read_text('utf-8'))
    for name in lock['files']:
        if name.startswith('build-tools/'):
            dependency(name)
    return DEPENDENCIES / 'build-tools'


def source_jar(default):
    if not Path(default).exists():
        default = runtime_root() / 'data/app/OtisTX-changer.jar'
    parser = argparse.ArgumentParser(description='Build and test only; deploy separately.')
    parser.add_argument('--source', type=Path, default=default, help='Exact pre-patch baseline JAR')
    return parser.parse_args().source.resolve()
