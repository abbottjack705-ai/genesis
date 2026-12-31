"""The families of LAB_RULES.md. Each returns {name: (player 1's fact, player 2's fact)} or {name: one signed number}, one row a match, from earlier days only.
   python families.py A B ...      writes built/lab_<family>.parquet for the matches with both prices from 2021 on"""
import json
import sys
import time

import numpy as np
import pandas as pd
from numba import njit

import history as h
from history import L, S, OUT

nan = np.nan


def logit_fit(x, y):
    b = 1.
    for _ in range(30):
        p = S(b * x)
        b += (x * (y - p)).sum() / (x * x * p * (1 - p)).sum()
    return b


def fixed(t, name, make):
    """a number learned from the whole table (a slope, a usual figure): taken from t.const when it is there, so that a small table gives the same facts as the whole one"""
    if name not in t.const:
        t.const[name] = make()
    return t.const[name]


def points(t):
    """serve and return numbers of a match from the player's side"""
    m = {}
    for k in ('ace', 'df', 'svpt', '1stIn', '1stWon', '2ndWon', 'bpSaved', 'bpFaced'):
        m[k], m['o' + k] = t.two('w_' + k, 'l_' + k), t.two('l_' + k, 'w_' + k)
    ok = (m['svpt'] > 20) & (m['osvpt'] > 20)
    for k in m:
        m[k] = np.where(ok, m[k], nan)
    return m


def A(t):
    m = points(t)
    f = {}
    q = t.done & (t.g + t.ga > 0)
    x = np.where(q, t.g / np.maximum(t.g + t.ga, 1) - .5, nan)
    b = fixed(t, 'games', lambda: logit_fit(x[q], t.win[q]))
    f['games'] = t.win - S(b * x)
    pts = (m['1stWon'] + m['2ndWon'] + m['osvpt'] - m['o1stWon'] - m['o2ndWon']) / (m['svpt'] + m['osvpt']) - .5
    k = t.done & np.isfinite(pts)
    f['points'] = np.where(k, t.win - S(fixed(t, 'points', lambda: logit_fit(pts[k], t.win[k])) * pts), nan)
    f['gpoints'] = np.where(k, x - np.polyval(fixed(t, 'gpoints', lambda: np.polyfit(pts[k], x[k], 1)), pts), nan)          # more games than the points say
    o = {}
    for n, half in (('games', 60), ('games', 365), ('points', 60), ('points', 365), ('gpoints', 60), ('gpoints', 365)):
        o['%s%d' % (n, half)] = t.pair(t.mean(f[n], half))
    ties = t.tb + t.tba
    x1, w1 = t.before(np.where(ties > 0, t.tb - .5 * ties, 0.), 365)
    w2 = t.before(ties, 365)[0]
    o['tie'] = t.pair(x1 / (w2 + 8))
    last = t.done & (np.minimum(t.st, t.sa) >= 1) & (np.abs(t.st - t.sa) == 1)
    o['decider'] = t.pair(t.mean(np.where(np.isfinite(t.close), t.win - t.close, t.win - .5), 365, 8, only=last))
    for n, face, save, won in (('saved', 'bpFaced', 'bpSaved', 1 - (m['o1stWon'] * 0 + (m['svpt'] - m['1stWon'] - m['2ndWon']) / m['svpt'])), ('taken', 'obpFaced', 'obpSaved', None)):
        if n == 'saved':
            v = m[save] - m[face] * won
        else:
            v = (m[face] - m[save]) - m[face] * (m['osvpt'] - m['o1stWon'] - m['o2ndWon']) / m['osvpt']
        o['bp' + n] = t.pair(t.before(v, 180)[0] / (t.before(m[face], 180)[0] + 40))
    return o


