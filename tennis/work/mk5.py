"""Total points and aces, best of three. usage: mk5.py dev|final"""
import sys, time
from pathlib import Path
import lightgbm as lgb, numpy as np, pandas as pd
from scipy.special import ndtr
from scipy.stats import nbinom
from scipy.optimize import minimize_scalar
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import aces, data, model
from model import L, S, boot, signs
t0 = time.time(); kind = sys.argv[1]; TEST = (2023, 2024) if kind == 'dev' else (2025, 2026); Z, W = np.load(data.OUT / 'mk_all.npz'), np.load(data.OUT / 'mk_ace.npz'); f = pd.read_parquet(data.OUT / 'mk_f.parquet'); yr = f.day.dt.year.to_numpy(); wk = f.day.dt.strftime('%G%V').to_numpy(); grp = f.level.map({'itf': 'itf', 'chall': 'chall'}).fillna('main').to_numpy(); wta = (f.tour == 'wta').to_numpy()
ok, F, U, pmf = W['ok'], W['F'], W['U'], W['pmf'].astype(float); fav = Z['fav']; pf = np.where(fav, Z['p'], 1 - Z['p']); s = Z['s']; C = {c: i for i, c in enumerate(aces.COLS)}; GM = np.arange(11, 40.); EG = pmf @ GM; pts = W['fn'] + W['un']
D = model.design(f); X = np.where(fav[:, None], 1, signs(D.columns)) * D.to_numpy(); sp = [i for i, c in enumerate(D.columns) if not model.is_price(c)]; surf = f.surface.map({'hard': 0, 'clay': 1, 'grass': 2, 'indoor': 3}).fillna(0).to_numpy(int)
ll = lambda p, y: -np.log(np.where(y == 1, p, 1 - p).clip(1e-6)); PAR = dict(num_leaves=4, min_data_in_leaf=1500, lambda_l2=100, learning_rate=.03, feature_fraction=.6, bagging_fraction=.7, bagging_freq=1, verbosity=-1, num_threads=4, deterministic=True, force_row_wise=True)


def slope(x, y):
    a, b = 0., 1.
    for _ in range(20): q = S(a + b * x); V = q * (1 - q); d = np.linalg.solve([[V.sum(), (V * x).sum()], [(V * x).sum(), (V * x * x).sum()]], [(y - q).sum(), ((y - q) * x).sum()]); a += d[0]; b += d[1]
    return b


def show(name, te, P0, P1, y, lines, by=None):
    d = (ll(P1, y) - ll(P0, y)).mean(1); print('%-22s simple %.5f new %.5f  gain %+.5f [%+.5f %+.5f]' % (name, ll(P0, y).mean(), ll(P1, y).mean(), *boot(d, wk[te], 500)), '| by year', {Y: round(float(d[yr[te] == Y].mean()), 5) for Y in TEST}, '| by level', {g: round(float(d[grp[te] == g].mean()), 5) for g in ('main', 'chall', 'itf') if (grp[te] == g).sum() > 300}, '| n %d' % len(te))
    print('    line: simple/new/happened (slope new): ' + ' | '.join('%g: %.3f/%.3f/%.3f (%.2f)' % (x, P0[:, i].mean(), P1[:, i].mean(), y[:, i].mean(), slope(L(P1[:, i].clip(1e-4, 1 - 1e-4)), y[:, i])) for i, x in enumerate(lines)), flush=True)


