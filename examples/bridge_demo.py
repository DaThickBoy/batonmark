"""Exercise an offline handoff between two synthetic workers. No model is invoked."""
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    with tempfile.TemporaryDirectory() as temp:
        base = Path(temp)
        work = base / "work"
        work.mkdir()
        def execute(*args):
            subprocess.run([sys.executable, "-m", "batonmark", "--store",
                            str(base / "private"), *args], cwd=work, check=True)

        (work / "handoff.txt").write_bytes(b"synthetic task 001")
        execute("open", "relay", "--handoff", "handoff.txt", "--output", "result.txt")
        (work / "result.txt").write_bytes(b"sample output")
        execute("check", "--name", "compare", "--", sys.executable, "-c",
                "from pathlib import Path; assert Path('result.txt').read_bytes()==b'sample output'")
        execute("review", "synthetic-reviewer", "accepted")
        execute("close")
        from batonmark.store import Store
        record, = Store(base / "private").audit()["records"]
        execute("verify", record)


if __name__ == "__main__":
    main()
