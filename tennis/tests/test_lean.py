"""The low-memory road must give the plain road's answers, and a computer short of memory must keep working with yesterday's models."""
import json
import os
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import brain
import desk
import feeds
import lean
import loop
import model
import players
import ratings


def season(n=700, seed=3):
    """an invented season: 40 players, four surfaces, gaps in the statistics and in the prices"""
    r = np.random.default_rng(seed)
    w = r.integers(1, 41, n)
    l = (w + r.integers(1, 40, n) - 1) % 40 + 1
    day = pd.Timestamp('2024-01-01') + pd.to_timedelta(np.sort(r.integers(0, 300, n)), 'D')
    d = pd.DataFrame({'id': np.arange(n), 'when': day, 'day': day, 'timed': False, 'tour': 'atp', 'level': r.choice(['itf', 'chall', 'tour', 'slam'], n), 'code': 5, 'surface': r.choice(['hard', 'clay', 'grass', 'indoor'], n), 'best_of': 3, 'status': r.choice(['done', 'done', 'done', 'ret', 'wo'], n),
                      'event': r.choice(['ATP 250 - Lyon', 'Challenger - Rome', 'M15 - Bali'], n), 'w': w, 'l': l, 'minutes': np.where(r.random(n) < .5, np.nan, 95.), 'sets': [[[6, 4], [6, int(x)]] for x in r.integers(0, 5, n)]})
    d.loc[d.status == 'wo', 'sets'] = d.sets.map(lambda x: [])
    for s, side in (('w', 'winner_'), ('l', 'loser_')):
        d[s + '_svpt'] = np.where(r.random(n) < .3, np.nan, r.integers(40, 90, n))
        d[s + '_1stWon'], d[s + '_2ndWon'] = np.floor(d[s + '_svpt'] * .4), np.floor(d[s + '_svpt'] * .2)
        d[side + 'rank'], d[side + 'age'], d[side + 'ht'], d[side + 'hand'] = r.integers(1, 900, n), r.uniform(17, 38, n), np.where(r.random(n) < .4, np.nan, 185.), r.choice(['L', 'R', 'U'], n)
        for c in ('open', 'close'):
            d['%s_%s' % (s, c)] = np.where(np.arange(n) % 3 == 0, np.nan, r.uniform(1.8, 2., n))
    return d


def test_ratings_from_columns_equal_the_locked_ones(tmp_path):
    d = season()
    whole = ratings.run(d)
    s = lean.slim(d)
    f = ratings.coin(d)
    t = lambda x, y: (np.where(f, s[x], s[y]), np.where(f, s[y], s[x]))
    both = np.isfinite(s.w_n) & np.isfinite(s.l_n)
    z = lambda x: np.nan_to_num(np.where(both, x, 0.))
    c = dict(day=s.day, tour=s.tour, surf=s.surf, lev=s.level, bo=s.bo, ev=s.ev.cat.codes.astype('int32'), evy=s.evy.cat.codes.astype('int32'), win=f.astype('int8'), done=s.status == 0, played=s.status < 2, ret=(s.status == 1).astype('int8'), minutes=s.minutes)
    c['a'], c['b'] = (x.astype('int32') for x in t('w', 'l'))
    c['ga'], c['gb'] = (x.astype(float) for x in t('gw', 'gl'))
    (n1, n2), (w1, w2) = t('w_n', 'l_n'), t('w_won', 'l_won')
    c.update(na=z(n1), nb=z(n2), wa=z(w1), wb=z(w2), cl=ratings.fair2(*t('w_close', 'l_close')), op=ratings.fair2(*t('w_open', 'l_open')))
    for k, x in (('rk', '_rank'), ('ag', '_age'), ('hts', '_ht'), ('lf', '_hand')):
        c[k] = np.stack(t('w' + x, 'l' + x), 1)
    c = {k: np.asarray(v) for k, v in c.items()}
    out, sh = lean.walk(c, {'players': 41, 'ev': 99, 'evy': 2000}, 500)
    names = [k + i for i in '12' for k in ratings.NAMES] + ratings.SHARED
    assert len(out) == 200 and np.array_equal(np.concatenate([out[:, 0], out[:, 1], sh], 1), whole[names].to_numpy(np.float32)[500:], equal_nan=True)


def test_trees_without_spare_copies_are_the_same_trees():
    r = np.random.default_rng(0)
    X = r.normal(size=(4000, 5)).astype(np.float32)
    y, sg = (X[:, 0] + r.normal(size=4000) > 0).astype(float), [-1., 1., -1., 1., 1.]
    p = dict(model.TREES, min_data_in_leaf=50)
    a = model.Trees(p, 20).fit(X, y, sg)
    b = lean.trees(p, 20, (lambda Z: np.copyto(Z, X), 4000, np.float32), y, sg)
    assert np.array_equal(a(X), b(X)) and np.array_equal(lean.ask(b, X), b(X))


