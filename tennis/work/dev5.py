"""Development only. Teach the model where Pinnacle will CLOSE, from the open and what we know: a clean label instead of one noisy result a match. Reason first: the close is the best forecast there is, so anything that predicts it from the open is worth money at the open."""
import sys, time
from pathlib import Path
import numpy as np, pandas as pd, lightgbm as lgb
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data
t0 = time.time(); L = lambda p: np.log(p / (1 - p)); S = lambda x: 1 / (1 + np.exp(-x)); ll = lambda p, w: -np.log(np.clip(np.where(w == 1, p, 1 - p), 1e-6, 1)); rng = np.random.default_rng(4)
def boot(v, g, n=500): t = pd.DataFrame(dict(v=v, g=g)).groupby('g').v.agg(['sum', 'size']).to_numpy(float); i = rng.integers(0, len(t), (n, len(t))); s = t[i].sum(1); return np.quantile(s[:, 0] / s[:, 1], [.025, .975])
f = pd.read_parquet(data.OUT / 'dev_f.parquet'); Z = np.load(data.OUT / 'dev_design.npz'); X = Z['X']; cols = pd.read_csv(data.OUT / 'dev_cols.csv').iloc[:, 0].tolist(); y = Z['y']; yr = f.y.to_numpy(); sg = np.array([-1. if c.startswith('d_') or c == 'h2h' else 1. for c in cols])
mo, mc = L(f.p_open.to_numpy(float)), L(f.p_close.to_numpy(float)); cut = (1 / f.o1_open + 1 / f.o2_open).to_numpy(float); hour = f.when.dt.hour.to_numpy(float)
A0 = np.c_[X, f.ours - mo, mo, np.abs(mo), cut]; s = np.r_[sg, -1, -1, 1, 1]; P = dict(objective='regression', learning_rate=.03, num_leaves=16, min_data_in_leaf=600, lambda_l2=50, feature_fraction=.5, bagging_fraction=.7, bagging_freq=1, verbosity=-1, num_threads=4, seed=3); out = np.full(len(f), np.nan)
for Y in (2023, 2024):   # 2021 has no closing prices, so learning starts with 2022
    tr = np.flatnonzero((yr < Y) & (yr >= 2021) & np.isfinite(mo + mc)); te = np.flatnonzero((yr == Y) & np.isfinite(mo)); A = A0[tr]; t = np.clip(mc - mo, -.8, .8)[tr]
    m = lgb.train(P, lgb.Dataset(np.r_[A, A * s], np.r_[t, -t]), 400); out[te] = (m.predict(A0[te]) - m.predict(A0[te] * s)) / 2
print('trained %.0f s' % (time.time() - t0), pd.Series(m.feature_importance('gain'), cols + ['gap', 'mo', 'absmo', 'cut']).sort_values(ascending=False).head(16).round(0).to_dict())
f['mv'] = out; f[['id', 'mv']].to_parquet(data.OUT / 'dev_move.parquet'); f['mo'], f['mc'] = mo, mc; f = f.merge(pd.read_parquet(data.OUT / 'dev_resid.parquet'), on='id'); f['week'] = f.day.dt.strftime('%G%V'); f['grp'] = f.level.map({'itf': 'itf', 'chall': 'chall'}).fillna('main'); q = f[f.y.isin([2023, 2024]) & f.p_open.notna()].copy()
q['close_model'] = S(q.mo + q.mv); q['mix'] = S(q.mo + q.mv * .5 + q.resid * .5); q['sum'] = S(q.mo + q.mv + .5 * q.resid)
for grp, z in q.groupby('grp'):
    k = z.mc.notna(); a = z.mc - z.mo
    for n in ('close_model', 'mix', 'sum'): d = pd.Series(ll(z[n], z.win) - ll(z.p_open, z.win), z.index); g = L(z[n]) - z.mo; print('%-6s %-12s against the open %+.5f [%+.5f %+.5f]; moves %2.0f%%, correlation %.3f' % (grp, n, d.mean(), *boot(d, z.week.to_numpy()), 100 * (g[k] @ a[k]) / (g[k] @ g[k]), np.corrcoef(g[k], a[k])[0, 1]))
    print('       real close against the open %+.5f' % (ll(z.p_close, z.win) - ll(z.p_open, z.win))[k].mean())
    sd = pd.concat([pd.DataFrame(dict(week=z.week, y=z.y, odds=z['o%d_open' % i], c=z.close_model if i == 1 else 1 - z.close_model, x=z.mix if i == 1 else 1 - z.mix, cl=z.p_close if i == 1 else 1 - z.p_close, won=z.win if i == 1 else 1 - z.win)) for i in (1, 2)]); sd['ret'] = sd.odds * sd.won - 1; sd['clv'] = sd.odds * sd.cl - 1
    for n in 'cx':
        for e in (0, .02, .04):
            t = sd[(sd[n] * sd.odds - 1 >= e) & sd.odds.between(1.2, 5)]
            if len(t) > 60: print('       %s edge %.0f%%+: %5d bets return %+.1f%% [%+.1f %+.1f] against the close %+.2f%% by year %s' % ({'c': 'close model', 'x': 'mix'}[n], 100 * e, len(t), 100 * t.ret.mean(), *(100 * boot(t.ret.to_numpy(), t.week.to_numpy())), 100 * t.clv.mean(), (100 * t.groupby('y').ret.mean()).round(1).to_dict()))
