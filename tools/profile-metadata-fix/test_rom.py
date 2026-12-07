from pathlib import Path
import importlib.util
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
spec = importlib.util.spec_from_file_location('base', ROOT / 'tools/rom-properties-fix/test_properties.py')
base = importlib.util.module_from_spec(spec); spec.loader.exec_module(base)
MOCK = '''chown() { return 0; }
chcon() { return 0; }
ls() { if [ "$1" = -Zd ]; then printf 'u:object_r:system_file:s0 %s\\n' "$2"; else command ls "$@"; fi; }
'''


def main():
    script = Path(sys.argv[1]).read_text(encoding='utf-8')
    with zipfile.ZipFile(sys.argv[2]) as rom:
        wallpaper = rom.read('otistx-port/payload/system/product/etc/wallpaper.png')
    with tempfile.TemporaryDirectory(dir=HERE / 'work', prefix='rom-test-') as directory:
        root = Path(directory)
        product = root / 'system/product/etc'
        (product / 'otistx').mkdir(parents=True)
        prop = product / 'build.prop'
        prop.write_text('ro.product.name=fixture\nro.config.wallpaper=/product/etc/otistx/wallpaper.png\n')
        before = prop.read_bytes()
        command = MOCK + '\nset -- "' + base.posix(root) + '"\n' + script
        result = base.bash(command)
        assert result.returncode != 0 and prop.read_bytes() == before
        (product / 'wallpaper.png').write_bytes(wallpaper)
        result = base.bash(command)
        assert result.returncode == 0, result.stderr
        for _ in range(2):
            result = base.bash(command)
            assert result.returncode == 0, result.stderr
            text = prop.read_text()
            assert text.count('ro.config.wallpaper=') == 1
            assert 'ro.config.wallpaper=/product/etc/wallpaper.png\n' in text
            assert '/product/etc/otistx/wallpaper.png' not in text
            assert 'ro.product.name=fixture' in text
        assert (product / 'wallpaper.png').read_bytes() == wallpaper
    print('PASS: actual ROM visual-defaults script uses neutral wallpaper, rejects missing asset before property writes and is idempotent')


if __name__ == '__main__':
    main()
