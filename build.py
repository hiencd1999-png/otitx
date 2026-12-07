"""Source-only build entry point. It never reads a runtime or a pre-patched application JAR."""
from pathlib import Path
import argparse
import importlib.util
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'tools'))
from source_readiness import readiness
from build_support import java_tool


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', choices=['core', 'desktop', 'rom', 'all'], default='all')
    parser.add_argument('--fetch-deps', action='store_true', help='Download missing pinned core dependencies from official hosts')
    parser.add_argument('--status', action='store_true', help='Report source readiness without downloads or compilation')
    args = parser.parse_args(argv)
    state = readiness(ROOT)
    if args.status:
        print(json.dumps(state, ensure_ascii=False, indent=2))
        return
    blocked = [name for name in (['core', 'desktop', 'rom'] if args.target == 'all' else [args.target]) if not state[name]['sourceBuild']]
    if blocked:
        print(json.dumps({name: state[name] for name in blocked}, ensure_ascii=False, indent=2))
        raise SystemExit('Cannot build these targets from source: ' + ', '.join(blocked) + '. See docs/SOURCE-BUILD.md. No binary fallback was used.')
    java_tool('javac')
    java_tool('java')
    spec = importlib.util.spec_from_file_location('dependency_bootstrap', ROOT / 'dependencies/bootstrap.py')
    bootstrap = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bootstrap)
    bootstrap.bootstrap('core', root=ROOT / 'dependencies', offline=not args.fetch_deps)
    subprocess.run([sys.executable, str(ROOT / 'platform/profile-core/build.py')], check=True, cwd=ROOT)
    print('Built Profile Core from source; this artifact is a development library, not the desktop application or a flashable ROM.')


if __name__ == '__main__':
    main()
