"""Conservative relative paths and bounded file reads under a stable root."""
import errno
import hashlib
import os
import re
import stat
import unicodedata
from pathlib import Path

MAX_FILE_BYTES = 64 * 1024 * 1024
MAX_TOTAL_BYTES = 256 * 1024 * 1024
MAX_ITEMS = 10000
_RESERVED = re.compile(r'^(CON|CONIN\$|CONOUT\$|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³]) *(?:\..*)?$', re.I)
_SHORT = re.compile(r'~[0-9]+(?:\.|$)', re.I)

def validate_path(path):
    if not isinstance(path, str) or not path or len(path) > 4096 or '\\' in path:
        raise ValueError('invalid path')
    parts = path.split('/')
    if len(parts) > 128:
        raise ValueError('too many path segments')
    for part in parts:
        if (not part or part in ('.', '..') or len(part) > 255 or part[-1] in ' .' or
            _RESERVED.match(part) or _SHORT.search(part) or
            any(unicodedata.category(c) in ('Cf', 'Cc') or
                (c != ' ' and c.isspace()) for c in part) or
            any(ord(c) < 32 or c in '<>:"|?*' or 0xD800 <= ord(c) <= 0xDFFF for c in part)):
            raise ValueError('invalid path')
    return path

def _check(info, directory=False):
    if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
        raise ValueError('link or reparse point')
    if directory:
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError('not a directory')
    elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ValueError('expected a regular file with one link')

def _open_posix(root, parts):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY
    fd = os.open(root, flags)
    try:
        for part in parts[:-1]:
            next_fd = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = next_fd
        _check(os.stat(parts[-1], dir_fd=fd, follow_symlinks=False))
        return os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | getattr(os, 'O_NONBLOCK', 0), dir_fd=fd)
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.ENOTDIR):
            raise ValueError('unsafe path') from exc
        raise
    finally:
        os.close(fd)

def read(root, path, limit=MAX_FILE_BYTES):
    """Read a file under a trusted stable root, rejecting links and changes."""
    validate_path(path)
    if type(limit) is not int or limit < 0:
        raise ValueError('invalid limit')
    parts = path.split('/')
    if os.name == 'posix' and os.open in os.supports_dir_fd and hasattr(os, 'O_NOFOLLOW'):
        fd = _open_posix(root, parts)
    else:
        current = Path(root)
        _check(os.lstat(current), True)
        for index, part in enumerate(parts):
            current = current / part
            _check(os.lstat(current), index < len(parts) - 1)
        fd = os.open(current, os.O_RDONLY | getattr(os, 'O_BINARY', 0))
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        _check(before)
        if before.st_size > limit:
            raise ValueError('file too large')
        h = hashlib.sha256()
        count = 0
        while True:
            chunk = stream.read(min(1024 * 1024, limit - count + 1))
            if not chunk:
                break
            count += len(chunk)
            if count > limit:
                raise ValueError('file too large')
            h.update(chunk)
        after = os.fstat(stream.fileno())
        if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns, before.st_nlink) != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns, after.st_nlink) or count != after.st_size:
            raise ValueError('file changed during read')
        return h.hexdigest(), count
