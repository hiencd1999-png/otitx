"""Explicit consent and serial selection for live checks; no device calls on import."""
from pathlib import Path
from dataclasses import dataclass
import argparse
import json
import re
from runtime_support import CODE_ROOT, runtime_root

CASES = {
    'contacts-reset': ('Replace the entire Android address book with synthetic contacts', True, True),
    'contacts-labels': ('Install the contacts helper and normalize owned phone labels', True, False),
    'observe-launch': ('Launch the selected app and collect local diagnostics', True, False),
    'measure-profile': ('Install, run and remove the local measurement probe', True, False),
    'view-inspect': ('Read display diagnostics and capture a screenshot', False, False),
    'view-record': ('Start temporary scrcpy servers and record display streams', True, False),
}


@dataclass(frozen=True)
class DeviceContext:
    case: str
    serial: str
    runtime: Path

    @property
    def adb(self):
        return self.runtime / 'data/adb/adb.exe'

    @property
    def output(self):
        return self.runtime / 'reports/device-tests' / self.case


def authorize(case, serial=None, run=False, allow_changes=False, allow_reset=False, runtime=None):
    description, changes, resets = CASES[case]
    plan = {'check': case, 'description': description, 'serial': serial, 'run': run,
            'requiresDeviceChanges': changes, 'replacesAllContacts': resets}
    if not run:
        print(json.dumps(plan, indent=2))
        return None
    if not serial or not re.fullmatch(r'[A-Za-z0-9_.:-]+', serial):
        raise ValueError('Select an explicit valid --serial; automatic device selection is disabled.')
    if changes and not allow_changes:
        raise ValueError('This check changes the device; add --allow-device-changes after reviewing its description.')
    if resets and not allow_reset:
        raise ValueError('This check replaces ALL contacts; --allow-contact-reset is required.')
    target = Path(runtime).resolve() if runtime else runtime_root()
    if target == CODE_ROOT or target.is_relative_to(CODE_ROOT):
        raise ValueError('Device reports must be outside the source checkout.')
    return DeviceContext(case, serial, target)


def context(case, argv=None):
    parser = argparse.ArgumentParser(description=CASES[case][0])
    parser.add_argument('--serial')
    parser.add_argument('--run', action='store_true')
    parser.add_argument('--allow-device-changes', action='store_true')
    parser.add_argument('--allow-contact-reset', action='store_true')
    parser.add_argument('--runtime-root', type=Path)
    args = parser.parse_args(argv)
    return authorize(case, args.serial, args.run, args.allow_device_changes, args.allow_contact_reset, args.runtime_root)
