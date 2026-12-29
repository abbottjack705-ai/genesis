"""The live forecaster: learns from every finished match up to now, then answers for matches that have not been played.

    python brain.py          refresh the season files, rebuild the tables, teach the models (a few minutes, once a day)

It may learn from the exam years because the exam is over (LOCKED.json) and nothing here is a test."""
import json
import os
import pickle
import sys
import time

import numpy as np
import pandas as pd

import data
import level
import model
import points
import ratings
from model import L, S

FILE = data.STORE / 'live' / 'brain.pkl'
# How much a player's level swings from day to day. The exam used one number a tour and said three-set matches too often; lower down
# the ladder form swings more. Chosen on 2021-24 (work/after2.py, after the exam), so it is mended but not yet proved.
SPREAD = {('atp', 'main'): .075, ('atp', 'chall'): .08, ('atp', 'itf'): .09, ('wta', 'main'): .08, ('wta', 'chall'): .085, ('wta', 'itf'): .095}


def rung(lev):
    return lev if lev in ('itf', 'chall') else 'main'


def spread(tour, lev):
    return SPREAD[tour, rung(lev)]


def table(f, p):
    """level.table with a spread for every rung of the ladder"""
    out, g = np.full((len(f), len(points.SUMS)), np.nan), f.level.map(rung)
    for (t, r), sd in SPREAD.items():
        k = ((f.tour == t) & (g == r) & (f.best_of == 3)).to_numpy() & np.isfinite(np.asarray(p, float))
        if k.any():
            out[k] = level.likelihood(f[k], np.asarray(p)[k], sd, 3)
    return out


def year():
    return pd.Timestamp.now('UTC').year


def teach(refresh=True):
    os.environ['GENESIS_TENNIS_LIVE'] = '1'
    t = time.time()
    done, failed = data.refresh() if refresh else ({}, {})
    d = data.build(year())
    d = d[d.day >= '2009-01-01'].reset_index(drop=True)
    f = ratings.run(d)
    d.to_parquet(data.STORE / 'live' / 'matches.parquet')
    w = model.Winner().fit(f[(f.day >= '2012-01-01')], verbose=True)
    g = f[(f.status == 'done') & f.level.ne('team') & (f.best_of == 3) & (f.day >= '2021-01-01')].reset_index(drop=True)
    p = np.where(g.p_close.notna(), g.p_close, g.p_open)
    g, p = g[np.isfinite(p)].reset_index(drop=True), p[np.isfinite(p)]
    v = level.Level().fit(g, p, table(g, p))
    b = {'winner': w, 'level': v, 'made': pd.Timestamp.now('UTC').isoformat(timespec='seconds'), 'through': str(d[d.status == 'done'].when.max()), 'matches': len(d), 'refresh_failed': failed}
    FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix('.part')
    tmp.write_bytes(pickle.dumps(b))
    os.replace(tmp, FILE)
    print('learnt from %d matches, newest %s, %.0f s; files that failed to refresh: %s' % (len(d), b['through'], time.time() - t, failed or 'none'))
    return b


def load():
    b = pickle.loads(FILE.read_bytes())                         # our own file, written above
    return b, pd.read_parquet(data.STORE / 'live' / 'matches.parquet')


def features(d, new):
    """new: rows with key, start (UTC), tour, level, code, surface, best_of, event, a, b. What was known about both players by that day."""
    n = pd.DataFrame(new)
    when = pd.to_datetime(n.start, utc=True).dt.tz_localize(None)
    g = pd.DataFrame({'id': 2 * 10 ** 9 + np.arange(len(n)), 'when': when, 'day': when.dt.normalize(), 'timed': True, 'tour': n.tour, 'level': n.level, 'code': n.code.astype('int16'), 'surface': n.surface, 'best_of': n.best_of.astype('int16'), 'status': 'wo', 'event': n.event,
                      'w': n.a.astype('int64'), 'l': n.b.astype('int64'), 'sets': [[] for _ in range(len(n))], 'one': True})
    d = d.assign(one=ratings.coin(d))
    x = pd.concat([d, g], ignore_index=True).sort_values(['day', 'when', 'id'], kind='stable').reset_index(drop=True)
    x['one'] = x.one.astype(bool)
    r = ratings.run(x)
    r = r[r.id >= 2 * 10 ** 9].sort_values('id').reset_index(drop=True)
    assert (r.w.to_numpy() == g.w.to_numpy()).all()
    return r.assign(key=n.key.to_numpy())


def answer(b, f, opened, now, fresh):
    """opened: fair chance of player 1 at the first price we saw; now: fair chance now; fresh: 0 to 1, how sure we are that
    the first price seen was really the opening price. The tested rule is fresh = 1 and now = opened; the rest is a shrunk version of it."""
    o = b['winner'](f, opened)
    n, op, fresh = L(np.asarray(now, float)), L(np.asarray(opened, float)), np.asarray(fresh, float)
    left = np.where(np.sign(o.settle - op) * (o.settle - n) > 0, o.settle - n, 0.)      # the part of the expected move that has not happened yet
    o['final'] = n + fresh * .5 * left + fresh * .5 * o.resid
    o['serve'] = b['level'](f, np.asarray(now, float))
    return pd.DataFrame({'key': f.key, 'sport': S(o.sport), 'settle': S(o.settle), 'resid': o.resid, 'final': S(o.final), 'serve': o.serve})


if __name__ == '__main__':
    teach('norefresh' not in sys.argv)
