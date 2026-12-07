"""Read public upstream metadata for starlte/API32; write evidence only inside this folder."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
import datetime
import hashlib
import json
import urllib.error
import urllib.parse
import urllib.request

HERE = Path(__file__).resolve().parent
CACHE = HERE / 'evidence'
QUERIES = {
    'elixir-device-repos': '/search/repositories?q=' + urllib.parse.quote('org:ProjectElixir-Devices starlte'),
    'elixir-common-repos': '/search/repositories?q=' + urllib.parse.quote('org:ProjectElixir-Devices 9810'),
    'maintainer-repos': '/users/Tungpham1122/repos?per_page=100',
    'kernel-lumi-repos': '/search/repositories?q=' + urllib.parse.quote('android_kernel_samsung 9810 lumi'),
    'sexynos-repos': '/orgs/Sexynos/repos?per_page=100',
    'elixir-manifest': '/repos/Project-Elixir/manifest',
    'elixir-manifest-branches': '/repos/Project-Elixir/manifest/branches?per_page=100',
    'elixir-starlte': '/repos/ProjectElixir-Devices/android_device_samsung_starlte',
    'elixir-common': '/repos/ProjectElixir-Devices/android_device_samsung_exynos9810-common',
    'elixir-kernel': '/repos/ProjectElixir-Devices/android_kernel_samsung_exynos9810',
    'elixir-framework': '/repos/Project-Elixir/frameworks_base',
    'elixir-libcore': '/repos/Project-Elixir/libcore',
    'lineage-starlte': '/repos/LineageOS/android_device_samsung_starlte',
    'lineage-common': '/repos/LineageOS/android_device_samsung_exynos9810-common',
    'elixir-samsung-repos': '/search/repositories?q=' + urllib.parse.quote('org:ProjectElixir-Devices samsung'),
    'elixir-kernel-real': '/repos/ProjectElixir-Devices/kernel_samsung_exynos9810',
    'elixir-kernel-branches': '/repos/ProjectElixir-Devices/kernel_samsung_exynos9810/branches?per_page=100',
    'elixir-vendor-common': '/repos/ProjectElixir-Devices/vendor_samsung_exynos9810-common',
    'elixir-vendor-branches': '/repos/ProjectElixir-Devices/vendor_samsung_exynos9810-common/branches?per_page=100',
    'elixir-snow-manifest': '/repos/Project-Elixir/manifest/contents/default.xml?ref=snow',
    'elixir-snow-readme': '/repos/Project-Elixir/manifest/contents/Readme.md?ref=snow',
    'elixir-framework-branches': '/repos/Project-Elixir/frameworks_base/branches?per_page=100',
    'sexynos-starlte-branches': '/repos/Sexynos/android_device_samsung_starlte/branches?per_page=100',
    'sexynos-manifests-branches': '/repos/Sexynos/local_manifests/branches?per_page=100',
    'lineage-starlte-branches': '/repos/LineageOS/android_device_samsung_starlte/branches?per_page=100',
}


def fetch(name, path):
    url = 'https://api.github.com' + path
    request = urllib.request.Request(url, headers={'User-Agent': 'OtisTX-starlte-source-research', 'Accept': 'application/vnd.github+json'})
    result = {'url': url, 'capturedUtc': datetime.datetime.now(datetime.timezone.utc).isoformat()}
    try:
        cached = CACHE / (name + '.json')
        if cached.exists() and json.loads(cached.read_text(encoding='utf-8')).get('status') in (200, 404):
            result = json.loads(cached.read_text(encoding='utf-8'))
        else:
            with urllib.request.urlopen(request, timeout=25) as response:
                raw = response.read(8 * 1024 * 1024)
                result.update(status=response.status, sha256=hashlib.sha256(raw).hexdigest(), rateLimitRemaining=response.headers.get('X-RateLimit-Remaining'), data=json.loads(raw))
    except urllib.error.HTTPError as e:
        result.update(status=e.code, error=e.read(2048).decode('utf-8', errors='replace'))
    except Exception as e:
        result.update(status='NETWORK_ERROR', error=str(e))
    CACHE.mkdir(exist_ok=True)
    (CACHE / (name + '.json')).write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    summary = {'name': name, 'status': result['status']}
    data = result.get('data')
    if isinstance(data, dict) and 'items' in data:
        summary['repos'] = [x['full_name'] for x in data['items']]
    elif isinstance(data, list):
        summary['items'] = [x.get('full_name', x.get('name')) for x in data]
    elif isinstance(data, dict):
        summary.update(repo=data.get('full_name'), branch=data.get('default_branch'), archived=data.get('archived'))
    print(json.dumps(summary), flush=True)
    return summary


def main():
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(fetch, k, v) for k, v in QUERIES.items()]
        summary = [future.result() for future in as_completed(futures)]
    (HERE / 'DISCOVERY.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    if all(x['status'] == 'NETWORK_ERROR' for x in summary):
        raise SystemExit('All upstream requests failed; network access is required')


if __name__ == '__main__':
    main()
