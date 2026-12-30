"""Learn only the correction to the engine. usage: mk3.py dev|final [family...]   dev: 2023-24, for choosing; final: 2025-26, looked at once"""
import sys, time
from pathlib import Path
import lightgbm as lgb, numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data, model
from model import L, S, boot, signs, is_price
t0 = time.time(); kind = sys.argv[1]; Z = np.load(data.OUT / 'mk_all.npz'); f = pd.read_parquet(data.OUT / 'mk_f.parquet'); names = Z['names'].tolist(); fam = np.array([n.split()[0] for n in names]); line = np.array([float(n.split()[1]) for n in names])
yr, wk, fav, Q, A = f.day.dt.year.to_numpy(), f.day.dt.strftime('%G%V').to_numpy(), Z['fav'], Z['Q'], Z['A']
X = model.design(f); sg = signs(X.columns); X = X.to_numpy() * np.where(fav[:, None], 1, sg); pf = np.where(fav, Z['p'], 1 - Z['p'])
po = np.where(fav, f.p_open, 1 - f.p_open); X = np.c_[X, L(pf), Z['s'], L(pf) - L(po)].astype(np.float32); cols = list(model.design(f.head(2)).columns) + ['price', 'serve', 'moved']
grp = f.level.map({'itf': 'itf', 'chall': 'chall'}).fillna('main').to_numpy(); ll = lambda p, y: -np.log(np.where(y == 1, p, 1 - p).clip(1e-6))
CFG = {'small': dict(num_leaves=8, min_data_in_leaf=1500, lambda_l2=100, learning_rate=.03), 'wide': dict(num_leaves=16, min_data_in_leaf=800, lambda_l2=50, learning_rate=.03), 'tiny': dict(num_leaves=4, min_data_in_leaf=5000, lambda_l2=300, learning_rate=.03)}
TEST = (2023, 2024) if kind == 'dev' else (2025, 2026); fams = sys.argv[2:] or ['set1', 'sets', 'total', 'hcap', 's1g']; choice = {'dev': [('tiny', 250), ('tiny', 250.3)], 'final': [('tiny', 250.3)]}[kind]


def slope(x, y):
    a, b = 0., 1.
    for _ in range(20): q = S(a + b * x); W = q * (1 - q); d = np.linalg.solve([[W.sum(), (W * x).sum()], [(W * x).sum(), (W * x * x).sum()]], [(y - q).sum(), ((y - q) * x).sum()]); a += d[0]; b += d[1]
    return b


out = {}
for k in fams:
    c = np.flatnonzero(fam == k); ok = np.isfinite(A[:, c]).all(1); q = Q[:, c].clip(1e-4, 1 - 1e-4); te = np.flatnonzero(ok & np.isin(yr, TEST)); rng = np.random.default_rng(1)
    for name, n in choice:
        P = np.full((len(f), len(c)), np.nan)
        for Y in TEST:
            tr, tt = np.flatnonzero(ok & (yr < Y)), np.flatnonzero(ok & (yr == Y)); m = min(4, len(c)); pick = np.stack([rng.permutation(len(c))[:m] for _ in tr]) if len(c) > 1 else np.zeros((len(tr), 1), int)
            r, j = np.repeat(tr, m), pick.ravel(); B = np.c_[X[r], line[c][j], L(q[r, j])]
            base = q.copy()
            if name.startswith('line'):                       # no trees: every line gets its own straightening, by tour and level, from the price and the serve strength
                for i in range(len(c)):
                    D = np.c_[np.ones(len(f)), L(q[:, i]), L(pf), (Z['s'] - .6) * 10, (f.tour == 'wta'), grp == 'itf', grp == 'chall', (f.tour == 'wta') * L(q[:, i])].astype(float); o = L(q[:, i]); w = np.zeros(D.shape[1])
                    for _ in range(12): e = S(o[tr] + D[tr] @ w); w += np.linalg.solve((D[tr] * (e * (1 - e))[:, None]).T @ D[tr] + 20 * np.eye(len(w)), D[tr].T @ (A[tr, c[i]] - e) - 20 * w)
                    base[:, i] = S(o + D @ w)
                P[tt] = base[tt]
                if name == 'line': continue
                B[:, -1] = L(base[r, j])
            sees = 1 if n == int(n) else 3                    # the same small trees three times with other random draws, averaged
            bs = [lgb.train(dict(CFG[name.split('+')[-1]], objective='binary', feature_fraction=.6, bagging_fraction=.7, bagging_freq=1, verbosity=-1, num_threads=2, seed=3 + 10 * z, deterministic=True, force_row_wise=True), lgb.Dataset(B, A[r, c[j]], init_score=L(base[r, j])), int(n)) for z in range(sees)]; b = bs[0]
            for i in range(len(c)): P[tt, i] = S(L(base[tt, i]) + np.mean([b.predict(np.c_[X[tt], np.full(len(tt), line[c][i]), L(base[tt, i])], raw_score=True) for b in bs], 0))
            last = b
        if k in ('total', 's1g'): P = -np.maximum.accumulate(-P[:, ::1], 1) if False else np.minimum.accumulate(P, 1)      # a higher line can never be likelier
        if k == 'hcap': P = np.maximum.accumulate(P, 1)
        y = A[te][:, c]; d = (ll(P[te], y) - ll(q[te], y)).mean(1); print('%-6s %-5s %3d  engine %.5f new %.5f  gain %+.5f [%+.5f %+.5f]' % (k, name, n, ll(q[te], y).mean(), ll(P[te], y).mean(), *boot(d, wk[te], 500)), '| by year', {Y: round(d[yr[te] == Y].mean(), 5) for Y in TEST}, '| by level', {g: round(d[grp[te] == g].mean(), 5) for g in ('main', 'chall', 'itf')}, '| %.0f s' % (time.time() - t0), flush=True); out[k, name, n] = P
    if 'last' in globals(): print('   leans on:', ', '.join('%s' % x for x in pd.Series(last.feature_importance('gain'), cols + ['line', 'q']).sort_values(ascending=False).head(9).index))
    print('   line: engine said / new said / happened (slope engine, new):', ' | '.join('%g: %.3f/%.3f/%.3f (%.2f, %.2f)' % (line[x], q[te, i].mean(), P[te, i].mean(), y[:, i].mean(), slope(L(q[te, i]), y[:, i]), slope(L(P[te, i].clip(1e-4, 1 - 1e-4)), y[:, i])) for i, x in enumerate(c)), flush=True)
if kind == 'final': np.savez(data.OUT / 'mk_new.npz', **{k: v for (k, _, _), v in out.items()})
