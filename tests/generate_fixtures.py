"""Regenerate the public example using only synthetic bytes."""
from pathlib import Path
from batonmark import canonical, manifest, schema


def generate(root, version="v0.2"):
    root.mkdir(exist_ok=True, parents=True)
    for name, content in {"task.txt": b"sample task\n", "output.txt": b"sample result\n"}.items():
        (root / name).write_bytes(content)
    outputs = manifest.capture(root, ["output.txt"])
    handoff, = manifest.capture(root, ["task.txt"], "input")
    receipt = schema.make("sample", 1, handoff, outputs, [], [], [], [], [], links=[
        {"kind": "receipt", "value": "sha256:" + "a" * 64},
        {"kind": "trace", "value": "1" * 32},
        {"kind": "ci", "value": "https://github.com/example/project/actions/runs/123"},
    ])
    if version == "v0":
        receipt["predicateType"] = "https://github.com/DaThickBoy/batonmark/blob/main/spec/task-receipt/v0.md"
        receipt["predicate"]["recorder"]["version"] = "0.1.0"
        del receipt["predicate"]["links"]
    elif version != "v0.2":
        raise ValueError("unknown fixture version")
    schema.validate(receipt)
    (root / "manifest.json").write_bytes(canonical.dumps(outputs))
    (root / "receipt.json").write_bytes(canonical.dumps(receipt))


if __name__ == "__main__":
    generate(Path("fixtures/v0.2"))
