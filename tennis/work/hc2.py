"""The games handicap mended: the small trees as before, then every line straightened on the season just before, from forecasts made without having seen it.
usage: hc2.py dev | final    dev: 2023-24, for choosing between ways. final: 2025-26, the chosen way only."""
import sys, time
from pathlib import Path
import lightgbm as lgb, numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data, model
from model import L, S, boot, signs
t0 = time.time(); kind = sys.argv[1]; TEST = (2023, 2024) if kind == 'dev' else (2025, 2026); Z = np.load(data.OUT / 'mk_all.npz'); f = pd.read_parquet(data.OUT / 'mk_f.parquet'); nm = Z['names'].tolist(); c = np.array([i for i, n in enumerate(nm) if n.startswith('hcap')]); ln = np.array([float(nm[i].split()[1]) for i in c]); yr = f.day.dt.year.to_numpy(); wk = f.day.dt.strftime('%G%V').to_numpy(); fav = Z['fav']; pf = np.where(fav, Z['p'], 1 - Z['p']); s = Z['s']; wta = (f.tour == 'wta').to_numpy(); g = f.level.map({'itf': 2, 'chall': 1}).fillna(0).to_numpy(int)
Q, A = Z['Q'][:, c].clip(1e-4, 1 - 1e-4), Z['A'][:, c]; ok = np.isfinite(A).all(1); D = model.design(f); X = D.to_numpy() * np.where(fav[:, None], 1, signs(D.columns)); po = np.where(fav, f.p_open, 1 - f.p_open); X = np.c_[X, L(pf), s, L(pf) - L(po)].astype(np.float32); ll = lambda p, y: -np.log(np.where(y == 1, p, 1 - p).clip(1e-6))
P = np.full(Q.shape, np.nan); f_ = data.OUT / ('hc_%s.npz' % kind)
if f_.exists(): P = np.load(f_)['P']
else:
    for Y in range(TEST[0] - 1, TEST[1] + 1):
        rng = np.random.default_rng(1); tr, tt = np.flatnonzero(ok & (yr < Y)), np.flatnonzero(yr == Y); r, j = np.repeat(tr, 4), np.stack([rng.permutation(len(c))[:4] for _ in tr]).ravel(); B = lgb.Dataset(np.c_[X[r], ln[j], L(Q[r, j])], A[r, j], init_score=L(Q[r, j]), free_raw_data=False)
        b = [lgb.train(dict(num_leaves=4, min_data_in_leaf=5000, lambda_l2=300, learning_rate=.03, objective='binary', feature_fraction=.6, bagging_fraction=.7, bagging_freq=1, verbosity=-1, num_threads=4, seed=3 + 10 * z, deterministic=True, force_row_wise=True), B, 250) for z in range(3)]
        for i in range(len(c)): P[tt, i] = S(L(Q[tt, i]) + np.mean([q.predict(np.c_[X[tt], np.full(len(tt), ln[i]), L(Q[tt, i])], raw_score=True) for q in b], 0))
        print(Y, '%.0f s' % (time.time() - t0), flush=True)
    np.savez(f_, P=P)


def straight(base, parts, slope, years, ridge):
    out = base.copy()
    for Y in TEST:
        a, b = np.flatnonzero(ok & (yr < Y) & (yr >= Y - years) & np.isfinite(base[:, 0])), np.flatnonzero(yr == Y)
        for i in range(len(c)):
            def M(k): x = L(base[k, i].clip(1e-4, 1 - 1e-4)); return np.c_[parts(k), *([x[:, None] * parts(k)[:, :2]] if slope else [])]
            F, G = M(a), M(b); o = L(base[a, i].clip(1e-4, 1 - 1e-4)); w = np.zeros(F.shape[1])
            for _ in range(12): e = S(o + F @ w); w += np.linalg.solve((F * (e * (1 - e))[:, None]).T @ F + ridge * np.eye(len(w)), F.T @ (A[a, i] - e) - ridge * w)
            out[b, i] = S(L(base[b, i].clip(1e-4, 1 - 1e-4)) + G @ w)
    return np.maximum.accumulate(out, 1)


def slope(x, y):
    a, b = 0., 1.
    for _ in range(20): q = S(a + b * x); W = q * (1 - q); d = np.linalg.solve([[W.sum(), (W * x).sum()], [(W * x).sum(), (W * x * x).sum()]], [(y - q).sum(), ((y - q) * x).sum()]); a += d[0]; b += d[1]
    return b


te = np.flatnonzero(ok & np.isin(yr, TEST)); lev = f.level.map({'itf': 'itf', 'chall': 'chall'}).fillna('main').to_numpy()
def show(n, M):
    d = (ll(M[te], A[te]) - ll(Q[te], A[te])).mean(1); e = [100 * (A[te, i].mean() - M[te, i].mean()) for i in range(len(c))]; sl = [slope(L(M[te, i].clip(1e-4, 1 - 1e-4)), A[te, i]) for i in range(len(c))]
    print('%-34s %.5f gain %+.5f [%+.5f %+.5f]' % (n, ll(M[te], A[te]).mean(), *boot(d, wk[te], 500)), {Y: round(d[yr[te] == Y].mean(), 5) for Y in TEST}, {l: round(d[lev[te] == l].mean(), 5) for l in ('main', 'chall', 'itf')}, 'worst line %+.2f at %g, slopes %.2f to %.2f' % (max(e, key=abs), ln[int(np.argmax(np.abs(e)))], min(sl), max(sl)), flush=True); return e
tour = lambda k: np.c_[~wta[k], wta[k]].astype(float); deep = lambda k: np.c_[tour(k), (s[k] - .6) * 10, L(pf[k]) - .7, g[k] == 1, g[k] == 2].astype(float)
show('engine', Q); show('trees', np.maximum.accumulate(P, 1))
if kind == 'dev':
    for n, a in (('trees, tour, 1 year', (P, tour, False, 1, 30)), ('trees, tour, 2 years', (P, tour, False, 2, 30)), ('trees, tour + slope, 1 year', (P, tour, True, 1, 30)), ('trees, serve and price too, 1 year', (P, deep, False, 1, 60)), ('trees, serve and price too, 2 years', (P, deep, False, 2, 60)), ('trees, all + slope, 2 years', (P, deep, True, 2, 60))): show(n, straight(*a))
else:
    M = straight(P, tour, True, 1, 30); e = show('trees, tour + slope, 1 year', M); print('every line, happened minus said:', ' '.join('%g:%+.2f' % z for z in zip(ln, e))); np.savez(data.OUT / 'hc_done.npz', M=M)
