"""The fair chance of any bet, and how any bet is settled. One joint table per match, so no two prices can disagree with each other."""
from functools import lru_cache

import numpy as np

import points


def fair(odds, other):
    """The bookmaker's cut taken out of a two-way price (power method)."""
    a, b = 1 / odds, 1 / other
    lo, hi = .5, 4.
    for _ in range(50):
        k = (lo + hi) / 2
        lo, hi = (k, hi) if a ** k + b ** k > 1 else (lo, k)
    return a ** k / (a ** k + b ** k)


@lru_cache(None)
def _first(i):
    """Set one's score at every difference in strength, averaged over who serves first."""
    s = points.SUMS[i]
    return np.stack([points.one_set(min(max(s + g / 2, .2), .95), min(max(s - g / 2, .2), .95), 7).mean(0) for g in points.GRID])


class Book:
    """Chances for one match from side 1's view. chance(bet) -> (wins, stake returned, loses)"""

    def __init__(m, p, s, sd, best_of=3, last_to=7, ssd=.02):
        m.J = points.Joint(p, s, sd, best_of, last_to, ssd)
        w = points.bell(m.J.mu, sd)
        m.one = sum(q * k * np.tensordot(w, _first(i), 1) for ds, q in ((-ssd * 1.2247, 1 / 3), (0, 1 / 3), (ssd * 1.2247, 1 / 3)) for i, k in points.near(s + ds))
        m.g = np.arange(8)

    def chance(m, bet):
        J, k = m.J, bet[0]
        two = lambda x: (x, 0., 1 - x)
        turn = lambda t, ou: t if ou == 'over' else t[::-1]
        side = lambda x, s: two(x if s == 1 else 1 - x)
        cut = lambda v, line, T: (float(T[v > line].sum()), float(T[np.isclose(v, line)].sum()), float(T[(v < line) & ~np.isclose(v, line)].sum()))
        if k == 'win':
            return side(J.win(), bet[1])
        if k == 'set':
            return side(J.first_set() if bet[1] == 1 else J.set_n(bet[1]), bet[2]) if bet[1] <= J.best_of else None
        if k == 'score':
            return two(J.score(bet[1], bet[2])) if max(bet[1:]) == J.need and min(bet[1:]) < J.need else None
        if k == 'sets':
            return turn(two(J.sets_over(bet[2])), bet[1]) if bet[2] % 1 else None
        if k == 'sethcap':
            return side(J.sets_cover(bet[2] if bet[1] == 1 else -bet[2]), bet[1]) if bet[2] % 1 else None
        if k == 'total':
            return turn(J.total(bet[2]), bet[1])
        if k == 'hcap':
            t = J.cover(bet[2] if bet[1] == 1 else -bet[2])
            return t if bet[1] == 1 else t[::-1]
        if k == 'player':
            return turn(J.player(bet[1], bet[3]), bet[2])
        if k == 'set1total':
            return turn(cut(m.g[:, None] + m.g[None], bet[2], m.one), bet[1])
        if k == 'set1hcap':
            t = cut(m.g[:, None] - m.g[None] + (bet[2] if bet[1] == 1 else -bet[2]), 0, m.one)
            return t if bet[1] == 1 else t[::-1]
        if k == 'nil':
            return two(J.bag if bet[1] == 'yes' else 1 - J.bag)
        if k == 'odd':
            return two(J.odd() if bet[1] == 'odd' else 1 - J.odd())
        return None


def quarter(bet):
    """Lines such as 21.25 are two half bets; nobody here offers them on tennis, so they are refused."""
    return any(isinstance(x, float) and x * 2 % 1 for x in bet)


def expected(ch, odds):
    """average profit for one unit"""
    return ch[0] * odds + ch[1] - 1


def strength(p, line, over, sd, best_of=3):
    """The average serve strength at which our table agrees with the market's own total."""
    lo, hi = .50, points.SUMS[-1] - .03                          # below one half the table is its own mirror image
    for _ in range(18):
        m = (lo + hi) / 2
        a, _, b = points.Joint(p, m, sd, best_of).total(line)
        lo, hi = (m, hi) if a / (a + b) < over else (lo, m)
    return (lo + hi) / 2