def B(t):
    o = {}
    r = t.win - t.close
    for half in (30, 120, 400, 1200):
        o['res%d' % half] = t.pair(t.mean(r, half, 8))
    o['resS'] = t.pair(t.mean(r, 600, 8, key=t.surf))
    o['resL'] = t.pair(t.mean(r, 600, 8, key=np.minimum(t.lev, 3)))
    o['fav'] = t.pair(t.mean(r, 600, 8, only=t.close > .6))
    o['dog'] = t.pair(t.mean(r, 600, 8, only=t.close < .4))
    side = np.where(t.close > .6, 1, np.where(t.close < .4, 2, 0))
    now = np.where(np.isfinite(t.open), np.where(t.open > .6, 1, np.where(t.open < .4, 2, 0)), 0)
    o['role'] = t.pair(np.where(now == 1, np.r_[o['fav']], np.where(now == 2, np.r_[o['dog']], 0.)))
    x = t.g / np.maximum(t.g + t.ga, 1)
    k = t.done & np.isfinite(t.close)
    gr = np.where(k, x - np.polyval(fixed(t, 'share', lambda: np.polyfit(t.close[k], x[k], 3)), t.close), nan)
    for half in (45, 200, 800):
        o['g%d' % half] = t.pair(t.mean(gr, half, 6))
    o['gS'] = t.pair(t.mean(gr, 600, 6, key=t.surf))
    mv = L(t.close) - L(t.open)
    for half in (30, 200, 800):
        o['mv%d' % half] = t.pair(t.mean(mv, half, 6))
    o['wild'] = t.pair(t.mean(np.abs(mv), 400, 6))
    return o


def C(t):
    o = {}
    g = t.g + t.ga
    for half in (1, 2.5, 6, 14, 40, 120):
        o['g%g' % half] = t.pair(np.log1p(t.before(g, half)[0]))
        if half < 50:
            o['m%g' % half] = t.pair(t.before(np.ones(2 * t.n), half)[0])
    long = t.played & ((g >= 30) | (t.st + t.sa == 3) & (g >= 26))
    al = np.ones(2 * t.n, bool)
    o['off'] = t.pair(np.log1p(t.since(al)))
    o['long'] = t.pair(np.log1p(t.since(long)))
    o['lost'] = t.pair(np.log1p(t.since(t.win == 0)))
    o['quit'] = t.pair(np.log1p(t.since(~t.done & (t.win == 0))))
    o['surf'] = t.pair(np.log1p(t.since(al, key=t.surf)))
    o['here'] = t.pair(t.before(g, 6, key=t.event)[0])
    o['heren'] = t.pair(t.before(np.ones(2 * t.n), 1e5, key=t.event)[0])
    o['usual'] = t.pair(np.log1p(t.before(g, 6)[0]) - np.log1p(t.before(g, 250)[0] * 6 / 250))
    hr = np.tile(pd.to_datetime(t.d.when).dt.hour.to_numpy(float), 2)
    y = t.before(np.where(hr >= 19, 1., 0.), .4)[0]
    o['late'] = t.pair(y)
    o['hour'] = ('same', np.tile(hr, 1)[:t.n])
    return o


