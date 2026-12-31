"""The bench of LAB_RULES.md: does a family know anything the price does not?
   python bench.py K|O A B ...        scores families from July 2022 (K) or January 2023 (O) to 2024
   python bench.py K shuffled A ...   the same with the facts dealt out to the wrong matches: must show nothing
   python bench.py K peek1|peek2      a hidden clue worth about one or two points: must be found"""
import json
import sys
import time

import lightgbm as lgb
import numpy as np
import pandas as pd

import history as h
from history import L, S, OUT
from model import boot

data_here = h.data.HERE

T = dict(num_leaves=8, min_data_in_leaf=1500, lambda_l2=100, learning_rate=.03, feature_fraction=.5, bagging_fraction=.7, bagging_freq=1, verbosity=-1, num_threads=1, seed=3, deterministic=True, force_row_wise=True, objective='binary')
ROUNDS, RIDGE, YEARS = 150, 300., {'K': (2022.5, 2023, 2023.5, 2024, 2024.5), 'O': (2023, 2023.5, 2024, 2024.5)}      # half-years scored
BOOT = 4000
GROUPS = {'ALL': 'ABCDEFS', 'NEW': 'ABCDEF', 'LATE': 'ABCDF', 'LIVE': 'ABCDFS', 'PS': 'PS'}


def base(last=2024):
    f = pd.read_parquet(OUT / 'exam_f.parquet', columns=['id', 'day', 'tour', 'level', 'surface', 'status', 'win', 'p_open', 'p_close', 'best_of', 'o1_close', 'o2_close', 'o1_open', 'o2_open'])
    f = f[(f.status == 'done') & f.p_open.notna() & f.p_close.notna() & f.level.ne('team') & (f.day.dt.year <= last)].drop_duplicates('id').reset_index(drop=True)
    f['y'], f['yr'], f['week'] = f.win.astype(float), f.day.dt.year + .5 * (f.day.dt.month > 6), f.day.dt.strftime('%G%V')
    f['lo'], f['lc'] = L(f.p_open.to_numpy(float)), L(f.p_close.to_numpy(float))
    f['grp'] = (f.tour == 'wta').astype(int) * 3 + f.level.map({'itf': 0, 'chall': 1}).fillna(2).astype(int)
    fin = [pd.read_parquet(OUT / 'dev_final_0.parquet', columns=['id', 'final', 'sport'])]
    if last > 2024:
        fin.append(pd.read_parquet(OUT / 'exam_real_as_dated.parquet', columns=['id', 'final', 'sport']))
    fin = pd.concat(fin).drop_duplicates('id').set_index('id').reindex(f.id)
    f['final'], f['sport'] = fin.final.to_numpy(float), fin.sport.to_numpy(float)
    return f


def newton(X, y, off, ridge=0.):
    b = np.zeros(X.shape[1])
    for _ in range(12):
        p = S(off + X @ b)
        step = np.linalg.solve((X * (p * (1 - p))[:, None]).T @ X + (ridge + 1e-6) * np.eye(len(b)), X.T @ (y - p) - ridge * b)
        b += step
        if np.abs(step).max() < 1e-7:
            break
    return b


def level(f, tr, te, col):
    """the price with its own slope mended by tour and level, learned on earlier seasons: a family must not be paid for this"""
    out = np.zeros(len(te))
    trout = np.zeros(len(tr))
    for g in range(6):
        a, b = f.grp.to_numpy()[tr] == g, f.grp.to_numpy()[te] == g
        x = f[col].to_numpy()
        s = newton(x[tr][a][:, None], f.y.to_numpy()[tr][a], x[tr][a], 20.)[0]
        trout[a], out[b] = x[tr][a] * (1 + s), x[te][b] * (1 + s)
    return trout, out


def learn(X, y, off, sg, target=None):
    """straight line and trees on what the price leaves over; both give the exact opposite when the players are swapped"""
    odd = np.flatnonzero(sg < 0)
    Z = np.nan_to_num(X[:, odd])
    sd = Z.std(0) + 1e-9
    b = newton(Z / sd, y, off, RIDGE) if target is None else np.linalg.solve((Z / sd).T @ (Z / sd) + RIDGE * 4 * np.eye(len(odd)), (Z / sd).T @ target)
    A2 = np.r_[X, X * sg]
    if target is None:
        m = lgb.train(T, lgb.Dataset(A2, np.r_[y, 1 - y], init_score=np.r_[off, -off]), ROUNDS)
    else:
        m = lgb.train(dict(T, objective='regression'), lgb.Dataset(A2, np.r_[target, -target]), ROUNDS)
    return lambda Q: .5 * (np.nan_to_num(Q[:, odd]) / sd) @ b + .5 * (m.predict(Q, raw_score=True) - m.predict(Q * sg, raw_score=True)) / 2


def matrix(f, name, end=''):
    one = lambda n: pd.read_parquet(OUT / ('lab_%s%s.parquet' % (n, end))).drop_duplicates('id').set_index('id').reindex(f.id)
    x = one(name) if name not in GROUPS else pd.concat([one(n).rename(columns=lambda c, n=n: c + '_' + n) for n in GROUPS[name]], axis=1)      # several families as one
    x['s_tour'], x['s_lev'], x['s_surf'], x['s_bo'] = (f.tour == 'wta').to_numpy(float), f.grp.to_numpy() % 3, f.surface.map({'hard': 0, 'indoor': 1, 'clay': 2, 'grass': 3}).to_numpy(float), f.best_of.to_numpy(float)
    return x.to_numpy(np.float32), np.array([-1. if c.startswith('d_') else 1. for c in x.columns]), list(x.columns)


