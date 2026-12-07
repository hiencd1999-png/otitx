"""Import reviewed dependencies from explicit local paths; never download or run them."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import tempfile

HERE = Path(__file__).resolve().parent


def sha(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime-root', type=Path, required=True, help='Extracted Tool package or local OtisTX root')
    parser.add_argument('--build-tools', type=Path, help='Existing ASM/smali/Android build tools directory')
    parser.add_argument('--android-jar', type=Path, help='Reviewed Android API 35 android.jar')
    parser.add_argument('--java-home', type=Path, help='JDK home, stored only in ignored local.json')
    parser.add_argument('--group', choices=['all', 'core'], default='all')
    args = parser.parse_args()
    lock = json.loads((HERE / 'lock.json').read_text('utf-8'))
    planned = []
    for relative, entry in lock['files'].items():
        if args.group == 'core' and relative not in ('runtime-lib/gson-2.10.1.jar', 'android-sdk/platforms/android-35/android.jar'):
            continue
        rel = Path(relative)
        if rel.is_absolute() or '..' in rel.parts or ':' in relative or '\\' in relative:
            raise ValueError('Invalid dependency destination')
        if entry['origin'] == 'runtime-lib':
            source = args.runtime_root / 'data/lib' / rel.name
        elif entry['origin'] == 'build-tools':
            if not args.build_tools:
                parser.error('--build-tools is required for all dependencies')
            source = args.build_tools / Path(*rel.parts[1:])
        else:
            if not args.android_jar:
                parser.error('--android-jar is required')
            source = args.android_jar
        if not source.is_file() or sha(source) != entry['sha256']:
            raise RuntimeError('Dependency missing or SHA-256 mismatch: ' + relative)
        target = HERE / rel
        if not target.resolve().is_relative_to(HERE.resolve()):
            raise ValueError('Dependency path escapes destination')
        planned.append((source, target))
    # Validate the complete selected group before making changes.
    for source, target in planned:
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as stream:
            temp = Path(stream.name)
        try:
            shutil.copyfile(source, temp)
            if sha(temp) != lock['files'][target.relative_to(HERE).as_posix()]['sha256']:
                raise RuntimeError('Dependency changed while copying: ' + str(source))
            os.replace(temp, target)
        finally:
            temp.unlink(missing_ok=True)
    if args.java_home:
        (HERE / 'local.json').write_text(json.dumps({'javaHome': str(args.java_home.resolve())}, indent=2) + '\n', encoding='utf-8')
    print(f'Imported and verified {len(planned)} dependencies ({args.group}).')


if __name__ == '__main__':
    main()
