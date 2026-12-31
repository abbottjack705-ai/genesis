"""One long table, two rows a match (each player's view), and averages of anything a player did before a given day.
Everything is as of the evening before: matches of one calendar day never inform each other."""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from numba import njit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data
import ratings

OUT = data.OUT
LAG = int(os.environ.get('LAB_LAG', 0))          # hostile test: hold every result back this many extra days
S = lambda x: 1 / (1 + np.exp(-x))
L = lambda p: np.log(p / (1 - p))


@njit(cache=True)
def _before(key, day, val, half, nk):
    """for every row (sorted by day): weighted sum and weight of val over earlier days of the same key; weight halves every `half` days"""
    n = len(key)
    s, w, last = np.zeros(nk), np.zeros(nk), np.full(nk, -10 ** 6)
    a, b = np.zeros(n), np.zeros(n)
    i = 0
    while i < n:
        j = i
        while j < n and day[j] == day[i]:
            j += 1
        for r in range(i, j):
            k = key[r]
            if k >= 0:
                f = .5 ** ((day[r] - last[k]) / half)
                a[r], b[r] = s[k] * f, w[k] * f
        for r in range(i, j):
            k = key[r]
            if k >= 0 and not np.isnan(val[r]):
                f = .5 ** ((day[r] - last[k]) / half)
                s[k], w[k], last[k] = s[k] * f + val[r], w[k] * f + 1., day[r]
        i = j
    return a, b


@njit(cache=True)
def _since(key, day, flag, nk):
    """days since the last earlier day on which flag was true"""
    n = len(key)
    last = np.full(nk, -10 ** 6)
    out = np.zeros(n)
    i = 0
    while i < n:
        j = i
        while j < n and day[j] == day[i]:
            j += 1
        for r in range(i, j):
            if key[r] >= 0:
                out[r] = min(day[r] - last[key[r]], 1000)
        for r in range(i, j):
            if key[r] >= 0 and flag[r]:
                last[key[r]] = day[r]
        i = j
    return out