# ---- total points: games, then points a game
LP = np.arange(110.5, 191, 10); over = lambda m, v, x: (pmf_ * ndtr((GM[None] * m[:, None] - x) / (np.sqrt(GM)[None] * v))).sum(1)
key = wta * 10 + surf; EP, M1 = np.full(len(f), np.nan), np.full(len(f), np.nan); H0, H1 = np.full((len(f), len(LP)), np.nan), np.full((len(f), len(LP)), np.nan)
for Y in range(2021, max(TEST) + 1):                       # 2021, the first year, is learnt from 2022: it is only ever used for learning
    tr, tt = np.flatnonzero(ok & ((yr < Y) if Y > 2021 else (yr == 2022))), np.flatnonzero(yr == Y); r = pts / W['games']; m0 = np.array([r[tr][key[tr] == k].mean() if (key[tr] == k).sum() > 100 else np.nan for k in range(14)]); m0 = np.where(np.isfinite(m0), m0, np.nanmean(m0)); v = np.sqrt(np.mean((pts[tr] - m0[key[tr]] * W['games'][tr]) ** 2 / W['games'][tr]))
    A = np.c_[X[:, sp], F[:, [C['ppg_base'], C['ppg1'], C['ppg2']]], F[:, C['ppg1']] + F[:, C['ppg2']], F[:, C['base']], L(pf), s, EG].astype(np.float32)
    b = [lgb.train(dict(PAR, objective='regression', seed=3 + z), lgb.Dataset(A[tr], r[tr] - m0[key[tr]], weight=W['games'][tr] / 22.), 250) for z in range(3)]; AP = A; m1 = m0[key] + np.mean([q.predict(A) for q in b], 0); M1[tt] = m1[tt]; v1 = np.sqrt(np.mean((pts[tr] - m1[tr] * W['games'][tr]) ** 2 / W['games'][tr])); EP[tt] = (EG * m1)[tt]
    if Y == max(TEST): print('points a game leans on:', ', '.join(pd.Series(b[0].feature_importance('gain'), [D.columns[i] for i in sp] + ['ppg_base', 'ppg1', 'ppg2', 'ppg_sum', 'ace_base', 'price', 'serve', 'games']).sort_values(ascending=False).head(8).index), '| spread a game %.3f then %.3f' % (v, v1))
    te = tt[ok[tt]]; pmf_ = pmf[te]; H0[te] = np.stack([over(m0[key[te]], v, x) for x in LP], 1); H1[te] = np.stack([over(m1[te], v1, x) for x in LP], 1)
te = np.flatnonzero(ok & np.isin(yr, TEST)); yp = (pts[:, None] > LP[None]).astype(float); show('points: own rate', te, H0[te], H1[te], yp[te], LP); H2 = np.full(H1.shape, np.nan); rng = np.random.default_rng(1)
for Y in TEST:
    tr, tt = np.flatnonzero(ok & (yr < Y) & (yr >= 2022)), np.flatnonzero(ok & (yr == Y)); r, j = np.repeat(tr, 4), np.stack([rng.permutation(len(LP))[:4] for _ in tr]).ravel(); q = L(H1.clip(1e-4, 1 - 1e-4)); full = lambda i, x: np.c_[AP[i], LP[x], q[i, x]]
    b = [lgb.train(dict(PAR, objective='binary', min_data_in_leaf=5000, lambda_l2=300, seed=3 + 10 * z), lgb.Dataset(full(r, j), yp[r, j], init_score=q[r, j]), 250) for z in range(3)]
    for x in range(len(LP)): i = np.full(len(tt), x); H2[tt, x] = S(q[tt, x] + np.mean([g.predict(full(tt, i), raw_score=True) for g in b], 0))
    H2[tt] = np.minimum.accumulate(H2[tt], 1)
show('points: + correction', te, H0[te], H2[te], yp[te], LP); T = [te]
print('    middle guess misses by %.1f points on average (simple %.1f)' % (np.abs(pts[te] - EP[te]).mean(), np.abs(pts[te] - EG[te] * 6.4).mean()), '%.0f s' % (time.time() - t0), flush=True)
# ---- aces: rate times service points
ha, hu = np.where(fav, f.ht1, f.ht2), np.where(fav, f.ht2, f.ht1); K1, K2 = [2, 3, 5, 7, 10, 15], [5, 10, 15, 20]
def nb(mu, phi, k): return nbinom.sf(np.asarray(k) - 1, phi, phi / (phi + mu))
def mix(rate, i, phi, k): n = GM[None] * M1[i][:, None] / 2; mu = (rate[:, None] * n).clip(.02); return (pmf[i] * nbinom.sf(k - 1, np.asarray(phi)[:, None], np.asarray(phi)[:, None] / (np.asarray(phi)[:, None] + mu))).sum(1)
def phi_of(mu, a): return float(np.exp(minimize_scalar(lambda z: -nbinom.logpmf(a, np.exp(z), np.exp(z) / (np.exp(z) + mu)).mean(), bounds=(-1, 5), method='bounded').x))
def simple(M): return (M[:, C['avg52']] + 5 * M[:, C['tour52']]) / (M[:, C['n52']] + 5)
def rows(M, side):   # one player's serving
    e = EP / 2; mu = e * M[:, C['base']] * M[:, C['ownS']] * M[:, C['gives']] * M[:, C['event']]; p = pf if side == 0 else 1 - pf; hs, hr = (ha, hu) if side == 0 else (hu, ha)
    return mu, np.c_[np.log(M[:, [C['base'], C['own'], C['ownS'], C['gives'], C['event']]]), M[:, [C['seen_s'], C['seen_r'], C['ppg1'], C['ppg2']]], L(p), np.abs(L(p)), s, EG, e, hs, hr, wta, surf, grp == 'itf', grp == 'chall', f.evs, f.curs, np.log(np.maximum(simple(M), .05)), np.log(mu.clip(.05))].astype(np.float32)