def correct(f, X, sg, which, years):
    """out-of-season correction for every match of `years`, and the weight learned before that season"""
    y, yr, col = f.y.to_numpy(), f.yr.to_numpy(), 'lc' if which == 'K' else 'lo'
    c, w, b0 = np.full(len(f), np.nan), np.full(len(f), np.nan), np.full(len(f), np.nan)
    def go(tr, te):
        o1, o2 = level(f, tr, te, col)
        r = learn(X[tr], y[tr], o1, sg)(X[te])
        if which == 'O':
            r = .5 * r + .5 * learn(X[tr], y[tr], o1, sg, np.clip(f.lc.to_numpy()[tr] - o1, -.8, .8))(X[te])
        return r, o2
    for Y in years:
        tr, te = np.flatnonzero(yr < Y), np.flatnonzero(yr == Y)
        c[te], b0[te] = go(tr, te)
        cut = f.day[tr].quantile(.65)                                                    # inside the earlier seasons: learn on the first part, weigh on the rest
        a, b = tr[(f.day[tr] < cut).to_numpy()], tr[(f.day[tr] >= cut).to_numpy()]
        r, o = go(a, b)
        p = S(o)
        w[te] = np.clip((r * (y[b] - p)).sum() / ((r * r * p * (1 - p)).sum() + 40 * np.mean(r * r)), 0, 1)
    return c, w, b0


def judge(f, c, w, b0, which):
    k = np.isfinite(c) & (np.isfinite(f.final.to_numpy()) if which == 'O' else True)
    y, c, w = f.y.to_numpy()[k], c[k], w[k]
    ref = b0[k] if which == 'K' else f.final.to_numpy()[k]
    C = np.c_[ref] if which == 'K' else np.c_[ref, ref - b0[k]]                          # what is known already
    a = newton(C, y, ref)
    p = S(ref + C @ a)
    v = p * (1 - p)
    r = c - C @ np.linalg.solve((C * v[:, None]).T @ C, (C * v[:, None]).T @ c)
    d = pd.DataFrame({'g': f.week.to_numpy()[k], 'n': r * (y - p), 'd': r * r * v})
    q = S(ref + w * c)
    ll = lambda z: -np.where(y == 1, np.log(z), np.log(1 - z))
    d['ll'], d['one'] = ll(q) - ll(S(ref)), 1.
    d['mv'], d['mm'] = r * (f.lc.to_numpy()[k] - ref - C @ a), r * r
    t = d.groupby('g')[['n', 'd', 'll', 'one', 'mv', 'mm']].sum().to_numpy()
    s = t[np.random.default_rng(5).integers(0, len(t), (BOOT, len(t)))].sum(1)
    b, bb = t[:, 0].sum() / t[:, 1].sum(), s[:, 0] / s[:, 1]
    g, gg = t[:, 2].sum() / t[:, 3].sum(), s[:, 2] / s[:, 3]
    from math import erf, sqrt
    z = b / bb.std()
    o = dict(n=int(k.sum()), weight=b, lo=np.quantile(bb, .025), hi=np.quantile(bb, .975), z=z, p=.5 * (1 - erf(z / sqrt(2))), gain=-1e4 * g, gain_lo=-1e4 * np.quantile(gg, .975), gain_hi=-1e4 * np.quantile(gg, .025), size=float(r.std()), used=float(np.mean(w)))
    if which == 'O':
        m, mm = t[:, 4].sum() / t[:, 5].sum(), s[:, 4] / s[:, 5]
        o.update(toclose=m, toclose_lo=np.quantile(mm, .025), toclose_hi=np.quantile(mm, .975))
    return {k: (round(float(v), 4) if k != 'p' else float('%.3g' % v)) for k, v in o.items()}


def run(which, name, f=None, mode='', end='', years=None, seed=0):
    f = base() if f is None else f
    if name.startswith('peek'):
        m = {'peek1': .02, 'peek2': .04}[name]
        X = np.random.default_rng(9).normal((2 * f.y.to_numpy() - 1) * m, 1)[:, None]
        X, sg = np.c_[X, f.grp.to_numpy() % 3].astype(np.float32), np.array([-1., 1.])
    else:
        X, sg, _ = matrix(f, name, end)
    if mode == 'shuffled':
        rng = np.random.default_rng(100 + seed)
        X = X.copy()
        for Y in f.yr.unique():
            i = np.flatnonzero(f.yr.to_numpy() == Y)
            X[i] = X[rng.permutation(i)]
    c, w, b0 = correct(f, X, sg, which, years or YEARS[which])
    return dict(family=name, price=which, mode=mode, **judge(f, c, w, b0, which)), c, w


if __name__ == '__main__':
    which, rest = sys.argv[1], sys.argv[2:]
    mode = 'shuffled' if 'shuffled' in rest else ''
    f = base()
    end = next((r for r in rest if r.startswith('_')), '')
    for name in [r for r in rest if r != 'shuffled' and r[0] != '_']:
        s = time.time()
        r, c, w = run(which, name, f, mode, end)
        r['mode'] += end
        r['seconds'] = round(time.time() - s)
        print(json.dumps(r), flush=True)
        with open(OUT / 'lab_log.jsonl', 'a') as g:
            g.write(json.dumps(r) + '\n')
        if not mode and not name.startswith('peek'):
            np.savez_compressed(OUT / ('lab_c_%s_%s%s.npz' % (which, name, end)), id=f.id.to_numpy(), c=c, w=w)
