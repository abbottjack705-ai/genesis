"""TEAM at UK prices: finds the money when its correction is true, none when it is noise; a bet needs two looks and our side the right way round"""
import numpy as np
import pytest

import uk_score as u
import uk_team as t
from model import L, S


def test_one_match():
    a, b = ('win', 1), ('win', 2)
    pin = {a: [[900., 2.0]], b: [[900., 2.0]]}
    firms = {'pinnacle': pin, 'bet365': {a: [[900., 1.9]], b: [[900., 1.9]]}, 'unibet': {a: [[300., 1.95], [295., None]], b: [[205., 2.1]]}}
    x = t.one(firms, .3, {'i': 0}, 'team')                       # we say 57.4%
    assert (x['bet'], x['firm'], x['odds'], x['before']) == (a, 'bet365', 1.9, 590) and abs(x['value'] - (S(.3) * 1.9 - 1)) < 1e-6 and abs(x['plain'] + .05) < 1e-6 and abs(x['close'] + .05) < 1e-6
    x = t.one(firms, -.3, {'i': 0}, 'team')
    assert (x['bet'], x['firm'], x['before']) == (b, 'bet365', 590)                # the other way round
    x = t.one(firms, 0., {'i': 0}, 'price alone')
    assert (x['bet'], x['firm'], x['odds'], x['before']) == (b, 'unibet', 2.1, 190)              # second look at which it was there
    assert t.one(firms, np.nan, {'i': 0}, 'team') is None and t.one({'bet365': firms['bet365']}, .3, {'i': 0}, 'team') is None and t.one(firms, 1.2, {'i': 0}, 'team') is None      # more than 15% is a mistake, not a gift


@pytest.mark.parametrize('true', [True, False])
def test_known_worlds(true, tmp_path, monkeypatch):
    rng, n = np.random.default_rng(4), 5000
    q, c = rng.uniform(.3, .7, n), rng.normal(0, .5 if true else .25, n)
    y = rng.random(n) < S(L(q) + c * true)
    rows = [(i, {f: {('win', 1): [[900., 1 / (q[i] * k)]], ('win', 2): [[900., 1 / ((1 - q[i]) * k)]]} for f, k in (('pinnacle', 1.02), ('bet365', 1.04))}) for i in range(n)]
    said = {'id': np.arange(n), 'when': np.array([str(np.datetime64('2026-01-05T12:00:00') + np.timedelta64(int(k * 350 / n), 'D')) for k in range(n)]), 'level': np.array(['tour', 'chall'] * (n // 2))}
    half = {'uk_said': rows[:n // 2], 'uk_rest': rows[n // 2:]}
    monkeypatch.setattr(t.past_uk, 'draw', lambda name: dict(said, name=name))
    monkeypatch.setattr(u, 'each', lambda s, which='a': iter(half[s['name']]))
    monkeypatch.setattr(u, 'outcomes', lambda s, ids: {i: ([(6, 4), (6, 4)], 1, 0., 0.) if y[i] else ([(4, 6), (4, 6)], 2, 0., 0.) for i in ids})
    monkeypatch.setattr(t, 'OUT', tmp_path / 'x.txt')
    monkeypatch.setattr(t.np, 'load', lambda p: {'id': np.arange(n), 'c': c})
    t.main('count')
    assert not t.OUT.exists()
    t.main('score')
    text = t.OUT.read_text()
    assert text.count('HOLDS') == (2 if true else 0) and 'price alone 0' in text, text
    with pytest.raises(SystemExit, match='once already'):
        t.main('score')
