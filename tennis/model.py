"""The forecasting models, in one place, used the same way by the tests and by the live side.

sport    chance of winning from sport alone (no prices anywhere in it): trees on ratings, serve and return, rest, age, rank
move     where the price will settle: trained on the bookmaker's last price, given an earlier one and everything we know
resid    what the results say the price still gets wrong
final chance (log-odds) = price now + .5 * move + .5 * resid        [weights fixed in TEST_RULES.md, rule OPEN]
level    average serve strength of the two players: it decides totals, tie-breaks and handicaps

Every match is learned from both sides and scored from both sides, so no model can favour whoever is listed first."""
import json
import sys
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

import data
import ratings

HERE = Path(__file__).resolve().parent
L = lambda p: np.log(p / (1 - p))
S = lambda x: 1 / (1 + np.exp(-x))
TREES = dict(num_leaves=31, min_data_in_leaf=400, lambda_l2=20, learning_rate=.05, feature_fraction=.6, bagging_fraction=.7, bagging_freq=1, verbosity=-1, num_threads=4, seed=3, deterministic=True, force_row_wise=True)
SMALL = dict(TREES, num_leaves=8, min_data_in_leaf=1500, lambda_l2=100, learning_rate=.02)
MOVE = dict(TREES, num_leaves=16, min_data_in_leaf=600, lambda_l2=50, learning_rate=.03, feature_fraction=.5)


def design(f):
    c = {}
    d = lambda k: (f[k + '1'] - f[k + '2']).to_numpy(float)
    for k in ('elo', 'eloS', 'gr', 'gS', 'sv', 'rt', 'form', 'formq', 'steam', 'ret', 'inev', 'swS', 'm3', 'm7', 'm14', 'm60', 'm365', 'gm3', 'gm7', 'mi3', 'n', 'nS', 'age', 'ht', 'left', 'mk', 'mkS'):
        c['d_' + k] = d(k)
    c['d_eloT'], c['d_grT'], c['d_skill'], c['d_mkT'] = c['d_elo'] + c['d_eloS'], c['d_gr'] + c['d_gS'], c['d_sv'] + c['d_rt'], c['d_mk'] + c['d_mkS']
    c['d_rank'] = (np.log(f.rank2.clip(1, 2500)) - np.log(f.rank1.clip(1, 2500))).to_numpy(float)
    c['d_gap'] = (np.log1p(f.gap1) - np.log1p(f.gap2)).to_numpy(float)
    c['h2h'] = (f.h2h / (f.h2hn + 3)).to_numpy(float)
    for k in ('gv', 'svv', 'nst', 'n', 'mkn', 'gap', 'age', 'inev'):
        c['lo_' + k], c['hi_' + k] = np.minimum(f[k + '1'], f[k + '2']).to_numpy(float), np.maximum(f[k + '1'], f[k + '2']).to_numpy(float)
    c['tour'], c['surf'], c['lev'] = (f.tour == 'wta').to_numpy(float), f.surface.map(ratings.SURF).to_numpy(float), f.level.map(ratings.LEV).to_numpy(float)
    c['code'], c['bo'], c['curs'], c['evs'] = f.code.to_numpy(float), f.best_of.to_numpy(float), f.curs.to_numpy(float), f.evs.to_numpy(float)
    return pd.DataFrame(c, index=f.index).astype(np.float32)


def signs(cols):
    return np.array([-1. if c.startswith('d_') or c == 'h2h' else 1. for c in cols])


def is_price(c):
    return 'mk' in c or 'steam' in c or c == 'd_form'


class Trees:
    """Trees that give the exact opposite answer when the two players are swapped."""

    def __init__(m, params, rounds):
        m.params, m.rounds = params, rounds

    def fit(m, A, y, sg, base=None, binary=True):
        m.sg = np.asarray(sg, float)
        y2 = np.r_[y, 1 - y] if binary else np.r_[y, -y]
        s = lgb.Dataset(np.r_[A, A * m.sg], y2, init_score=None if base is None else np.r_[base, -base])
        m.b = lgb.train(dict(m.params, objective='binary' if binary else 'regression'), s, m.rounds)
        return m

    def __call__(m, A):
        return (m.b.predict(A, raw_score=True) - m.b.predict(A * m.sg, raw_score=True)) / 2