nm = ['base', 'own', 'ownS', 'gives', 'event', 'seen_s', 'seen_r', 'ppg1', 'ppg2', 'price', 'closeness', 'serve', 'games', 'points', 'height', 'height_r', 'wta', 'surf', 'itf', 'chall', 'evs', 'curs', 'avg52', 'mu0']
mf, Af = rows(F, 0); mu_, Au = rows(U, 1); good = ok & np.isfinite(EP) & np.isfinite(mf + mu_); a_f, a_u = W['fa'], W['ua']; P0, P1, P2, Yv, T, Q0, Q1 = [], [], [], [], [], [], []; P3, Q3 = [], []
for Y in range(2022, max(TEST) + 1):
    tr, tt = np.flatnonzero(good & (yr < Y)), np.flatnonzero(good & (yr == Y)); mu = np.r_[mf[tr], mu_[tr]]; y = np.r_[a_f[tr], a_u[tr]]; A = np.r_[Af[tr], Au[tr]]
    b = [lgb.train(dict(PAR, objective='poisson', num_leaves=8, seed=3 + z), lgb.Dataset(A, y, init_score=np.log(mu.clip(.05))), 300) for z in range(3)]; go = lambda A, mu: mu.clip(.05) * np.exp(np.mean([q.predict(A, raw_score=True) for q in b], 0))
    n_tr = go(A, mu); nf, nu = go(Af[tt], mf[tt]), go(Au[tt], mu_[tt]); s0 = np.r_[simple(F)[tr], simple(U)[tr]].clip(.05); two = lambda x: np.r_[wta[x], wta[x]]
    ph = {g: (phi_of(s0[two(tr) == g], y[two(tr) == g]), phi_of(mu.clip(.05)[two(tr) == g], y[two(tr) == g]), phi_of(n_tr[two(tr) == g], y[two(tr) == g])) for g in (False, True)}; h = np.array([[ph[g][z] for g in (False, True)] for z in range(3)])[:, wta[tt].astype(int)]
    T.append(tt); one = lambda a, b, z: np.concatenate([np.stack([nb(a, h[z], k) for k in K1], 1), np.stack([nb(b, h[z], k) for k in K1], 1)], 1)
    e = EP / 2; len_tr, rt = np.r_[W['fn'][tr], W['un'][tr]], n_tr / np.r_[e[tr], e[tr]]; rf, ru = nf / e[tt], nu / e[tt]; pl = {g: phi_of((rt * len_tr).clip(.02)[two(tr) == g], y[two(tr) == g]) for g in (False, True)}; hl = np.array([pl[bool(g)] for g in wta[tt]]); P3.append(np.concatenate([np.stack([mix(q, tt, hl, k) for k in K1], 1) for q in (rf, ru)], 1))
    kt = len(tr); pm = {g: phi_of(((rt * len_tr)[:kt] + (rt * len_tr)[kt:]).clip(.02)[wta[tr] == g], (a_f + a_u)[tr][wta[tr] == g]) for g in (False, True)}; hm = np.array([pm[bool(g)] for g in wta[tt]]); Q3.append(np.stack([mix(rf + ru, tt, hm, k) for k in K2], 1))
    P0.append(one(simple(F)[tt].clip(.05), simple(U)[tt].clip(.05), 0)); P1.append(one(nf, nu, 2)); P2.append(one(mf[tt].clip(.05), mu_[tt].clip(.05), 1)); t_tr = a_f[tr] + a_u[tr]; k2 = len(tr); s_t, n_t = s0[:k2] + s0[k2:], n_tr[:k2] + n_tr[k2:]
    pt = {g: (phi_of(s_t[wta[tr] == g], t_tr[wta[tr] == g]), phi_of(n_t[wta[tr] == g], t_tr[wta[tr] == g])) for g in (False, True)}; hh = np.array([[pt[g][z] for g in (False, True)] for z in range(2)])[:, wta[tt].astype(int)]; Q0.append(np.stack([nb((simple(F) + simple(U))[tt].clip(.05), hh[0], k) for k in K2], 1)); Q1.append(np.stack([nb(nf + nu, hh[1], k) for k in K2], 1))