def D(t):
    m = points(t)
    grp, done = t.tour * 100 + t.surf * 10 + np.minimum(t.lev, 3), set()
    def flat(v):
        n = 'usual%d' % sum(k.startswith('usual') and k in done for k in t.const)
        done.add(n)
        return v - pd.Series(grp).map(fixed(t, n, lambda: pd.Series(v).groupby(grp).mean())).to_numpy(float)              # against the usual figure for tour, surface and level
    v = {'ace': flat(m['ace'] / m['svpt']), 'df': flat(m['df'] / m['svpt']), 'in': flat(m['1stIn'] / m['svpt']), 'w1': flat(m['1stWon'] / m['1stIn']), 'w2': flat(m['2ndWon'] / (m['svpt'] - m['1stIn'])),
         'r1': flat(1 - m['o1stWon'] / m['o1stIn']), 'r2': flat(1 - m['o2ndWon'] / (m['osvpt'] - m['o1stIn'])), 'aced': flat(m['oace'] / m['osvpt']), 'dfed': flat(m['odf'] / m['osvpt'])}
    a = {k: t.mean(x, 400, 5) for k, x in v.items()}
    o = {k: t.pair(x) for k, x in a.items()}
    n = t.before(np.where(np.isfinite(v['ace']), 1., nan), 400)[0]
    known = np.minimum(n[:t.n], n[t.n:])
    o['known'] = ('same', known)
    op = lambda x: np.r_[x[t.n:], x[:t.n]]
    o['fit1'], o['fit2'], o['fita'] = t.pair(a['w1'] * op(a['r1']) * 100), t.pair(a['w2'] * op(a['r2']) * 100), t.pair(a['ace'] * op(a['aced']) * 1000)
    hand = lambda c: t.d[c].map({'L': 1., 'R': 0.}).to_numpy(float)
    w, l = hand('winner_hand'), hand('loser_hand')
    lf = np.r_[np.where(t.one, w, l), np.where(t.one, l, w)]
    both = np.isfinite(lf + op(lf))
    lf = np.where(both, lf, nan)
    o['left'] = t.pair(np.nan_to_num(lf))
    ht = t.two('winner_ht', 'loser_ht')
    ht = np.where((ht > 140) & (ht < 230), ht, nan)                                    # the files hold heights of 0 and one birth date
    o['ht'] = t.pair(np.where(np.isfinite(ht + op(ht)), ht, nan))
    ag = t.two('winner_age', 'loser_age')
    o['age'] = t.pair(np.where(np.isfinite(ag + op(ag)), ag, nan))
    r = t.win - t.close
    kind = np.nan_to_num(op(lf), nan=2).astype(int)
    o['vhand'] = t.pair(np.where(kind < 2, t.mean(r, 900, 10, key=kind) - t.mean(r, 900, 10), 0.))
    cut = np.where(n > 3, np.digitize(a['ace'], np.nanquantile(a['ace'][n > 3], [.33, .67])), 3)
    ret = np.where(n > 3, np.digitize(a['r1'] + a['r2'], np.nanquantile((a['r1'] + a['r2'])[n > 3], [.33, .67])), 3)
    for nme, c in (('vserve', op(cut)), ('vreturn', op(ret))):
        o[nme] = t.pair(np.where(c < 3, t.mean(r, 900, 10, key=c) - t.mean(r, 900, 10), 0.))
    return o


@njit(cache=True)
def _common(p, q, day, share, played, need, NP, H, B):
    """for each match asked: weighted mean over common opponents of (player 1's games share against them minus player 2's), and its weight"""
    M = len(p)
    opp, dd, sh, c = np.full((NP, B), -1), np.zeros((NP, B)), np.zeros((NP, B)), np.zeros(NP, np.int64)
    out, wt, dirn, dirw = np.zeros(M), np.zeros(M), np.zeros(M), np.zeros(M)
    seen, s1, w1 = np.full(NP, -1), np.zeros(NP), np.zeros(NP)
    i = 0
    while i < M:
        j = i
        while j < M and day[j] == day[i]:
            j += 1
        for r in range(i, j):
            if not need[r]:
                continue
            a, b = p[r], q[r]
            for k in range(min(c[a], B)):
                o = opp[a, k]
                w = .5 ** ((day[r] - dd[a, k]) / H)
                if o == b:
                    dirn[r] += w * sh[a, k]; dirw[r] += w
                    continue
                if seen[o] != r:
                    seen[o], s1[o], w1[o] = r, 0., 0.
                s1[o] += w * sh[a, k]; w1[o] += w
            for k in range(min(c[b], B)):
                o = opp[b, k]
                if o != a and seen[o] == r:
                    w = min(.5 ** ((day[r] - dd[b, k]) / H), w1[o])
                    out[r] += w * (s1[o] / w1[o] - sh[b, k]); wt[r] += w
        for r in range(i, j):
            if played[r]:
                for a, b, v in ((p[r], q[r], share[r]), (q[r], p[r], -share[r])):
                    k = c[a] % B
                    opp[a, k], dd[a, k], sh[a, k] = b, day[r], v
                    c[a] += 1
        i = j
    return out, wt, dirn, dirw


