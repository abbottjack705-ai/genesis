"""What we would have said in 2026 for every line of every market, learning from 2021-25 only: once from Pinnacle's first price (strict, the version that counts) and once from its last.
No result of 2026 is used. Writes built/bt_said.npz: from side 1's view of mk_f's own favourite each time."""
import sys, time
from pathlib import Path
import lightgbm as lgb, numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).parent))
import brain, data, mk2, model
from model import L, S, signs
t0 = time.time(); Z = np.load(data.OUT / 'mk_all.npz'); f = pd.read_parquet(data.OUT / 'mk_f.parquet'); yr = f.day.dt.year.to_numpy(); names = Z['names'].tolist(); fam = np.array([n.split()[0] for n in names]); line = np.array([float(n.split()[1]) for n in names]); old, new = np.flatnonzero((yr < 2026)), np.flatnonzero(yr == 2026); p, A = Z['p'], Z['A']
YS = {y: np.load(data.OUT / ('mk_%d.npz' % y)) for y in range(2021, 2026)}; LL = np.concatenate([YS[y]['LL'] for y in YS]); assert (np.concatenate([YS[y]['id'] for y in YS]) == f.id.to_numpy()[old]).all()
m = brain.Strength(); m.PAR = dict(m.PAR, num_threads=3); m.fit(f.iloc[old].reset_index(drop=True), p[old], LL); g = f.iloc[new].reset_index(drop=True); s_late, k0 = m(g, p[new]), g.p_open.notna().to_numpy(); po = np.where(k0, g.p_open, np.nan); s_open = np.full(len(g), np.nan); s_open[k0] = m(g[k0].reset_index(drop=True), po[k0]); print('strength: agrees with before to %.5f' % np.abs(s_late - Z['s'][new]).max(), '%.0f s' % (time.time() - t0), flush=True)
D = model.design(f); sg = signs(D.columns); X = D.to_numpy(); hc = np.load(data.OUT / 'hc_final.npz')['P']; out = {}
def rows(i, q, s, o): fav = q >= .5; pf = np.where(fav, q, 1 - q); of = np.where(fav, o, 1 - o); return fav, pf, np.c_[X[i] * np.where(fav[:, None], 1, sg), L(pf), s, L(pf) - L(of)].astype(np.float32)
fo, _, Xo = rows(old, p[old], Z['s'][old], f.p_open.to_numpy(float)[old]); V = {'late': (p[new], s_late), 'strict': (po, s_open)}; ENG = {}
for v, (q, s) in V.items():
    fav, pf, B = rows(new, q, s, g.p_open.to_numpy(float)); Q = np.full((len(new), len(names)), np.nan)
    for (t, r), sd in brain.SPREAD.items(): k = ((g.tour == t) & (g.level.map(brain.rung) == r)).to_numpy() & np.isfinite(q); Q[k] = mk2.engine(pf[k], s[k], sd)
    ENG[v] = (fav, B, Q); out['fav_' + v] = fav; out['eng_' + v] = Q; out['new_' + v] = Q.copy()
for k in ('set1', 'total', 's1g', 'hcap'):
    c = np.flatnonzero(fam == k); ok = np.isfinite(A[old][:, c]).all(1); q = Z['Q'][old][:, c].clip(1e-4, 1 - 1e-4); rng = np.random.default_rng(1); tr = np.flatnonzero(ok); n = min(4, len(c)); pick = np.stack([rng.permutation(len(c))[:n] for _ in tr]) if len(c) > 1 else np.zeros((len(tr), 1), int); r, j = np.repeat(tr, n), pick.ravel()
    B = lgb.Dataset(np.c_[Xo[r], line[c][j], L(q[r, j])], A[old][r, c[j]], init_score=L(q[r, j]), free_raw_data=False); bs = [lgb.train(dict(num_leaves=4, min_data_in_leaf=5000, lambda_l2=300, learning_rate=.03, objective='binary', feature_fraction=.6, bagging_fraction=.7, bagging_freq=1, verbosity=-1, num_threads=3, seed=3 + 10 * z, deterministic=True, force_row_wise=True), B, 250) for z in range(3)]
    W = {}
    if k == 'hcap':
        for t in ('atp', 'wta'):
            a = np.flatnonzero((yr == 2025) & (f.tour == t).to_numpy() & np.isfinite(A[:, c]).all(1)); W[t] = []
            for i in range(len(c)):
                o = L(hc[a, i].clip(1e-4, 1 - 1e-4)); F = np.c_[np.ones(len(a)), o]; w = np.zeros(2)
                for _ in range(12): e = S(o + F @ w); w += np.linalg.solve((F * (e * (1 - e))[:, None]).T @ F + 30 * np.eye(2), F.T @ (A[a, c[i]] - e) - 30 * w)
                W[t].append(w)
    for v, (fav, Bx, Q) in ENG.items():
        P = np.full((len(new), len(c)), np.nan); z = np.isfinite(Q[:, c]).all(1)
        for i, x in enumerate(c):
            o = L(Q[z, x].clip(1e-4, 1 - 1e-4)); u = o + np.mean([b.predict(np.c_[Bx[z], np.full(z.sum(), line[x]), o], raw_score=True) for b in bs], 0)
            if W: w = np.array([W[t][i] for t in g.tour[z]]); u = u + w[:, 0] + w[:, 1] * u
            P[z, i] = S(u)
        out['new_' + v][:, c] = np.maximum.accumulate(P, 1) if k == 'hcap' else np.minimum.accumulate(P, 1) if len(c) > 1 else P
    print(k, '%.0f s' % (time.time() - t0), flush=True)
np.savez(data.OUT / 'bt_said.npz', id=g.id.to_numpy(), names=np.array(names), p_late=p[new], p_strict=po, **out)
nk = np.load(data.OUT / 'mk_new.npz'); print('largest gap to the scored forecasts:', {k: float(np.nanmax(np.abs(nk[k][new] - out['new_late'][:, fam == k]))) for k in ('set1', 'total', 's1g')}, '| handicap', float(np.nanmax(np.abs(np.load(data.OUT / 'hc_done.npz')['M'][new] - out['new_late'][:, fam == 'hcap']))))
