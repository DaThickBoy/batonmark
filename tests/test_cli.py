import json
import sys

import pytest
from batonmark import cli


@pytest.fixture
def context(tmp_path):
    root = tmp_path / 'work'
    root.mkdir()
    (root / 'handoff.txt').write_text('handoff')
    store = tmp_path / 'store'
    return root, store


def call(context, capsys, *args):
    root, store = context
    rc = cli.main(['--root', str(root), '--store', str(store), *args])
    out = capsys.readouterr()
    return rc, json.loads(out.out or out.err)


def test_lifecycle_and_integrity(context, capsys):
    root, _ = context
    (root / 'old.txt').write_text('before')
    assert call(context, capsys, 'init')[0] == 0
    assert call(context, capsys, 'open', 'task', '--handoff', 'handoff.txt', '--output', 'old.txt')[0] == 0
    (root / 'old.txt').write_text('after')
    (root / 'new.txt').write_text('new')
    assert call(context, capsys, 'attach', 'new.txt')[0] == 0
    rc, result = call(context, capsys, 'check', '--name', 'tests', '--', sys.executable, '-c', 'raise SystemExit(7)')
    assert rc == 1 and result['check']['exit_code'] == 7
    assert call(context, capsys, 'review', 'reviewer', 'pass')[0] == 0
    assert call(context, capsys, 'approve', 'owner', 'yes')[0] == 0
    rc, result = call(context, capsys, 'close')
    assert rc == 5
    record = result['record']
    rc, document = call(context, capsys, 'show', record)
    # A late attachment has no opening snapshot to prove it was added.
    assert rc == 0 and {x['status'] for x in document['predicate']['changes']} == {'M'}
    assert {x['name'] for x in document['subject']} == {'old.txt', 'new.txt'}
    assert document['predicate']['failures'][0]['error_class'] == 'nonzero_exit'
    assert call(context, capsys, 'audit')[0] == 0
    rc, report = call(context, capsys, 'verify', record)
    assert rc == 5 and report["integrity"] == "ok"
    assert report["outputs_without_change_claim"] == ["new.txt"]
    assert call(context, capsys, 'open', 'task', '--handoff', 'handoff.txt')[0] == 2
    (root / 'old.txt').write_text('tampered')
    assert call(context, capsys, 'verify', record)[0] == 3
    (root / 'old.txt').unlink()
    assert call(context, capsys, 'verify', record)[0] == 4
    assert call(context, capsys, 'show', 'not-an-id')[0] == 2
    assert 'raise SystemExit' not in json.dumps(document)


def test_deletion_and_missing_output(context, capsys):
    root, _ = context
    (root / 'deleted.txt').write_text('before')
    assert call(context, capsys, 'open', 'delete', '--handoff', 'handoff.txt', '--output', 'deleted.txt', '--output', 'missing.txt')[0] == 0
    (root / 'deleted.txt').unlink()
    rc, result = call(context, capsys, 'close')
    assert rc == 5 and result['output_evidence'] == 'no output evidence'
    assert result['missing_outputs'] == ['missing.txt']
    assert {'stage': 'capture', 'error_class': 'missing_output'} in result['failures']
    _, document = call(context, capsys, 'show', result['record'])
    assert document['subject'][0]['name'] == 'handoff.txt'
    assert document['predicate']['changes'][0]['status'] == 'D'


def test_check_becomes_stale_after_mutation(context, capsys):
    root, _ = context
    (root / 'out.txt').write_text('first')
    assert call(context, capsys, 'open', 'stale', '--handoff', 'handoff.txt', '--output', 'out.txt')[0] == 0
    assert call(context, capsys, 'check', '--', sys.executable, '-c', 'pass')[0] == 0
    (root / 'out.txt').write_text('second')
    _, result = call(context, capsys, 'close')
    rc, report = call(context, capsys, 'verify', result['record'])
    assert rc == 6
    assert any(x.get('stale') for x in report['observed'])


def test_repeated_checks_and_changed_handoff(context, capsys):
    root, _ = context
    assert call(context, capsys, 'open', 'repeat', '--handoff', 'handoff.txt')[0] == 0
    for _ in range(2):
        assert call(context, capsys, 'check', '--', sys.executable, '-c', 'pass')[0] == 0
    (root / 'handoff.txt').write_text('changed')
    assert call(context, capsys, 'check', '--', sys.executable, '-c', 'pass')[0] == 2
    (root / 'handoff.txt').write_text('handoff')
    _, result = call(context, capsys, 'close')
    _, document = call(context, capsys, 'show', result['record'])
    assert len(document['predicate']['checks']) == 2
