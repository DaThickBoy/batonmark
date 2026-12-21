import json
from batonmark import cli


def test_links_and_doctor(tmp_path, capsys):
    work = tmp_path / "work"
    work.mkdir()
    (work / "handoff").write_bytes(b"sample")
    store = tmp_path / "private"
    def call(*args, expected=0):
        status = cli.main(["--root", str(work), "--store", str(store), *args])
        output = capsys.readouterr()
        assert status == expected, output
        return json.loads(output.out or output.err)
    assert call("doctor")["status"] == "ok"
    assert not store.exists()
    call("open", "trial", "--handoff", "handoff")
    call("link", "trace", "a" * 32)
    call("link", "trace", "a" * 32, expected=2)
    call("link", "ci", "https://example.invalid", expected=2)
    record = call("close")["record"]
    report = call("verify", record)
    assert report["links"] == [{"kind": "trace", "value": "a" * 32}]
    assert report["links_source"] == "unsigned recorder claim"
    assert "external link contents" in report["not_assessed"]
