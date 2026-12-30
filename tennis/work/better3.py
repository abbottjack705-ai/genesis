"""The match winner, once, on 2025-26: the present own view (trees on results) against the average of it and the trees taught by past closing prices."""
import sys, time
from pathlib import Path
import lightgbm as lgb, numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data, model
from model import L, S, TREES, boot, is_price, loss, signs
t0 = time.time(); a = pd.read_parquet(data.OUT / 'dev_f.parquet'); a = a[a.day >= '2018-01-01']; b = pd.read_parquet(data.OUT / 'exam_real_as_dated.parquet'); f = pd.concat([a[[c for c in b.columns if c in a.columns]], b[[c for c in b.columns if c in a.columns]]], ignore_index=True); f = f[(f.status == 'done') & f.level.ne('team')].reset_index(drop=True)
X = model.design(f); sg = signs(X.columns); sp = [i for i, c in enumerate(X.columns) if not is_price(c)]; X = X.to_numpy()[:, sp]; g = sg[sp]; y = f.win.to_numpy(float); yr = f.day.dt.year.to_numpy(); itf = (f.level == 'itf').to_numpy(); thin = ~itf | (np.arange(len(f)) % 3 == 0); best = np.where(f.p_close.notna(), f.p_close, f.p_open).astype(float); f['week'] = f.day.dt.strftime('%G%V'); f['grp'] = f.level.map({'itf': 'itf', 'chall': 'chall'}).fillna('main')
def grow(tr, te, par, n, t=None):
    y2 = np.r_[y[tr], 1 - y[tr]] if t is None else np.r_[t, 1 - t]; m = lgb.train(dict(par, objective='binary' if t is None else 'cross_entropy'), lgb.Dataset(np.r_[X[tr], X[tr] * g], y2), n); return (m.predict(X[te], raw_score=True) - m.predict(X[te] * g, raw_score=True)) / 2
O, N = np.full(len(f), np.nan), np.full(len(f), np.nan)
for Y in (2025, 2026):
    old, te = (yr < Y) & (yr >= Y - 7), np.flatnonzero(yr == Y); O[te] = grow(np.flatnonzero(old & thin), te, TREES, 350); k = np.flatnonzero(old & np.isfinite(best)); N[te] = (O[te] + grow(k, te, dict(TREES, learning_rate=.03, min_data_in_leaf=200), 500, best[k])) / 2; print(Y, len(k), '%.0f s' % (time.time() - t0), flush=True)
q = np.isin(yr, (2025, 2026)) & np.isfinite(best)
for n, k in [('all', q)] + [(x, q & (f.grp == x).to_numpy()) for x in ('main', 'chall', 'itf')] + [(str(Y), q & (yr == Y)) for Y in (2025, 2026)]:
    d = loss(S(N[k]), y[k]) - loss(S(O[k]), y[k]); print('winner, no price  %-6s present %.5f new %.5f gain %+.5f [%+.5f %+.5f] | right %.1f%% then %.1f%% | first price %.5f' % (n, loss(S(O[k]), y[k]).mean(), loss(S(N[k]), y[k]).mean(), *boot(d, f.week[k], 500), 100 * ((O[k] > 0) == y[k]).mean(), 100 * ((N[k] > 0) == y[k]).mean(), loss(f.p_open[k], y[k]).mean()))
p = S(N[q]); fv = np.maximum(p, 1 - p); w = np.where(p > .5, y[q], 1 - y[q]); print('said / happened:', ' | '.join('%.3f/%.3f' % (fv[i].mean(), w[i].mean()) for i in [(fv >= x) & (fv < x + .1) for x in (.5, .6, .7, .8, .9)]))
