"""Development only. Two ideas, reasons first: (1) learn the games margin too, because a margin holds more information than a win; (2) learn what a residual tree finds on top of the price. usage: dev3.py margin|resid"""
import sys, time
from pathlib import Path
import numpy as np, pandas as pd, lightgbm as lgb
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data
t0 = time.time(); L = lambda p: np.log(p / (1 - p)); S = lambda x: 1 / (1 + np.exp(-x)); ll = lambda p, w: -np.log(np.clip(np.where(w == 1, p, 1 - p), 1e-6, 1))
f = pd.read_parquet(data.OUT / 'dev_f.parquet'); Z = np.load(data.OUT / 'dev_design.npz'); X = Z['X']; cols = pd.read_csv(data.OUT / 'dev_cols.csv').iloc[:, 0].tolist(); y = Z['y']; yr = f.y.to_numpy(); lev = f.level.to_numpy()
sg = np.array([-1. if c.startswith('d_') or c == 'h2h' else 1. for c in cols]); sport = [i for i, c in enumerate(cols) if not ('mk' in c or 'steam' in c or c == 'd_form')]
P = dict(learning_rate=.05, num_leaves=31, min_data_in_leaf=400, lambda_l2=20, feature_fraction=.6, bagging_fraction=.7, bagging_freq=1, verbosity=-1, num_threads=2, seed=3)
def anti(m, B, s): return (m.predict(B, raw_score=True) - m.predict(B * s, raw_score=True)) / 2
if sys.argv[1] == 'margin':
    tot = (f.g1 + f.g2).to_numpy(float); t = ((f.g1 - f.g2) / tot).to_numpy(float); out = np.full(len(f), np.nan)
    for Y in (2021, 2022, 2023, 2024):
        tr = np.flatnonzero((yr < Y) & (yr >= Y - 7) & (tot > 0)); tr = tr[(lev[tr] != 'itf') | (np.arange(len(tr)) % 3 == 0)]; te = np.flatnonzero(yr == Y); A = X[tr][:, sport]; s = sg[sport]
        m = lgb.train(dict(P, objective='regression'), lgb.Dataset(np.r_[A, A * s], np.r_[t[tr], -t[tr]]), 350); out[te] = anti(m, X[te][:, sport], s); print(Y, '%.0f s' % (time.time() - t0), flush=True)
    f['margin'] = out; f[['id', 'margin']].to_parquet(data.OUT / 'dev_margin.parquet')
else:
    mo = L(f.p_open.to_numpy(float)); out = np.full(len(f), np.nan); f2 = f.merge(pd.read_parquet(data.OUT / 'dev_ours.parquet').rename(columns={'ours': 'o2'}), on='id', how='left'); ours = f2.o2.to_numpy(); A0 = np.c_[X, ours - mo, mo, np.abs(mo)]; s = np.r_[sg, -1, -1, 1]
    for Y in (2023, 2024):
        tr = np.flatnonzero((yr < Y) & (yr >= 2021) & np.isfinite(mo)); te = np.flatnonzero((yr == Y) & np.isfinite(mo)); A = A0[tr]
        m = lgb.train(dict(P, objective='binary', learning_rate=.02, num_leaves=8, min_data_in_leaf=1500, lambda_l2=100), lgb.Dataset(np.r_[A, A * s], np.r_[y[tr], 1 - y[tr]], init_score=np.r_[mo[tr], -mo[tr]]), 250); out[te] = anti(m, A0[te], s); print(Y, '%.0f s' % (time.time() - t0), flush=True)
        if Y == 2024: print(pd.Series(m.feature_importance('gain'), cols + ['gap', 'mo', 'absmo']).sort_values(ascending=False).head(14).round(0).to_dict())
    f['resid'] = out; f[['id', 'resid']].to_parquet(data.OUT / 'dev_resid.parquet')