@njit(cache=True)
def _blade(p, q, day, err, NP, K, lr, reg, seed):
    """player-against-player leftovers after the price as two small vectors each ("blade" and "chest"): m = b1.c2 - b2.c1. Learned as time goes on, day after day"""
    np.random.seed(seed)
    X, Y = np.random.normal(0, .1, (NP, K)), np.random.normal(0, .1, (NP, K))
    M = len(p)
    out = np.zeros(M)
    i = 0
    while i < M:
        j = i
        while j < M and day[j] == day[i]:
            j += 1
        for r in range(i, j):
            out[r] = (X[p[r]] * Y[q[r]]).sum() - (X[q[r]] * Y[p[r]]).sum()
        for r in range(i, j):
            if not np.isnan(err[r]):
                a, b = p[r], q[r]
                e = err[r] - out[r]
                xa, xb, ya, yb = X[a].copy(), X[b].copy(), Y[a].copy(), Y[b].copy()
                X[a] += lr * (e * yb - reg * xa); Y[b] += lr * (e * xa - reg * yb)
                X[b] += lr * (-e * ya - reg * xb); Y[a] += lr * (-e * xb - reg * ya)
        i = j
    return out


def E(t):
    n = t.n
    p, q, day = t.p[:n].astype('int64'), t.q[:n].astype('int64'), t.day[:n]
    x = (t.g / np.maximum(t.g + t.ga, 1) - .5)[:n]
    need = np.isfinite(t.close[:n])
    NP = int(max(t.p.max(), t.q.max())) + 1
    o = {}
    for H in (150., 600.):
        a, w, d, dw = _common(p, q, day, x, t.done[:n], need, NP, H, 300)
        o['com%d' % H], o['comw%d' % H] = ('signed', a / (w + 2)), ('same', w)
    o['met'] = ('signed', d / (dw + 1))
    r = t.win - t.close
    a, w = t.before(r, 1500, key=t.q)
    o['h2h'] = ('signed', (a / (w + 3))[:n])
    k = t.done & np.isfinite(t.close)
    sh = t.g / np.maximum(t.g + t.ga, 1)
    gr = np.where(k, sh - np.polyval(np.polyfit(t.close[k], sh[k], 3), t.close), nan)[:n]
    for K in (3, 8):
        o['blade%d' % K] = ('signed', _blade(p, q, day, gr * 5, NP, K, .06, .02, 1))
    same = t.tour * 10 + np.minimum(t.lev, 3)
    up = np.where(t.close > 0, L(np.clip(t.close, .02, .98)), nan)
    st = t.mean(up, 300, 3)                                                             # strength the prices gave lately
    ops = np.r_[st[n:], st[:n]]
    band = np.digitize(ops - st, [-.8, 0, .8])
    o['vlevel'] = t.pair(t.mean(r, 900, 10, key=band) - t.mean(r, 900, 10))
    return o


