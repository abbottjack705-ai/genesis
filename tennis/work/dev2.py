"""Development only. Does our forecast add to the opening price, to the closing price, and does the price move towards us? Learn on earlier years, score the next."""
import sys, time
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data
L = lambda p: np.log(p / (1 - p)); S = lambda x: 1 / (1 + np.exp(-x)); ll = lambda p, w: -np.log(np.clip(np.where(w == 1, p, 1 - p), 1e-6, 1)); rng = np.random.default_rng(4)
f = pd.read_parquet(data.OUT / 'dev_f.parquet'); f = f[f.y.between(2021, 2024) & f.p_open.notna()].copy(); f['mo'], f['mc'] = L(f.p_open), L(f.p_close); f['week'] = f.day.dt.strftime('%G%V'); f['grp'] = f.level.map({'itf': 'itf', 'chall': 'chall'}).fillna('main'); f['mk'] = f.mk1 - f.mk2 + f.mkS1 - f.mkS2; f['kn'] = np.minimum(np.minimum(f.mkn1, f.mkn2), 30) / 30
def nw(X, y, off, lam=5.):
    b = np.zeros(X.shape[1])
    for _ in range(15): p = S(off + X @ b); b += np.linalg.solve(X.T @ (X * (p * (1 - p))[:, None]) + lam * np.eye(len(b)), X.T @ (y - p) - lam * b)
    return b
def des(q, m): return np.c_[m, m * np.abs(m), q.ours - m, (q.mk - m) * q.kn, q.steam1 - q.steam2, q.form1 - q.form2]
def boot(v, g, n=500): t = pd.DataFrame(dict(v=v, g=g)).groupby('g').v.agg(['sum', 'size']).to_numpy(float); i = rng.integers(0, len(t), (n, len(t))); s = t[i].sum(1); return np.quantile(s[:, 0] / s[:, 1], [.025, .975])
R = []
for grp, z in f.groupby('grp'):
    for w in ('mo', 'mc'):
        P = []
        for Y in (2023, 2024):
            a, b = z[(z.y < Y) & z[w].notna()], z[(z.y == Y) & z[w].notna()]; ya = a.win.to_numpy(float); A, B = des(a, a[w]), des(b, b[w]); base = nw(A[:, :2], ya, a[w].to_numpy()); full = nw(A, ya, a[w].to_numpy()); P.append(b.assign(base=S(b[w] + B[:, :2] @ base), full=S(b[w] + B @ full)))
        q = pd.concat(P); d = pd.Series(ll(q.full, q.win) - ll(q.base, q.win), index=q.index); print('%-5s on top of the %s: n %d price %.5f ours+price %+.5f [%+.5f %+.5f] by year %s weights %s' % (grp, {'mo': 'OPEN', 'mc': 'CLOSE'}[w], len(q), ll(q.base, q.win).mean(), d.mean(), *boot(d.to_numpy(), q.week.to_numpy()), d.groupby(q.y).mean().round(5).to_dict(), full.round(3)))
        if w == 'mo': R.append(q)
q = pd.concat(R); q.to_parquet(data.OUT / 'dev_blend.parquet'); c = q[q.mc.notna()]; g = L(c.full) - c.mo; mv = c.mc - c.mo
for grp, i in c.groupby('grp').groups.items(): print(grp, 'price moves %.0f%% of the way to our blend; same direction %.1f%% when gap > .05 (n %d)' % (100 * (g[i] @ mv[i]) / (g[i] @ g[i]), 100 * (np.sign(g[i]) == np.sign(mv[i]))[g[i].abs() > .05].mean(), (g[i].abs() > .05).sum()))
print('\nBETS at Pinnacle opening odds, both sides, blend chance x odds - 1 >= edge')
for grp, z in q.groupby('grp'):
    s = pd.concat([pd.DataFrame(dict(day=z.day, week=z.week, y=z.y, odds=z['o%d_open' % i], p=z.full if i == 1 else 1 - z.full, cl=z.p_close if i == 1 else 1 - z.p_close, won=z.win if i == 1 else 1 - z.win)) for i in (1, 2)]); s['e'] = s.p * s.odds - 1; s['ret'] = s.odds * s.won - 1; s['clv'] = s.odds * s.cl - 1
    for e in (0, .02, .04, .07):
        t = s[(s.e >= e) & s.odds.between(1.2, 5)]
        if len(t) > 40: print('  %-5s edge %2.0f%%+: %5d bets, return %+5.1f%% [%+.1f %+.1f], against the close %+.1f%% (n %d), odds %.2f, by year %s' % (grp, 100 * e, len(t), 100 * t.ret.mean(), *(100 * boot(t.ret.to_numpy(), t.week.to_numpy())), 100 * t.clv.mean(), t.clv.notna().sum(), t.odds.mean(), (100 * t.groupby('y').ret.mean()).round(1).to_dict()))
