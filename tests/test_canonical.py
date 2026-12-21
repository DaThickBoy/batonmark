import pytest
import rfc8785
from hypothesis import given, strategies as st
from batonmark import canonical as c, manifest, verify


@given(st.dictionaries(st.text(alphabet="aAz09\n"), st.lists(
    st.none() | st.booleans() | st.integers(-c.SAFE, c.SAFE) | st.text(), max_size=8), max_size=6))
def test_oracle(value):
    assert c.dumps(value) == rfc8785.dumps(value)
    assert c.loads(c.dumps(value)) == value


@pytest.mark.parametrize("data", [b'{"k":0,"\\u006b":1}', b'-0', b'1.0', b'1e2',
    b'NaN', b'Infinity', b'"\\ud800"', b'9007199254740992', b'\xef\xbb\xbf{}',
    b'{"\\u00ff":0}', b'['*50+b']'*50, b'\xff'])
def test_invalid(data):
    with pytest.raises(ValueError):
        c.loads(data)


def test_bounds(monkeypatch):
    monkeypatch.setattr(c, 'LIMIT', 5)
    with pytest.raises(ValueError):
        c.loads(b'      1')


def test_mixed(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.write_bytes(b"one")
    b.write_bytes(b"two")
    items = manifest.capture(tmp_path, ["b", "a"])
    assert verify.verify(tmp_path, items)["integrity"] == "ok"
    a.unlink()
    assert verify.verify(tmp_path, items)["integrity"] == "incomplete"
    b.write_bytes(b"bad")
    report = verify.verify(tmp_path, items)
    assert report["integrity"] == "mismatch"
    assert [r["status"] for r in report["artifacts"]] == ["missing", "mismatch"]
    assert verify.verify(tmp_path, [])["integrity"] == "incomplete"
