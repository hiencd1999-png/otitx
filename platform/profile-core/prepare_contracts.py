"""Regenerate reviewed V1 contracts and inventory evidence; no device access or synthetic OEM data."""
from pathlib import Path
import hashlib
import json
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GROUPS = 'identity build os hardware cpu gpu memory storage display identifiers telephony wifi bluetooth network locale timezone system_metadata'.split()


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for b in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def write(folder, name, value):
    folder.mkdir(exist_ok=True)
    (folder / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    contracts = HERE / 'contracts'
    required = ['schema_version', 'profile_id', 'profile_name', 'profile_version', 'created_at', 'updated_at', 'device_template', 'validation_status', 'target', 'data']
    schema = {
        '$schema': 'https://json-schema.org/draft/2020-12/schema',
        '$id': 'urn:otistx:starlte:device-profile:1',
        'title': 'OtisTX starlte API32 Device Profile V1',
        'type': 'object', 'additionalProperties': False, 'required': required,
        'properties': {
            'schema_version': {'const': 1},
            'profile_id': {'type': 'string', 'pattern': '^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$'},
            'profile_name': {'type': 'string', 'minLength': 1, 'maxLength': 128, 'pattern': '\\S'},
            'profile_version': {'type': 'integer', 'minimum': 1, 'maximum': 2147483647},
            'created_at': {'type': 'string', 'format': 'date-time'},
            'updated_at': {'type': 'string', 'format': 'date-time'},
            'device_template': {'type': 'string', 'pattern': '^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}$'},
            'validation_status': {'enum': ['UNVALIDATED', 'VALID', 'INVALID'], 'description': 'Informational on import; runtime always validates against ROM-owned policy.'},
            'target': {'type': 'object', 'additionalProperties': False, 'required': ['device', 'soc', 'architecture', 'rom_api'], 'properties': {
                'device': {'const': 'starlte'}, 'soc': {'const': 'exynos9810'}, 'architecture': {'const': 'arm64'}, 'rom_api': {'const': 32}}},
            'data': {'type': 'object', 'additionalProperties': False, 'required': GROUPS,
                     'properties': {name: {'type': 'object', 'description': 'Empty means no requested override. Every populated override requires a matching trusted template constraint.'} for name in GROUPS}}
        },
        '$comment': 'Runtime also rejects duplicate keys, depth >24, >256KiB UTF-8, invalid timestamp order, unsupported SDK and untrusted/unconstrained overrides. This schema describes the initial API32 product, not every future OtisTX release.'
    }
    schema['properties']['data']['properties']['build'].update({
        'required': ['brand', 'manufacturer', 'model', 'device', 'product', 'fingerprint'],
        'properties': {name: {'type': 'string', 'minLength': 1, 'pattern': '\\S'} for name in ['brand', 'manufacturer', 'model', 'device', 'product', 'fingerprint']}})
    schema['properties']['data']['properties']['os'].update({'required': ['sdk', 'release'], 'properties': {'sdk': {'const': 32}, 'release': {'type': 'string', 'minLength': 1, 'pattern': '\\S'}}})
    write(contracts, 'device-profile.schema.json', schema)

    sources = {}

    def add(prop, source, capability, target, evidence, comparison='EXACT', expected='ACTIVE_PROFILE'):
        sources[prop + '@' + source] = {
            'logical_property': prop, 'source': source, 'layer': source.split('/')[0],
            'capability': capability, 'target_capability': target,
            'integration_status': 'NOT_CONNECTED_TO_NEW_RESOLVER',
            'expected': expected, 'comparison': comparison, 'evidence': evidence,
            'read_permission': 'SOURCE_DEPENDENT; missing access => UNVERIFIED',
            'restart_semantics': 'REBOOT_REQUIRED',
        }

    historic = 'tools/shopee-audit/dist/measurement-20261023-201323/REPORT.md; historical, not current-device acceptance'
    for field in ['brand', 'manufacturer', 'model', 'device', 'product', 'board', 'hardware', 'soc_model', 'soc_manufacturer']:
        add('build.' + field, 'java/Build', 'PARTIAL', 'VIRTUALIZED', historic)
    for field in ['fingerprint', 'build_id', 'display', 'type', 'tags']:
        add('build.' + field, 'java/Build', 'PARTIAL', 'VIRTUALIZED', 'Legacy implementation exists; complete field acceptance pending')
    for source in ['java/SystemProperties', 'native/property', 'system/getprop']:
        for field in ['model', 'board', 'hardware', 'soc_model']:
            add('build.' + field, source, 'PARTIAL' if source != 'native/property' else 'OBSERVE_ONLY', 'VIRTUALIZED' if source.startswith('java') else 'PARTIAL', historic if source != 'native/property' else 'Direct JNI coverage pending')
    for field in ['release', 'sdk', 'security_patch', 'build_type', 'build_tags']:
        add('os.' + field, 'java/BuildVersion', 'OBSERVE_ONLY', 'PARTIAL', 'Must agree with actual ROM capability; no API-level impersonation', expected='ROM_CAPABILITY_AND_PROFILE')
    for source in ['java/libcore', 'native/JNI', 'system/proc_sys']:
        for field in ['architecture', 'supported_abis', 'core_identities', 'max_frequencies_khz']:
            add('cpu.' + field, source, 'PARTIAL' if source == 'java/libcore' else 'OBSERVE_ONLY', 'PARTIAL' if source == 'java/libcore' else 'OBSERVE_ONLY', historic, 'ARRAY_EXACT_OR_DECLARED_RELATION')
    for field in ['vendor', 'renderer', 'version', 'extensions', 'limits']:
        add('gpu.' + field, 'native/OpenGL', 'PARTIAL' if field in {'vendor', 'renderer', 'version'} else 'OBSERVE_ONLY', 'PARTIAL' if field in {'vendor', 'renderer', 'version'} else 'OBSERVE_ONLY', historic, 'EXACT_OR_CAPABILITY_RELATION')
    add('gpu.vulkan', 'native/Vulkan', 'OBSERVE_ONLY', 'OBSERVE_ONLY', 'Vulkan collector and acceptance pending')
    add('memory.total_bytes', 'java/ActivityManager', 'PARTIAL', 'VIRTUALIZED', historic, 'NOMINAL_CAPACITY_EXACT')
    add('memory.total_bytes', 'system/proc_meminfo', 'OBSERVE_ONLY', 'OBSERVE_ONLY', 'Physical memory remains separate', 'REAL_BASELINE_RELATION', 'REAL_BASELINE')
    for field in ['size', 'density_dpi', 'refresh_rate']:
        add('display.' + field, 'framework/Display', 'PARTIAL', 'VIRTUALIZED' if field != 'refresh_rate' else 'PARTIAL', historic, 'ORIENTATION_NORMALIZED_OR_EXACT')
    for field in ['capacity', 'available_bytes']:
        add('storage.' + field, 'system/StatFs', 'OBSERVE_ONLY', 'OBSERVE_ONLY', 'No storage virtualization claim', 'REAL_BASELINE_RELATION', 'REAL_BASELINE')
    for category in ['os_controlled', 'application_scoped', 'network_related', 'telephony_related']:
        add('identifiers.' + category, 'framework/IdentifierAPI', 'OBSERVE_ONLY', 'PARTIAL', 'Identifier scope/permissions and per-field acceptance required', 'SCOPE_AWARE')
    add('identifiers.hardware_backed', 'native/HardwareIdentity', 'UNSUPPORTED', 'UNSUPPORTED', 'No hardware-backed identity virtualization')
    for field in ['operator', 'operator_name', 'country', 'network_type', 'sim_metadata']:
        add('telephony.' + field, 'framework/Telephony', 'PARTIAL', 'PARTIAL', 'Legacy identity has operator metadata; full subscription-aware acceptance pending', 'SUBSCRIPTION_AWARE')
    add('telephony.modem_state', 'system/RIL', 'OBSERVE_ONLY', 'OBSERVE_ONLY', 'Preserve calls/SIM/IMS/mobile data', 'REAL_BASELINE_RELATION', 'REAL_BASELINE')
    for group, fields in {'wifi': ['mac', 'ssid', 'bssid', 'scan'], 'bluetooth': ['name', 'address'], 'network': ['hostname', 'interfaces']}.items():
        for field in fields:
            for source in ['framework/NetworkAPI', 'system/interfaces']:
                add(group + '.' + field, source, 'OBSERVE_ONLY', 'PARTIAL', 'No whole-network identity consistency acceptance', 'SOURCE_AND_PERMISSION_AWARE')
    for prop in ['locale.language', 'locale.country', 'timezone.id']:
        add(prop, 'framework/RegionalSettings', 'OBSERVE_ONLY', 'PARTIAL', 'Regional provider integration pending; travel combinations may warn', 'REGIONAL_RULES')
    for source in ['java/libcore', 'native/uname', 'system/proc_version']:
        add('system_metadata.kernel_release', source, 'PARTIAL' if source == 'java/libcore' else 'OBSERVE_ONLY', 'PARTIAL' if source == 'java/libcore' else 'OBSERVE_ONLY', historic)
    write(contracts, 'capability-matrix.json', {
        'schema_version': 1, 'target_device': 'starlte', 'target_rom_api': 32,
        'status': 'REVIEWED_CONTRACT_NOT_DEVICE_ACCEPTED',
        'default_capability': 'UNSUPPORTED',
        'activation_policy': 'Only ROM-owned trusted template constraints; profile files cannot grant capabilities',
        'resolution_policy': 'Only VIRTUALIZED + DEVICE_VERIFIED sources may override via the new resolver; otherwise delegate to unmodified provider',
        'verdicts': ['PASS', 'MISMATCH', 'UNVERIFIED', 'PARTIAL', 'REAL', 'UNSUPPORTED'],
        'severities': ['INFO', 'WARNING', 'ERROR', 'CRITICAL'],
        'score_policy': 'Show measured coverage separately; REAL/UNSUPPORTED are not virtualized PASS; required-source mismatch blocks acceptance',
        'sources': sources,
    })
    write(contracts, 'starlte-baseline.pending.json', {
        'schema_version': 1, 'device': 'starlte', 'rom_api': 32,
        'verified_real_mode': False, 'templates': {},
        'status': 'PENDING_UNMODIFIED_DEVICE_MEASUREMENT',
        'required_sources': ['Build', 'CPU', 'ABI', 'GPU/OpenGL', 'GPU/Vulkan', 'RAM', 'display', 'kernel', '/proc', '/sys', 'network', 'telephony_capabilities', 'sensors'],
        'required_provenance': ['boot_id', 'rom_sha256', 'runtime_hashes', 'probe_sha256', 'captured_at', 'real_mode_verification', 'command_exit_status'],
        'note': 'No OEM values fabricated. Existing dumps under virtualized profiles are not promoted to real baseline.',
    })
    jar = ROOT / 'data/app/OtisTX-changer.jar'
    rom = ROOT / 'OtisTX-S9-EXP1/BoCai/RomInstall/OtisTX.zip'
    with zipfile.ZipFile(rom) as z:
        entries = [name for name in z.namelist() if any(s in name for s in ('framework.jar', 'services.jar', 'libpchanger_', 'PchangerExtra.properties'))]
    candidates = []
    for candidate in [ROOT, ROOT / 'research/android-override-a10', Path('D:/[12]-Pchanger-S9-4.4')]:
        candidates.append({'root': str(candidate), 'exists': candidate.exists(), 'markers': {
            marker: (candidate / marker).exists() for marker in ['.repo/manifest.xml', 'build/envsetup.sh', 'frameworks/base/services', 'device/samsung/starlte', 'vendor/samsung', 'kernel/samsung']}})
    write(contracts, 'rom-baseline-inventory.json', {
        'schema_version': 1, 'target_device': 'starlte', 'target_soc': 'exynos9810', 'target_rom_api': 32,
        'source_tree_status': 'NOT_ESTABLISHED',
        'candidate_root_checks': candidates,
        'missing_build_inputs': ['Pinned ROM repo manifest', 'starlte device tree', 'matching vendor tree', 'matching kernel tree', 'framework/runtime modification sources', 'toolchain/build recipe'],
        'reference_repo': {'path': 'research/android-override-a10', 'purpose': 'REFERENCE_ONLY_NOT_STArLTE_API32_SOURCE_TREE'},
        'legacy_jar': {'path': str(jar.relative_to(ROOT)), 'sha256': sha(jar)},
        'packaged_rom': {'path': str(rom.relative_to(ROOT)), 'sha256': sha(rom), 'relevant_entries': entries},
        'device_boot_acceptance': 'NOT_RUN', 'full_rom_build': 'BLOCKED_SOURCE_TREE_MISSING',
    })
    print('Wrote profile schema,', len(sources), 'source capabilities, pending real baseline and ROM inventory')


if __name__ == '__main__':
    main()