def F(t):
    o = {}
    n2 = 2 * t.n
    al = np.ones(n2, bool)
    r = t.win - t.close
    o['place'], o['placen'] = t.pair(t.mean(r, 1500, 5, key=t.city)), t.pair(np.log1p(t.before(np.ones(n2), 1500, key=t.city)[0]))
    o['newsurf'] = t.pair((t.since(al, key=t.surf) > 60).astype(float))
    lv = t.mean(t.lev.astype(float), 120, .01)
    o['step'] = t.pair(np.where(t.before(np.ones(n2), 120)[1] > 1, t.lev - lv, 0.))
    w, k = t.before(t.win, 10)
    o['hot'] = t.pair((w - .5 * k))
    o['heat30'] = t.pair(t.mean(t.win - .5, 30, 3))
    o['run'] = t.pair(np.log1p(t.since(t.win == 0)))
    o['n'] = t.pair(np.log1p(t.before(np.ones(n2), 1e5)[0]))
    o['yr'] = t.pair(np.log1p(t.before(np.ones(n2), 300)[0]))
    rk = t.two('winner_rank', 'loser_rank')
    op = lambda x: np.r_[x[t.n:], x[:t.n]]
    ok = np.isfinite(rk + op(rk))
    lr = np.where(ok, np.log(np.clip(rk, 1, 2500)), nan)
    was = t.mean(lr, 200, .01)
    o['climb'] = t.pair(np.where(ok & (t.before(np.where(ok, 1., nan), 200)[1] > 1), was - lr, 0.))
    ent = lambda c: t.d[c].astype('string')
    known = t.d.w_svpt.notna().to_numpy()                                              # rows that come from the full tour files
    for k in ('Q', 'WC', 'LL'):
        a, b = (ent('winner_entry') == k).fillna(False).to_numpy(), (ent('loser_entry') == k).fillna(False).to_numpy()
        o[k] = t.pair(np.r_[np.where(t.one, a, b), np.where(t.one, b, a)].astype(float) * np.tile(known, 2))
    slam = t.before(np.where(t.lev == 5, 1., 0.), 6)[0]
    o['slam'] = t.pair(slam)
    return o


def G(t):
    place = json.loads((OUT / 'places.json').read_text()) if (OUT / 'places.json').exists() else {}
    x = pd.read_parquet(OUT / 'exam_f.parquet', columns=['id', 'evs', 'curs', 'sv1', 'sv2', 'rt1', 'rt2']).drop_duplicates('id').set_index('id').reindex(t.d.id)
    speed = np.tile((x.evs + x.curs).to_numpy(float), 2)
    city = ratings_city(t)
    alt = np.tile(np.array([place.get(c, {}).get('elevation', nan) for c in city], float), 2)
    o = {'speed': ('same', speed[:t.n]), 'alt': ('same', alt[:t.n])}
    big = np.r_[(x.sv1 - x.rt1).to_numpy(float), (x.sv2 - x.rt2).to_numpy(float)]        # lives from the serve rather than the return
    o['big'], o['bigfast'], o['bighigh'] = t.pair(big), t.pair(big * speed * 100), t.pair(big * np.nan_to_num(alt) / 1000)
    inn = np.tile((t.d.surface == 'indoor').to_numpy(), 2)
    o['bigin'] = t.pair(big * inn)
    r = t.win - t.close
    cut = np.where(np.isfinite(speed), np.digitize(speed, np.nanquantile(speed, [.33, .67])), 3)
    o['vspeed'] = t.pair(np.where(cut < 3, t.mean(r, 900, 10, key=cut) - t.mean(r, 900, 10), 0.))
    hi = np.where(np.isfinite(alt), (alt > 500).astype(int), 2)
    o['vhigh'] = t.pair(np.where(hi < 2, t.mean(r, 900, 8, key=hi) - t.mean(r, 900, 8), 0.))
    was = t.mean(np.nan_to_num(alt) / 1000, 4, .3)
    o['climbed'] = t.pair(np.nan_to_num(alt) / 1000 - was)
    lat, lon = (np.tile(np.array([place.get(c, {}).get(k, nan) for c in city], float), 2) for k in ('latitude', 'longitude'))
    a, w = t.before(lon, 5)
    o['east'] = t.pair(np.where((w > .3) & np.isfinite(lon), (lon - a / np.maximum(w, 1e-9) + 180) % 360 - 180, 0.) / 60)
    a, w = t.before(lat, 5)
    o['north'] = t.pair(np.where((w > .3) & np.isfinite(lat), lat - a / np.maximum(w, 1e-9), 0.) / 30)
    return o


