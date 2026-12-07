"""Pin public refs and download small upstream build/source files. Does not run upstream code."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
import datetime
import hashlib
import json
import subprocess
import urllib.request
import urllib.error

HERE = Path(__file__).resolve().parent
REPOS = {
    'manifest': ('Project-Elixir/manifest', 'snow', ['default.xml', 'README.md', 'Readme.md']),
    'framework': ('Project-Elixir/frameworks_base', 'snow', ['services/core/java/com/android/server/SystemService.java', 'services/java/com/android/server/SystemServer.java', 'services/Android.bp', 'services/core/Android.bp', 'core/java/android/util/AtomicFile.java', 'core/java/android/os/Build.java']),
    'kernel': ('ProjectElixir-Devices/kernel_samsung_exynos9810', 'twelve', ['Makefile', 'arch/arm64/configs/exynos9810-starlte_defconfig', 'arch/arm64/configs/exynos9810_defconfig', 'build.sh']),
    'vendor-common': ('ProjectElixir-Devices/vendor_samsung_exynos9810-common', 'twelve', ['exynos9810-common-vendor.mk', 'Android.bp', 'BoardConfigVendor.mk']),
    'device': ('Sexynos/android_device_samsung_starlte', 'elixir', ['BoardConfig.mk', 'device.mk', 'AndroidProducts.mk', 'aosp_starlte.mk', 'lineage.dependencies', 'elixir.dependencies', 'proprietary-files.txt', 'extract-files.sh', 'setup-makefiles.sh']),
    'device-common': ('Sexynos/android_device_samsung_exynos9810-common', 'elixir', ['BoardConfigCommon.mk', 'common.mk', 'device.mk', 'lineage.dependencies', 'elixir.dependencies', 'proprietary-files.txt', 'Android.bp']),
    'local-manifest': ('Sexynos/local_manifests', 'elixir', ['roomservice.xml', 'exynos9810.xml', 'starlte.xml', 'default.xml', 'README.md']),
    'vendor-device': ('Sexynos/android_vendor_samsung_starlte', 'twelve', ['starlte-vendor.mk', 'BoardConfigVendor.mk', 'Android.bp']),
    'hardware-samsung': ('ProjectElixir-Devices/hardware_samsung', 'twelve', ['Android.bp', 'Android.mk']),
    'sepolicy': ('Sexynos/android_device_samsung_slsi_sepolicy', 'elixir', ['sepolicy.mk', 'Android.mk']),
}


def run(repo):
    p = subprocess.run(['git', '-c', 'credential.helper=', 'ls-remote', '--heads', 'https://github.com/' + repo + '.git'], capture_output=True, encoding='utf-8', errors='replace', timeout=45)
    if p.returncode:
        return {'error': p.stderr.strip()}
    return {ref.removeprefix('refs/heads/'): sha for sha, ref in (line.split() for line in p.stdout.splitlines())}


def fetch_one(name, repo, sha, path):
    url = 'https://raw.githubusercontent.com/' + repo + '/' + sha + '/' + path
    dest = HERE / 'upstream-files' / name / path
    entry = {'path': path, 'url': url}
    try:
        if dest.exists():
            data = dest.read_bytes()
        else:
            request = urllib.request.Request(url, headers={'User-Agent': 'OtisTX-source-research'})
            with urllib.request.urlopen(request, timeout=25) as response:
                data = response.read(2 * 1024 * 1024 + 1)
            if len(data) > 2 * 1024 * 1024:
                raise ValueError('Source evidence exceeds size bound')
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        entry.update(status=200, sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
    except urllib.error.HTTPError as e:
        entry.update(status=e.code)
    except Exception as e:
        entry.update(status='ERROR', error=str(e))
    return entry


def main():
    result = {'capturedUtc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'repositories': {}}
    with ThreadPoolExecutor(max_workers=4) as pool:
        pending = {pool.submit(run, repo): name for name, (repo, _, _) in REPOS.items()}
        for future in as_completed(pending):
            name = pending[future]
            repo, branch, paths = REPOS[name]
            refs = future.result()
            sha = refs.get(branch)
            result['repositories'][name] = {'repository': repo, 'requested_branch': branch, 'refs': refs, 'commit': sha, 'files': []}
            print(name + ': ' + (sha or 'BRANCH_NOT_FOUND') + ' branches=' + ','.join(refs), flush=True)
    # Record pins before downloads so partial network failures preserve discovery.
    (HERE / 'SOURCE-PINS.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    with ThreadPoolExecutor(max_workers=6) as pool:
        pending = {}
        for name, info in result['repositories'].items():
            if not info['commit']:
                continue
            for path in REPOS[name][2]:
                pending[pool.submit(fetch_one, name, info['repository'], info['commit'], path)] = name
        for future in as_completed(pending):
            result['repositories'][pending[future]]['files'].append(future.result())
    for name, info in result['repositories'].items():
        info['files'].sort(key=lambda x: x['path'])
        print(name + ': fetched ' + str(sum(x['status'] == 200 for x in info['files'])) + ' files', flush=True)
    (HERE / 'SOURCE-PINS.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
