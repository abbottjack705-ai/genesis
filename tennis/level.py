"""How strongly the two players will serve on average: the number behind totals, tie-breaks, straight sets and handicaps.

The match winner fixes the DIFFERENCE between the players; this fixes the SUM. Most free tennis models use one average for the
surface. Here each match gets its own, from both players' serve and return skill, the event's speed so far, the surface and the level.
Taught by the scores themselves: for every past match, the average strength that makes its exact score most likely is what the
model must predict, so it also works at ITF level, where nobody records serve statistics."""
import lightgbm as lgb
import numpy as np
import pandas as pd

import data
import model
import points
import ratings

FORM = {'atp': .07, 'wta': .08}            # spread of the day's difference; chosen on 2021-22 only (work/dev9.py)


def design(f, p):
    """p: player 1's chance of winning. Every column is the same whichever player is listed first."""
    c = {}
    s = lambda k: (f[k + '1'] + f[k + '2']).to_numpy(float) / 2
    c['serve_sum'] = f.base.to_numpy(float) + s('sv') - s('rt')
    c['serve_sum_event'] = c['serve_sum'] + (f.evs + f.curs).to_numpy(float)
    for k in ('sv', 'rt', 'svv', 'nst', 'age', 'ht', 'n', 'gr', 'elo'):
        c['m_' + k] = s(k)
    c['m_rank'] = (np.log(f.rank1.clip(1, 2500)) + np.log(f.rank2.clip(1, 2500))).to_numpy(float) / 2
    c['gap'] = np.abs(model.L(np.asarray(p, float)))
    c['tour'], c['surf'], c['lev'] = (f.tour == 'wta').to_numpy(float), f.surface.map(ratings.SURF).to_numpy(float), f.level.map(ratings.LEV).to_numpy(float)
    c['evs'], c['curs'], c['base'], c['code'] = f.evs.to_numpy(float), f.curs.to_numpy(float), f.base.to_numpy(float), f.code.to_numpy(float)
    return pd.DataFrame(c, index=f.index).astype(np.float32)


def scores(f):
    """(finished score index, games of player 1, games of player 2) for normal finished matches; -1 for the rest"""
    k, a, b, win = np.full(len(f), -1), np.zeros(len(f), int), np.zeros(len(f), int), f.win.to_numpy()
    for i, (sets, bo, st) in enumerate(zip(f.sets, f.best_of, f.status)):
        z = [tuple(x) for x in sets]
        if st != 'done' or not data.legal(z, bo):
            continue
        if not win[i]:
            z = [(y, x) for x, y in z]                     # stored from the winner's side; turned to player 1's
        need = bo // 2 + 1
        x, y = sum(q[0] > q[1] for q in z), sum(q[1] > q[0] for q in z)
        k[i] = (y if x == need else need + x) * 2 + (z[0][0] > z[0][1])
        a[i], b[i] = sum(q[0] for q in z), sum(q[1] for q in z)
    return k, a, b


def likelihood(f, p, sd, best_of):
    """log chance of the exact score (sets, first set, games each) at every average strength: [match, strength]"""
    k, a, b = scores(f)
    out = np.full((len(f), len(points.SUMS)), np.nan)
    ok = k >= 0
    for i in range(len(points.SUMS)):
        T = points.layer(i, best_of, 7)[0]
        P = points.winchance(i, best_of, 7)
        mus = np.linspace(-.38, .38, 153)
        W = np.stack([points.bell(m, sd) for m in mus])
        mu = np.interp(np.asarray(p, float)[ok], W @ P, mus)
        w = np.exp(-.5 * ((points.GRID[None] - mu[:, None]) / max(sd, .004)) ** 2)
        w /= w.sum(1, keepdims=True)
        q = T[:, k[ok] // 2, k[ok] % 2, a[ok], b[ok]].T
        out[ok, i] = np.log((w * q).sum(1) + 1e-12)
    return out


class Level:
    """Trees whose target is the exact score: at each round every match says which way its strength should move, and how firmly."""
    PAR = dict(objective='none', num_leaves=15, min_data_in_leaf=800, lambda_l2=30, learning_rate=.04, feature_fraction=.6, bagging_fraction=.7, bagging_freq=1, verbosity=-1, num_threads=4, seed=3)

    def fit(m, f, p, LL, rounds=250):
        ok = np.isfinite(LL).all(1)
        A, LL = design(f, p)[ok], LL[ok]
        m.cols = list(A.columns)
        step = points.SUMS[1] - points.SUMS[0]
        group = (A.tour * 10 + A.surf).to_numpy(int)
        m.start = {g: points.SUMS[LL[group == g].sum(0).argmax()] for g in np.unique(group)}
        s0 = np.array([m.start[g] for g in group])
        U = 100.                                               # trees work in hundredths

        def slope(s):
            x = (np.clip(s, points.SUMS[1], points.SUMS[-2]) - points.SUMS[0]) / step
            i = np.clip(np.round(x).astype(int), 1, len(points.SUMS) - 2)
            r = np.arange(len(s))
            c, l, h = LL[r, i], LL[r, i - 1], LL[r, i + 1]
            d2 = (h - 2 * c + l) / step ** 2
            d1 = (h - l) / (2 * step) + d2 * (s - points.SUMS[i])
            return d1, d2

        def obj(score, _):
            d1, d2 = slope(s0 + score / U)
            return -d1 / U, np.maximum(-d2, 20.) / U ** 2
        m.b = lgb.train(dict(m.PAR, objective=obj), lgb.Dataset(A.to_numpy(), np.zeros(len(A))), rounds)
        return m

    def __call__(m, f, p):
        A = design(f, p)[m.cols]
        s0 = np.array([m.start.get(g, .60) for g in (A.tour * 10 + A.surf).to_numpy(int)])
        return np.clip(s0 + m.b.predict(A.to_numpy()) / 100., points.SUMS[0] + .01, points.SUMS[-1] - .01)


def table(f, p):
    """likelihood() for best-of-three matches of both tours, each with its own spread; nothing for best of five"""
    out = np.full((len(f), len(points.SUMS)), np.nan)
    for t, sd in FORM.items():
        k = ((f.tour == t) & (f.best_of == 3)).to_numpy() & np.isfinite(np.asarray(p, float))
        if k.any():
            out[k] = likelihood(f[k], np.asarray(p)[k], sd, 3)
    return out


def at(LL, s):
    """log chance read off the table between two strengths"""
    x = (np.asarray(s) - points.SUMS[0]) / (points.SUMS[1] - points.SUMS[0])
    i = np.clip(x.astype(int), 0, len(points.SUMS) - 2)
    r = np.arange(len(x))
    return (1 - (x - i)) * LL[r, i] + (x - i) * LL[r, i + 1]
