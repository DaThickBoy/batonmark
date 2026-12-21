import sys
from unittest.mock import patch
import pytest
from batonmark import codex

ID = 'sha256:' + '0' * 64

def run_stream(data, exit_code=0):
    real = codex.subprocess.Popen
    def launch(args, **kwargs):
        script = 'import sys; sys.stdout.buffer.write(bytes.fromhex(%r)); sys.exit(%d)' % (data.hex(), exit_code)
        return real([sys.executable, '-c', script], **kwargs)
    with patch('batonmark.codex._executable', return_value=sys.executable), patch('batonmark.codex.subprocess.Popen', side_effect=launch):
        return codex.run('.', ['codex', 'exec', '--json', '--model', 'test-model', 'sample'], ID)

def test_observations_are_sanitized():
    data = (b'{"type":"item.completed","item":{"type":"command_execution","exit_code":0,"command":"secret"}}\n'
            b'{"type":"turn.completed"}\n')
    checks, failures, summary = run_stream(data)
    assert checks == [] and failures == []
    assert summary == dict(requested_model='test-model', event_count=2, command_exit_codes=[0], process_exit_code=0, opening_manifest_id=ID)
    assert 'secret' not in repr(summary)

@pytest.mark.parametrize('data', [b'{}\n', b'{', b'{"type":"turn.failed"}\n', b'', b'{"type":"x","type":"y"}\n', b'{"type":"turn.completed"}\n{', b'{"type":"item.completed","item":{"type":"command_execution","exit_code":2147483648}}\n'])
def test_bad_stream(data):
    assert run_stream(data)[1]

def test_recovered_child_command():
    events = [b'{"type":"item.completed","item":{"type":"command_execution","exit_code":1}}',
              b'{"type":"item.completed","item":{"type":"command_execution","exit_code":0}}',
              b'{"type":"turn.completed"}']
    _, failures, summary = run_stream(b'\n'.join(events) + b'\n')
    assert summary["process_exit_code"] == 0
    assert summary["command_exit_codes"] == [1, 0]
    assert [f["error_class"] for f in failures] == ["child_command_failed"]


def test_nonzero_process():
    assert run_stream(b'{"type":"turn.completed"}\n', 1)[1]

def test_end_to_end(tmp_path, capsys):
    import json
    from pathlib import Path
    import jsonschema
    from batonmark import cli
    work = tmp_path / 'work'
    work.mkdir()
    (work / 'input').write_bytes(b'example')

    def call(*args, expected=0):
        status = cli.main(['--root', str(work), '--store', str(tmp_path / 'private'), *args])
        output = capsys.readouterr()
        assert status == expected, output
        return json.loads(output.out or output.err)

    call('open', 'sample', '--handoff', 'input', '--output', 'answer')
    real = codex.subprocess.Popen
    def launch(args, **kwargs):
        script = """from pathlib import Path
Path('answer').write_bytes(b'42')
print('{"type":"item.completed","item":{"type":"command_execution","exit_code":0,"command":"never-keep"}}')
print('{"type":"turn.completed"}')
"""
        return real([sys.executable, '-c', script], **kwargs)

    with patch('batonmark.codex._executable', return_value=sys.executable), patch('batonmark.codex.subprocess.Popen', side_effect=launch):
        call('codex', '--', 'codex', 'exec', '--json', '-m', 'demo', 'never-keep')
        call('codex', '--', 'codex', 'exec', '--json', expected=2)
    call('check', '--', sys.executable, '-c', 'pass')
    record = call('close')['record']
    doc = call('show', record)
    jsonschema.validate(doc, json.loads(Path('schemas/v0.2/statement.schema.json').read_text()))
    assert doc['predicate']['changes'][0]['status'] == 'A'
    assert 'never-keep' not in repr(doc)
    report = call('verify', record)
    assert report['codex']['declared']['requested_model'] == 'demo'
    assert report['codex']['reported']['command_exit_codes'] == [0]
    assert len(report['observed']) == 1
    (work / 'answer').write_bytes(b'43')
    call('verify', record, expected=3)


@pytest.mark.parametrize("options", [
    ["-mhidden"], ["-c", "model=hidden"], ["--profile", "other"], ["--oss"],
    ["--add-dir", "/"], ["-C", ".."], ["--cd=.."], ["--sandbox", "danger-full-access"],
    ["--dangerously-bypass-approvals-and-sandbox"], ["--model=x", "-m", "y"],
    ["--", "--cd", ".."], ["resume"],
])
def test_reject_scope_and_ambiguous_model(options):
    with patch('batonmark.codex.subprocess.Popen') as child, pytest.raises(ValueError):
        codex.run('.', ['codex', 'exec', '--json', *options], ID)
    child.assert_not_called()


def test_nonterminal_error_preserved():
    _, failures, summary = run_stream(b'{"type":"error"}\n{"type":"turn.completed"}\n')
    assert summary["event_count"] == 2 and summary["process_exit_code"] == 0
    assert failures[0]["error_class"] == "reported_error"


def test_reject_output():
    with pytest.raises(ValueError):
        codex.run('.', ['codex', 'exec', '--json', '-o', 'file'], ID)
