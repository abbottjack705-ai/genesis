"""Our side of the UK backtest: what we would have said about a random draw of 2026 matches, at any winner price Pinnacle might have shown when the bet was placed. Learnt from 2021-25 only.
Writes past/uk_said.npz, from side 1's view. It holds no result and no price (the scorer works out Pinnacle's first price from the computer's own store). usage: uk0.py"""
import sys, time
from pathlib import Path
import lightgbm as lgb, numpy as np, pandas as pd
HERE = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(Path(__file__).parent))
import brain, data, mk2, model
from model import L, S, signs
t0 = time.time(); Z = np.load(data.OUT / 'mk_all.npz'); f = pd.read_parquet(data.OUT / 'mk_f.parquet'); yr = f.day.dt.year.to_numpy(); names = Z['names'].tolist(); fam = np.array([n.split()[0] for n in names]); line = np.array([float(n.split()[1]) for n in names]); old = np.flatnonzero(yr < 2026); p, A = Z['p'], Z['A']
# the draw: every best-of-three match of 2026 with a first price, retired ones too; order fixed by a seed, three main-tour matches to two Challengers and one ITF
E = pd.read_parquet(data.OUT / 'exam_real_as_dated.parquet', columns=['id', 'when', 'day', 'tour', 'level', 'best_of', 'status', 'w', 'l', 'win', 'p_open', 'final']); E = E[(E.day.dt.year == 2026) & (E.best_of == 3) & (E.status != 'wo') & E.p_open.notna() & E.final.notna()].sort_values('id'); rng = np.random.default_rng(20261230)
g3 = E.level.map({'itf': 'itf', 'chall': 'chall'}).fillna('main'); draw = {k: rng.permutation(np.flatnonzero(g3 == k)) for k in ('main', 'chall', 'itf')}; order, at = [], dict.fromkeys(draw, 0)
for n in range(7000):
    k = ('main', 'chall', 'main', 'itf', 'main', 'chall')[n % 6]; order.append(draw[k][at[k]]); at[k] += 1
E = E.iloc[order].reset_index(drop=True); nm = pd.read_parquet(data.OUT / 'matches_2026.parquet', columns=['id', 'w_name', 'l_name']).drop_duplicates('id').set_index('id').reindex(E.id); one = E.win.to_numpy() == 1
who = np.where(one[:, None], nm[['w_name', 'l_name']], nm[['l_name', 'w_name']]).astype(str); pid = np.where(one[:, None], E[['w', 'l']], E[['l', 'w']]).astype(np.int64)
at = pd.Series(np.arange(len(f)), f.id).reindex(E.id).to_numpy(); have = np.isfinite(at); new = at[have].astype(int); print('drawn', len(E), E.level.value_counts().to_dict(), '| side 1 won %.3f' % one.mean(), '| with a set and games forecast', have.sum())
YS = {y: np.load(data.OUT / ('mk_%d.npz' % y)) for y in range(2021, 2026)}; LL = np.concatenate([YS[y]['LL'] for y in YS])
m = brain.Strength(); m.PAR = dict(m.PAR, num_threads=3); m.fit(f.iloc[old].reset_index(drop=True), p[old], LL); g = f.iloc[new].reset_index(drop=True); po = g.p_open.to_numpy(float); print('taught %.0f s' % (time.time() - t0), flush=True)
D = model.design(f); sg = signs(D.columns); X = D.to_numpy(); hc = np.load(data.OUT / 'hc_final.npz')['P']; MOVE = np.array([-.9, -.6, -.3, 0, .3, .6, .9]); KEEP = np.flatnonzero(np.isin(fam, ['set1', 'total', 'hcap', 's1g']))
def rows(i, q, s, o): fav = q >= .5; pf = np.where(fav, q, 1 - q); of = np.where(fav, o, 1 - o); return fav, pf, np.c_[X[i] * np.where(fav[:, None], 1, sg), L(pf), s, L(pf) - L(of)].astype(np.float32)
_, _, Xo = rows(old, p[old], Z['s'][old], f.p_open.to_numpy(float)[old]); ENG = []
for mv in MOVE:
    q = S(L(po) + mv); fav, pf, B = rows(new, q, m(g, q), po); Q = np.full((len(new), len(names)), np.nan); s = B[:, -2].astype(float)
    for (t, r), sd in brain.SPREAD.items(): k = ((g.tour == t) & (g.level.map(brain.rung) == r)).to_numpy(); Q[k] = mk2.engine(pf[k], s[k], sd)
    ENG.append((fav, B, Q, Q.copy()))
