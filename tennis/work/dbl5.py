"""Doubles beside the price, and money. Price = Kalshi's last hourly buying and selling price H hours before the market closed. Development months only unless EXAM is given.  usage: dbl5.py"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent)); import dbl4
from dbl4 import O, SER, lg, sg, ll
fee = lambda p: .07 * p * (1 - p)


def prices(w, H):
    c = {}
    for x in map(json.loads, open(O / 'doubles_hours.jsonl')): c[x['event']] = x
    b, a, v = (np.full(len(w), np.nan) for _ in range(3)); have = np.zeros(len(w), bool)
    for i, e in enumerate(w.event):
        if e not in c: continue
        have[i] = True; z = [k for k in c[e]['c'] if k[0] <= c[e]['close'] - 3600 * H]
        if z: b[i], a[i], v[i] = z[-1][1], z[-1][2], sum(k[3] for k in z)
    bad = ~((b > 0) & (a < 1) & (a > b)); b[bad] = a[bad] = np.nan
    return b, a, v, have


def logit(X, y, ridge=1e-6):
    b = np.zeros(X.shape[1])
    for _ in range(30):
        p = sg(X @ b); H = (X * (p * (1 - p))[:, None]).T @ X + ridge * np.eye(len(b)); s = np.linalg.solve(H, X.T @ (y - p) - ridge * b); b += s
        if abs(s).max() < 1e-9: break
    return b, np.sqrt(np.diag(np.linalg.inv(H)))


def money(p, b, a, y, edge, wide=.10):
    """p: our chance for side A. One bet a match at most, at the asking price, fee paid. returns profit per unit staked, one row a bet"""
    ok = np.isfinite(b + a + p) & (a - b <= wide + 1e-9); ca, cb = a + fee(a), (1 - b) + fee(b); ea, eb = p / ca - 1, (1 - p) / cb - 1; A = ea >= eb; e = np.where(A, ea, eb); k = ok & (e > edge) & (np.where(A, ca, cb) > .05)
    return np.where(A, y / ca, (1 - y) / cb)[k] - 1, k


def ci(r, n=4000, seed=1):
    if len(r) < 5: return np.nan, np.nan
    return np.percentile(np.random.default_rng(seed).choice(r, (n, len(r))).mean(1), [2.5, 97.5])


def stack(q, y, z, t, first, every=24 * 7, gap=24):
    """our chance beside the price, learned week by week on earlier matches only: logit = a*price + b*(ours - price)"""
    out = np.full(len(y), np.nan); X = np.c_[lg(q), z - lg(q)]; ok = np.isfinite(X).all(1); w = np.floor((t - first) / every)
    for k in np.unique(w[ok & (t >= first)]):
        tr = ok & (t < first + k * every - gap)
        if tr.sum() < 150: continue
        i = ok & (w == k); out[i] = sg(X[i] @ logit(X[tr], y[tr], 1.)[0])
    return out


def show(w, z, H, name='', first='2026-08-15', edges=(0, .05, .10, .15, .2)):
    y = w.y.to_numpy(); b, a, v, have = prices(w, H); q = (a + b) / 2; t = w.closed.to_numpy().astype('datetime64[s]').astype('int64') / 3600; tight = a - b <= .10; g = np.isfinite(q + z) & tight
    print('\n== %s, price %g hours before the close: prices in hand %d of %d, both sides quoted %d, gap 0.10 or less and forecast %d; contracts traded by then, median %.0f' % (name, H, have.sum(), len(w), np.isfinite(q).sum(), g.sum(), np.median(v[g])))
    for n, k in [('all', g)] + [(s[2:], g & (w.series == s).to_numpy()) for s in SER]:
        if k.sum() < 80: continue
        c, se = logit(np.c_[lg(q[k]), z[k] - lg(q[k])], y[k]); print('  %-24s n %5d | log loss price %.4f ours %.4f | weight of ours beside the price %+.2f (%.2f) z %.1f' % (n, k.sum(), ll(y[k], q[k]).mean(), ll(y[k], sg(np.clip(z[k], -5, 5))).mean(), c[1], se[1], c[1] / se[1]))
    p = stack(np.where(tight, q, np.nan), y, z, t, pd.Timestamp(first).timestamp() / 3600); k = np.isfinite(p); print('  mixed, learned on earlier weeks: n %d log loss %.4f against the price %.4f' % (k.sum(), ll(y[k], p[k]).mean(), ll(y[k], q[k]).mean()) if k.any() else '  too few to mix')
    for e in edges:
        r, j = money(p, b, a, y, e); lo, hi = ci(r); print('    edge over %2.0f%%: %4d bets %+.1f%% [%+.1f, %+.1f]' % (100 * e, len(r), 100 * r.mean() if len(r) else np.nan, 100 * lo, 100 * hi), end='\n' if e == edges[-1] else ' |')
    return p


if __name__ == '__main__':
    w, X = dbl4.table(); G = dbl4.graph(w); z = dbl4.walk(w, dbl4.design(w, X, split=False), G, ridge=40.)[0]; w['z'] = z; w.to_parquet(dbl4.data.OUT / 'dbl_dev.parquet')
    for H in (3, 6, 10): show(w, z, H, 'July to September')
    s = np.random.default_rng(3).permutation(len(z)); show(w, z[s], 3, 'GUARD: forecasts shuffled among matches', edges=(0, .1))
