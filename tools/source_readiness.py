"""Report actual source coverage; binary bytecode is never counted as Java source."""
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parent.parent


def declared_types(root):
    found = set()
    for path in Path(root).rglob('*.java'):
        if {'work', 'dist', 'build', 'dependencies', '.git'}.intersection(path.parts):
            continue
        text = path.read_text('utf-8-sig', errors='replace')
        package = re.search(r'(?m)^\s*package\s+([\w.]+)\s*;', text)
        if package:
            for name in re.findall(r'\b(?:class|interface|enum)\s+(\w+)', text):
                found.add(package.group(1).replace('.', '/') + '/' + name)
    return found


def readiness(root=ROOT):
    root = Path(root)
    requirements = json.loads((root / 'build-targets.json').read_text('utf-8'))
    types = declared_types(root)
    missing = sorted(set(requirements['desktop']['requiredTypes']) - types)
    return {
        'core': {'sourceBuild': True, 'command': 'python build.py --target core --fetch-deps'},
        'desktop': {'sourceBuild': False, 'requiredTypes': len(requirements['desktop']['requiredTypes']),
                    'missingTypeDeclarations': missing,
                    'reason': 'Original desktop sources and their build recipe are not present; legacy builders modify binary inputs.'},
        'rom': {'sourceBuild': False, 'missingInputs': requirements['rom']['missingInputs'],
                'reason': 'Installer scripts and framework patches do not constitute the complete ROM source tree.'},
    }
