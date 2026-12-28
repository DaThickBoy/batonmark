"""Build and scan a local release without publishing it."""
import argparse
import gzip
import hashlib
import io
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
EPOCH = 1700000000
ROOT_FILES = {'.gitattributes', '.gitignore', 'LICENSE', 'NOTICE', 'README.md', 'SECURITY.md', 'CHANGELOG.md', 'CONTRIBUTING.md', 'MANIFEST.in', 'pyproject.toml', 'action.yml', 'CODE_OF_CONDUCT.md', '.github/pull_request_template.md'}
DIRS = ('src/batonmark/', 'tests/', 'schemas/', 'fixtures/', 'spec/', 'docs/', 'tools/', 'adapters/', 'examples/', 'skills/', '.github/workflows/', '.github/ISSUE_TEMPLATE/')
DENIED = {'AGENTS.md', 'CLAUDE.md', 'PLAN.md', 'WAITING.md'}
PATTERN = re.compile(rb'[A-Z]:[\\/]+Users|[\w.+-]+@[\w-]+\.[A-Za-z]{2,}|/home/[\w-]+/|/Users/[\w-]+/|' + rb'-----BE' + rb'GIN .*PRIVATE KEY', re.I)


def safe_name(name):
    if not name or name.startswith('/') or any(c in name for c in '\\:\x00'):
        return False
    parts = name.split('/')
    if parts[-1] == '':
        parts.pop()
    reserved = re.compile(r'^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)', re.I)
    return bool(parts) and all(part not in ('', '.', '..') and part[-1] not in ' .' and not reserved.match(part) and part.casefold() not in {item.casefold() for item in DENIED} and not any(ord(c) < 32 for c in part) for part in parts)


def contained(base, name):
    if not safe_name(name):
        raise ValueError('unsafe path')
    dest = base / name
    if not dest.resolve().is_relative_to(base.resolve()):
        raise ValueError('destination escapes root')
    return dest


def check_source(root, name):
    parts = PurePosixPath(name).parts
    for i in range(1, len(parts) + 1):
        path = root.joinpath(*parts[:i])
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise ValueError('links forbidden: ' + name)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError('non-regular or hard-linked source: ' + name)


def approved(name):
    return safe_name(name) and (name in ROOT_FILES or any(name.startswith(d) for d in DIRS))


def scan(name, data, words):
    combined = name.encode() + b'\n' + data
    if not safe_name(name) or PATTERN.search(combined) or any(w.lower() in combined.lower() for w in words):
        raise ValueError('private or unsafe content: ' + name)


def tracked(root):
    raw = subprocess.run(['git', 'ls-files', '-z'], cwd=root, check=True, stdout=subprocess.PIPE).stdout
    names = [item.decode('utf-8') for item in raw.split(b'\0') if item]
    if any(not approved(name) for name in names):
        raise ValueError('tracked files outside public allowlist')
    return names


def run(*args, cwd):
    subprocess.run(args, cwd=cwd, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scanner', type=Path, required=True)
    parser.add_argument('--private-words', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    scanner = args.scanner.resolve(strict=True)
    words = [line.strip() for line in args.private_words.read_bytes().splitlines() if line.strip()]
    if not words:
        raise ValueError('empty private words list')
    base = args.output.resolve()
    base.mkdir(parents=True, exist_ok=False)
    target = base / 'source'
    target.mkdir()
    files = tracked(ROOT)
    if not files:
        raise ValueError('no public tracked files')
    for name in files:
        check_source(ROOT, name)
        data = (ROOT / name).read_bytes()
        scan(name, data, words)
        dest = contained(target, name)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    run(str(scanner), 'dir', '--no-banner', '--redact', '--log-level', 'warn', str(target), cwd=base)
    os.environ.update(SOURCE_DATE_EPOCH=str(EPOCH), PYTHONHASHSEED='0', PIP_NO_INDEX='1')
    stage, dist = base / 'build-tree', base / 'dist'
    shutil.copytree(target, stage)
    run(sys.executable, '-m', 'build', '--no-isolation', '--outdir', str(dist), cwd=stage)
    sdists = list(dist.glob('*.tar.gz'))
    if len(list(dist.glob('*.whl'))) != 1:
        raise ValueError('expected one wheel')
    if len(sdists) != 1:
        raise ValueError('expected one source archive')
    sdist = sdists[0]
    buf = io.BytesIO()
    with tarfile.open(sdist) as src, tarfile.open(fileobj=buf, mode='w') as archive:
        for member in sorted(src, key=lambda x: x.name):
            if not (member.isdir() or member.isfile()) or not safe_name(member.name):
                raise ValueError('unsafe archive member')
            member.mtime = EPOCH
            member.uid = member.gid = 0
            member.uname = member.gname = ''
            member.pax_headers = {}
            member.mode = 0o755 if member.isdir() else 0o644
            archive.addfile(member, src.extractfile(member) if member.isfile() else None)
    sdist.write_bytes(gzip.compress(buf.getvalue(), mtime=EPOCH))
    expanded = base / 'expanded'
    hashes = []
    for artifact in sorted(dist.iterdir()):
        if artifact != sdist and artifact.suffix != '.whl':
            raise ValueError('unexpected artifact')
        hashes.append(f'{hashlib.sha256(artifact.read_bytes()).hexdigest()}  {artifact.name}')
        with (tarfile.open(artifact) if artifact == sdist else zipfile.ZipFile(artifact)) as arc:
            members = arc.getmembers() if artifact == sdist else arc.infolist()
            for member in members:
                name = member.name if artifact == sdist else member.filename
                if not safe_name(name):
                    raise ValueError('unsafe archive path')
                if artifact == sdist:
                    if member.isdir():
                        continue
                    if not member.isfile():
                        raise ValueError('unsafe archive member')
                    data = arc.extractfile(member).read()
                else:
                    if stat.S_ISLNK(member.external_attr >> 16):
                        raise ValueError('archive link')
                    if member.is_dir():
                        continue
                    data = arc.read(member)
                scan(name, data, words)
                dest = contained(expanded, artifact.name + "/" + name)
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
    run(str(scanner), 'dir', '--no-banner', '--redact', '--log-level', 'warn', str(expanded), cwd=base)
    (dist / 'SHA256SUMS').write_text('\n'.join(hashes) + '\n', encoding='utf-8', newline='\n')
    print('Scanned source and archives; checksums written.')


if __name__ == '__main__':
    main()
