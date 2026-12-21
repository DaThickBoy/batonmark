"""A bounded integer-only profile of RFC 8785."""
import hashlib
import json

LIMIT = 8 * 1024 * 1024
SAFE = 2**53 - 1


def _reject(*args):
    raise ValueError("outside canonical profile")


def _pairs(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key")
    return result


def _int(token):
    if token == "-0" or len(token) > 17:
        _reject()
    return int(token)


def _check(obj, budget, depth=0):
    budget[0] -= 1
    if budget[0] < 0 or depth > 48:
        _reject()
    if type(obj) is dict:
        for key, value in obj.items():
            if type(key) is not str or not key.isascii():
                _reject()
            _check(value, budget, depth + 1)
    elif type(obj) is list:
        for value in obj:
            _check(value, budget, depth + 1)
    elif type(obj) is str:
        obj.encode("utf-8")
    elif type(obj) is int:
        if abs(obj) > SAFE:
            _reject()
    elif obj is not None and type(obj) is not bool:
        _reject()


def dumps(obj):
    _check(obj, [200000])
    data = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    if len(data) > LIMIT:
        _reject()
    return data


def loads(data):
    if type(data) is not bytes or len(data) > LIMIT:
        _reject()
    text = data.decode("utf-8")
    # Limit structural work before allocating the decoded tree.
    quoted = escaped = False
    depth = 0
    budget = 200000
    for ch in text:
        if quoted:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                quoted = False
        elif ch == '"':
            quoted = True
        elif ch in "[{,":
            depth += ch != ","
            budget -= 1
            if depth > 48 or budget < 0:
                _reject()
        elif ch in "]}":
            depth -= 1
    obj = json.loads(text, object_pairs_hook=_pairs, parse_int=_int,
                     parse_float=_reject, parse_constant=_reject)
    dumps(obj)
    return obj


def identity(obj):
    return "sha256:" + hashlib.sha256(dumps(obj)).hexdigest()


def read(path):
    with path.open("rb") as stream:
        return loads(stream.read(LIMIT + 1))