def test_player_list_from_names_or_from_matches():
    d = season().assign(w_name=lambda x: 'Player Number' + x.w.map(lambda i: chr(97 + i // 26) + chr(97 + i % 26)), l_name=lambda x: 'Player Number' + x.l.map(lambda i: chr(97 + i // 26) + chr(97 + i % 26)))
    one = players.Players(d)
    two = players.Players(names=one.g.drop(columns=['key']).copy(), last=d.day.max())
    for i in (1, 17, 40):
        n = 'Player Number' + chr(97 + i // 26) + chr(97 + i % 26)
        assert one.find(n, 'atp') == two.find(n, 'atp') == i


def test_short_of_memory_keeps_yesterdays_models(tmp_path, monkeypatch):
    (tmp_path / 'walk').mkdir()
    pd.DataFrame({'tour': ['atp'], 'id': [7], 'name': ['Jo Bloggs'], 'max': [pd.Timestamp('2026-12-01')], 'size': [3]}).to_parquet(tmp_path / 'walk' / 'names.parquet')
    pd.DataFrame({'tour': ['atp'], 'level': ['itf'], 'surface': ['clay'], 'event': ['M15 - Bali'], 'day': [pd.Timestamp('2026-12-01')]}).to_parquet(tmp_path / 'walk' / 'events.parquet')
    (tmp_path / 'walk' / 'about.json').write_text('{"last_day": "2026-12-01"}')
    (tmp_path / 'brain.pkl').write_bytes(pickle.dumps({'made': 'yesterday'}))
    os.utime(tmp_path / 'brain.pkl', (1, 1))
    monkeypatch.setattr(feeds, 'LIVE', tmp_path)
    monkeypatch.setattr(brain, 'FILE', tmp_path / 'brain.pkl')
    monkeypatch.setattr(lean, 'free_mb', lambda: 100)
    fetched = []
    import data
    monkeypatch.setattr(data, 'refresh', lambda: fetched.append(1))
    b, people, events = desk.ready_brain()
    assert b['made'] == 'yesterday' and people.find('Jo Bloggs', 'atp') == 7 and len(events) == 1 and not fetched
    with pytest.raises(MemoryError):
        lean.step('assemble')


def test_the_loop_stops_when_the_ledger_has_moved(tmp_path, monkeypatch):
    (tmp_path / 'desk.py').write_text("import sys, pathlib; p = pathlib.Path(__file__).parent; n = len(list(p.glob('round*'))); (p / ('round%d' % n)).write_text(' '.join(sys.argv[1:])); (p / 'next.txt').write_text('60'); sys.exit(0 if n == 0 else 3)")
    for k, v in (('HERE', tmp_path), ('LIVE', tmp_path), ('LOCK', tmp_path / 'desk.lock'), ('NEXT', tmp_path / 'next.txt')):
        monkeypatch.setattr(loop, k, v)
    waits = []
    monkeypatch.setattr(loop.time, 'sleep', waits.append)
    monkeypatch.setattr(sys, 'argv', ['loop.py', '1', '--desk=pc', '--push'])
    loop.main()
    assert (tmp_path / 'round0').read_text() == 'once --inside --desk=pc --push' and (tmp_path / 'round1').exists() and not (tmp_path / 'round2').exists()
    assert 60 in waits and not (tmp_path / 'desk.lock').exists()
    (tmp_path / 'desk.lock').write_text('1')
    with pytest.raises(SystemExit):
        loop.main()


def test_a_lock_left_by_a_reset_does_not_hold_up_the_desk(tmp_path, monkeypatch):
    import time
    monkeypatch.setattr(loop, 'LOCK', tmp_path / 'desk.lock')
    assert 0 < loop.booted() < time.time() and abs(loop.booted() - loop.booted()) < 1 and not loop.busy()
    loop.LOCK.write_text('1')
    monkeypatch.setattr(loop, 'booted', lambda: time.time() - 3600)
    assert loop.busy()                                            # written while this computer was running: a loop is at work
    monkeypatch.setattr(loop, 'booted', lambda: time.time() + 60)
    assert not loop.busy()                                        # written before it started
    monkeypatch.setattr(loop, 'booted', lambda: 0.)
    os.utime(loop.LOCK, (time.time() - 1600,) * 2)
    assert not loop.busy()                                        # or not kept young
