from pathlib import Path
import importlib.util
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
spec = importlib.util.spec_from_file_location('properties_tests', ROOT / 'tools/rom-properties-fix/test_properties.py')
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
OLD = 'system_root/system/product/etc/otistx/wallpaper.png'
NEW = 'system_root/system/product/etc/wallpaper.png'
MOCK_LABELS = '''chown() { return 0; }
chcon() { return 0; }
ls() { if [ "$1" = -Zd ]; then printf 'u:object_r:system_file:s0 %s\\n' "$2"; else command ls "$@"; fi; }
'''


def main():
    original = Path(sys.argv[1]).read_text(encoding='utf-8')
    with zipfile.ZipFile(ROOT / 'OtisTX-S9-EXP1/BoCai/RomInstall/OtisTX.zip') as rom:
        name = 'otistx-port/payload/system/product/etc/otistx/wallpaper.png'
        if name not in rom.namelist():
            name = 'otistx-port/payload/system/product/etc/wallpaper.png'
        wallpaper = rom.read(name)
    cases = [('sm8475', 'Qualcomm'), ('SM8475', 'Qualcomm'), ('msm8998', 'Qualcomm'), ('sdm845', 'Qualcomm'),
             ('apq8096', 'Qualcomm'), ('mt6893', 'MediaTek'), ('exynos9810', 'Samsung'),
             ('samsungexynos9810', 'Samsung'), ('unknown123', None)]
    for platform, expected in cases:
        with tempfile.TemporaryDirectory(dir=HERE / 'work', prefix='metadata-test-') as directory:
            root = Path(directory)
            tx = root / 'system_root/system/etc/.pchanger-transaction'
            tx.mkdir(parents=True)
            identity = tx.parent / 'PchangerIdentity.properties'
            identity.write_text('schema=1\nplatform=' + platform + '\n')
            fixture = base.FIXTURE + b'ro.soc.manufacturer=asus\nro.soc.manufacturer=wrong_duplicate\nro.config.wallpaper=/product/etc/otistx/wallpaper.png\nro.hardware=samsungexynos9810\nro.hardware.egl=mali\n'
            for path in base.PATHS:
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(fixture)
            old, new = root / OLD, root / NEW
            old.parent.mkdir(exist_ok=True)
            old.write_bytes(wallpaper)
            script = original.replace('/system_root/', base.posix(root) + '/system_root/').replace('/vendor/', base.posix(root) + '/vendor/')
            inode = (root / base.PATHS[0]).stat().st_ino
            (tx / 'pending').touch()
            result = base.bash(MOCK_LABELS + script)
            assert result.returncode == 0 and 'PCHANGER_COMMIT_OK' in result.stdout, result.stdout + result.stderr
            assert new.read_bytes() == wallpaper and not old.exists()
            assert not (tx / 'pending').exists()
            for path in base.PATHS:
                data = (root / path).read_text()
                assert 'org.elixir.' not in data and 'ro.elixir.' not in data
                assert 'ro.config.wallpaper=/product/etc/wallpaper.png' in data
                assert '/product/etc/otistx/wallpaper.png' not in data
                assert 'ro.hardware=samsungexynos9810\nro.hardware.egl=mali\n' in data
                if expected:
                    assert data.count('ro.soc.manufacturer=') == 1 and 'ro.soc.manufacturer=' + expected + '\n' in data
                else:
                    assert 'ro.soc.manufacturer=asus\nro.soc.manufacturer=wrong_duplicate\n' in data
            assert (root / base.PATHS[0]).stat().st_ino == inode
            result = base.bash(MOCK_LABELS + script)
            assert result.returncode == 0, result.stderr
            # Missing or conflicting assets must not result in a successful commit.
            new.unlink()
            for path in base.PATHS:
                (root / path).write_bytes(fixture)
            (tx / 'pending').touch()
            result = base.bash(MOCK_LABELS + script)
            assert result.returncode != 0 and (tx / 'pending').exists() and 'PCHANGER_COMMIT_OK' not in result.stdout
            old.write_bytes(wallpaper)
            new.write_bytes(b'custom asset that must not be overwritten')
            result = base.bash(MOCK_LABELS + script)
            assert result.returncode != 0 and old.exists() and new.read_bytes() == b'custom asset that must not be overwritten'
            # Unrelated user wallpaper references stay intact; add missing SoC only to system.
            old.unlink(); new.unlink()
            for path in base.PATHS:
                (root / path).write_bytes(base.EXPECTED + b'ro.config.wallpaper=/product/etc/custom.png\n')
            result = base.bash(MOCK_LABELS + script)
            assert result.returncode == 0, result.stderr
            for path in base.PATHS:
                data = (root / path).read_text()
                assert 'ro.config.wallpaper=/product/etc/custom.png' in data
                assert ('ro.soc.manufacturer=' in data) == bool(expected and path == base.PATHS[0])
    print('PASS: nine platform mappings, unknown fallback, duplicate/missing SoC metadata, exact wallpaper bytes, property migration, idempotence, asset conflicts/missing files, custom wallpaper preserved, driver properties and inode preserved')


if __name__ == '__main__':
    main()
