"""Fetch pinned third-party build dependencies; never reads an application JAR."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import tempfile
import urllib.parse
import urllib.request
import zipfile

HERE = Path(__file__).resolve().parent
HOSTS = {'repo.maven.apache.org', 'dl.google.com'}


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def download(url, target, limit=512 * 1024 * 1024):
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != 'https' or parsed.hostname not in HOSTS:
        raise ValueError('Dependency URL must use a reviewed HTTPS host.')
    request = urllib.request.Request(url, headers={'User-Agent': 'OtisTX-source-build/1'})
    with urllib.request.urlopen(request, timeout=60) as response, target.open('wb') as output:
        final = urllib.parse.urlparse(response.geturl())
        if final.scheme != 'https' or final.hostname not in HOSTS:
            raise ValueError('Unexpected dependency redirect.')
        size = 0
        while block := response.read(1024 * 1024):
            size += len(block)
            if size > limit:
                raise ValueError('Dependency download exceeds its size limit.')
            output.write(block)


def bootstrap(group='core', root=HERE, offline=False):
    root = Path(root)
    lock = json.loads((root / 'lock.json').read_text('utf-8'))
    entries = lock['bootstrapGroups'][group]
    verified = []
    for relative, source in entries.items():
        expected = lock['files'][relative]
        target = root / relative
        if not target.resolve().is_relative_to(root.resolve()):
            raise ValueError('Dependency path escapes its root.')
        if target.is_file() and sha(target) == expected['sha256']:
            verified.append(relative)
            continue
        if offline:
            raise RuntimeError('Offline dependency missing or changed: ' + relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='fetch-', dir=root) as directory:
            folder = Path(directory)
            payload = folder / 'download'
            print('Fetching pinned dependency: ' + relative, flush=True)
            download(source['url'], payload)
            candidate = payload
            if source.get('memberSuffix'):
                with zipfile.ZipFile(payload) as archive:
                    names = [name for name in archive.namelist() if name.endswith(source['memberSuffix'])]
                    if len(names) != 1:
                        raise ValueError('Expected exactly one SDK android.jar.')
                    info = archive.getinfo(names[0])
                    if info.file_size != expected['bytes']:
                        raise ValueError('SDK dependency size differs from the reviewed lock.')
                    candidate = folder / 'artifact.jar'
                    with archive.open(info) as stream, candidate.open('wb') as output:
                        while block := stream.read(1024 * 1024):
                            output.write(block)
            if candidate.stat().st_size != expected['bytes'] or sha(candidate) != expected['sha256']:
                raise ValueError('Dependency SHA-256/size mismatch: ' + relative)
            os.replace(candidate, target)
        verified.append(relative)
    return verified


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--group', choices=['core'], default='core')
    parser.add_argument('--offline', action='store_true')
    args = parser.parse_args()
    print(json.dumps({'verified': bootstrap(args.group, offline=args.offline)}, indent=2))


if __name__ == '__main__':
    main()
