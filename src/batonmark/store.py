"""Private local content-addressed store; root must be a trusted stable directory."""
import contextlib
import hashlib
import os
from pathlib import Path
import re
import tempfile
from datetime import datetime, timezone

from . import canonical, schema

_ID = re.compile(r'sha256:[0-9a-f]{64}\Z')
_NAME = re.compile(r'[A-Za-z0-9_-]{1,128}\Z')


def default_path(root):
    resolved = str(Path(root).resolve())
    key = hashlib.sha256(os.fsencode(os.path.normcase(resolved))).hexdigest()
    return Path.home() / '.batonmark' / 'stores' / key


def _sync_dir(path):
    if os.name != 'nt':
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _safe_dir(path):
    for component in reversed((path, *path.parents)):
        try:
            info = component.lstat()
        except FileNotFoundError:
            component.mkdir(mode=0o700, exist_ok=True)
            _sync_dir(component.parent)
            info = component.lstat()
        if component.is_symlink() or getattr(info, 'st_file_attributes', 0) & 0x400 or not component.is_dir():
            raise ValueError('unsafe store path')


def _read(path, limit=canonical.LIMIT):
    info = path.lstat()
    if path.is_symlink() or getattr(info, 'st_file_attributes', 0) & 0x400 or not path.is_file() or info.st_nlink != 1:
        raise ValueError('unsafe store file')
    with path.open('rb') as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        raise ValueError('store file too large')
    return data


class Store:
    def __init__(self, path):
        self.path = Path(path).absolute()
        for p in (self.path, self.path / 'objects', self.path / 'objects' / 'sha256', self.path / 'drafts', self.path / 'staging'):
            _safe_dir(p)

    @contextlib.contextmanager
    def _lock(self, name='.lock'):
        path = self.path / name
        try:
            info = path.lstat()
        except FileNotFoundError:
            pass
        else:
            if path.is_symlink() or getattr(info, 'st_file_attributes', 0) & 0x400 or not path.is_file() or info.st_nlink != 1:
                raise ValueError('unsafe lock')
        with path.open('a+b') as f:
            if os.name == 'nt':
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
            else:
                import fcntl
                fcntl.flock(f.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                if os.name == 'nt':
                    f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(f.fileno(), fcntl.LOCK_UN)

    @contextlib.contextmanager
    def session(self):
        """Serialize a multi-operation draft workflow across processes."""
        with self._lock('.session-lock'):
            yield self

    def _object(self, record):
        if not isinstance(record, str) or not _ID.fullmatch(record):
            raise ValueError('invalid record id')
        return self.path / 'objects' / 'sha256' / record[7:9] / (record[9:] + '.json')

    def get(self, record):
        path = self._object(record)
        info = path.parent.lstat()
        if path.parent.is_symlink() or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise ValueError('unsafe object directory')
        data = _read(path)
        value = canonical.loads(data)
        if canonical.dumps(value) != data or canonical.identity(value) != record:
            raise ValueError('corrupt object')
        schema.validate(value)
        return value

    def _audit(self):
        log = self.path / 'log.jsonl'
        try:
            raw = _read(log, 64 * 1024 * 1024)
        except FileNotFoundError:
            if log.is_symlink():
                raise ValueError('unsafe log')
            raw = b''
        torn = bool(raw and not raw.endswith(b'\n'))
        lines = raw.split(b'\n')[:-1]
        records = []
        prev = None
        seen = set()
        for seq, line in enumerate(lines, 1):
            entry = canonical.loads(line)
            if (not isinstance(entry, dict) or set(entry) != {'seq', 'at_utc', 'record', 'prev'} or
                type(entry['seq']) is not int or entry['seq'] != seq or entry['prev'] != prev or
                not isinstance(entry['at_utc'], str) or not entry['at_utc'] or
                not isinstance(entry['record'], str) or not _ID.fullmatch(entry['record']) or
                canonical.dumps(entry) != line or entry['record'] in seen):
                raise ValueError('corrupt index')
            records.append(entry['record'])
            seen.add(entry['record'])
            prev = 'sha256:' + hashlib.sha256(line).hexdigest()
        objects = set()
        base = self.path / 'objects' / 'sha256'
        for directory in base.iterdir():
            if not re.fullmatch(r'[0-9a-f]{2}', directory.name) or directory.is_symlink() or not directory.is_dir() or getattr(directory.lstat(), 'st_file_attributes', 0) & 0x400:
                raise ValueError('invalid object directory')
            for path in directory.iterdir():
                if not re.fullmatch(r'[0-9a-f]{62}\.json', path.name):
                    raise ValueError('invalid object filename')
                record = 'sha256:' + directory.name + path.name[:-5]
                self.get(record)
                objects.add(record)
        missing = bool(seen - objects)
        orphans = sorted(objects - seen)
        status = 'mismatch' if missing else 'incomplete' if torn or orphans else 'ok'
        return {'status': status, 'records': records, 'orphans': orphans}, prev

    def audit(self):
        with self._lock():
            return self._audit()[0]

    def put(self, statement):
        schema.validate(statement)
        data = canonical.dumps(statement)
        record = canonical.identity(statement)
        with self._lock():
            state, prev = self._audit()
            if state['status'] != 'ok':
                raise ValueError('store requires recovery')
            if record in state['records']:
                return record
            target = self._object(record)
            _safe_dir(target.parent)
            fd, temp = tempfile.mkstemp(dir=self.path / 'staging', prefix='object-')
            try:
                with os.fdopen(fd, 'wb') as f:
                    f.write(data); f.flush(); os.fsync(f.fileno())
                try:
                    if os.name == 'nt':
                        os.rename(temp, target)
                    else:
                        os.link(temp, target)
                        os.unlink(temp)
                except FileExistsError as exc:
                    raise ValueError('object already exists') from exc
                _sync_dir(target.parent)
                _sync_dir(self.path / 'staging')
            finally:
                if os.path.exists(temp):
                    os.unlink(temp)
            entry = {'seq': len(state['records']) + 1, 'at_utc': datetime.now(timezone.utc).isoformat(), 'record': record, 'prev': prev}
            log = self.path / 'log.jsonl'
            with log.open('ab') as f:
                f.write(canonical.dumps(entry) + b'\n'); f.flush(); os.fsync(f.fileno())
            _sync_dir(self.path)
        return record

    def _draft(self, name):
        if not isinstance(name, str) or not _NAME.fullmatch(name) or re.fullmatch(r'(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])', name, re.I):
            raise ValueError('invalid draft name')
        return self.path / 'drafts' / name

    def save_draft(self, name, value):
        target = self._draft(name)
        if type(value) is not dict:
            raise ValueError('draft must be object')
        data = canonical.dumps(value)
        with self._lock():
            fd, temp = tempfile.mkstemp(dir=target.parent, prefix='.draft-')
            try:
                with os.fdopen(fd, 'wb') as f:
                    f.write(data); f.flush(); os.fsync(f.fileno())
                os.replace(temp, target)
                _sync_dir(target.parent)
            finally:
                if os.path.exists(temp):
                    os.unlink(temp)

    def load_draft(self, name):
        with self._lock():
            data = _read(self._draft(name))
            obj = canonical.loads(data)
            if type(obj) is not dict or canonical.dumps(obj) != data:
                raise ValueError('invalid draft')
            return obj

    def remove_draft(self, name):
        with self._lock():
            self._draft(name).unlink()
            _sync_dir(self.path / 'drafts')