print('engine %.0f s' % (time.time() - t0), flush=True)
for k in ('set1', 'total', 's1g', 'hcap'):             # the same lessons as bt0.py, line for line
    c = np.flatnonzero(fam == k); ok = np.isfinite(A[old][:, c]).all(1); q = Z['Q'][old][:, c].clip(1e-4, 1 - 1e-4); rng = np.random.default_rng(1); tr = np.flatnonzero(ok); n = min(4, len(c)); pick = np.stack([rng.permutation(len(c))[:n] for _ in tr]) if len(c) > 1 else np.zeros((len(tr), 1), int); r, j = np.repeat(tr, n), pick.ravel()
    B = lgb.Dataset(np.c_[Xo[r], line[c][j], L(q[r, j])], A[old][r, c[j]], init_score=L(q[r, j]), free_raw_data=False); bs = [lgb.train(dict(num_leaves=4, min_data_in_leaf=5000, lambda_l2=300, learning_rate=.03, objective='binary', feature_fraction=.6, bagging_fraction=.7, bagging_freq=1, verbosity=-1, num_threads=3, seed=3 + 10 * z, deterministic=True, force_row_wise=True), B, 250) for z in range(3)]; W = {}
    if k == 'hcap':
        for t in ('atp', 'wta'):
            a = np.flatnonzero((yr == 2025) & (f.tour == t).to_numpy() & np.isfinite(A[:, c]).all(1)); W[t] = []
            for i in range(len(c)):
                o = L(hc[a, i].clip(1e-4, 1 - 1e-4)); F = np.c_[np.ones(len(a)), o]; w = np.zeros(2)
                for _ in range(12): e = S(o + F @ w); w += np.linalg.solve((F * (e * (1 - e))[:, None]).T @ F + 30 * np.eye(2), F.T @ (A[a, c[i]] - e) - 30 * w)
                W[t].append(w)
    for fav, Bx, Q, N in ENG:
        P = np.empty((len(new), len(c)))
        for i, x in enumerate(c):
            o = L(Q[:, x].clip(1e-4, 1 - 1e-4)); u = o + np.mean([b.predict(np.c_[Bx, np.full(len(new), line[x]), o], raw_score=True) for b in bs], 0)
            if W: w = np.array([W[t][i] for t in g.tour]); u = u + w[:, 0] + w[:, 1] * u
            P[:, i] = S(u)
        N[:, c] = np.maximum.accumulate(P, 1) if k == 'hcap' else np.minimum.accumulate(P, 1) if len(c) > 1 else P
    print(k, '%.0f s' % (time.time() - t0), flush=True)
b0 = np.load(data.OUT / 'bt_said.npz'); i0 = pd.Series(np.arange(len(b0['id'])), b0['id']).reindex(g.id).to_numpy().astype(int); print('largest gap to the forecasts already scored (no move): %.6f' % np.nanmax(np.abs(ENG[3][3][:, KEEP] - b0['new_strict'][i0][:, KEEP])))
out = np.full((len(E), len(MOVE), len(KEEP)), np.nan, np.float16); h = np.flatnonzero(fam == 'hcap'); s1 = np.flatnonzero(fam == 'set1')
for i, (fav, _, _, N) in enumerate(ENG):               # from the favourite's view to side 1's
    N = N.copy(); N[:, s1] = np.where(fav[:, None], N[:, s1], 1 - N[:, s1]); N[:, h] = np.where(fav[:, None], N[:, h], 1 - N[:, h[::-1]]); out[have, i] = N[:, KEEP]
(HERE / 'past').mkdir(exist_ok=True)
np.savez_compressed(HERE / 'past' / 'uk_said.npz', id=E.id.to_numpy(), when=E.when.astype(str).to_numpy(dtype='U19'), tour=E.tour.to_numpy(dtype='U3'), level=E.level.to_numpy(dtype='U8'), side1=who[:, 0].astype('U60'), side2=who[:, 1].astype('U60'), lines=np.array(names)[KEEP].astype('U12'), move=MOVE, said=out, winner=S(E.final.to_numpy(float)).astype(np.float32))
# our own check on results already seen: the turning round is right if what was said agrees with what happened
y = Z['A'][new]; fv = Z['fav'][new]; y = y.copy(); y[:, s1] = np.where(fv[:, None], y[:, s1], 1 - y[:, s1]); y[:, h] = np.where(fv[:, None], y[:, h], 1 - y[:, h[::-1]]); N = out[have, 3].astype(float); Y = y[:, KEEP]
print('said/happened, side 1 favourite then underdog:'); 
for z in (po >= .5, po < .5): print('  ', ' | '.join('%s %.3f/%.3f' % (names[KEEP[i]], np.nanmean(N[z, i]), np.nanmean(Y[z, i])) for i in range(len(KEEP)) if names[KEEP[i]] in ('set1 0', 'total 21.5', 'hcap -3.5', 'hcap 3.5', 's1g 9.5')))
print('%.0f s' % (time.time() - t0))
