"""Doubles: the forecast. Chance = logistic(singles facts of the four + each player's own doubles skill learned from results so far). Refitted for every 6 hours of closing time on matches that closed 12 hours or more before that block.
No price is used. Results from October on are not opened unless EXAM is given.  import: table(), walk()"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd, scipy.sparse as sp
from scipy.optimize import minimize
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); import data
O = data.STORE / 'odds'; CUT = pd.Timestamp('2026-10-01'); lg = lambda p: np.log(p / (1 - p)); sg = lambda z: 1 / (1 + np.exp(-z))
SER = 'KXITFDOUBLES', 'KXITFWDOUBLES', 'KXATPCHALLENGERDOUBLES'
FACT = ['elo', 'mk', 'gr', 'eloS', 'sv', 'rt', 'rank', 'form', 'young', 'n', 'new']


def table(exam=False):
    w = pd.read_parquet(data.OUT / 'dbl_who.parquet').reset_index(drop=True); w['no'] = w.index
    if not exam: w = w[w.closed < CUT]
    res = {}
    for s in SER:
        for x in map(json.loads, open(O / ('kalshi_%s.jsonl' % s))): res[x['ticker']] = (x['event_ticker'], x['result'])
    first = {}
    for t, (e, r) in sorted(res.items()): first.setdefault(e, r)
    w['y'] = w.event.map(first).map({'yes': 1., 'no': 0.}); w = w[w.y.notna()].sort_values('closed').reset_index(drop=True)
    f = pd.read_parquet(data.OUT / 'dbl_facts.parquet').set_index(['no', 'place']); men = (w.tour == 'atp').to_numpy(); X = {}
    for p in ('a1', 'a2', 'b1', 'b2'):
        z = f.loc[[(n, p) for n in w.no]].reset_index(drop=True); new = ~(z.n > 0).to_numpy(); q = pd.DataFrame({'elo': z.elo / 250, 'mk': z.mk, 'gr': z.gr * 10, 'eloS': (z.elo + z.eloS) / 250, 'sv': z.sv * 20, 'rt': z.rt * 20, 'rank': -np.log(z['rank'].clip(5, 2500)) + 7.6, 'form': z.form * 5,
                                                              'young': -(z.age - 24).abs() / 5, 'n': np.log1p(z.n) / 2})
        q[new] = np.nan; q['rank'] = q['rank'].fillna(0.); q['new'] = new.astype(float); X[p] = q
    al = pd.concat(X.values()); mu = {c: [al[c][np.tile(men, 4) == k].quantile(.25) if c != 'new' else 0 for k in (False, True)] for c in al}                  # an unknown player: the weaker quarter, plus a term of its own
    for p in X:
        for c in X[p]: X[p][c] = X[p][c].fillna(pd.Series(np.where(men, mu[c][1], mu[c][0])))
    return w, X


def design(w, X, facts=FACT, split=True, low=True):
    """A minus B: the sum of the two; and how much the weaker one lags"""
    men = (w.tour == 'atp').to_numpy(float); o = {}
    for c in facts:
        v = {p: X[p][c].to_numpy(float) for p in X}; d = v['a1'] + v['a2'] - v['b1'] - v['b2']; o[c] = d
        if split: o[c + '_m'] = d * (men - .5)
        if low and c in ('elo', 'mk'): o[c + '_low'] = np.minimum(v['a1'], v['a2']) - np.minimum(v['b1'], v['b2'])
    return pd.DataFrame(o)


def graph(w):
    """each player's own column, +1 for side A, -1 for side B; the unknown by the name on the ticket; and each pair"""
    k = {}; r, c, v = [], [], []; names = [json.loads(n) for n in w.names]; P = w[['a1', 'a2', 'b1', 'b2']].to_numpy()
    for i in range(len(w)):
        who = [(w.tour[i], P[i, j]) if P[i, j] else (w.tour[i], names[i][j].lower()) for j in range(4)]
        for j, s in enumerate((1, 1, -1, -1)): r.append(i); c.append(k.setdefault(who[j], len(k))); v.append(s)
    return sp.csr_matrix((v, (r, c)), shape=(len(w), len(k)))


