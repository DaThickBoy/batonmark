"""Run checks without retaining command arguments or subprocess output."""
import os
import re
import subprocess
import time

_LABEL = re.compile(r'^[A-Za-z0-9][A-Za-z0-9 _.-]{0,127}$')
_ID = re.compile(r'^sha256:[0-9a-f]{64}$')
_ENV_KEYS = ('PATH', 'SystemRoot', 'WINDIR', 'PATHEXT', 'TEMP', 'TMP')


def run(root, argv, name, manifest_id, timeout=300):
    """Return an observed check and an optional sanitized failure."""
    if not isinstance(name, str) or not _LABEL.fullmatch(name):
        raise ValueError('invalid check name')
    if not isinstance(manifest_id, str) or not _ID.fullmatch(manifest_id):
        raise ValueError('invalid manifest id')
    if (not isinstance(argv, list) or not argv or
            any(not isinstance(arg, str) or '\x00' in arg for arg in argv) or not argv[0]):
        raise ValueError('invalid command')
    if type(timeout) not in (int, float) or not 0 < timeout <= 3600:
        raise ValueError('invalid timeout')
    env = {key: os.environ[key] for key in _ENV_KEYS if key in os.environ}
    started = time.monotonic()
    try:
        result = subprocess.run(argv, cwd=root, env=env, shell=False,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return None, {'stage': 'check', 'error_class': 'timeout'}
    except PermissionError:
        return None, {'stage': 'check', 'error_class': 'permission_denied'}
    except (OSError, ValueError):
        return None, {'stage': 'check', 'error_class': 'launch_error'}
    check = {'name': name, 'exit_code': result.returncode,
             'duration_ms': int((time.monotonic() - started) * 1000),
             'manifest_id': manifest_id, 'level': 'observed'}
    failure = None if result.returncode == 0 else {'stage': 'check', 'error_class': 'nonzero_exit'}
    return check, failure
