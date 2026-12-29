"""From two serve strengths to the chance of every score. Point by point, exactly, no simulation.

pa, pb = chance each player wins a point on own serve. A match is a run of sets; within a match the strengths are fixed, and
the uncertainty about them (form on the day, and our ignorance) is a spread over a grid. That spread is what makes sets of one
match go together, so every market comes out of ONE joint table and can never contradict another.

table(...) -> Joint with chances for: match, sets, first set, exact score, total games, game handicap, each player's games,
tie-break played, any 6-0 set, odd or even games."""
import math
from functools import lru_cache

import numpy as np
from numba import njit


@njit(cache=True)
def hold(p):
    q = 1 - p
    return p ** 4 * (1 + 4 * q + 10 * q * q) + 20 * (p * q) ** 3 * p * p / (p * p + q * q)


@njit(cache=True)
def tiebreak(a, b, to):
    """first to `to`, two clear; a = first server's chance on own serve, b = the other's"""
    f = np.zeros((to + 1, to + 1))
    f[0, 0] = 1.
    win = 0.
    for n in range(0, 2 * to - 2):
        for x in range(max(0, n - to + 1), min(n, to - 1) + 1):
            y = n - x
            if y > to - 1 or f[x, y] == 0.:
                continue
            p = a if ((n + 1) // 2) % 2 == 0 else 1 - b
            c = f[x, y]
            if x + 1 == to and y <= to - 2:
                win += c * p
            else:
                f[x + 1, y] += c * p
            if not (y + 1 == to and x <= to - 2):
                f[x, y + 1] += c * (1 - p)
    w, l = a * (1 - b), (1 - a) * b
    return win + f[to - 1, to - 1] * w / (w + l)


@njit(cache=True)
def one_set(pa, pb, to):
    """[who serves first][games A, games B] -> chance, and the chance that B serves first in the next set is worked out from the games' parity"""
    ha, hb = hold(pa), hold(pb)
    out = np.zeros((2, 8, 8))
    for first in range(2):
        f = np.zeros((8, 8))
        f[0, 0] = 1.
        for n in range(12):
            for x in range(max(0, n - 6), min(n, 6) + 1):
                y = n - x
                c = f[x, y]
                if c == 0. or (max(x, y) == 6 and abs(x - y) >= 2):
                    continue
                p = ha if (n + first) % 2 == 0 else 1 - hb
                f[x + 1, y] += c * p
                f[x, y + 1] += c * (1 - p)
        t = tiebreak(pa, pb, to) if first == 0 else 1 - tiebreak(pb, pa, to)
        c = f[6, 6]
        for x in range(8):
            for y in range(8):
                hi, lo = max(x, y), min(x, y)
                if (hi == 6 and hi - lo >= 2) or (hi == 7 and lo == 5):
                    out[first, x, y] = f[x, y]
        out[first, 7, 6], out[first, 6, 7] = c * t, c * (1 - t)
    return out


@njit(cache=True)
def match(pa, pb, need, last_to):
    """Joint table [sets A, sets B, first set to A?, games A, games B] plus side tables, averaged over who serves first.
    Returns T[(sa,sb,f), ga, gb], chance of any tie-break, any 6-0 set, by set winner tables W[set number, 0/1]."""
    G = 7 * (2 * need - 1) + 1
    K = need * 2                                             # finished scores: need-0..need-(need-1), and the mirror
    T = np.zeros((K, 2, G, G))
    tb0, bag0 = 0., 0.                                       # chance of NO tie-break / NO 6-0 set
    W = np.zeros((2 * need - 1, 2))                          # set n won by A / by B (given it is played, before dividing)
    S = one_set(pa, pb, 7)
    SL = one_set(pa, pb, last_to) if last_to != 7 else S
    A = np.zeros((need, need, 2, 2, G, G))                   # sets A, sets B, first set winner, next first server
    N1, N2 = np.zeros((need, need, 2)), np.zeros((need, need, 2))
    for first in range(2):
        A[0, 0, 0, first, 0, 0] = .5
        N1[0, 0, first] = N2[0, 0, first] = .5
    for total in range(2 * need - 1):
        for sa in range(max(0, total - need + 1), min(total, need - 1) + 1):
            sb = total - sa
            Z = SL if total == 2 * need - 2 else S
            for srv in range(2):
                for x in range(8):
                    for y in range(8):
                        c = Z[srv, x, y]
                        if c == 0.:
                            continue
                        nxt = (srv + x + y) % 2
                        won = x > y
                        na, nb = sa + (1 if won else 0), sb + (0 if won else 1)
                        over = na == need or nb == need
                        clean, nobag = not (x + y == 13), not (min(x, y) == 0)
                        if clean:
                            if over: tb0 += c * N1[sa, sb, srv]
                            else: N1[na, nb, nxt] += c * N1[sa, sb, srv]
                        if nobag:
                            if over: bag0 += c * N2[sa, sb, srv]
                            else: N2[na, nb, nxt] += c * N2[sa, sb, srv]
                        for f in range(2):
                            f2 = (1 if won else 0) if total == 0 else f
                            if total == 0 and f == 1:
                                continue
                            M = A[sa, sb, f, srv]
                            hi = 7 * total + 1
                            if over:
                                k = nb if na == need else need + na
                                D = T[k, f2]
                            else:
                                D = A[na, nb, f2, nxt]
                            for ga in range(hi):
                                for gb in range(hi):
                                    m = M[ga, gb]
                                    if m > 1e-14:
                                        D[ga + x, gb + y] += c * m
                                        W[total, 0 if won else 1] += c * m
    return T, 1 - tb0, 1 - bag0, W


STEP = .01
GRID = np.round(np.arange(-.40, .4001, STEP), 3)               # difference in serve strength, A minus B
SUMS = np.round(np.arange(.44, .8001, .02), 3)                 # average serve strength of the two


@lru_cache(None)
def layer(i, best_of, last_to):
    """All differences at one average strength: stacked tables, ready to be averaged with any spread."""
    s, need = SUMS[i], best_of // 2 + 1
    Q = [match(min(max(s + g / 2, .20), .95), min(max(s - g / 2, .20), .95), need, last_to) for g in GRID]
    return np.stack([q[0] for q in Q]).astype(np.float32), np.array([q[1] for q in Q]), np.array([q[2] for q in Q]), np.stack([q[3] for q in Q])


@lru_cache(None)
def winchance(i, best_of, last_to):
    T = layer(i, best_of, last_to)[0]
    return T[:, :best_of // 2 + 1].sum((1, 2, 3, 4)).astype(float)


def bell(mu, sd):
    w = np.exp(-.5 * ((GRID - mu) / max(sd, .004)) ** 2)
    return w / w.sum()


def near(s):
    x = (min(max(s, SUMS[0]), SUMS[-1]) - SUMS[0]) / (SUMS[1] - SUMS[0])
    i = min(int(x), len(SUMS) - 2)
    return ((i, 1 - (x - i)), (i + 1, x - i))


def centre(p, s, sd, best_of=3, last_to=7):
    """The average difference in serve strength that gives player A exactly chance p of winning."""
    P = sum(w * winchance(i, best_of, last_to) for i, w in near(s))
    lo, hi = GRID[0], GRID[-1]
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if (bell(m, sd) * P).sum() < p else (lo, m)
    return (lo + hi) / 2


class Joint:
    """Every chance for one match. p: chance A wins; s: average serve strength; sd: spread of the difference; ssd: spread of the average."""

    def __init__(J, p, s, sd=.07, best_of=3, last_to=7, ssd=.02):
        J.best_of, J.need = best_of, best_of // 2 + 1
        J.mu = centre(p, s, sd, best_of, last_to)
        w = bell(J.mu, sd)
        use = np.flatnonzero(w > 1e-5)
        T = tb = bag = W = 0
        for ds, q in ((-ssd * 1.2247, 1 / 3), (0, 1 / 3), (ssd * 1.2247, 1 / 3)) if ssd else ((0, 1.),):
            for i, k in near(s + ds):
                a, b, c, d = layer(i, best_of, last_to)
                v = (w[use] * q * k)
                T = T + np.tensordot(v.astype(np.float32), a[use], 1)
                tb, bag, W = tb + v @ b[use], bag + v @ c[use], W + np.tensordot(v, d[use], 1)
        J.T = T.astype(float) / T.sum()
        J.tb, J.bag, J.W = float(tb / w[use].sum()), float(bag / w[use].sum()), W
        k = np.arange(J.T.shape[2])
        J.ga, J.gb = k[:, None], k[None, :]
        J.byscore = J.T.sum((2, 3))                              # [score, who won set one]
        J.games = J.T.sum((0, 1))

    def win(J):
        return float(J.byscore[:J.need].sum())

    def score(J, sa, sb):
        k = sb if sa == J.need else J.need + sa
        return float(J.byscore[k].sum())

    def first_set(J):
        return float(J.byscore[:, 1].sum())

    def set_n(J, n):
        """chance A wins set n, given it is played (sets three and later may not be: bets are then void)"""
        a, b = J.W[n - 1]
        return float(a / (a + b))

    def sets_over(J, line):
        return float(sum(J.byscore[k].sum() for k in range(2 * J.need) if J.need + k % J.need > line))

    def sets_cover(J, h):
        """A with handicap h sets"""
        return float(sum(J.byscore[k].sum() for k in range(2 * J.need) if ((J.need - k) if k < J.need else (k - J.need) - J.need) + h > 0))

    def _three(J, value, line):
        """(over, push, under) chances of a table of games against a line"""
        return float(J.games[value > line].sum()), float(J.games[value == line].sum()), float(J.games[value < line].sum())

    def total(J, line):
        return J._three(J.ga + J.gb, line)

    def cover(J, h):
        """A with a handicap of h games: (wins, returned, loses)"""
        return J._three(J.ga - J.gb + h, 0)

    def player(J, who, line):
        return J._three(np.broadcast_to(J.ga if who == 1 else J.gb, J.games.shape), line)

    def odd(J):
        return float(J.games[(J.ga + J.gb) % 2 == 1].sum())

    def any_set(J, who):
        return 1 - J.score(0, J.need) if who == 1 else 1 - J.score(J.need, 0)


if __name__ == '__main__':
    import time
    t = time.time(); layer(9, 3, 7); print('one layer, best of three: %.2f s' % (time.time() - t))
    t = time.time(); J = Joint(.62, .63); print('%.2f s' % (time.time() - t), J.win(), J.first_set(), J.score(2, 0), J.total(22.5), J.cover(-2.5), J.tb, J.bag, J.odd())
