"""Teach the finished models on every season to date and write models/markets.json.gz. Exactly the recipes that were scored (mk3.py final, hc2.py, mk5.py): same trees, same settings; only the learning years go to the end.
usage: teach_markets.py markets | aces | join     (the first two may run side by side)"""
import gzip, json, sys, time
from pathlib import Path
import lightgbm as lgb, numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).parent))
import data, model
from model import L, S, signs
t0, what, HERE = time.time(), sys.argv[1], Path(__file__).resolve().parents[1]; slot = lambda n: data.OUT / ('teach_%s.json' % n)
if what == 'markets':
    Z = np.load(data.OUT / 'mk_all.npz'); f = pd.read_parquet(data.OUT / 'mk_f.parquet'); names = Z['names'].tolist(); fam = np.array([n.split()[0] for n in names]); line = np.array([float(n.split()[1]) for n in names]); yr = f.day.dt.year.to_numpy(); fav, Q, A = Z['fav'], Z['Q'], Z['A']
    D = model.design(f); X = D.to_numpy() * np.where(fav[:, None], 1, signs(D.columns)); pf = np.where(fav, Z['p'], 1 - Z['p']); po = np.where(fav, f.p_open, 1 - f.p_open); X = np.c_[X, L(pf), Z['s'], L(pf) - L(po)].astype(np.float32); out = {}
    for k in ('set1', 'total', 's1g', 'hcap'):
        c = np.flatnonzero(fam == k); ok = np.isfinite(A[:, c]).all(1); q = Q[:, c].clip(1e-4, 1 - 1e-4); rng = np.random.default_rng(1); tr = np.flatnonzero(ok); m = min(4, len(c)); pick = np.stack([rng.permutation(len(c))[:m] for _ in tr]) if len(c) > 1 else np.zeros((len(tr), 1), int); r, j = np.repeat(tr, m), pick.ravel()
        B = lgb.Dataset(np.c_[X[r], line[c][j], L(q[r, j])], A[r, c[j]], init_score=L(q[r, j]), free_raw_data=False); bs = [lgb.train(dict(num_leaves=4, min_data_in_leaf=5000, lambda_l2=300, learning_rate=.03, objective='binary', feature_fraction=.6, bagging_fraction=.7, bagging_freq=1, verbosity=-1, num_threads=2, seed=3 + 10 * z, deterministic=True, force_row_wise=True), B, 250) for z in range(3)]
        out[k] = {'lines': line[c].tolist(), 'trees': [b.model_to_string() for b in bs]}
        if k == 'hcap':                                           # straightened on 2026, from forecasts made without 2026
            P = np.load(data.OUT / 'hc_final.npz')['P']; out[k]['straight'] = {}
            for t in ('atp', 'wta'):
                a = np.flatnonzero(ok & (yr == 2026) & (f.tour == t).to_numpy()); W = []
                for i in range(len(c)):
                    o = L(P[a, i].clip(1e-4, 1 - 1e-4)); F = np.c_[np.ones(len(a)), o]; w = np.zeros(2)
                    for _ in range(12): e = S(o + F @ w); w += np.linalg.solve((F * (e * (1 - e))[:, None]).T @ F + 30 * np.eye(2), F.T @ (A[a, c[i]] - e) - 30 * w)
                    W.append(w.tolist())
                out[k]['straight'][t] = W
        print(k, len(tr), '%.0f s' % (time.time() - t0), flush=True)
    slot('markets').write_text(json.dumps({'columns': list(D.columns), 'families': out, 'through': str(f.day.max().date()), 'matches': len(f)}))
