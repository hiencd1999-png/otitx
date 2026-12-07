"""Exercise the shipped shell guard and verify all unrelated JAR bytes survive."""
from pathlib import Path
import subprocess
import sys
import zipfile
from build import BASE, VIEW, RESOURCE, OLD, NEW, patch_script


def main():
    before, after = map(Path, sys.argv[1:])
    with zipfile.ZipFile(before) as old, zipfile.ZipFile(after) as new:
        assert new.testzip() is None
        assert old.namelist() == new.namelist()
        assert len(new.namelist()) == len(set(new.namelist()))
        changed = [n for n in old.namelist() if old.read(n) != new.read(n)]
        assert changed in ([RESOURCE], []), changed
        original, patched = old.read(RESOURCE), new.read(RESOURCE)
        assert patched == patch_script(original)
        assert patch_script(patched) == patched
        source = patched.decode()
        # Every runtime/framework check and profile transaction is unchanged.
        assert source.replace(NEW, OLD).encode() == original or original == patched
        assert source.index(NEW) < source.index('PROFILE=/tmp/PchangerExtra.properties')
        guard = source[source.index('SERVICES_ACTUAL='):source.index('\nesac', source.index('SERVICES_ACTUAL=')) + 6]
    shell = Path(r'C:\Program Files\Git\bin\bash.exe')
    syntax = subprocess.run([str(shell), '-n'], input=source, text=True, capture_output=True)
    assert syntax.returncode == 0, syntax.stderr
    cases = [(BASE, True), (VIEW, True), ('0' * 64, False), (VIEW + 'x', False), ('', False)]
    for actual, allowed in cases:
        # Missing file models sha256sum failing with no digest on stdout.
        mock = ("sha256sum() { return 1; }\n" if not actual else
                "sha256sum() { printf '%s  services.jar\\n' '" + actual + "'; }\n")
        script = ('set -eu\nSYSTEM=/unused\nfail() { echo "$*" >&2; exit 1; }\n'
                  + mock + guard + '\necho COMPATIBLE\n')
        result = subprocess.run([str(shell)], input=script, text=True, capture_output=True)
        assert (result.returncode == 0) == allowed, (actual, result.stdout, result.stderr)
        if allowed:
            assert result.stdout.strip() == 'COMPATIBLE'
        else:
            assert 'COMPATIBLE' not in result.stdout
            assert 'Install matching Extended services first' in result.stderr
            assert (actual or 'unavailable') in result.stderr
    print('PASS: original + View accepted; unknown, malformed, missing rejected; '
          'shell syntax, idempotence, JAR scope and other guards verified')


if __name__ == '__main__':
    main()
