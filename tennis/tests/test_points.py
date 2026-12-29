"""The exact scoring engine against plain simulation, point by point, for both formats."""
import sys
from pathlib import Path

import numpy as np
import pytest
from numba import njit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import points


@njit
def play(pa, pb, need, last_to, n, seed):
    np.random.seed(seed)
    out = np.zeros((n, 7))                                       # sets A, sets B, games A, games B, first set to A, any tie-break, any 6-0
    for i in range(n):
        srv, sa, sb = np.random.randint(2), 0, 0
        while sa < need and sb < need:
            ga = gb = 0
            to = last_to if sa + sb == 2 * need - 2 else 7
            while True:
                if ga == 6 and gb == 6:
                    x = y = k = 0
                    while max(x, y) < to or abs(x - y) < 2:
                        server = srv if ((k + 1) // 2) % 2 == 0 else 1 - srv
                        if np.random.random() < (pa if server == 0 else 1 - pb): x += 1
                        else: y += 1
                        k += 1
                    if x > y: ga += 1
                    else: gb += 1
                    srv = 1 - srv
                    out[i, 5] = 1
                    break
                x = y = 0
                while max(x, y) < 4 or abs(x - y) < 2:
                    if np.random.random() < (pa if srv == 0 else pb): x += 1
                    else: y += 1
                if (x > y) == (srv == 0): ga += 1
                else: gb += 1
                srv = 1 - srv
                if max(ga, gb) >= 6 and abs(ga - gb) >= 2: break
            if sa + sb == 0: out[i, 4] = ga > gb
            if min(ga, gb) == 0: out[i, 6] = 1
            if ga > gb: sa += 1
            else: sb += 1
            out[i, 2] += ga; out[i, 3] += gb
        out[i, 0], out[i, 1] = sa, sb
    return out


@pytest.mark.parametrize('pa,pb,best_of,last_to', [(.66, .61, 3, 7), (.55, .58, 3, 10), (.70, .68, 5, 10), (.50, .62, 5, 7)])
def test_engine_equals_simulation(pa, pb, best_of, last_to):
    need, n = best_of // 2 + 1, 300_000
    T, tb, bag, W = points.match(pa, pb, need, last_to)
    s = play(pa, pb, need, last_to, n, 7)
    near = lambda exact, seen: abs(exact - seen) < 4.5 * np.sqrt(max(exact * (1 - exact), 1e-5) / n)
    assert abs(T.sum() - 1) < 1e-9
    G = T.sum((0, 1))
    g = np.arange(G.shape[0])
    assert near(T[:need].sum(), (s[:, 0] == need).mean())
    assert near(T[:, 1].sum(), s[:, 4].mean())
    assert near(tb, s[:, 5].mean()) and near(bag, s[:, 6].mean())
    for k in range(2 * need):
        a, b = (need, k) if k < need else (k - need, need)
        assert near(T[k].sum(), ((s[:, 0] == a) & (s[:, 1] == b)).mean())
    tot, dif = g[:, None] + g[None], g[:, None] - g[None]
    for line in (18.5, 21.5, 24.5, 30.5, 38.5):
        assert near(G[tot > line].sum(), (s[:, 2] + s[:, 3] > line).mean())
    for h in (-5.5, -2.5, .5, 3.5):
        assert near(G[dif + h > 0].sum(), (s[:, 2] - s[:, 3] + h > 0).mean())
    for k in range(need * 2 - 1):                                 # set k+1 won by A, among matches in which it was played
        assert 0 < W[k].sum() <= 1 + 1e-9


def test_chance_goes_in_and_comes_out():
    for p in (.1, .37, .5, .82):
        for bo in (3, 5):
            J = points.Joint(p, .63, best_of=bo, ssd=0)
            assert abs(J.win() - p) < 2e-3
            assert abs(sum(J.total(21)) - 1) < 1e-6 and J.total(21)[1] > 0
            M = points.Joint(1 - p, .63, best_of=bo, ssd=0)          # turned round, everything mirrors
            assert abs(J.cover(-3.5)[0] - M.cover(3.5)[2]) < 2e-3 and abs(J.first_set() - 1 + M.first_set()) < 2e-3