def ratings_city(t):
    import ratings
    return ratings.city(t.d.event).to_numpy()


def H(t, close=True):
    p = t.close if close else t.open
    x = pd.read_parquet(OUT / 'exam_f.parquet', columns=['id', 'mk1', 'mkS1', 'mk2', 'mkS2', 'mkn1', 'mkn2']).drop_duplicates('id').set_index('id').reindex(t.d.id)
    lp = L(p)[:t.n]
    o = {'price': ('signed', lp), 'size': ('same', np.abs(lp)), 'cut': ('same', (t.cut if close else t.cut0)[:t.n]), 'cubed': ('signed', lp ** 3 / 10)}
    old = (x.mk1 + x.mkS1 - x.mk2 - x.mkS2).to_numpy(float)
    o['old'] = ('signed', np.where(np.minimum(x.mkn1, x.mkn2) > 5, lp - old, 0.))
    o['oldn'] = ('same', np.minimum(x.mkn1, x.mkn2).to_numpy(float))
    if close:
        mv = (L(t.close) - L(t.open))[:t.n]
        o['move'], o['moved'], o['big'], o['fell'] = ('signed', mv), ('same', np.abs(mv)), ('signed', np.sign(mv) * np.maximum(np.abs(mv) - .3, 0)), ('same', (t.cut0 - t.cut)[:t.n])
    hr = pd.to_datetime(t.d.when)
    o['hour'], o['weekday'] = ('same', hr.dt.hour.to_numpy(float)), ('same', hr.dt.dayofweek.to_numpy(float))
    return o


def present(t):
    """family S: the facts our present sport model uses, no prices among them"""
    import model
    f = pd.read_parquet(OUT / 'exam_f.parquet').drop_duplicates('id')
    for c in ('ht1', 'ht2'):
        f[c] = f[c].where(f[c].between(140, 230))
    x = model.design(f)
    o = {'id': f.id.to_numpy()}
    for c in x.columns:
        if not model.is_price(c):
            o[c if c.startswith('d_') else 'd_h2h' if c == 'h2h' else 's_' + c] = x[c].to_numpy(np.float32)
    k = np.isfinite(t.close[:t.n]) & np.isfinite(t.open[:t.n]) & t.done[:t.n] & (t.d.day >= '2021-01-01').to_numpy()
    return pd.DataFrame(o)[f.id.isin(t.d.id[k]).to_numpy()]


def frame(t, f):
    k = np.isfinite(t.close[:t.n]) & np.isfinite(t.open[:t.n]) & t.done[:t.n] & (t.d.day >= '2021-01-01').to_numpy()
    o = {'id': t.d.id.to_numpy()[k]}
    for n, v in f.items():
        if isinstance(v[0], str):
            o[{'same': 's_', 'signed': 'd_'}[v[0]] + n] = np.asarray(v[1], float)[k].astype(np.float32)
        else:
            a, b = np.asarray(v[0], float)[k], np.asarray(v[1], float)[k]
            o['d_' + n], o['s_' + n] = (a - b).astype(np.float32), (a + b).astype(np.float32)
    return pd.DataFrame(o)


if __name__ == '__main__':
    t0 = time.time()
    import os
    end = os.environ.get('LAB_END', '2024-12-31')                                      # the last two seasons stay shut until something has earned a look
    t = h.Long(last=end)
    for name in sys.argv[1:]:
        s = time.time()
        x = present(t) if name == 'S' else frame(t, H(t, False) if name == 'H0' else globals()[name](t))
        x.to_parquet(OUT / ('lab_%s%s.parquet' % (name, ('' if end == '2024-12-31' else '_all') + ('_lag%d' % h.LAG if h.LAG else ''))))
        print(name, x.shape, 'empty at most %.2f' % x.isna().mean().max(), '%.0f s' % (time.time() - s), flush=True)
