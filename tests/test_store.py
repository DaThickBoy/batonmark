import os
import subprocess
import sys
import pytest
from batonmark import canonical, schema
from batonmark.store import Store, default_path


def statement(name='task'):
    handoff = {'path': 'in.txt', 'sha256': '0' * 64, 'size': 0, 'role': 'input'}
    return schema.make(name, 1, handoff, [], [], [], [], [], [])


def test_store_and_duplicate(tmp_path):
    store = Store(tmp_path / 'store')
    item = statement()
    record = store.put(item)
    assert store.put(item) == record
    assert store.get(record) == item
    assert store.audit() == {'status': 'ok', 'records': [record], 'orphans': []}
    assert tmp_path not in default_path(tmp_path).parents


def test_draft(tmp_path):
    store = Store(tmp_path)
    store.save_draft('attempt-1', {'stage': 'open'})
    assert store.load_draft('attempt-1') == {'stage': 'open'}
    store.remove_draft('attempt-1')
    with pytest.raises(ValueError):
        store.save_draft('../bad', {})


def test_orphan_after_process_exit(tmp_path):
    store = Store(tmp_path)
    code = "from batonmark import canonical, schema; import os,sys; from pathlib import Path; s=schema.make('task',1,{'path':'in.txt','sha256':'0'*64,'size':0,'role':'input'},[],[],[],[],[],[]); h=canonical.identity(s)[7:]; p=Path(sys.argv[1])/'objects'/'sha256'/h[:2]/(h[2:]+'.json'); p.parent.mkdir(); f=p.open('xb'); f.write(canonical.dumps(s)); f.flush(); os.fsync(f.fileno()); os._exit(7)"
    child = subprocess.run([sys.executable, '-c', code, str(tmp_path)])
    assert child.returncode == 7
    assert store.audit()['status'] == 'incomplete'
    assert len(store.audit()['orphans']) == 1
    from batonmark import receipt
    with pytest.raises(ValueError, match="recovery"):
        receipt.begin(tmp_path, store, "new", 1, "task", [])
    assert not (tmp_path / "drafts" / "active").exists()
    with pytest.raises(ValueError):
        store.put(statement())


def test_torn_and_missing(tmp_path):
    store = Store(tmp_path)
    record = store.put(statement())
    with (tmp_path / 'log.jsonl').open('ab') as f:
        f.write(b'{')
    assert store.audit()['status'] == 'incomplete'
    store._object(record).unlink()
    assert store.audit()['status'] == 'mismatch'


def test_chain_corruption(tmp_path):
    store = Store(tmp_path)
    store.put(statement())
    store.put(statement('second'))
    path = tmp_path / 'log.jsonl'
    lines = path.read_bytes().splitlines()
    entry = canonical.loads(lines[1])
    entry['prev'] = 'sha256:' + '0' * 64
    path.write_bytes(lines[0] + b'\n' + canonical.dumps(entry) + b'\n')
    with pytest.raises(ValueError):
        store.audit()


def test_corrupt_object(tmp_path):
    store = Store(tmp_path)
    record = store.put(statement())
    store._object(record).write_bytes(b'{}')
    with pytest.raises(ValueError):
        store.audit()


def test_killed_during_staging(tmp_path):
    store = Store(tmp_path)
    code = """
import os, sys, time, stat
from batonmark import schema
from batonmark.store import Store
store = Store(sys.argv[1])
def pause(fd):
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        return
    print('ready', flush=True)
    time.sleep(60)
os.fsync = pause
task = dict(path='in', role='input', size=0, sha256='0'*64)
store.put(schema.make('sample', 1, task, [], [], [], [], [], []))
"""
    child = subprocess.Popen([sys.executable, '-c', code, str(tmp_path)], stdout=subprocess.PIPE)
    assert child.stdout.readline().strip() == b'ready'
    child.kill()
    child.wait(timeout=10)
    assert store.audit()['status'] == 'ok'
    assert not list((tmp_path / 'objects' / 'sha256').rglob('*.json'))


def test_duplicate_writers(tmp_path):
    Store(tmp_path)
    code = "from batonmark.store import Store; from batonmark import schema; import sys; s=schema.make('task',1,{'path':'in.txt','sha256':'0'*64,'size':0,'role':'input'},[],[],[],[],[],[]); print(Store(sys.argv[1]).put(s))"
    children = [subprocess.Popen([sys.executable, '-c', code, str(tmp_path)], stdout=subprocess.PIPE, stderr=subprocess.PIPE) for _ in range(2)]
    results = [child.communicate(timeout=15) for child in children]
    assert all(child.returncode == 0 for child in children), results
    assert results[0][0] == results[1][0]
    assert len(Store(tmp_path).audit()['records']) == 1


def test_session_lock(tmp_path):
    store = Store(tmp_path)
    code = "from batonmark.store import Store; import sys; s=Store(sys.argv[1]); print('ready',flush=True); exec(\"with s.session():\\n print('acquired',flush=True)\")"
    with store.session():
        child = subprocess.Popen([sys.executable, '-c', code, str(tmp_path)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        assert child.stdout.readline().strip() == b'ready'
        import time
        time.sleep(0.3)
        assert child.poll() is None
    out, err = child.communicate(timeout=15)
    assert child.returncode == 0, err
    assert b'acquired' in out
