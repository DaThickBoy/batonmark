from pathlib import Path
from generate_fixtures import generate
from batonmark import canonical, verify
from batonmark.store import Store


def test_generated(tmp_path):
    for version in ("v0", "v0.2"):
        for name in ("first", "second"):
            root = tmp_path / version / name
            generate(root, version)
            expected = Path("fixtures") / version
            assert {p.name for p in root.iterdir()} == {p.name for p in expected.iterdir()}
            for file in root.iterdir():
                assert file.read_bytes() == (expected / file.name).read_bytes()
            assert verify.verify(root, canonical.read(root / "receipt.json"))["integrity"] == "ok"


def test_mixed_store(tmp_path):
    store = Store(tmp_path / "store")
    docs = [canonical.read(Path("fixtures") / version / "receipt.json") for version in ("v0", "v0.2")]
    ids = [store.put(doc) for doc in docs]
    assert [store.get(item) for item in ids] == docs
    assert store.audit() == {"status": "ok", "records": ids, "orphans": []}
