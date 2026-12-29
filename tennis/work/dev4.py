"""Development only: put the pieces together and compare, by level, on 2023-24."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).parent))
import data
L = lambda p: np.log(p / (1 - p)); S = lambda x: 1 / (1 + np.exp(-x)); ll = lambda p, w: -np.log(np.clip(np.where(w == 1, p, 1 - p), 1e-6, 1)); rng = np.random.default_rng(4)
f = pd.read_parquet(data.OUT / 'dev_f.parquet')
for k in ('margin', 'resid'): f = f.merge(pd.read_parquet(data.OUT / ('dev_%s.parquet' % k)), on='id', how='left')
f = f[f.y.between(2021, 2024) & f.p_open.notna()].copy(); f['mo'], f['mc'] = L(f.p_open), L(f.p_close); f['week'] = f.day.dt.strftime('%G%V'); f['grp'] = f.level.map({'itf': 'itf', 'chall': 'chall'}).fillna('main'); f['mk'] = f.mk1 - f.mk2 + f.mkS1 - f.mkS2; f['kn'] = np.minimum(np.minimum(f.mkn1, f.mkn2), 30) / 30
def nw(X, y, off, lam=5.):
    b = np.zeros(X.shape[1])
    for _ in range(15): p = S(off + X @ b); b += np.linalg.solve(X.T @ (X * (p * (1 - p))[:, None]) + lam * np.eye(len(b)), X.T @ (y - p) - lam * b)
    return b
def boot(v, g, n=500): t = pd.DataFrame(dict(v=v, g=g)).groupby('g').v.agg(['sum', 'size']).to_numpy(float); i = rng.integers(0, len(t), (n, len(t))); s = t[i].sum(1); return np.quantile(s[:, 0] / s[:, 1], [.025, .975])
m = f.mo; K = dict(price=[m, m * m.abs()]); K['wins'] = K['price'] + [f.ours - m, (f.mk - m) * f.kn, f.steam1 - f.steam2, f.form1 - f.form2]; K['wins+margin'] = K['wins'] + [f.margin * 7.5 - m]; K['wins+margin, tours apart'] = K['wins+margin'] + [(f.ours - m) * (f.tour == 'wta'), (f.margin * 7.5 - m) * (f.tour == 'wta'), m * (f.tour == 'wta')]
f['sp'] = np.nan
for Y in (2021, 2022, 2023, 2024):   # sport only, two targets joined
    a = f[(f.y < Y) & f.margin.notna()] if Y > 2021 else f[f.y == Y]; b = nw(np.c_[a.ours, a.margin * 7.5], a.win.to_numpy(float), np.zeros(len(a))); i = f.y == Y; f.loc[i, 'sp'] = np.c_[f.ours, f.margin * 7.5][i] @ b
t = f[f.y >= 2023]; print('sport only: wins %.5f margin %.5f both %.5f | price %.5f' % (ll(S(t.ours), t.win).mean(), ll(S(t.margin * 7.5), t.win).mean(), ll(S(t.sp), t.win).mean(), ll(t.p_open, t.win).mean()))
for grp, z in f.groupby('grp'):
    o = {}
    for n, c in K.items():
        c = np.c_[tuple(c)][(f.grp == grp).to_numpy()]; P = []
        for Y in (2023, 2024): a, b = (z.y < Y).to_numpy(), (z.y == Y).to_numpy(); w = nw(c[a], z.win.to_numpy(float)[a], z.mo.to_numpy()[a]); P.append(pd.Series(S(z.mo[b] + c[b] @ w), z.index[b]))
        o[n] = pd.concat(P)
    q = z.loc[o['price'].index]; base = ll(o['price'], q.win)
    # residual tree, alone and joined half and half
    o['tree on price'] = S(q.mo + q.resid); o['half tree half wins+margin'] = S((L(o['wins+margin']) + q.mo + q.resid) / 2)
    for n, p in o.items(): d = ll(p, q.win) - base; mv = (q.mc - q.mo); g = L(p) - q.mo; k = mv.notna(); print('%-6s %-28s %+.5f [%+.5f %+.5f]  price moves %2.0f%% of the way, correlation of gap and move %.3f' % (grp, n, d.mean(), *boot(d, q.week.to_numpy()), 100 * (g[k] @ mv[k]) / (g[k] @ g[k]), np.corrcoef(g[k], mv[k])[0, 1]))