def fit(F, G, y, wt, tau, ridge, z0):
    A = sp.hstack([sp.csr_matrix(F), G]).tocsr(); At = A.T.tocsr(); pen = np.r_[np.full(F.shape[1], ridge), np.full(G.shape[1], 1 / tau ** 2)]
    def f(b):
        z = A @ b; p = sg(z); return (wt * (np.logaddexp(0, z) - y * z)).sum() + .5 * (pen * b * b).sum(), At @ (wt * (p - y)) + pen * b
    return minimize(f, z0, jac=True, method='L-BFGS-B', options={'maxiter': 200, 'ftol': 1e-9}).x


def walk(w, F, G, tau=.6, ridge=2., half=240, first='2026-07-20', y=None, gap=12, block=6):
    F = F.to_numpy(float); F = F / F.std(0); y = w.y.to_numpy() if y is None else y; t = w.closed.to_numpy().astype('datetime64[s]').astype('int64') / 3600; b = np.floor(t / block); z = np.full(len(w), np.nan); own = z.copy(); par = np.zeros(F.shape[1] + G.shape[1]); t0 = pd.Timestamp(first).timestamp() / 3600
    for k in np.unique(b[t >= t0]):
        i = np.flatnonzero(b == k); tr = np.flatnonzero(t < k * block - gap)
        if len(tr) < 100: continue
        par = fit(F[tr], G[tr], y[tr], .5 ** ((k * block - t[tr]) / 24 / half), tau, ridge, par); z[i] = F[i] @ par[:F.shape[1]] + G[i] @ par[F.shape[1]:]; own[i] = G[i] @ par[F.shape[1]:]
    return z, own, par


ll = lambda y, p: -(y * np.log(p) + (1 - y) * np.log(1 - p))
if __name__ == '__main__':
    import time
    from concurrent.futures import ProcessPoolExecutor
    s = time.time(); w, X = table(); G = graph(w); print(len(w), 'matches with a result before October', w.groupby('series').size().to_dict(), 'side A wins %.3f' % w.y.mean(), 'players', G.shape[1], flush=True)
    rng = np.random.default_rng(5); J = {'base (elo, mk, new)': dict(facts=['elo', 'mk', 'new']), 'all facts': {}, 'all, one scale for both tours': dict(split=False), 'all, no weakest': dict(low=False), 'elo only': dict(facts=['elo', 'new']), 'market only': dict(facts=['mk', 'new']), 'no singles facts': dict(facts=['new'])}
    todo = [(n, a, k) for n, a in J.items() for k in ({},)] + [('all facts, tau %s' % t, {}, dict(tau=t)) for t in (.05, .3, 1.)] + [('all facts, ridge %s' % r, {}, dict(ridge=r)) for r in (10., 40.)] + [('all facts, half-life 60', {}, dict(half=60))]
    ok = (w.closed >= '2026-08-01').to_numpy()
    with ProcessPoolExecutor(3) as pool:
        jobs = [(n, pool.submit(walk, w, design(w, X, **a), G, **k)) for n, a, k in todo] + [('GUARD answers shuffled', pool.submit(walk, w, design(w, X), G, y=rng.permutation(w.y.to_numpy())))]
        for n, j in jobs:
            z = j.result()[0]; g = ok & np.isfinite(z); p = sg(np.clip(z, -5, 5)); L = ll(w.y.to_numpy(), p)
            print('%-34s log loss %.4f |' % (n, L[g].mean()), ' '.join('%s %.4f' % (s[2:9], L[g & (w.series == s).to_numpy()].mean()) for s in SER), '| right %.3f' % ((p > .5) == (w.y > .5))[g].mean(), 'n', g.sum(), '%.0f s' % (time.time() - s), flush=True)