print('aces lean on:', ', '.join(pd.Series(b[0].feature_importance('gain'), nm).sort_values(ascending=False).head(9).index), '| spread', {('women' if g else 'men'): tuple(round(x, 1) for x in v) for g, v in ph.items()})
T = np.concatenate(T)
def straight(P, y, w, K):      # every line's own lean, learnt from forecasts made in earlier years for years not yet seen by the model that made them
    out = P.copy()
    for Y in TEST:
        for g in (False, True):
            a, b = (yr[T] == Y - 1) & (w == g), (yr[T] == Y) & (w == g)
            for i in range(len(K)):
                x = L(P[a][:, i].clip(1e-4, 1 - 1e-4)); D = np.c_[np.ones(len(x)), x]; c = np.zeros(2)
                for _ in range(15): e = S(x + D @ c); c += np.linalg.solve((D * (e * (1 - e))[:, None]).T @ D + 30 * np.eye(2), D.T @ (y[a][:, i] - e) - 30 * c)
                x = L(P[b][:, i].clip(1e-4, 1 - 1e-4)); out[b, i] = S(x + c[0] + c[1] * x)
    return np.minimum.accumulate(out, 1)
te = T; y = np.concatenate([(a_f[te][:, None] >= np.array(K1)), (a_u[te][:, None] >= np.array(K1))], 1).astype(float); P0, P1, P2 = map(np.concatenate, (P0, P1, P2)); Q0, Q1 = map(np.concatenate, (Q0, Q1)); P3, Q3 = np.concatenate(P3), np.concatenate(Q3); 
ym = ((a_f + a_u)[te][:, None] >= np.array(K2)).astype(float); half = np.r_[wta[T], wta[T]]
def both(P): return P.reshape(-1, 2, 6).transpose(1, 0, 2).reshape(-1, 6)
T0, T = T, np.r_[T, T]; P4 = straight(both(P3), both(y), half, K1).reshape(2, -1, 6).transpose(1, 0, 2).reshape(-1, 12); T = T0; Q4 = straight(Q3, ym, wta[T], K2); keep = np.isin(yr[T], TEST); te, y, P0, P1, P2, P3, P4, Q0, Q1, Q3, Q4 = (v[keep] for v in (te, y, P0, P1, P2, P3, P4, Q0, Q1, Q3, Q4))
print('spread with the length known', {('women' if g else 'men'): (round(pl[g], 1), round(pm[g], 1)) for g in pl})
for g, k in (('men', ~wta[te]), ('women', wta[te])):
    pool = lambda M: np.stack([np.r_[M[k, i], M[k, i + 6]] for i in range(6)], 1); t2 = np.r_[te[k], te[k]]; show('player aces, %s' % g, t2, pool(P0), pool(P1), pool(y), K1); show('  length mixed in', t2, pool(P0), pool(P3), pool(y), K1); show('  and straightened', t2, pool(P0), pool(P4), pool(y), K1); d = ll(pool(P2), pool(y)).mean() - ll(pool(P0), pool(y)).mean(); print('    rates alone, no trees: gain %+.5f' % d); show('match aces, %s' % g, te[k], Q0[k], Q1[k], ((a_f + a_u)[te[k]][:, None] >= np.array(K2)).astype(float), K2); show('  length mixed in', te[k], Q0[k], Q3[k], ((a_f + a_u)[te[k]][:, None] >= np.array(K2)).astype(float), K2); show('  and straightened', te[k], Q0[k], Q4[k], ((a_f + a_u)[te[k]][:, None] >= np.array(K2)).astype(float), K2)
print('%.0f s' % (time.time() - t0))
