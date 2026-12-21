"""Manifests of bounded regular files in a trusted, stable root."""
import re
import unicodedata
from . import digest

def path_key(path):
    return unicodedata.normalize("NFC", path.casefold())


def validate(items):
    if not isinstance(items, list) or len(items) > digest.MAX_ITEMS:
        raise ValueError('invalid manifest')
    seen = set()
    total = 0
    for item in items:
        if not isinstance(item, dict) or set(item) != {'path', 'sha256', 'size', 'role'}:
            raise ValueError('invalid item')
        path = digest.validate_path(item['path'])
        key = path_key(path)
        if key in seen:
            raise ValueError('duplicate path')
        seen.add(key)
        if not isinstance(item['sha256'], str) or not re.fullmatch(r'[0-9a-f]{64}', item['sha256']):
            raise ValueError('invalid digest')
        size = item['size']
        if type(size) is not int or size < 0 or size > digest.MAX_FILE_BYTES:
            raise ValueError('invalid size')
        if not isinstance(item['role'], str) or not item['role'].strip():
            raise ValueError('invalid role')
        total += size
        if total > digest.MAX_TOTAL_BYTES:
            raise ValueError('manifest too large')

def capture(root, paths, role='output'):
    if not isinstance(paths, list):
        raise ValueError('invalid paths')
    template = [{'path': p, 'sha256': '0' * 64, 'size': 0, 'role': role} for p in paths]
    validate(template)
    result = []
    total = 0
    for path in sorted(paths):
        sha, size = digest.read(root, path, min(digest.MAX_FILE_BYTES, digest.MAX_TOTAL_BYTES - total))
        total += size
        result.append({'path': path, 'sha256': sha, 'size': size, 'role': role})
    return result

def inspect(root, items):
    validate(items)
    result = []
    for item in items:
        row = {'path': item['path']}
        try:
            sha, size = digest.read(root, item['path'], item['size'])
            if size != item['size']:
                row.update(status='mismatch', reason='file shorter than recorded')
            elif sha != item['sha256']:
                row.update(status='mismatch', reason='SHA-256 differs')
            else:
                row['status'] = 'ok'
        except FileNotFoundError:
            row.update(status='missing', reason='file absent')
        except ValueError as exc:
            reason = 'file longer than recorded' if str(exc) == 'file too large' else str(exc)
            row.update(status='mismatch', reason=reason)
        except (IsADirectoryError, NotADirectoryError):
            row.update(status='mismatch', reason='file type changed')
        except OSError:
            row.update(status='unreadable', reason='read failed')
        result.append(row)
    return result
