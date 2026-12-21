import json
from pathlib import Path
import pytest
from batonmark import schema


def test_legacy_fixture():
    schema.validate(json.loads(Path('fixtures/v0/receipt.json').read_text(encoding='utf-8')))


def test_links():
    valid = [{'kind': 'receipt', 'value': 'sha256:' + 'a' * 64}, {'kind': 'trace', 'value': '1' * 32}, {'kind': 'ci', 'value': 'https://github.com/owner/repo/actions/runs/123'}]
    schema.validate_links(valid)
    for links in (valid * 2, valid * 22, [{'kind': 'trace', 'value': '0' * 32}], [{'kind': 'ci', 'value': valid[2]['value'] + '?x=1'}], [{'kind': 'receipt', 'value': 'A' * 64}], [{'kind': 'trace', 'value': '1' * 32, 'extra': 1}]):
        with pytest.raises(ValueError):
            schema.validate_links(links)


def test_version_mixing():
    old = json.loads(Path('fixtures/v0/receipt.json').read_text(encoding='utf-8'))
    old['predicate']['links'] = []
    with pytest.raises(ValueError): schema.validate(old)
    old['predicateType'] = schema._PREDICATE_V2
    with pytest.raises(ValueError): schema.validate(old)
    old['predicate']['recorder']['version'] = '0.2.0'
    schema.validate(old)
