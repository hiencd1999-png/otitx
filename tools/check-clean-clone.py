"""Clone committed source into an empty directory and verify a source-only core build."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--java-home', type=Path, help='Installed JDK 11 prerequisite')
    parser.add_argument('--fetch-deps', action='store_true', required=True, help='Permit official pinned dependency downloads')
    args = parser.parse_args()
    output = ROOT / 'build'
    output.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='clean-clone-', dir=output) as temporary:
        clone = Path(temporary) / 'source'
        subprocess.run(['git', 'clone', '--no-local', '--quiet', str(ROOT), str(clone)], check=True)
        forbidden = ['runtime.local.json', 'dependencies/local.json', 'dependencies/runtime-lib',
                     'dependencies/android-sdk', 'data/app/OtisTX-changer.jar', 'platform/profile-core/work',
                     'platform/profile-core/dist']
        for relative in forbidden:
            if (clone / relative).exists():
                raise RuntimeError('Fresh clone unexpectedly contains local build/runtime state: ' + relative)
        env = os.environ.copy()
        env.pop('OTISTX_RUNTIME_ROOT', None)
        env['PYTHONUTF8'] = '1'
        if args.java_home:
            env['JAVA_HOME'] = str(args.java_home.resolve())
        subprocess.run([sys.executable, str(clone / 'build.py'), '--target', 'core', '--fetch-deps'], check=True, cwd=clone, env=env)
        jar = clone / 'platform/profile-core/dist/otistx-profile-core.jar'
        first = hashlib.sha256(jar.read_bytes()).hexdigest()
        # Rebuild from a new empty work/output tree using only the now-verified dependencies.
        for relative in ('platform/profile-core/work', 'platform/profile-core/dist'):
            target = (clone / relative).resolve()
            if not target.is_relative_to(clone.resolve()):
                raise RuntimeError('Unsafe temporary build cleanup target')
            shutil.rmtree(target)
        subprocess.run([sys.executable, str(clone / 'build.py'), '--target', 'core'], check=True, cwd=clone, env=env)
        second = hashlib.sha256(jar.read_bytes()).hexdigest()
        if first != second:
            raise RuntimeError('Rebuilt library differs despite identical source and dependencies.')
        report = {'target': 'core', 'freshClone': True, 'usedRuntimeOrApplicationJar': False,
                  'downloadedDependencies': True, 'repeatBuildSha256Matches': True, 'jarSha256': second,
                  'desktopOrRomBuilt': False}
        (output / 'CLEAN-CLONE.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
