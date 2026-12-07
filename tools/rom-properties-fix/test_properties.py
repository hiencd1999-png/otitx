from pathlib import Path
import os
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BASH = r'C:\Program Files\Git\bin\bash.exe'
PATHS = ['system_root/system/build.prop', 'system_root/system/system_ext/etc/build.prop',
         'vendor/odm/etc/build.prop', 'vendor/build.prop', 'vendor/vendor_dlkm/etc/build.prop',
         'system_root/system/product/etc/build.prop', 'system_root/system/product/build.prop']
FIXTURE = b'''# preserve this comment\nro.product.model=TEST MODEL\nro.build.version.sdk=32\norg.elixir.version=2.0\norg.elixir.codename = Avalanche\norg.elixir.build_type=OFFICIAL\nro.elixir.maintainer=TungPham\nro.elixir.settings.android_version=12L\norg.elixir.version.display=OtisTX_Elixir_2.0_starlte-12.1-EXP1\norg.elixir.ota.version_code=twelve\n org.elixir.build_date=20220822\n\tro.elixir.extra = value\norg.elixirx.keep=present\nro.product.brand=TEST\n'''
EXPECTED = b''.join(line for line in FIXTURE.splitlines(keepends=True)
                    if not line.lstrip().startswith((b'org.elixir.', b'ro.elixir.')))


def bash(script):
    env = dict(os.environ, MSYS_NO_PATHCONV='1')
    return subprocess.run([BASH, '--noprofile', '--norc'], input=script, text=True,
                          capture_output=True, encoding='utf-8', env=env, timeout=30)


def posix(path):
    value = path.resolve().as_posix()
    return '/' + value[0].lower() + value[2:]


def main():
    script = Path(sys.argv[1]).read_text(encoding='utf-8')
    syntax = bash('bash -n <<\'CHECK\'\n' + script + '\nCHECK\n')
    assert syntax.returncode == 0, syntax.stderr
    with tempfile.TemporaryDirectory(dir=HERE / 'work', prefix='properties-test-') as directory:
        root = Path(directory)
        tx = root / 'system_root/system/etc/.pchanger-transaction'
        tx.mkdir(parents=True)
        (tx.parent / 'PchangerIdentity.properties').write_text('schema=1\n')
        for path in PATHS:
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(FIXTURE)
        script = script.replace('/system_root/', posix(root) + '/system_root/').replace('/vendor/', posix(root) + '/vendor/')
        inode = {path: (root / path).stat().st_ino for path in PATHS}
        (tx / 'pending').touch()
        result = bash(script)
        assert result.returncode == 0 and 'PCHANGER_COMMIT_OK' in result.stdout, result.stdout + result.stderr
        assert not (tx / 'pending').exists()
        for path in PATHS:
            assert (root / path).read_bytes() == EXPECTED, path
            assert (root / path).stat().st_ino == inode[path], 'Property file inode replaced: ' + path
        assert len((tx / 'applied.sha').read_text().splitlines()) == len(PATHS)
        result = bash(script)
        assert result.returncode == 0, result.stderr
        for path in PATHS:
            assert (root / path).read_bytes() == EXPECTED
        # Product paths are optional; the five existing required files stay mandatory.
        for path in PATHS[-2:]:
            (root / path).unlink()
        result = bash(script)
        assert result.returncode == 0, result.stderr
        (root / PATHS[0]).unlink()
        (tx / 'pending').touch()
        result = bash(script)
        assert result.returncode != 0 and 'PCHANGER_COMMIT_OK' not in result.stdout and (tx / 'pending').exists()
        (root / PATHS[0]).write_bytes(FIXTURE)
        result = bash('sed() { return 1; }\n' + script)
        assert result.returncode != 0 and 'PCHANGER_COMMIT_OK' not in result.stdout and (tx / 'pending').exists()
        assert (root / PATHS[0]).read_bytes() == FIXTURE
    print('PASS: seven build.prop paths, all Elixir namespace keys removed, unrelated bytes/inodes preserved, idempotence, optional product paths, missing required file and cleanup failure retain pending transaction')


if __name__ == '__main__':
    main()