def mirror(bet):
    """The same bet when the two players are listed the other way round."""
    k = bet[0]
    if k == 'win':
        return (k, 3 - bet[1])
    if k == 'set':
        return (k, bet[1], 3 - bet[2])
    if k == 'score':
        return (k, bet[2], bet[1])
    if k in ('hcap', 'sethcap', 'set1hcap'):
        return (k, 3 - bet[1], bet[2])
    if k == 'player':
        return (k, 3 - bet[1], *bet[2:])
    return bet


VOID, WIN, LOSE = 0, 1, -1


def settle(bet, sets, status, best_of=3, winner=None):
    """sets: [(side 1's games, side 2's), ...]; status 'done', 'ret' or 'wo'; winner: 1 or 2 when known apart from the score.
    A match cut short: the winner bet stands once a full set was played, a finished set stands, everything else is returned."""
    k = bet[0]
    full = [z for z in sets if (max(z) == 6 and max(z) - min(z) >= 2) or max(z) == 7 or max(z) >= 10]
    sign = lambda x: WIN if x > 0 else LOSE if x < 0 else VOID
    if status == 'wo' or not sets:
        return VOID
    if k == 'set':
        n = bet[1]
        done = len(sets) >= n and (status == 'done' or len(full) >= n)
        return sign((sets[n - 1][0] - sets[n - 1][1]) * (1 if bet[2] == 1 else -1)) if done else VOID
    if k in ('set1total', 'set1hcap'):
        if not full:
            return VOID
        a, b = sets[0]
        return sign((a + b - bet[2]) * (1 if bet[1] == 'over' else -1)) if k == 'set1total' else sign((a - b) * (1 if bet[1] == 1 else -1) + bet[2])
    sa, sb = sum(x > y for x, y in sets), sum(y > x for x, y in sets)
    if k == 'win':
        w = winner or (1 if sa > sb else 2)
        return VOID if status == 'ret' and not full else (WIN if w == bet[1] else LOSE)
    if status != 'done':
        return VOID
    a, b = sum(x for x, _ in sets), sum(y for _, y in sets)
    if k == 'score':
        return WIN if (sa, sb) == tuple(bet[1:]) else LOSE
    if k == 'sets':
        return sign((sa + sb - bet[2]) * (1 if bet[1] == 'over' else -1))
    if k == 'sethcap':
        return sign((sa - sb) * (1 if bet[1] == 1 else -1) + bet[2])
    if k == 'total':
        return sign((a + b - bet[2]) * (1 if bet[1] == 'over' else -1))
    if k == 'hcap':
        return sign((a - b) * (1 if bet[1] == 1 else -1) + bet[2])
    if k == 'player':
        return sign(((a if bet[1] == 1 else b) - bet[3]) * (1 if bet[2] == 'over' else -1))
    if k == 'nil':
        return WIN if any(min(z) == 0 for z in sets) == (bet[1] == 'yes') else LOSE
    if k == 'odd':
        return WIN if ((a + b) % 2 == 1) == (bet[1] == 'odd') else LOSE
    raise ValueError(bet)


def words(bet, a, b):
    """the bet in everyday words"""
    n, k = {1: a, 2: b}, bet[0]
    h = lambda x: ('%+g' % x)
    return {'win': lambda: '%s to win' % n[bet[1]], 'set': lambda: '%s to win set %d' % (n[bet[2]], bet[1]), 'score': lambda: '%s to win %d-%d in sets' % (n[1 if bet[1] > bet[2] else 2], max(bet[1:]), min(bet[1:])),
            'sets': lambda: '%s %g sets' % (bet[1], bet[2]), 'sethcap': lambda: '%s %s sets' % (n[bet[1]], h(bet[2])), 'total': lambda: '%s %g games in the match' % (bet[1], bet[2]), 'hcap': lambda: '%s %s games' % (n[bet[1]], h(bet[2])),
            'player': lambda: '%s %s %g games' % (n[bet[1]], bet[2], bet[3]), 'set1total': lambda: '%s %g games in set one' % (bet[1], bet[2]), 'set1hcap': lambda: '%s %s games in set one' % (n[bet[1]], h(bet[2])),
            'nil': lambda: 'a 6-0 set: %s' % bet[1], 'odd': lambda: 'total games %s' % bet[1]}[k]()
