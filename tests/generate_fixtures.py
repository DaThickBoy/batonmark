"""Regenerate the public example using only synthetic bytes."""
from pathlib import Path
from batonmark import canonical, manifest, schema


def generate(root):
    root.mkdir(exist_ok=True, parents=True)
    for name, content in {"task.txt": b"sample task\n", "output.txt": b"sample result\n"}.items():
        (root / name).write_bytes(content)
    outputs = manifest.capture(root, ["output.txt"])
    handoff, = manifest.capture(root, ["task.txt"], "input")
    receipt = schema.make("sample", 1, handoff, outputs, [], [], [], [], [])
    (root / "manifest.json").write_bytes(canonical.dumps(outputs))
    (root / "receipt.json").write_bytes(canonical.dumps(receipt))


if __name__ == "__main__":
    generate(Path("fixtures/v0"))
