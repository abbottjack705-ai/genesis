"""Development only, 2023-24. Can the winner model without prices be made better, and does that help once the price is known? usage: better1.py VARIANT...

base     as live: seven seasons, a third of ITF, 350 rounds
seeds    the same, five times with other random draws, averaged: less luck in the trees
slow     smaller steps, more of them
apart    men and women learnt apart: the games differ (serve counts for more in the men's)
recent   seasons count half as much for every two years they are old: tennis changes
allitf   every ITF match, not a third
teach    learnt from Pinnacle's price (last, or first where there is none) instead of who won: the price is a far less noisy teacher than one result.
         Only matches BEFORE the season being forecast are used as teachers, and the price is never an input."""
import sys, time
from pathlib import Path
import numpy as np, pandas as pd, lightgbm as lgb
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data, model
from model import L, S, TREES, SMALL, MOVE, Trees, is_price, signs
TH = 2
f = pd.read_parquet(data.OUT / 'dev_f.parquet', columns=['id', 'day', 'tour', 'level', 'win', 'p_open', 'p_close', 'ours'])
cols = pd.read_csv(data.OUT / 'dev_cols.csv').iloc[:, 0].astype(str).tolist()
Z = np.load(data.OUT / 'dev_design.npz'); X, y = Z['X'], Z['y']
assert len(cols) == X.shape[1], (len(cols), X.shape)
yr, itf, wta, sg = f.day.dt.year.to_numpy(), (f.level == 'itf').to_numpy(), (f.tour == 'wta').to_numpy(), signs(cols)
sp = [i for i, c in enumerate(cols) if not is_price(c)]
thin = ~itf | (np.arange(len(f)) % 3 == 0)
P = dict(TREES, num_threads=TH)
best = np.where(f.p_close.notna(), f.p_close, f.p_open).astype(float)


def grow(tr, te, par=P, n=350, w=None, t=None):
    A, B = X[tr][:, sp], X[te][:, sp]
    y2 = np.r_[y[tr], 1 - y[tr]] if t is None else np.r_[t, 1 - t]
    d = lgb.Dataset(np.r_[A, A * sg[sp]], y2, weight=None if w is None else np.r_[w, w])
    b = lgb.train(dict(par, objective='binary' if t is None else 'cross_entropy'), d, n)
    return (b.predict(B, raw_score=True) - b.predict(B * sg[sp], raw_score=True)) / 2


for name in sys.argv[1:]:
    t0, out = time.time(), np.full(len(f), np.nan)
    for Y in (2022, 2023, 2024):
        old, te = (yr < Y) & (yr >= Y - 7), np.flatnonzero(yr == Y)
        tr = np.flatnonzero(old & thin)
        if name == 'base': out[te] = grow(tr, te)
        if name == 'seeds': out[te] = np.mean([grow(tr, te, dict(P, seed=s)) for s in range(3, 8)], 0)
        if name == 'slow': out[te] = grow(tr, te, dict(P, learning_rate=.02), 1000)
        if name == 'apart':
            for k in (wta, ~wta): out[te[k[te]]] = grow(tr[k[tr]], te[k[te]])
        if name == 'recent': out[te] = grow(tr, te, w=.5 ** ((Y - 1 - yr[tr]) / 2))
        if name == 'allitf': out[te] = grow(np.flatnonzero(old), te)
        if name == 'teach':
            k = np.flatnonzero(old & np.isfinite(best)); out[te] = grow(k, te, dict(P, learning_rate=.03, min_data_in_leaf=200), 500, t=best[k])
    pd.DataFrame({'id': f.id, name: out}).to_parquet(data.OUT / ('better_%s.parquet' % name))
    q = np.flatnonzero(np.isin(yr, (2023, 2024)) & np.isfinite(best) & f.p_close.notna().to_numpy())
    e = lambda k: model.loss(S(out[k]), y[k]).mean()
    print('%-7s all %.5f main %.5f chall %.5f itf %.5f | %.0f s' % (name, e(q), e(q[~itf[q] & (f.level.to_numpy()[q] != 'chall')]), e(q[f.level.to_numpy()[q] == 'chall']), e(q[itf[q]]), time.time() - t0), flush=True)
