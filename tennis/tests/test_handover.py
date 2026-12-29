"""Two computers, one GitHub: the record is pushed on top of whatever is there, code changes never block it, and only one desk may write."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import desk
import feeds
import ledger


def run(where, *a):
    r = subprocess.run(['git', '-C', str(where), *a], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


@pytest.fixture
def two(tmp_path):
    hub, one = tmp_path / 'hub.git', tmp_path / 'one'
    subprocess.run(['git', 'init', '-q', '--bare', '-b', 'main', str(hub)], check=True)
    subprocess.run(['git', 'clone', '-q', str(hub), str(one)], check=True, capture_output=True)
    for k, v in (('user.name', 'Real Person'), ('user.email', 'real@person.example')):
        run(one, 'config', k, v)
    run(one, 'checkout', '-q', '-b', 'main')
    (one / 'tennis' / 'paper').mkdir(parents=True)
    (one / 'tennis' / 'code.py').write_text('1\n')
    (one / 'tennis' / 'paper' / 'desk_owner.json').write_text('{"desk": "cloud"}\n')
    run(one, 'add', '.')
    run(one, 'commit', '-q', '-m', 'start')
    run(one, 'push', '-q', 'origin', 'main')
    pc = tmp_path / 'pc'
    subprocess.run(['git', 'clone', '-q', str(hub), str(pc)], check=True, capture_output=True)
    return hub, one, pc


def test_the_record_goes_up_and_only_one_desk_writes(two, tmp_path, monkeypatch, capsys):
    hub, cloud, pc = two

    def be(folder, name):
        monkeypatch.setattr(desk, 'HERE', folder / 'tennis')
        monkeypatch.setattr(desk, 'DESK', name)
        monkeypatch.setattr(desk, 'PUSH', True)
        monkeypatch.setattr(ledger, 'FILE', folder / 'tennis' / 'paper' / 'ledger.jsonl')
        monkeypatch.setattr(feeds, 'LIVE', tmp_path / ('live_' + name))
        feeds.LIVE.mkdir(exist_ok=True)
    top = lambda f: run(hub, 'show', 'main:tennis/' + f)
    be(cloud, 'cloud')
    assert desk.mine()
    ledger.add([('note', {'x': 1})])
    desk.push()
    assert len(top('paper/ledger.jsonl').splitlines()) == 1 and run(cloud, 'status', '--short') == ''            # folder left clean
    assert 'real@person.example' not in run(hub, 'log', '-1', '--format=%ae %ce', 'main')     # the owner's address never goes out
    before = run(hub, 'rev-parse', 'main')
    desk.push()
    assert run(hub, 'rev-parse', 'main') == before                                                                   # nothing new, no commit
    # the PC takes over: names itself, catches up, writes
    be(pc, 'pc')
    assert not desk.mine()
    desk.update()
    desk.claim()
    assert desk.mine() and len(ledger.read()) == 1
    # the cloud desk was in the middle of a round: its last line still counts and does not take the ledger back
    be(cloud, 'cloud')
    ledger.add([('note', {'x': 1.5})])
    assert desk.push()
    be(pc, 'pc')
    desk.update()
    assert desk.mine() and len(ledger.read()) == 2 and json.loads(top('paper/desk_owner.json'))['desk'] == 'pc'
    ledger.add([('note', {'x': 2})])
    desk.push()
    assert len(top('paper/ledger.jsonl').splitlines()) == 3
    # the cloud desk sees it and stops; even if it had written, its lines are refused
    be(cloud, 'cloud')
    assert not desk.mine()
    ledger.add([('note', {'x': 99})])
    desk.push()
    assert 'push refused' in capsys.readouterr().out and len(top('paper/ledger.jsonl').splitlines()) == 3
    with pytest.raises(SystemExit):
        desk.update()                                                       # and it never throws its own lines away
    # code changed on GitHub: the record still goes up, and the PC's own code is left alone
    other = tmp_path / 'other'
    subprocess.run(['git', 'clone', '-q', str(hub), str(other)], check=True, capture_output=True)
    (other / 'tennis' / 'code.py').write_text('2\n')
    (other / 'tennis' / 'paper' / 'research').mkdir()
    (other / 'tennis' / 'paper' / 'research' / 'note.json').write_text('{}\n')
    run(other, 'add', '.')
    run(other, '-c', 'user.name=x', '-c', 'user.email=x@x', 'commit', '-qam', 'code')
    run(other, 'push', '-q', 'origin', 'main')
    be(pc, 'pc')
    ledger.add([('note', {'x': 3})])
    assert desk.push()
    assert len(top('paper/ledger.jsonl').splitlines()) == 4 and top('code.py') == '2' and (pc / 'tennis' / 'code.py').read_text() == '1\n'
    assert top('paper/research/note.json') == '{}'                                      # a note from elsewhere is not wiped, and arrives
    desk.fresh_notes()
    assert (pc / 'tennis' / 'paper' / 'research' / 'note.json').exists()
    ledger.add([('note', {'x': 4})])
    with pytest.raises(SystemExit):
        desk.update()
    desk.push()
    desk.update()                                                           # asked to, the PC takes the new code and keeps its record
    assert (pc / 'tennis' / 'code.py').read_text() == '2\n' and len(ledger.read()) == 5 and run(pc, 'status', '--short') == ''


def test_offline_is_not_a_reason_to_stop(two, monkeypatch):
    _, cloud, _ = two
    monkeypatch.setattr(desk, 'HERE', cloud / 'tennis')
    monkeypatch.setattr(desk, 'PUSH', True)
    run(cloud, 'remote', 'set-url', 'origin', str(cloud / 'nowhere'))
    assert desk.mine()
    desk.push()
