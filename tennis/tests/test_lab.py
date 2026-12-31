"""The lab: a fact may only know earlier days; the bench must find a hidden clue and nothing in noise"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'lab'))
h = pytest.importorskip('history')


def table(n=400, players=12, seed=1):
    r = np.random.default_rng(seed)
    d = pd.DataFrame({'id': np.arange(n), 'day': pd.Timestamp('2024-01-01') + pd.to_timedelta(np.sort(r.integers(0, 90, n)), 'D')})
    two = np.array([r.choice(players, 2, replace=False) for _ in range(n)])
    d['w'], d['l'] = two[:, 0], two[:, 1]
    d['when'], d['w_name'], d['l_name'], d['status'] = d.day, d.w.astype(str), d.l.astype(str), 'done'
    d['surface'], d['level'], d['tour'], d['event'], d['best_of'] = 'hard', 'itf', 'atp', 'M15 Rome', 3
    d['sets'] = [[(6, int(r.integers(0, 5))), (7, 6)] for _ in range(n)]
    d['w_open'], d['l_open'], d['w_close'], d['l_close'] = 1.8, 2.0, 1.7, 2.1
    return d


@pytest.fixture
def made(tmp_path, monkeypatch):
    def go(d):
        monkeypatch.setattr(h, 'OUT', tmp_path)
        d.to_pickle(tmp_path / 'x.pkl')
        monkeypatch.setattr(h.pd, 'read_parquet', lambda *a, **k: pd.read_pickle(tmp_path / 'x.pkl'))
        return h.Long()
    return go


def test_a_fact_knows_earlier_days_only(made):
    d = table()
    t = made(d)
    x, w = t.before(t.win, 30)
    s = t.since(t.win == 0)
    for r in range(0, 2 * t.n, 37):
        k = (t.p == t.p[r]) & (t.day < t.day[r])
        f = .5 ** ((t.day[r] - t.day[k]) / 30)
        assert abs(x[r] - (t.win[k] * f).sum()) < 1e-9 and abs(w[r] - f.sum()) < 1e-9
        lost = t.day[k & (t.win == 0)]
        assert s[r] == (t.day[r] - lost.max() if len(lost) else 1000)


def test_later_results_change_nothing_before_them(made):
    d = table()
    a = made(d)
    cut = d.day.iloc[250]
    late = d.day >= cut
    e = d.copy()
    e.loc[late, ['w', 'l']] = d.loc[late, ['l', 'w']].to_numpy()                          # every result from that day on turned round
    e.loc[late, ['w_name', 'l_name']] = d.loc[late, ['l_name', 'w_name']].to_numpy()
    b = made(e)
    early = np.tile((d.day <= cut).to_numpy(), 2)                                       # the day itself too: its facts come from before
    def facts(t):
        out = {}
        for half in (5, 100):
            x, _ = t.before(t.win, half)
            for r in range(2 * t.n):
                out[(int(t.d.id.iloc[r % t.n]), t.names[r], half)] = x[r]
        return out
    fa, fb = facts(a), facts(b)
    ids = set(d.id[d.day <= cut])
    k = [q for q in fa if q[0] in ids]
    assert len(k) > 900 and all(abs(fa[q] - fb[q]) < 1e-9 for q in k)
    assert any(abs(fa[q] - fb[q]) > 1e-6 for q in fa if q[0] not in ids) and early.any()


def test_held_back_facts_are_the_facts_of_that_day(made, monkeypatch):
    t = made(table())
    monkeypatch.setattr(h, 'LAG', 3)
    x, _ = t.before(t.win, 20)
    for r in range(0, 2 * t.n, 41):
        k = (t.p == t.p[r]) & (t.day < t.day[r] - 3)
        assert abs(x[r] - (t.win[k] * .5 ** ((t.day[r] - t.day[k]) / 20)).sum()) < 1e-9


def world(n=30000, clue=0., seed=2):
    r = np.random.default_rng(seed)
    f = pd.DataFrame({'id': np.arange(n), 'day': pd.Timestamp('2022-01-01') + pd.to_timedelta(np.sort(r.integers(0, 1095, n)), 'D'), 'tour': 'atp', 'level': 'itf'})
    f['lc'] = f['lo'] = r.normal(0, .8, n)
    x = r.normal(0, 1, n)
    f['y'] = (r.random(n) < h.S(f.lc + clue * x)).astype(float)
    f['yr'], f['week'], f['grp'], f['final'] = f.day.dt.year + .5 * (f.day.dt.month > 6), f.day.dt.strftime('%G%V'), 0, f.lc
    return f, np.c_[x, np.zeros(n)].astype(np.float32), np.array([-1., 1.])


@pytest.mark.parametrize('clue', [0., .15])
def test_the_bench_finds_a_clue_and_nothing_in_noise(clue):
    import bench
    f, X, sg = world(clue=clue)
    c, w, b0 = bench.correct(f, X, sg, 'K', (2023, 2024))
    r = bench.judge(f, c, w, b0, 'K')
    if clue:
        assert r['z'] > 5 and .6 < r['weight'] < 1.4 and r['gain_lo'] > 0
    else:
        assert abs(r['z']) < 3 and abs(r['gain']) < 3
