"""Capture bounded, sanitized observations from Codex JSON events."""
import json
import os
import queue
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path
from . import checks as _checks

_MAX_LINE = 1024 * 1024
_MAX_TOTAL = 16 * 1024 * 1024
_MAX_EVENTS = 10000
_MODEL = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$')
_ENV = (*_checks._ENV_KEYS, 'HOME', 'USERPROFILE', 'APPDATA', 'LOCALAPPDATA', 'CODEX_HOME', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME')


def _executable(name):
    found = shutil.which(name)
    if found and (os.name != 'nt' or found.lower().endswith('.exe')):
        return found
    if os.name == 'nt' and found:
        base = Path(found).parent / 'node_modules' / '@openai' / 'codex'
        candidates = [p for d in ('bin', 'codex')
                      for p in base.glob(f'node_modules/@openai/codex-win32-*/vendor/*/{d}/codex.exe')]
        if len(candidates) == 1:
            return str(candidates[0])
    return None


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate key')
        result[key] = value
    return result


def run(root, argv, manifest_id, timeout=300):
    if not isinstance(manifest_id, str) or not _checks._ID.fullmatch(manifest_id):
        raise ValueError('invalid manifest id')
    if (not isinstance(argv, list) or len(argv) < 3 or
            any(not isinstance(a, str) or '\x00' in a for a in argv) or
            argv[0].lower() not in ('codex', 'codex.exe') or argv[1:3] != ['exec', '--json']):
        raise ValueError('expected codex exec --json')
    if type(timeout) not in (int, float) or not 0 < timeout <= 3600:
        raise ValueError('invalid timeout')
    model = None
    # Accept a small, unambiguous exec interface. Never parse child options
    # from descriptions, allow configuration overrides or change working root.
    tokens = iter(argv[3:])
    task_seen = False
    for arg in tokens:
        if arg in ('--model', '-m') or arg.startswith('--model='):
            if model is not None:
                raise ValueError('specify one public model label')
            model = arg[8:] if arg.startswith('--model=') else next(tokens, '')
            if not _MODEL.fullmatch(model):
                raise ValueError('invalid public model label')
        elif arg in ('--sandbox', '-s'):
            if next(tokens, '') not in ('read-only', 'workspace-write'):
                raise ValueError('unsupported sandbox mode')
        elif arg == '--ephemeral':
            continue
        elif (task_seen or not arg.strip() or arg.startswith('-')
              or arg in ('resume', 'review', 'help')):
            raise ValueError('unsupported exec option or task, see docs/codex.md')
        else:
            task_seen = True
    if not task_seen:
        raise ValueError('supply a task argument')
    summary = dict(requested_model=model, event_count=0, command_exit_codes=[],
                   process_exit_code=None, opening_manifest_id=manifest_id)
    failures = []
    executable = _executable(argv[0])
    if not executable:
        return [], [dict(stage='check', error_class='launch_error')], summary
    env = {k: os.environ[k] for k in _ENV if k in os.environ}
    try:
        proc = subprocess.Popen([executable, *argv[1:]], cwd=root, env=env, shell=False, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except (OSError, ValueError):
        return [], [dict(stage='check', error_class='launch_error')], summary
    q = queue.Queue(maxsize=32)
    stop = threading.Event()
    def put(value):
        while not stop.is_set():
            try:
                q.put(value, timeout=0.1)
                return
            except queue.Full:
                pass
    def reader():
        try:
            while not stop.is_set():
                line = proc.stdout.readline(_MAX_LINE + 1)
                put(line)
                if not line or len(line) > _MAX_LINE:
                    break
        except (OSError, ValueError):
            put(None)
    thread = threading.Thread(target=reader, daemon=True)
    thread.start()
    deadline = time.monotonic() + timeout
    complete = False
    error = None
    total = 0
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            error = 'timeout'; break
        try:
            line = q.get(timeout=remaining)
        except queue.Empty:
            error = 'timeout'; break
        if line == b'':
            break
        if line is None or len(line) > _MAX_LINE or not line.endswith(b'\n'):
            error = 'invalid_stream'; break
        total += len(line)
        if total > _MAX_TOTAL:
            error = 'invalid_stream'; break
        try:
            event = json.loads(line.decode('utf-8'), object_pairs_hook=_object,
                               parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
            if not isinstance(event, dict) or not isinstance(event.get('type'), str) or complete:
                raise ValueError()
        except (ValueError, UnicodeDecodeError, RecursionError):
            error = 'invalid_stream'; break
        summary['event_count'] += 1
        if summary['event_count'] > _MAX_EVENTS:
            summary['event_count'] = _MAX_EVENTS
            error = 'invalid_stream'; break
        kind = event['type']
        if kind == 'error':
            # Keep draining the stream in case the client retries. Preserve
            # the event as a failure even if a later turn completes.
            failures.append(dict(stage='check', error_class='reported_error'))
        if kind == 'turn.failed':
            error = 'reported_failure'; break
        if kind == 'turn.completed':
            complete = True
        if kind == 'item.completed':
            item = event.get('item')
            if not isinstance(item, dict) or not isinstance(item.get('type'), str):
                error = 'invalid_stream'; break
            if item['type'] == 'command_execution':
                code = item.get('exit_code')
                if type(code) is not int or not -(2**31) <= code < 2**31:
                    error = 'invalid_stream'; break
                summary['command_exit_codes'].append(code)
                if code:
                    failures.append(dict(stage='check', error_class='child_command_failed'))
    if error:
        proc.kill()
    try:
        summary['process_exit_code'] = proc.wait(timeout=max(0.01, deadline - time.monotonic()))
    except subprocess.TimeoutExpired:
        proc.kill(); summary['process_exit_code'] = proc.wait(); error = 'timeout'
    stop.set()
    thread.join(timeout=1)
    if not thread.is_alive():
        proc.stdout.close()
    if not error and not complete:
        error = 'incomplete_stream'
    if not error and summary['process_exit_code'] != 0:
        error = 'nonzero_exit'
    if error:
        failures.append(dict(stage='check', error_class=error))
    return [], failures, summary
