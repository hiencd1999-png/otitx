"""Preview by default. Live checks require --run and an explicit serial."""
from pathlib import Path
import argparse
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from device_support import CASES, authorize

CHECKS = {'contacts-reset': 'tests/device/contacts_reset.py',
          'contacts-labels': 'tests/device/contacts_labels.py',
          'observe-launch': 'tests/device/observe_launch.py',
          'measure-profile': 'tools/shopee-audit/measure_profile.py',
          'view-inspect': 'tests/device/view_inspect.py',
          'view-record': 'tests/device/view_record.py'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('check', choices=CHECKS)
    parser.add_argument('--serial')
    parser.add_argument('--run', action='store_true')
    parser.add_argument('--allow-device-changes', action='store_true')
    parser.add_argument('--allow-contact-reset', action='store_true')
    parser.add_argument('--runtime-root', type=Path)
    args = parser.parse_args(argv)
    ctx = authorize(args.check, args.serial, args.run, args.allow_device_changes, args.allow_contact_reset, args.runtime_root)
    if ctx is None:
        return
    command = [sys.executable, str(ROOT / CHECKS[args.check]), '--serial', ctx.serial,
               '--runtime-root', str(ctx.runtime), '--run']
    if args.allow_device_changes:
        command.append('--allow-device-changes')
    if args.allow_contact_reset:
        command.append('--allow-contact-reset')
    subprocess.run(command, check=True)


if __name__ == '__main__':
    main()