elif what == 'aces':
    import aces
    from scipy.optimize import minimize_scalar
    from scipy.stats import nbinom
    Z, W = np.load(data.OUT / 'mk_all.npz'), np.load(data.OUT / 'mk_ace.npz'); f = pd.read_parquet(data.OUT / 'mk_f.parquet'); yr = f.day.dt.year.to_numpy(); grp = f.level.map({'itf': 'itf', 'chall': 'chall'}).fillna('main').to_numpy(); wta = (f.tour == 'wta').to_numpy(); ok, F, U, pmf = W['ok'], W['F'], W['U'], W['pmf'].astype(float); fav = Z['fav']; pf = np.where(fav, Z['p'], 1 - Z['p']); s = Z['s']; C = {c: i for i, c in enumerate(aces.COLS)}; GM = np.arange(11, 40.); EG = pmf @ GM; pts = W['fn'] + W['un']
    D = model.design(f); X = np.where(fav[:, None], 1, signs(D.columns)) * D.to_numpy(); sp = [i for i, c in enumerate(D.columns) if not model.is_price(c)]; surf = f.surface.map({'hard': 0, 'clay': 1, 'grass': 2, 'indoor': 3}).fillna(0).to_numpy(int); PAR = dict(num_leaves=4, min_data_in_leaf=1500, lambda_l2=100, learning_rate=.03, feature_fraction=.6, bagging_fraction=.7, bagging_freq=1, verbosity=-1, num_threads=2, deterministic=True, force_row_wise=True)
    key = wta * 10 + surf; EP, M1 = np.full(len(f), np.nan), np.full(len(f), np.nan); r = pts / W['games']; A = np.c_[X[:, sp], F[:, [C['ppg_base'], C['ppg1'], C['ppg2']]], F[:, C['ppg1']] + F[:, C['ppg2']], F[:, C['base']], L(pf), s, EG].astype(np.float32); end = int(yr.max()) + 1
    for Y in range(2021, end + 1):
        tr = np.flatnonzero(ok & ((yr < Y) if Y > 2021 else (yr == 2022))); m0 = np.array([r[tr][key[tr] == k].mean() if (key[tr] == k).sum() > 100 else np.nan for k in range(14)]); start = {str(k): float(m0[k]) for k in range(14) if np.isfinite(m0[k])} | {'mean': float(np.nanmean(m0))}; m0 = np.where(np.isfinite(m0), m0, np.nanmean(m0))
        pb = [lgb.train(dict(PAR, objective='regression', seed=3 + z), lgb.Dataset(A[tr], r[tr] - m0[key[tr]], weight=W['games'][tr] / 22.), 250) for z in range(3)]
        if Y < end: tt = np.flatnonzero(yr == Y); M1[tt] = m0[key[tt]] + np.mean([q.predict(A[tt]) for q in pb], 0); EP[tt] = (EG * M1)[tt]
        print('points', Y, '%.0f s' % (time.time() - t0), flush=True)
    ha, hu = np.where(fav, f.ht1, f.ht2), np.where(fav, f.ht2, f.ht1); K1, K2 = [2, 3, 5, 7, 10, 15], [5, 10, 15, 20]; phi_of = lambda mu, a: float(np.exp(minimize_scalar(lambda z: -nbinom.logpmf(a, np.exp(z), np.exp(z) / (np.exp(z) + mu)).mean(), bounds=(-1, 5), method='bounded').x)); simple = lambda M: (M[:, C['avg52']] + 5 * M[:, C['tour52']]) / (M[:, C['n52']] + 5)
    def rows(M, side): e = EP / 2; mu = e * M[:, C['base']] * M[:, C['ownS']] * M[:, C['gives']] * M[:, C['event']]; p = pf if side == 0 else 1 - pf; hs, hr = (ha, hu) if side == 0 else (hu, ha); return mu, np.c_[np.log(M[:, [C['base'], C['own'], C['ownS'], C['gives'], C['event']]]), M[:, [C['seen_s'], C['seen_r'], C['ppg1'], C['ppg2']]], L(p), np.abs(L(p)), s, EG, e, hs, hr, wta, surf, grp == 'itf', grp == 'chall', f.evs, f.curs, np.log(np.maximum(simple(M), .05)), np.log(mu.clip(.05))].astype(np.float32)
    mf, Af = rows(F, 0); mu_, Au = rows(U, 1); good = ok & np.isfinite(EP) & np.isfinite(mf + mu_); a_f, a_u = W['fa'], W['ua']
    def teach(Y):
        tr = np.flatnonzero(good & (yr < Y)); mu, y, B = np.r_[mf[tr], mu_[tr]], np.r_[a_f[tr], a_u[tr]], np.r_[Af[tr], Au[tr]]; b = [lgb.train(dict(PAR, objective='poisson', num_leaves=8, seed=3 + z), lgb.Dataset(B, y, init_score=np.log(mu.clip(.05))), 300) for z in range(3)]; go = lambda B, mu: mu.clip(.05) * np.exp(np.mean([q.predict(B, raw_score=True) for q in b], 0)); two = np.r_[wta[tr], wta[tr]]; e = EP / 2; rt = go(B, mu) / np.r_[e[tr], e[tr]] * np.r_[W['fn'][tr], W['un'][tr]]; k = len(tr)
        return b, go, {n: [phi_of(rt.clip(.02)[two == g], y[two == g]), phi_of((rt[:k] + rt[k:]).clip(.02)[wta[tr] == g], (a_f + a_u)[tr][wta[tr] == g])] for n, g in (('atp', False), ('wta', True))}
    def mix(rate, i, phi, k): n = GM[None] * M1[i][:, None] / 2; mu = (rate[:, None] * n).clip(.02); return (pmf[i] * nbinom.sf(k - 1, phi, phi / (phi + mu))).sum(1)
    last = end - 1; b, go, ph = teach(last); one, both = {}, {}
    for n, g in (('atp', False), ('wta', True)):                  # every line's own lean, from 2026 forecasts made without 2026
        i = np.flatnonzero(good & (yr == last) & (wta == g)); e = EP[i] / 2; rf, ru = go(Af[i], mf[i]) / e, go(Au[i], mu_[i]) / e
        def lean(P, y): x = L(P.clip(1e-4, 1 - 1e-4)); D_ = np.c_[np.ones(len(x)), x]; c = np.zeros(2); [c.__iadd__(np.linalg.solve((D_ * ((e_ := S(x + D_ @ c)) * (1 - e_))[:, None]).T @ D_ + 30 * np.eye(2), D_.T @ (y - e_) - 30 * c)) for _ in range(15)]; return c.tolist()
        one[n] = [lean(np.r_[mix(rf, i, ph[n][0], k), mix(ru, i, ph[n][0], k)], np.r_[a_f[i] >= k, a_u[i] >= k].astype(float)) for k in K1]; both[n] = [lean(mix(rf + ru, i, ph[n][1], k), ((a_f + a_u)[i] >= k).astype(float)) for k in K2]
    b, go, ph = teach(end); print('rates', {k: [round(x, 1) for x in v] for k, v in ph.items()}, '%.0f s' % (time.time() - t0))
    slot('aces').write_text(json.dumps({'sport': sp, 'start': start, 'points': [q.model_to_string() for q in pb], 'rate': [q.model_to_string() for q in b], 'spread': ph, 'one': K1, 'both': K2, 'straight_one': one, 'straight_both': both})); print(one['atp'], both['wta'])
elif what == 'join':
    m = json.loads(slot('markets').read_text()); m['aces'] = json.loads(slot('aces').read_text()); (HERE / 'models' / 'markets.json.gz').write_bytes(gzip.compress(json.dumps(m).encode(), 9, mtime=0)); print((HERE / 'models' / 'markets.json.gz').stat().st_size // 1024, 'KB')
