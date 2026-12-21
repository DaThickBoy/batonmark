from pathlib import Path
from generate_fixtures import generate
from batonmark import canonical, verify


def test_generated(tmp_path):
    for name in ("first", "second"):
        root = tmp_path / name
        generate(root)
        for file in root.iterdir():
            assert file.read_bytes() == (Path("fixtures/v0") / file.name).read_bytes()
        doc = canonical.read(root / "receipt.json")
        assert verify.verify(root, doc)["integrity"] == "ok"
