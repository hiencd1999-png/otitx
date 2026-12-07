"""Compatibility entry point for the separate ROM and tool packages."""
from pathlib import Path
import runpy

if __name__ == '__main__':
    runpy.run_path(str(Path(__file__).with_name('package-split-release.py')), run_name='__main__')