class Winner:
    """fit(f): f = finished matches with features, earlier than anything to be forecast."""

    def fit(m, f, verbose=False):
        t = time.time()
        f = f[(f.status == 'done') & f.level.ne('team')].reset_index(drop=True)
        X, y, yr = design(f), f.win.to_numpy(float), f.day.dt.year.to_numpy()
        m.cols = list(X.columns)
        m.sp = [i for i, c in enumerate(m.cols) if not is_price(c)]
        X, sg = X.to_numpy(), signs(m.cols)
        thin = (f.level.to_numpy() != 'itf') | (np.arange(len(f)) % 3 == 0)
        last = yr.max()
        # sport: for the price models it must be scored on matches it has not learned from, so earlier seasons get their own copy
        ours = np.full(len(f), np.nan)
        for Y in range(2021, last + 1):
            tr, te = np.flatnonzero((yr < Y) & (yr >= Y - 7) & thin), np.flatnonzero(yr == Y)
            ours[te] = Trees(TREES, 350).fit(X[tr][:, m.sp], y[tr], sg[m.sp])(X[te][:, m.sp])
        tr = np.flatnonzero((yr > last - 7) & thin)
        m.sport = Trees(TREES, 350).fit(X[tr][:, m.sp], y[tr], sg[m.sp])
        mo, mc = L(f.p_open.to_numpy(float)), L(f.p_close.to_numpy(float))
        A = m._price(X, ours, mo)
        sg2 = np.r_[sg, -1, -1, 1]
        tr = np.flatnonzero(np.isfinite(mo) & np.isfinite(ours))
        m.resid = Trees(SMALL, 250).fit(A[tr], y[tr], sg2, mo[tr])
        tr = np.flatnonzero(np.isfinite(mo + mc) & np.isfinite(ours))
        m.move = Trees(MOVE, 400).fit(A[tr], np.clip(mc - mo, -.8, .8)[tr], sg2, binary=False)
        m.through = str(f.day.max().date())
        if verbose:
            print('taught through %s on %d matches, %.0f s' % (m.through, len(f), time.time() - t), flush=True)
        return m

    @staticmethod
    def _price(X, ours, mo):
        return np.c_[X, ours - mo, mo, np.abs(mo)]

    def __call__(m, f, price=None):
        """price: player 1's fair chance now. Returns log-odds: sport alone, expected settling price, results view, final."""
        X = design(f)[m.cols].to_numpy()
        o = pd.DataFrame({'sport': m.sport(X[:, m.sp])}, index=f.index)
        if price is not None:
            mo = L(np.asarray(price, float))
            A, k = m._price(X, o.sport.to_numpy(), mo), np.isfinite(mo)
            for n, g in (('move', m.move), ('resid', m.resid)):
                o[n] = np.nan
                o.loc[k, n] = g(A[k])
            o['settle'], o['final'] = mo + o.move, mo + .5 * o.move + .5 * o.resid
        return o


def boot(v, g, n=1000, seed=4):
    """(mean, low, high), whole weeks drawn again and again"""
    t = pd.DataFrame({'v': np.asarray(v, float), 'g': np.asarray(g)}).groupby('g').v.agg(['sum', 'size']).to_numpy(float)
    s = t[np.random.default_rng(seed).integers(0, len(t), (n, len(t)))].sum(1)
    return (float(np.mean(v)), *np.quantile(s[:, 0] / s[:, 1], [.025, .975]))


def loss(p, w):
    return -np.log(np.clip(np.where(w == 1, p, 1 - p), 1e-6, 1))


def bets(f, p, col='open', lo=1.2, hi=5.):
    """both sides of every match as possible bets at the bookmaker's own odds"""
    w = f.day.dt.strftime('%G%V')
    s = pd.concat([pd.DataFrame({'id': f.id, 'week': w, 'y': f.day.dt.year, 'odds': f['o%d_%s' % (i, col)], 'p': p if i == 1 else 1 - p, 'cl': f.p_close if i == 1 else 1 - f.p_close, 'won': f.win if i == 1 else 1 - f.win}) for i in (1, 2)])
    s['edge'], s['ret'], s['clv'] = s.p * s.odds - 1, s.odds * s.won - 1, s.odds * s.cl - 1
    return s[s.odds.between(lo, hi)]
