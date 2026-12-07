"""Check the assembled method's control flow and the recovery ZIP safety guards."""
from pathlib import Path
import hashlib
import json
import re
import zipfile

HERE = Path(__file__).resolve().parent
CLASS = 'com/android/server/wm/WindowState.smali'
before = (HERE / 'work/rom-before' / CLASS).read_text(encoding='utf-8')
after = (HERE / 'work/rom-after' / CLASS).read_text(encoding='utf-8')


def methods(text):
    return {m.group().splitlines()[0]: m.group() for m in re.finditer(r'^\.method .*?^\.end method', text, re.M | re.S)}


old, new = methods(before), methods(after)
assert old.keys() == new.keys()
changed = [n for n in old if old[n] != new[n]]
assert changed == ['.method isSecureLocked()Z'], changed
method = new[changed[0]]
# Simulate the assembled method, including its branch labels, against fake inputs.
code = [line.strip() for line in method.splitlines()[1:] if line.strip()
        and not line.strip().startswith(('.', '#'))]
labels = {line: i for i, line in enumerate(code) if line.startswith(':')}


def execute(package, flags, policy_allowed, internal_owner=False):
    registers = {'p0': 'window'}
    result = None
    pc = 0
    for _ in range(100):
        line = code[pc]
        pc += 1
        if line.startswith(':'):
            continue
        regs = re.findall(r'\b[vp]\d+\b', line.split('->')[0])
        if line.startswith('iget-object ') and '->mAttrs:' in line:
            registers[regs[0]] = 'attrs'
        elif line.startswith('iget ') and '->flags:I' in line:
            registers[regs[0]] = flags
        elif line.startswith('and-int/lit16 '):
            registers[regs[0]] = registers[regs[1]] & int(line.rsplit(',', 1)[1].strip(), 0)
        elif line.startswith('const/4 '):
            registers[regs[0]] = int(line.rsplit(',', 1)[1].strip(), 0)
        elif line.startswith('if-eqz '):
            if registers[regs[0]] == 0:
                pc = labels[line.rsplit(',', 1)[1].strip()]
        elif line.startswith('if-nez '):
            if registers[regs[0]] != 0:
                pc = labels[line.rsplit(',', 1)[1].strip()]
        elif '->getOwningPackage()' in line:
            result = package
        elif line.startswith('const-string '):
            registers[regs[0]] = line.split('"')[1]
        elif '->equals(Ljava/lang/Object;)Z' in line:
            result = int(registers[regs[0]] == registers[regs[1]])
        elif 'DevicePolicyCache;->getInstance()' in line:
            result = 'policy-cache'
        elif line.startswith('move-result'):
            registers[regs[0]] = result
        elif line.startswith('iget ') and '->mShowUserId:I' in line:
            registers[regs[0]] = 0
        elif line.startswith('iget-boolean ') and '->mOwnerCanAddInternalSystemWindow:Z' in line:
            registers[regs[0]] = int(internal_owner)
        elif 'DevicePolicyCache;->isScreenCaptureAllowed(IZ)Z' in line:
            assert registers[regs[1]] == 0 and registers[regs[2]] == int(internal_owner)
            result = int(policy_allowed)
        elif line.startswith('xor-int/2addr '):
            registers[regs[0]] ^= registers[regs[1]]
        elif line.startswith('return '):
            return bool(registers[regs[0]])
        else:
            raise AssertionError('Unrecognized instruction: ' + line)
    raise AssertionError('No return')


cases = 0
for package in ['com.shopee.vn', 'com.shopee.vn.fake', 'com.shopee.sg', 'com.bank.test', '', None]:
    for flags in [0, 0x2000, 0x12000]:
        for policy in [False, True]:
            for internal in [False, True]:
                actual = execute(package, flags, policy, internal)
                expected = (bool(flags & 0x2000) and package != 'com.shopee.vn') or not policy
                assert actual == expected, (package, flags, policy, internal)
                cases += 1

report = json.loads((HERE / 'dist/ROM-BUILD.json').read_text())
for item in report['packages']:
    path = HERE / 'dist' / item['file']
    assert hashlib.sha256(path.read_bytes()).hexdigest() == item['sha256']
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        payload = z.read('services.jar')
        assert hashlib.sha256(payload).hexdigest() == item['targetServicesSha256']
        script = z.read('META-INF/com/google/android/update-binary').decode()
        # All validation and backup checks must occur before the atomic replacement.
        commit = script.index('mv -f "$STAGED" "$DEST"')
        for guard in ['Requires TWRP', 'Requires Samsung S9', 'Wrong ROM baseline',
                      'Staged payload hash mismatch', 'SELinux label mismatch', 'Backup hash mismatch']:
            assert script.index(guard) < commit, guard
        assert not re.search(r'^\s*(format|mkfs\S*|wipe|dd|reboot)\b', script, re.M)
        assert 'twrp format' not in script
        # The ZIP has no ZIP64 fields or streaming descriptors (old recovery compatibility).
        assert all(not entry.flag_bits & 8 and entry.file_size < 0xffffffff for entry in z.infolist())

result = {'passed': True, 'assembledPolicyCases': cases, 'changedMethods': changed,
          'recoveryPackagesVerified': len(report['packages']), 'bootTested': False,
          'liveOtpTestedAfterPatch': False}
(HERE / 'dist/ROM-TESTS.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
print(json.dumps(result, indent=2))
