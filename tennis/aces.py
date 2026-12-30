"""Running ace rates and points a game, for every player, from serve statistics. No prices.

A server's expected aces = his service points x the tour's rate on that surface x his own ratio x the returner's ratio x the event's ratio.
Each ratio is (seen + prior) / (expected + prior), old matches fading, so ten aces against a poor returner on grass count for less than ten on clay.
Results are used only once they are LAG days old: public statistics come a little late."""
import math
from collections import deque

import numpy as np
import pandas as pd

LAG, HALF, PRIOR, PRIOR_S, PRIOR_E = 2, 400., 12., 25., 60.
COLS = ['base', 'own', 'ownS', 'gives', 'event', 'seen_s', 'seen_r', 'ppg_base', 'ppg1', 'ppg2', 'avg52', 'n52', 'tour52']


def rung(x):
    return x if x in ('itf', 'chall') else 'main'


def fade(z, day, half):
    k = .5 ** ((day - z[-1]) / half)
    for i in range(len(z) - 1):
        z[i] *= k
    z[-1] = day


def run(m):
    """m: matches in time order with w, l, day, tour, surface, level, event, best_of, games, w_ace, w_svpt, l_ace, l_svpt (missing where unknown).
    Returns two rows for every match, the winner serving first, then the loser: what was known before it."""
    P, B, E, G = {}, {}, {}, {}                                 # players, tour averages, events, points a game
    out = np.full((len(m), 2, len(COLS)), np.nan)
    wait = deque()
    day = ((m.day - pd.Timestamp('2000-01-01')) / pd.Timedelta('1D')).to_numpy(int)
    R = list(zip(day.tolist(), m.w.tolist(), m.l.tolist(), m.tour, m.surface, [rung(x) for x in m.level], m.event, m.best_of.tolist(), m.games.tolist(), m.w_ace.tolist(), m.w_svpt.tolist(), m.l_ace.tolist(), m.l_svpt.tolist()))

    def player(i, t, d):
        z = P.get((t, i))
        if z is None:
            z = P[t, i] = {'s': [0., 0., d], 'r': [0., 0., d], 'S': {}, 'g': [0., 0., d], 'last': deque()}
        return z

    def base(t, s, v, d):
        z = B.get((t, s, v))
        if z is None:
            z = B[t, s, v] = [.04 * 3000, 3000., d] if t == 'wta' else [.08 * 3000, 3000., d]
        return z

    def own(z, s, d):
        k = .5 ** ((d - z['s'][2]) / HALF)
        r = (z['s'][0] * k + PRIOR) / (z['s'][1] * k + PRIOR)
        q = z['S'].get(s)
        if q is None:
            return r, r, z['s'][1] * k
        k2 = .5 ** ((d - q[2]) / HALF)
        return r, (q[0] * k2 + PRIOR_S * r) / (q[1] * k2 + PRIOR_S), z['s'][1] * k

    def gives(z, d):
        k = .5 ** ((d - z['r'][2]) / HALF)
        return (z['r'][0] * k + PRIOR) / (z['r'][1] * k + PRIOR), z['r'][1] * k

    def ev(e, t, d):
        z = E.get((t, e))
        if z is None:
            return 1.
        k = .5 ** ((d - z[2]) / 700.)
        return (z[0] * k + PRIOR_E) / (z[1] * k + PRIOR_E)

    def learn(r):
        d, w, l, t, s, v, e, bo, games, wa, wn, la, ln = r
        if not (wn >= 15 and ln >= 15 and games >= 12) or wa != wa or la != la:
            return
        b = base(t, s, v, d)
        rate = b[0] / b[1]
        x, y, f = player(w, t, d), player(l, t, d), ev(e, t, d)
        ox, oy, gx, gy = own(x, s, d)[1], own(y, s, d)[1], gives(x, d)[0], gives(y, d)[0]
        for a, n, me, him, o_me, g_him in ((wa, wn, x, y, ox, gy), (la, ln, y, x, oy, gx)):
            fade(me['s'], d, HALF); fade(him['r'], d, HALF)
            q = me['S'].setdefault(s, [0., 0., d])
            fade(q, d, HALF)
            u = n * rate * f
            me['s'][0] += a; me['s'][1] += u * g_him
            q[0] += a; q[1] += u * g_him
            him['r'][0] += a; him['r'][1] += u * o_me
            z = E.setdefault((t, e), [0., 0., d])
            fade(z, d, 700.)
            z[0] += a; z[1] += n * rate * o_me * g_him
            me['last'].append((d, a / (1.6 if bo == 5 else 1.)))
        fade(b, d, 700.)
        b[0] += wa + la; b[1] += wn + ln
        g = G.setdefault((t, s, v), [6.4 * 40, 40., d])
        fade(g, d, 700.)
        res = (wn + ln) / games - g[0] / g[1]
        g[0] += (wn + ln) / games; g[1] += 1
        if abs(res) < 3:
            for z in (x, y):
                fade(z['g'], d, HALF)
                z['g'][0] += res; z['g'][1] += 1

    def recent(z, d):
        q = z['last']
        while q and q[0][0] < d - 365:
            q.popleft()
        return (sum(a for _, a in q), len(q))

    T52 = {}
    for i, r in enumerate(R):
        d, w, l, t, s, v, e = r[:7]
        while wait and wait[0][0] <= d - LAG:
            q = wait.popleft()
            learn(q)
            if q[9] == q[9] and q[11] == q[11]:
                z = T52.setdefault((q[3], q[5]), [3.5 * 50, 50., q[0]])
                fade(z, q[0], 365.)
                z[0] += (q[9] + q[11]) / (1.6 if q[7] == 5 else 1.); z[1] += 2
        b, x, y, f = base(t, s, v, d), player(w, t, d), player(l, t, d), ev(e, t, d)
        g = G.get((t, s, v), [6.4, 1., d])
        pg = [z['g'][0] * (k := .5 ** ((d - z['g'][2]) / HALF)) / (z['g'][1] * k + 12) for z in (x, y)]
        t52 = T52.get((t, v), [3.5, 1., d])
        for j, (me, him) in enumerate(((x, y), (y, x))):
            o, oS, n1 = own(me, s, d)
            c, n2 = gives(him, d)
            a52, n52 = recent(me, d)
            out[i, j] = (b[0] / b[1], o, oS, c, f, n1, n2, g[0] / g[1], pg[j], pg[1 - j], a52, n52, t52[0] / t52[1])
        wait.append(r)
    return out
