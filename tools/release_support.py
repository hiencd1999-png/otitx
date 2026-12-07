"""Read-only release planning from an explicit, versioned file allowlist."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import re

PRIVATE_PARTS = {'wifi', 'history', 'reports', 'backups', 'backup', 'baocao-may', '__pycache__', '.git', 'work'}
PRIVATE_NAMES = {'cookies.txt', 'android_info.txt', 'shopee-link.txt'}


def release_plan(root, manifest=None, code_root=None):
    root = Path(root).resolve()
    code_root = Path(code_root).resolve() if code_root else root
    path = Path(manifest) if manifest else root / 'release-inputs.json'
    data = json.loads(path.read_text('utf-8-sig'))
    if data.get('schemaVersion') != 1:
        raise ValueError('Unknown release input schema')
    result = {}
    for group in ('toolFiles', 'romFiles'):
        selected, seen = [], set()
        for relative in data[group]:
            rel = PurePosixPath(relative)
            if not relative or rel.is_absolute() or '..' in rel.parts or ':' in relative or '\\' in relative:
                raise ValueError('Invalid release path: ' + relative)
            if group == 'romFiles' and rel.parts[0] != 'OtisTX-S9-EXP1':
                raise ValueError('ROM inputs must be inside OtisTX-S9-EXP1')
            if relative.casefold() in seen:
                raise ValueError('Duplicate release path: ' + relative)
            seen.add(relative.casefold())
            lower = [part.casefold() for part in rel.parts]
            if PRIVATE_PARTS.intersection(lower) or lower[-1] in PRIVATE_NAMES or re.search(r'\.log(?:\.|$)', lower[-1]):
                raise ValueError('Private or generated input: ' + relative)
            origin = root if rel.parts[0] in ('data', 'apk') else code_root
            source = origin.joinpath(*rel.parts)
            if not source.resolve().is_relative_to(origin) or any(p.is_symlink() or p.is_junction() for p in [source, *source.parents] if p != origin.parent):
                raise ValueError('Linked release input: ' + relative)
            if not source.is_file():
                raise FileNotFoundError('Missing release input: ' + relative)
            if rel.parts[0] == 'apk':
                if len(rel.parts) != 2 or source.suffix.lower() not in ('.apk', '.xapk'):
                    raise ValueError('Only explicitly approved top-level APK/XAPK files may be packaged')
                expected = data['apkSha256'].get(relative)
                with source.open('rb') as stream:
                    actual = hashlib.file_digest(stream, 'sha256').hexdigest()
                if actual != expected:
                    raise ValueError('APK SHA-256 mismatch: ' + relative)
            selected.append((relative, source))
        result[group] = selected
    return result
