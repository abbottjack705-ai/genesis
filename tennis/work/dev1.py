"""Development only (2021-24, already seen by earlier work). What do ratings add to Pinnacle's opening and closing price? Learn on earlier years, score the next."""
import sys, time
from pathlib import Path
import numpy as np, pandas as pd, lightgbm as lgb
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data, ratings
t0 = time.time(); L = lambda p: np.log(p / (1 - p)); S = lambda x: 1 / (1 + np.exp(-x))
f = pd.read_parquet(data.OUT / 'features_2024.parquet'); f = f[(f.day >= '2012-01-01') & (f.status == 'done') & (f.level != 'team')].reset_index(drop=True); f['y'] = f.day.dt.year
def design(f):
    c = {}
    d = lambda k: (f[k + '1'] - f[k + '2']).to_numpy(float)
    for k in ('elo', 'eloS', 'gr', 'gS', 'sv', 'rt', 'form', 'formq', 'steam', 'ret', 'inev', 'swS', 'm3', 'm7', 'm14', 'm60', 'm365', 'gm3', 'gm7', 'mi3', 'n', 'nS', 'age', 'ht', 'left', 'mk', 'mkS'): c['d_' + k] = d(k)
    c['d_eloT'] = c['d_elo'] + c['d_eloS']; c['d_grT'] = c['d_gr'] + c['d_gS']; c['d_skill'] = c['d_sv'] + c['d_rt']; c['d_mkT'] = c['d_mk'] + c['d_mkS']
    c['d_rank'] = np.log(f.rank2.clip(1, 2500)).to_numpy(float) - np.log(f.rank1.clip(1, 2500)).to_numpy(float); c['d_gap'] = np.log1p(f.gap1).to_numpy(float) - np.log1p(f.gap2).to_numpy(float)
    c['h2h'] = (f.h2h / (f.h2hn + 3)).to_numpy(float)
    for k in ('gv', 'svv', 'nst', 'n', 'mkn', 'gap', 'age', 'inev'): c['lo_' + k], c['hi_' + k] = np.minimum(f[k + '1'], f[k + '2']).to_numpy(float), np.maximum(f[k + '1'], f[k + '2']).to_numpy(float)
    c['tour'] = (f.tour == 'wta').to_numpy(float); c['surf'] = f.surface.map(ratings.SURF).to_numpy(float); c['lev'] = f.level.map(ratings.LEV).to_numpy(float); c['code'] = f.code.to_numpy(float); c['bo'] = f.best_of.to_numpy(float); c['curs'] = f.curs.to_numpy(float); c['evs'] = f.evs.to_numpy(float)
    return pd.DataFrame(c).astype(np.float32)
X = design(f); sign = np.array([-1. if c.startswith('d_') or c == 'h2h' else 1. for c in X.columns]); y = f.win.to_numpy(float)
SPORT = [c for c in X.columns if not any(k in c for k in ('mk', 'steam', 'd_form'))] + ['d_formq']; SPORT = list(dict.fromkeys(SPORT))
def fit(rows, cols, off=None, n=350, lr=.05, leaves=31, mn=400, l2=20):
    i = [X.columns.get_loc(c) for c in cols]; A = X.to_numpy()[rows][:, i]; A = np.r_[A, A * sign[i]]; Y = np.r_[y[rows], 1 - y[rows]]; o = None if off is None else np.r_[off, -off]     # every match from both sides, so neither side can be favoured
    m = lgb.train(dict(objective='binary', learning_rate=lr, num_leaves=leaves, min_data_in_leaf=mn, lambda_l2=l2, feature_fraction=.6, bagging_fraction=.7, bagging_freq=1, verbosity=-1, num_threads=4, seed=3), lgb.Dataset(A, Y, init_score=o), n)
    def go(r): B = X.to_numpy()[r][:, i]; return (m.predict(B, raw_score=True) - m.predict(B * sign[i], raw_score=True)) / 2
    go.m, go.c = m, cols; return go
ll = lambda p, w: -np.log(np.clip(np.where(w == 1, p, 1 - p), 1e-6, 1))
yr = f.y.to_numpy(); ours = np.full(len(f), np.nan)
for Y in (2021, 2022, 2023, 2024):
    tr = np.flatnonzero((yr < Y) & (yr >= Y - 7)); tr = tr[(f.level.to_numpy()[tr] != 'itf') | (np.arange(len(tr)) % 3 == 0)]; te = np.flatnonzero(yr == Y); ours[te] = fit(tr, SPORT)(te)
    print(Y, 'sport model trained on', len(tr), '%.0f s' % (time.time() - t0), flush=True)
f['ours'] = ours; f[['id', 'ours']].to_parquet(data.OUT / 'dev_ours.parquet'); mo, mc = L(f.p_open.to_numpy(float)), L(f.p_close.to_numpy(float))
z = f[f.y.isin([2023, 2024])]; print('\nlog loss 2023-24, matches with both prices'); 
for g, q in z[z.p_open.notna() & z.p_close.notna()].groupby(['tour', 'level']):
    e = lambda x: ll(S(x), q.win.to_numpy()).mean(); print(g, len(q), 'elo %.4f games %.4f OURS %.4f open %.4f close %.4f' % (e((q.elo1 - q.elo2 + q.eloS1 - q.eloS2) / 173.7), e((q.gr1 - q.gr2 + q.gS1 - q.gS2) * 9.5), e(q.ours), ll(q.p_open, q.win).mean(), ll(q.p_close, q.win).mean()))
np.savez(data.OUT / 'dev_design.npz', X=X.to_numpy(), y=y); X.columns.to_series().to_csv(data.OUT / 'dev_cols.csv', index=False); f.to_parquet(data.OUT / 'dev_f.parquet'); print('%.0f s' % (time.time() - t0))
