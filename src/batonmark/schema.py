"""Construction and validation of version zero task statements."""
import re

from . import canonical, digest, manifest

_TYPE = 'https://in-toto.io/Statement/v1'
_PREDICATE = 'https://github.com/DaThickBoy/batonmark/blob/main/spec/task-receipt/v0.md'
_PREDICATE_V2 = 'https://github.com/DaThickBoy/batonmark/blob/main/spec/task-receipt/v0.2.md'
_HEX = re.compile(r'^[0-9a-f]{64}$')


def _object(value, keys):
    if not isinstance(value, dict) or set(value) != set(keys):
        raise ValueError('invalid object fields')


def _string(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('expected nonempty string')


def _integer(value, minimum=None):
    if type(value) is not int or (minimum is not None and value < minimum):
        raise ValueError('invalid integer')


def _hash(value):
    if not isinstance(value, str) or not _HEX.fullmatch(value):
        raise ValueError('invalid digest')


def validate_links(links):
    if not isinstance(links, list) or len(links) > 64:
        raise ValueError('invalid links')
    seen = set()
    patterns = {
        'receipt': r'sha256:[0-9a-f]{64}',
        'trace': r'[0-9a-f]{32}',
        'ci': r'https://github\.com/[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})/[A-Za-z0-9_.-]{1,100}/actions/runs/[1-9][0-9]{0,19}',
    }
    for link in links:
        _object(link, ('kind', 'value'))
        kind, value = link['kind'], link['value']
        if not isinstance(kind, str) or kind not in patterns or not isinstance(value, str) or not re.fullmatch(patterns[kind], value):
            raise ValueError('invalid link')
        if kind == 'trace' and value == '0' * 32:
            raise ValueError('invalid trace')
        if kind == 'ci' and (value.split('/')[3].endswith('-') or value.split('/')[4] in ('.', '..')):
            raise ValueError('invalid CI link')
        if (kind, value) in seen:
            raise ValueError('duplicate link')
        seen.add((kind, value))


def validate(statement):
    canonical.dumps(statement)
    _object(statement, ('_type', 'subject', 'predicateType', 'predicate'))
    if statement['_type'] != _TYPE or statement['predicateType'] not in (_PREDICATE, _PREDICATE_V2):
        raise ValueError('invalid statement type')
    subjects = statement['subject']
    if not isinstance(subjects, list) or not subjects:
        raise ValueError('subject required')
    for subject in subjects:
        _object(subject, ('name', 'digest'))
        digest.validate_path(subject['name'])
        _object(subject['digest'], ('sha256',))
        _hash(subject['digest']['sha256'])
    p = statement['predicate']
    fields = ('task', 'outputs', 'output_evidence', 'recorder', 'changes',
              'checks', 'failures', 'review', 'approval')
    if statement['predicateType'] == _PREDICATE_V2:
        fields += ('links',)
        if isinstance(p, dict) and 'links' in p:
            validate_links(p['links'])
    if isinstance(p, dict) and 'codex' in p:
        fields += ('codex',)
        _codex(p['codex'])
    _object(p, fields)
    task = p['task']
    _object(task, ('id', 'attempt', 'handoff'))
    _string(task['id'])
    _integer(task['attempt'], 1)
    if not isinstance(p['outputs'], list):
        raise ValueError('outputs must be a list')
    manifest.validate([task['handoff'], *p['outputs']])
    if p['outputs'] != sorted(p['outputs'], key=lambda item: item['path']):
        raise ValueError('outputs must be ordered by path')
    if task['handoff']['role'] != 'input' or any(a['role'] != 'output' for a in p['outputs']):
        raise ValueError('invalid artifact role')
    output_map = {manifest.path_key(a['path']): a for a in p['outputs']}
    if manifest.path_key(task['handoff']['path']) in output_map:
        raise ValueError('input and output overlap')
    if p['output_evidence'] != ('present' if p['outputs'] else 'no output evidence'):
        raise ValueError('incorrect output evidence')
    if p['recorder'] != {'name': 'batonmark', 'version': '0.2.0' if statement['predicateType'] == _PREDICATE_V2 else '0.1.0'}:
        raise ValueError('invalid recorder')
    expected = p['outputs'] or [task['handoff']]
    if subjects != [{'name': a['path'], 'digest': {'sha256': a['sha256']}} for a in expected]:
        raise ValueError('subjects do not match artifacts')
    for name in ('changes', 'checks', 'failures', 'review', 'approval'):
        if not isinstance(p[name], list):
            raise ValueError('expected list')
    seen = {manifest.path_key(task['handoff']['path'])}
    for change in p['changes']:
        if not isinstance(change, dict):
            raise ValueError('invalid change')
        keys = ('path', 'status', 'sha256_before', 'sha256_after')
        if change.get('status') == 'R':
            keys += ('old_path',)
        _object(change, keys)
        digest.validate_path(change['path'])
        status = change['status']
        if status not in ('A', 'M', 'D', 'R'):
            raise ValueError('invalid status')
        if status == 'R':
            old_key = manifest.path_key(digest.validate_path(change['old_path']))
            if old_key in seen or old_key in output_map:
                raise ValueError('conflicting rename source')
            seen.add(old_key)
        key = manifest.path_key(change['path'])
        if key in seen:
            raise ValueError('duplicate change')
        seen.add(key)
        before, after = change['sha256_before'], change['sha256_after']
        if status == 'A':
            if before is not None:
                raise ValueError('added file has before digest')
        else:
            _hash(before)
        if status == 'D':
            if after is not None or key in output_map:
                raise ValueError('deleted file has output')
        else:
            _hash(after)
            if key not in output_map or output_map[key]['path'] != change['path'] or output_map[key]['sha256'] != after:
                raise ValueError('change does not match output')
    for check in p['checks']:
        _object(check, ('name', 'exit_code', 'duration_ms', 'manifest_id', 'level'))
        _string(check['name'])
        _integer(check['exit_code'])
        _integer(check['duration_ms'], 0)
        if not isinstance(check['manifest_id'], str) or not re.fullmatch(r'sha256:[0-9a-f]{64}', check['manifest_id']):
            raise ValueError('invalid manifest id')
        if check['level'] not in ('observed', 'reported'):
            raise ValueError('invalid level')
    for failure in p['failures']:
        _object(failure, ('stage', 'error_class'))
        _string(failure['stage'])
        _string(failure['error_class'])
    if 'codex' in p:
        run = p['codex']
        failed = (run['process_exit_code'] != 0 or not run['event_count']
                  or any(run['command_exit_codes']))
        if failed and not any(f['stage'] == 'codex' for f in p['failures']):
            raise ValueError('missing Codex failure')
    for field in ('review', 'approval'):
        for item in p[field]:
            _object(item, ('role', 'verdict'))
            _string(item['role'])
            _string(item['verdict'])


def _codex(run):
    _object(run, ('requested_model', 'opening_manifest_id', 'process_exit_code',
                  'command_exit_codes', 'event_count'))
    model = run['requested_model']
    if model is not None:
        _string(model)
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}', model):
            raise ValueError('invalid model')
    ref = run['opening_manifest_id']
    if not isinstance(ref, str) or not re.fullmatch(r'sha256:[0-9a-f]{64}', ref):
        raise ValueError('invalid opening manifest')
    _integer(run['event_count'], 0)
    codes = run['command_exit_codes']
    if not isinstance(codes, list) or not len(codes) <= run['event_count'] <= 10000:
        raise ValueError('invalid event count')
    for code in codes:
        _integer(code, -(2**31))
        if code >= 2**31:
            raise ValueError('invalid command exit')
    if run['process_exit_code'] is not None:
        _integer(run['process_exit_code'], -(2**31))
        if run['process_exit_code'] >= 2**32:
            raise ValueError('invalid process exit')


def make(task_id, attempt, handoff, outputs, checks, failures, changes, review, approval, links=None):
    artifacts = outputs or [handoff]
    result = {
        '_type': _TYPE,
        'subject': [{'name': a['path'], 'digest': {'sha256': a['sha256']}} for a in artifacts],
        'predicateType': _PREDICATE_V2,
        'predicate': {
            'task': {'id': task_id, 'attempt': attempt, 'handoff': handoff},
            'outputs': outputs,
            'output_evidence': 'present' if outputs else 'no output evidence',
            'recorder': {'name': 'batonmark', 'version': '0.2.0'},
            'links': [] if links is None else links,
            'changes': changes, 'checks': checks, 'failures': failures,
            'review': review, 'approval': approval,
        },
    }
    validate(result)
    return result
