"""Locate local runtime/state without putting private files in a source checkout."""
from pathlib import Path
import json
import os

CODE_ROOT = Path(__file__).resolve().parent.parent


def runtime_root(code_root=CODE_ROOT):
    code_root = Path(code_root).resolve()
    configured = os.environ.get('OTISTX_RUNTIME_ROOT')
    config = code_root / 'runtime.local.json'
    if not configured and config.is_file():
        configured = json.loads(config.read_text('utf-8-sig'))['runtimeRoot']
    if configured:
        result = Path(configured).resolve()
        if result == code_root or result.is_relative_to(code_root):
            raise ValueError('Configured runtime must be outside the source checkout.')
        return result
    # Extracted portable releases keep their existing layout. Fresh source clones
    # use a separate user directory and never create data/ inside the checkout.
    if (code_root / 'data/app/OtisTX-changer.jar').is_file():
        return code_root
    base = os.environ.get('LOCALAPPDATA')
    if not base:
        base = Path.home() / '.local/share'
    return Path(base) / 'OtisTX'


def archived_input(relative, code_root=CODE_ROOT):
    code_root = Path(code_root).resolve()
    path = code_root / relative
    return path if path.exists() else runtime_root(code_root) / 'legacy-builds' / relative
