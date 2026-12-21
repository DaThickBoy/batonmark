import copy
import json
from pathlib import Path
import jsonschema
import pytest
from batonmark import schema

SCHEMA = json.loads(Path('schemas/v0.2/statement.schema.json').read_text())

@pytest.mark.parametrize("kind,value", [
    ("trace", "1" * 32),
    ("receipt", "sha256:" + "a" * 64),
    ("ci", "https://github.com/owner/repo/actions/runs/1"),
])
def test_link_terminator(kind, value):
    statement = json.loads(Path("fixtures/v0.2/receipt.json").read_bytes())
    statement["predicate"]["links"] = [{"kind": kind, "value": value + "\n"}]
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(statement, SCHEMA)
    with pytest.raises(ValueError):
        schema.validate(statement)


def artifact(path, role):
    return {'path': path, 'sha256': 'a' * 64, 'size': 1, 'role': role}

@pytest.mark.parametrize('outputs', [[], [artifact('out.txt', 'output')]])
def test_statement(outputs):
    result = schema.make('task', 1, artifact('in.txt', 'input'), outputs, [], [], [], [], [])
    jsonschema.validate(result, SCHEMA)
    schema.validate(result)
    assert result['subject'][0]['name'] == (outputs[0]['path'] if outputs else 'in.txt')

@pytest.mark.parametrize('mutation', [lambda s: s['predicate']['task'].update(attempt=0), lambda s: s['predicate'].update(checks=[{'name':'x','exit_code':0,'duration_ms':0,'manifest_id':'bad','level':'observed'}]), lambda s: s['predicate'].update(changes=[{'path':'x','status':'R','sha256_before':None,'sha256_after':None}])])
def test_invalid(mutation):
    result = schema.make('task', 1, artifact('in.txt', 'input'), [], [], [], [], [], [])
    mutation(result)
    with pytest.raises(ValueError): schema.validate(result)
    with pytest.raises(jsonschema.ValidationError): jsonschema.validate(result, SCHEMA)

def test_output_order_and_input_role():
    handoff = artifact('task.txt', 'input')
    outputs = [artifact(p, 'output') for p in ('b', 'a')]
    with pytest.raises(ValueError, match="ordered"):
        schema.make('task', 1, handoff, outputs, [], [], [], [], [])
    doc = schema.make('task', 1, handoff, [], [], [], [], [], [])
    doc['predicate']['task']['handoff']['role'] = 'output'
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(doc, SCHEMA)
    with pytest.raises(ValueError):
        schema.validate(doc)


def test_subject_binding():
    result = schema.make('task', 1, artifact('in.txt', 'input'), [], [], [], [], [], [])
    result['subject'][0]['name'] = 'other.txt'
    with pytest.raises(ValueError): schema.validate(result)

@pytest.mark.parametrize('status,before,after', [
    ('A', None, 'a' * 64), ('M', 'b' * 64, 'a' * 64),
    ('D', 'b' * 64, None), ('R', 'b' * 64, 'a' * 64),
])
def test_change_contract(status, before, after):
    change = {'path': 'out.txt', 'status': status, 'sha256_before': before, 'sha256_after': after}
    if status == 'R':
        change['old_path'] = 'old.txt'
    outputs = [] if status == 'D' else [artifact('out.txt', 'output')]
    result = schema.make('task', 1, artifact('in.txt', 'input'), outputs, [], [], [change], [], [])
    jsonschema.validate(result, SCHEMA)
    assert result['predicate']['output_evidence'] == ('present' if outputs else 'no output evidence')
    result['predicate']['changes'][0]['sha256_before'] = 'b' * 64 if status == 'A' else None
    with pytest.raises(ValueError):
        schema.validate(result)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(result, SCHEMA)


def test_cross_field_invariants():
    output = artifact('out.txt', 'output')
    change = {'path': 'out.txt', 'status': 'A', 'sha256_before': None, 'sha256_after': 'a' * 64}
    result = schema.make('task', 1, artifact('in.txt', 'input'), [output], [], [], [change], [], [])
    for mutate in (
        lambda p: p['changes'].append(copy.deepcopy(p['changes'][0])),
        lambda p: p['changes'][0].update(sha256_after='b' * 64),
        lambda p: p['changes'][0].update(path='CON'),
        lambda p: p.update(output_evidence='no output evidence'),
        lambda p: p['recorder'].update(version='wrong'),
    ):
        bad = copy.deepcopy(result)
        mutate(bad['predicate'])
        with pytest.raises(ValueError):
            schema.validate(bad)
    with pytest.raises(ValueError):
        schema.make('task', 1, artifact('out.txt', 'input'), [output], [], [], [], [], [])
