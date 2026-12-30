"""The learnt corrections to the scoring engine: first set, total games, games handicap, first-set games; and fair chances for aces.
Taught once by work/teach_markets.py, proved by the marks in MARKET_RULES.md, kept in models/markets.json.gz. Nothing is learnt here.

The engine says a chance q for a line; small trees that know the two players say how far such matches usually differ from it. Everything is
asked from the favourite's side, so listing the players the other way round gives the exact opposite answer. Best of three only."""
import gzip
import hashlib
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

FILE = Path(__file__).resolve().parent / 'models' / 'markets.json.gz'
KIND = {'total': 'total', 'hcap': 'hcap', 'set1total': 's1g'}
TESTED = {'total': (17.5, 27.5), 'hcap': (-6.5, 6.5), 's1g': (8.5, 12.5)}      # lines the models were taught and scored on
GAMES = np.arange(11, 40.)
L = lambda p: np.log(np.clip(p, 1e-4, 1 - 1e-4) / (1 - np.clip(p, 1e-4, 1 - 1e-4)))
S = lambda x: 1 / (1 + np.exp(-x))


@lru_cache(None)
def models():
    import lightgbm as lgb
    if not FILE.exists():
        return None
    raw = FILE.read_bytes()
    m = json.loads(gzip.decompress(raw))
    grow = lambda z: [lgb.Booster(model_str=x) for x in z]
    for k in m['families'].values():
        k['trees'] = grow(k['trees'])
        k['lines'] = np.array(k['lines'], float)
    m['aces']['points'], m['aces']['rate'] = grow(m['aces']['points']), grow(m['aces']['rate'])
    m['id'] = hashlib.sha256(raw).hexdigest()[:8]
    return m


def say(trees, A):
    return np.mean([b.predict(A, raw_score=True, num_threads=1) for b in trees], 0)


def facts(f):
    """one row of numbers for every match, from side 1's view, and which of them change sign with the side"""
    import model
    D = model.design(f)
    M = models()
    assert list(D.columns) == M['columns'], 'the ratings no longer give what the models were taught on'
    return D.to_numpy(float), model.signs(D.columns)


class Mended:
    """price.Book with the corrections laid over it. p: side 1's chance; s: serve strength; first: side 1's chance at the first price seen;
    anchor: the sharp book's own total line, where the engine was already set to agree with it and needs no correction."""

    def __init__(m, book, p, s, x, sg, tour, first=None, anchor=None):
        m.book, M = book, models()
        m.fav = 1 if p >= .5 else 2
        q, o = (p, first or p) if m.fav == 1 else (1 - p, 1 - (first or p))
        x = np.r_[x * (1 if m.fav == 1 else sg), L(q), s, L(q) - L(o)]
        m.G, m.plain = {}, {}
        for k, z in M['families'].items():
            ln = z['lines']
            Q = np.clip([m._engine(k, v) for v in ln], 1e-4, 1 - 1e-4)
            v = L(Q) + say(z['trees'], np.c_[np.tile(x, (len(ln), 1)), ln, L(Q)].astype(np.float32))
            if 'straight' in z:
                w = np.array(z['straight'][tour])
                v = v + w[:, 0] + w[:, 1] * v
            if k == 'total' and anchor is not None:
                v = v - np.interp(anchor, ln, v - L(Q))
            P = S(v)
            if k == 'hcap':
                P = np.maximum.accumulate(P)
            elif len(ln) > 1:
                P = np.minimum.accumulate(P)
            m.G[k], m.plain[k] = dict(zip(ln.tolist(), P.tolist())), dict(zip(ln.tolist(), Q.tolist()))
        a, b = m.G['s1g'], m.plain['s1g']                          # a set never has exactly eleven games
        a[11.5], b[11.5] = a[10.5], b[10.5]

    def _engine(m, k, v):
        two = lambda t: t[0] / (1 - t[1]) if t[1] < 1 else t[0]
        return two(m.book.chance({'set1': ('set', 1, m.fav), 'total': ('total', 'over', v), 'hcap': ('hcap', m.fav, v), 's1g': ('set1total', 'over', v)}[k]))

    def chance(m, bet):
        k = bet[0]
        if k == 'set' and bet[1] == 1:
            p = m.G['set1'][0.]
            p = p if bet[2] == m.fav else 1 - p
            return p, 0., 1 - p
        if k not in KIND or not tested(bet):
            return m.book.chance(bet)
        g, x = m.G[KIND[k]], float(bet[2])
        if k == 'hcap':
            h = x if bet[1] == m.fav else -x
            up, lo = (g[h], g[h]) if h % 1 else (g[h - .5], g[h + .5])       # the favourite covers; covers or lands on the line
            t = (up, lo - up, 1 - lo)
            return t if bet[1] == m.fav else t[::-1]
        up, lo = (g[x], g[x]) if x % 1 else (g[x + .5], g[x - .5])
        t = (up, lo - up, 1 - lo)
        return t if bet[1] == 'over' else t[::-1]


