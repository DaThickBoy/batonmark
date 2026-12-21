import pytest
from batonmark import digest, manifest, schema, verify


def test_replacement_does_not_hide_results(tmp_path, monkeypatch):
    for name in "abc":
        (tmp_path / name).write_bytes(b"x")
    items = manifest.capture(tmp_path, list("abc"))
    (tmp_path / "a").unlink()
    (tmp_path / "a").mkdir()
    (tmp_path / "b").write_bytes(b"xx")
    result = verify.verify(tmp_path, items)
    assert [r["status"] for r in result["artifacts"]] == ["mismatch", "mismatch", "ok"]
    assert result["integrity"] == "mismatch"

    def denied(*args):
        raise PermissionError
    monkeypatch.setattr(digest, "read", denied)
    assert verify.verify(tmp_path, items)["integrity"] == "incomplete"


@pytest.mark.parametrize("data,reason", [
    (b"a", "file shorter than recorded"),
    (b"abc", "file longer than recorded"),
    (b"cd", "SHA-256 differs"),
])
def test_specific_mismatch(tmp_path, data, reason):
    f = tmp_path / "example"
    f.write_bytes(b"ab")
    items = manifest.capture(tmp_path, ["example"])
    f.write_bytes(data)
    assert verify.verify(tmp_path, items)["artifacts"][0]["reason"] == reason


def test_rejected_aliases(tmp_path):
    for path in ("CONIN$", "conout$.txt", "CON .txt", "a\u00a0", "b\u202e", "c\u200b"):
        with pytest.raises(ValueError):
            digest.validate_path(path)
    with pytest.raises(ValueError):
        manifest.capture(tmp_path, ["é", "e\u0301"])


def test_statement_constraints(tmp_path):
    (tmp_path / "input").write_bytes(b"x")
    (tmp_path / "output").write_bytes(b"y")
    handoff, = manifest.capture(tmp_path, ["input"], "input")
    outputs = manifest.capture(tmp_path, ["output"])
    for task in (" ", "\udfff"):
        with pytest.raises(ValueError):
            schema.make(task, 1, handoff, outputs, [], [], [], [], [])
    for source in ("input", "output"):
        change = dict(old_path=source, path="output", status="R",
                      sha256_before="a"*64, sha256_after=outputs[0]["sha256"])
        with pytest.raises(ValueError):
            schema.make("task", 1, handoff, outputs, [], [], [change], [], [])