class Long:
    """rows 0..n-1: player 1's view; n..2n-1: player 2's; .o sorts them by day"""

    def __init__(s, first='2016-01-01', last=None, d=None, const=None):
        s.const = dict(const or {})
        d = pd.read_parquet(OUT / 'matches_2026.parquet') if d is None else d
        d = d[(d.day >= first) & d.status.isin(['done', 'ret', 'wo'])]
        if last is not None:
            d = d[d.day <= last]
        d = d.sort_values(['day', 'when', 'id'], kind='stable').reset_index(drop=True)
        one = ratings.coin(d)
        s.d, s.n, s.one = d, len(d), one
        ids = pd.Index(pd.unique(pd.concat([d.w, d.l])))
        pick = lambda a, b: np.where(one, d[a], d[b])
        a, b = ids.get_indexer(pick('w', 'l').astype('int64')), ids.get_indexer(pick('l', 'w').astype('int64'))
        s.names = pd.Series(np.r_[pick('w_name', 'l_name'), pick('l_name', 'w_name')])
        s.p, s.q = np.r_[a, b], np.r_[b, a]
        s.day = np.tile(d.day.to_numpy().astype('datetime64[D]').astype('int64'), 2)
        s.o = np.argsort(s.day, kind='stable')
        s.win = np.r_[one, ~one].astype(float)
        s.played = np.tile(d.status.isin(['done', 'ret']).to_numpy(), 2)
        s.done = np.tile((d.status == 'done').to_numpy(), 2)
        two = lambda x, y: np.r_[pick(x, y).astype(float), pick(y, x).astype(float)]
        s.two = two
        s.surf = np.tile(d.surface.map(ratings.SURF).to_numpy('int64'), 2)
        s.lev = np.tile(d.level.map(ratings.LEV).to_numpy('int64'), 2)
        s.tour = np.tile((d.tour == 'wta').to_numpy('int64'), 2)
        s.city = np.tile(pd.factorize(d.tour + '|' + ratings.city(d.event))[0], 2)
        s.event = np.tile(pd.factorize(d.tour + '|' + d.event.fillna('?') + '|' + (d.day - pd.to_timedelta(3, 'D')).dt.strftime('%G%V').where(d.level.ne('slam'), d.day.dt.year.astype(str)))[0], 2)
        for k in ('open', 'close'):
            p = ratings.fair2(pick('w_' + k, 'l_' + k).astype(float), pick('l_' + k, 'w_' + k).astype(float))
            setattr(s, k, np.r_[p, 1 - p])
        s.cut = np.tile(1 / d.w_close.to_numpy(float) + 1 / d.l_close.to_numpy(float) - 1, 2)
        s.cut0 = np.tile(1 / d.w_open.to_numpy(float) + 1 / d.l_open.to_numpy(float) - 1, 2)
        mine = [[(x if o else (x[1], x[0])) for x in z] for z, o in zip(d.sets, one)]
        s.sets = mine
        f = np.array([(sum(x[0] for x in z), sum(x[1] for x in z), sum(x[0] > x[1] for x in z), sum(x[1] > x[0] for x in z), sum(max(x) == 7 and min(x) == 6 and x[0] == 7 for x in z), sum(max(x) == 7 and min(x) == 6 and x[1] == 7 for x in z)) for z in mine], float).reshape(-1, 6)
        both = lambda i, j: np.r_[f[:, i], f[:, j]]
        s.g, s.ga, s.st, s.sa, s.tb, s.tba = both(0, 1), both(1, 0), both(2, 3), both(3, 2), both(4, 5), both(5, 4)

    def before(s, val, half, key=None, only=None):
        """(sum, weight) of val over the player's earlier days. key: extra grouping, same length as the table; only: rows that count"""
        v = np.where(s.played if only is None else (only & s.played), np.asarray(val, float), np.nan)
        k = s.p.astype('int64') if key is None else pd.factorize(s.p.astype('int64') * 10 ** 7 + np.asarray(key, 'int64'))[0]
        if LAG:
            m = 2 * s.n
            K, D, V = np.r_[k, k], np.r_[s.day - LAG, s.day], np.r_[np.full(m, np.nan), v]
            o = np.argsort(D, kind='stable')
            a, b = _before(K[o], D[o], V[o], float(half), int(k.max()) + 1)
            x, w = np.empty(2 * m), np.empty(2 * m)
            x[o], w[o] = a, b
            return x[:m] * .5 ** (LAG / half), w[:m] * .5 ** (LAG / half)
        a, b = _before(k[s.o], s.day[s.o], v[s.o], float(half), int(k.max()) + 1)
        x, w = np.empty(2 * s.n), np.empty(2 * s.n)
        x[s.o], w[s.o] = a, b
        return x, w

    def mean(s, val, half, prior=5., key=None, only=None):
        x, w = s.before(val, half, key, only)
        return x / (w + prior)

    def since(s, flag, key=None):
        k = s.p.astype('int64') if key is None else pd.factorize(s.p.astype('int64') * 10 ** 7 + np.asarray(key, 'int64'))[0]
        fl = np.asarray(flag, bool) & s.played
        if LAG:
            m = 2 * s.n
            K, D, V = np.r_[k, k], np.r_[s.day - LAG, s.day], np.r_[np.zeros(m, bool), fl]
            o = np.argsort(D, kind='stable')
            x = np.empty(2 * m)
            x[o] = _since(K[o], D[o], V[o], int(k.max()) + 1)
            return np.minimum(x[:m] + LAG, 1000)
        r = _since(k[s.o], s.day[s.o], fl[s.o], int(k.max()) + 1)
        x = np.empty(2 * s.n)
        x[s.o] = r
        return x

    def pair(s, x):
        """(player 1's, player 2's) for every match"""
        return x[:s.n], x[s.n:]