def tested(bet):
    """is this line inside what the corrected models were taught and scored on?"""
    k = KIND.get(bet[0])
    if k is None:
        return True
    lo, hi = TESTED[k]
    x = float(bet[2])
    if k == 's1g':
        return x in (8.5, 9.5, 10.5, 11.5, 12.5)
    if x % 1:
        return lo <= x <= hi
    return lo + .5 <= x <= hi - .5


# ---------------------------------------------------------------- aces
def games_table(book):
    """chance of 11, 12, ... 39 games in the match"""
    J = book.J
    n = (J.ga + J.gb).astype(int).ravel()
    w = np.bincount(np.clip(n, 11, 39) - 11, weights=J.games.ravel(), minlength=29)
    return w / w.sum()


def plain_aces(k):
    return (k['avg52'] + 5 * k['tour52']) / (k['n52'] + 5)


def ace_facts(k, him, p, s, eg, ep, h, h2, wta, surf, lev, evs, curs):
    """one server's row, in the order the trees were taught. k: aces.COLS by name for him serving"""
    mu = ep / 2 * k['base'] * k['ownS'] * k['gives'] * k['event']
    return mu, [*np.log([k['base'], k['own'], k['ownS'], k['gives'], k['event']]), k['seen_s'], k['seen_r'], k['ppg1'], k['ppg2'], L(p), abs(L(p)), s, eg, ep / 2, h, h2, wta, surf, lev == 'itf', lev == 'chall', evs, curs, np.log(max(plain_aces(k), .05)), np.log(max(mu, .05))]


def aces(book, p, s, x, sg, f, K1, K2):
    """Fair chances of ace milestones. K1, K2: aces.COLS by name for side 1 serving and side 2 serving; f: the match's row of ratings.
    -> {'1': {2: chance of two or more, ...}, '2': {...}, 'both': {5: ...}}, expected aces of each"""
    from scipy.stats import nbinom
    A = models()['aces']
    fav = p >= .5
    q, (F, U) = (p, (K1, K2)) if fav else (1 - p, (K2, K1))
    h, u = (f.ht1, f.ht2) if fav else (f.ht2, f.ht1)
    wta, surf, lev = f.tour == 'wta', {'hard': 0, 'clay': 1, 'grass': 2, 'indoor': 3}[f.surface], f.level if f.level in ('itf', 'chall') else 'main'
    pm = games_table(book)
    eg = float(pm @ GAMES)
    x = x * (1 if fav else sg)
    a = np.r_[x[A['sport']], F['ppg_base'], F['ppg1'], F['ppg2'], F['ppg1'] + F['ppg2'], F['base'], L(q), s, eg]
    each = A['start'].get(str(int(wta) * 10 + surf), A['start']['mean']) + float(say(A['points'], a[None].astype(np.float32))[0])      # points in a game
    ep = eg * each
    rate = []
    for k, him, pp, hs, hr in ((F, U, q, h, u), (U, F, 1 - q, u, h)):
        mu, r = ace_facts(k, him, pp, s, eg, ep, hs, hr, wta, surf, lev, f.evs, f.curs)
        rate.append(max(mu, .05) * float(np.exp(say(A['rate'], np.array([r], float).astype(np.float32))[0])) / (ep / 2))
    t, n = 'wta' if wta else 'atp', GAMES * each / 2
    def over(r, phi, ks, w):
        mu = np.maximum(r * n, .02)
        P = np.array([float(pm @ nbinom.sf(k - 1, phi, phi / (phi + mu))) for k in ks])
        w = np.array(w)
        return dict(zip(ks, np.minimum.accumulate(S(L(P) + w[:, 0] + w[:, 1] * L(P))).tolist()))
    one = [over(r, A['spread'][t][0], A['one'], A['straight_one'][t]) for r in rate]
    both = over(sum(rate), A['spread'][t][1], A['both'], A['straight_both'][t])
    ex = [float(r * (pm @ n)) for r in rate]
    if not fav:
        one, ex = one[::-1], ex[::-1]
    return {'1': one[0], '2': one[1], 'both': both}, ex
