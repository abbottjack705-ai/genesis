"""The backtest on UK bookmakers' past prices, by UK_BACKTEST_RULES.md. Runs where the prices are: on the owner's computer. Prints counts, averages and ranges, never a price.
   python -X utf8 -B uk_score.py count     how many matches, lines and bets there are. Reads no result
   python -X utf8 -B uk_score.py score     the one look at the results; writes results/backtest/uk_score.txt and will not run again while that file is there"""
import gzip
import json
import sys
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

import data
import past_uk
import price
from model import L, S, boot

UK, AT, LOOKS = ('bet365', 'unibet'), 30, np.arange(1440, 9, -10)        # the two firms of the marks; the moment; the looks of test B, minutes before the start
FRESH = 60
NEED_B, NEED_C, TOP, ODDS = {'win': .02}, {'win': .03}, .15, (1.2, 5.)   # .03 and .04 on everything else
FAMS = ('win', 'set', 'total', 'hcap', 'set1total')
NAMES = {'win': 'match winner', 'set': 'first set winner', 'total': 'total games', 'hcap': 'games handicap', 'set1total': 'first-set games', 'ace': "one player's aces", 'aces': "the match's aces"}
OUT = data.HERE / 'results' / 'backtest' / 'uk_score.txt'


def fair(a, b):
    """price.fair for whole arrays; nan where a side has no price"""
    a, b = 1 / np.asarray(a, float), 1 / np.asarray(b, float)
    lo, hi = np.full(a.shape, .5), np.full(a.shape, 4.)
    for _ in range(40):
        k = (lo + hi) / 2
        big = a ** k + b ** k > 1
        lo, hi = np.where(big, k, lo), np.where(big, hi, k)
    k = (lo + hi) / 2
    return a ** k / (a ** k + b ** k)


def standing(entries, minutes):
    """The price on offer at each of these minutes before the start; nan when there was none or it had been taken down. entries: oldest first"""
    t = -np.array([e[0] for e in entries])
    i = np.searchsorted(t, -np.asarray(minutes, float), side='right') - 1
    p = np.array([np.nan if e[1] is None or e[1] <= 1 else e[1] for e in entries])
    return np.where(i >= 0, p[np.maximum(i, 0)], np.nan)


def age(entries, minute):
    """Minutes since the price standing at this moment was set"""
    return min((e[0] for e in entries if e[0] >= minute), default=np.nan) - minute


def last_standing(entries, within=60):
    """The last price there was before the start, if it was still on offer in the last hour: books take a line down as play begins"""
    for n in range(len(entries) - 1, -1, -1):
        if entries[n][1] is not None and entries[n][1] > 1:
            gone = entries[n + 1][0] if n + 1 < len(entries) else 0.
            return entries[n][1] if gone <= within else np.nan
    return np.nan


def other(bet):
    if bet[0] in ('ace', 'aces'):
        return (*bet[:-2], {'over': 'under', 'under': 'over'}[bet[-2]], bet[-1])
    from feeds import _other
    return _other(bet)


def turned(bet):
    """the same bet when the two players change places"""
    if bet[0] == 'ace':
        return ('ace', 3 - bet[1], *bet[2:])
    return bet if bet[0] == 'aces' else tuple(price.mirror(bet))


class Ours:
    """What we would have said at the moment, from side 1's view"""
    def __init__(m, said):
        m.z, m.col = said, {n: k for k, n in enumerate(said['lines'].tolist())}

    def at(m, i, now):
        """our lines with Pinnacle's fair winner chance `now`; None if it had moved too far"""
        z, mv = m.z, L(now) - L(float(m.z['start'][i]))
        if not np.isfinite(mv) or abs(mv) > .9:
            return None
        g, k = z['move'], int(np.clip(np.searchsorted(z['move'], mv) - 1, 0, len(z['move']) - 2))
        w, q = (mv - g[k]) / (g[k + 1] - g[k]), L(z['said'][i].astype(float).clip(.001, .999))
        return S((1 - w) * q[k] + w * q[k + 1])

    def chance(m, i, row, bet):
        """(chance leaving returned stakes out) or nan. row: from at()"""
        f, z = bet[0], m.z
        if f == 'win':
            return float(z['winner'][i]) if bet[1] == 1 else 1 - float(z['winner'][i])
        if f in ('ace', 'aces'):
            x, lo, P = bet[-1], (1, 3)[f == 'aces'], z['aces'][i] if f == 'aces' else z['ace%d' % bet[1]][i]
            k = int(np.ceil(x)) - lo
            p = float(P[k]) if x % 1 == .5 and 0 <= k < len(P) else np.nan
            return p if bet[-2] == 'over' else 1 - p
        if row is None:
            return np.nan
        g = lambda n: float(row[m.col[n]]) if n in m.col else np.nan
        if f == 'set' and bet[1] == 1:
            return g('set1 0') if bet[2] == 1 else 1 - g('set1 0')
        if f in ('total', 'set1total') and bet[2] * 2 % 1 == 0:
            n, x = ('total %g', 's1g %g')[f == 'set1total'], bet[2]
            a, b = (g(n % x), 1 - g(n % x)) if x % 1 else (g(n % (x + .5)), 1 - g(n % (x - .5)))
            return (a if bet[1] == 'over' else b) / (a + b)
        if f == 'hcap' and bet[2] * 2 % 1 == 0:
            x = bet[2] if bet[1] == 1 else -bet[2]                # as side 1's line
            a, b = (g('hcap %g' % x), 1 - g('hcap %g' % x)) if x % 1 else (g('hcap %g' % (x - .5)), 1 - g('hcap %g' % (x + .5)))
            return (a if bet[1] == 1 else b) / (a + b)
        return np.nan


def table(which):
    """Our own matches of 2026 from the season files lean.store() writes on this computer: {(tour, winner's number, loser's number): [match]} and {(tour, name key): numbers}.
    which: 'prices' (first prices only) or 'results' (sets and aces)"""
    at, parts, who = data.STORE / 'live' / 'season', [], defaultdict(set)
    for y in ('2025', '2026'):
        if not (at / ('slim_%s.parquet' % y)).exists():
            continue
        t = pd.read_parquet(at / ('slim_%s.parquet' % y), columns=['id', 'day', 'tour', 'status', 'w', 'l', *(['w_open', 'l_open'] if which == 'prices' else [])])
        t = t[(t.day >= (pd.Timestamp('2025-12-30') - pd.Timestamp(0)).days) & (t.status != 2)]
        if which == 'results':
            t = t[t.status == 0].merge(pd.read_parquet(at / ('sets_%s.parquet' % y)), on='id').merge(pd.read_parquet(at / ('aces_%s.parquet' % y), columns=['id', 'w_ace', 'l_ace']), on='id', how='left')
        parts.append(t)
        n = pd.read_parquet(at / ('names_%s.parquet' % y), columns=['tour', 'id', 'name'])
        for r in n.itertuples():
            who[r.tour, data.name_key(r.name)].add(r.id)
    by = defaultdict(list)
    for r in pd.concat(parts).drop_duplicates('id').itertuples():
        by[('atp', 'wta')[r.tour], r.w, r.l].append(r)
    return by, who


def ours_of(tab, said, i):
    """(our row of this match, did side 1 win it: said only by which of the two numbers is written first) or None"""
    (by, who), tour, day = tab, str(said['tour'][i]), (pd.Timestamp(str(said['when'][i])[:10]) - pd.Timestamp(0)).days
    one, two = (who.get((tour, data.name_key(said[k][i])), ()) for k in ('side1', 'side2'))
    r = {r.id: (r, first) for a in one for b in two if a != b for first in (True, False) for r in by.get((tour, a, b) if first else (tour, b, a), ()) if abs(r.day - day) <= 1}
    return next(iter(r.values())) if len(r) == 1 else None


def starts(said):
    """Pinnacle's first winner price, cut taken out, from side 1's view: the forecasts were built around it. It stays on this computer"""
    by, o = table('prices'), np.full((len(said['id']), 2), np.nan)
    for i in range(len(o)):
        r = ours_of(by, said, i)
        if r:
            o[i] = (r[0].w_open, r[0].l_open) if r[1] else (r[0].l_open, r[0].w_open)
    return fair(o[:, 0], o[:, 1])


def each(said, which='a'):
    """one match after another, so that thousands fit a small memory: (row of the draw, {firm: {bet from our side 1's view: entries}})"""
    words = {str(m['marketId']): past_uk.written(m) for m in past_uk.ask('markets', 'markets')[1] if m.get('sportId') == 12}
    found, why = past_uk.match(said, list(past_uk.year().values()))
    said['why'] = why
    for i, (x, ours_first) in found.items():
        f = past_uk.STORE / 'uk' / ('%s_%s.json.gz' % (x['fixtureId'], which))
        if not f.exists():
            continue
        firms = {}
        for firm, z in json.loads(gzip.decompress(f.read_bytes()))['firms'].items():
            for m, o in z.items():
                for n, e in o.items():
                    bet = (words.get(m) or {}).get(n)
                    if bet:
                        firms.setdefault(firm, {})[bet if ours_first else turned(bet)] = e
        yield i, firms


def load(which='a'):
    """the matches that are in, and why others are not"""
    said = past_uk.draw()
    said['start'] = starts(said)
    rows = list(each(said, which))
    return said, rows, said.pop('why')


def gifts(firms, uk, meta, n, looks):
    """Test B for one match: the bets where a UK firm pays more than Pinnacle says is fair, at two looks running. looks(bet): Pinnacle's fair chance at every look"""
    pin = firms.get('pinnacle', {})
    hit = {}
    for b in pin:
        if b[0] not in FAMS or b[0] == 'set' and b[1] != 1 or other(b) not in pin or price.quarter(b):
            continue
        here = [f for f in uk if b in firms.get(f, ())]
        if not here:
            continue
        q = looks(b)
        for f in here:
            o = standing(firms[f][b], LOOKS)
            v = q * o - 1
            good = (v >= NEED_B.get(b[0], .03)) & (v <= TOP) & (o >= ODDS[0]) & (o <= ODDS[1])
            j = np.flatnonzero(good[1:] & good[:-1]) + 1
            n['lines above the mark at a single look'] += bool(good.any())
            if len(j):
                j = int(j[0])
                close = float(fair(last_standing(pin[b]), last_standing(pin[other(b)])))
                for who in (f, 'both'):
                    g = (who, 'winner' if b[0] in ('win', 'set') else 'games')
                    if g not in hit or (j, -v[j]) < hit[g][0]:
                        hit[g] = ((j, -v[j]), dict(meta, who=who, kind=g[1], fam=b[0], bet=b, odds=float(o[j]), fair=float(q[j]), value=float(v[j]), before=int(LOOKS[j]), age=age(firms[f][b], LOOKS[j]), firm=f, close=close * float(o[j]) - 1))
    return [h[1] for h in hit.values()]


def work(said, rows, uk=UK):
    """Every line and bet the tests need, still without a result"""
    us, A, B, C, K, n = Ours(said), [], [], [], [], Counter()
    for i, firms in rows:
        pin, meta = firms.get('pinnacle', {}), dict(i=i, level=str(said['level'][i]), when=str(said['when'][i]))
        n['matches'] += 1
        n['with Pinnacle'] += bool(pin)
        for f in uk:
            n['with ' + f] += f in firms
        point = lambda firm, bet: float(standing(firms[firm][bet], [AT])[0]) if bet in firms.get(firm, ()) else np.nan
        kept = {}
        def two(firm, bet, look=None):
            """the fair chance at the moment, or at every look of test B; both sides of a line are worked out once"""
            k = firm, bet, look
            if k not in kept:
                o = other(bet)
                a, b = (standing(firms[firm][z], LOOKS) if z in firms.get(firm, ()) else np.full(len(LOOKS), np.nan) for z in (bet, o)) if look else (point(firm, bet), point(firm, o))
                p = fair(a, b) if np.isfinite(a + b).any() else a + b
                kept[k] = p if look else float(p)
                kept[firm, o, look] = 1 - kept[k]
            return kept[k]
        now = two('pinnacle', ('win', 1))
        row = us.at(i, now) if np.isfinite(now) else None
        n['Pinnacle winner price at the moment'] += np.isfinite(now)
        n['moved too far'] += bool(np.isfinite(now) and row is None)
        first = lambda b: b in (('win', 1), ('set', 1, 1)) or b[0] in ('total', 'set1total', 'aces') and b[1] == 'over' or b[0] == 'hcap' and b[1] == 1 or b[0] == 'ace' and b[2] == 'over'
        even = lambda firm, fam: min(((abs(p - .5), b, p, o) for b in firms.get(firm, ()) if b[0] == fam and first(b) for p, o in [(two(firm, b), us.chance(i, row, b))] if np.isfinite(p) and np.isfinite(o)), default=None)
        for fam in FAMS[1:]:                                      # test A
            e = even('pinnacle', fam)
            if e:
                A.append(dict(meta, fam=fam, bet=e[1], theirs=e[2], ours=e[3]))
        sharp = {b: p for b in pin if first(b) or b[0] in FAMS for p in [two('pinnacle', b)] if np.isfinite(p)}
        for fam in NAMES:                                         # test C
            for firm in uk:
                e = even(firm, fam)
                if e:
                    K.append(dict(meta, fam=fam, bet=e[1], theirs=e[2], ours=e[3], firm=firm))
                    break
            best = {}
            for who in (*uk, 'both'):
                for firm in (uk if who == 'both' else (who,)):
                    for b in firms.get(firm, ()):
                        if b[0] == fam and (fam != 'set' or b[1] == 1):
                            o, p = point(firm, b), us.chance(i, row, b)
                            v = p * o - 1
                            if ODDS[0] <= o <= ODDS[1] and NEED_C.get(fam, .04) <= v <= TOP and v > best.get(who, (-1,))[0]:
                                best[who] = (v, b, o, p, firm, sharp.get(b, np.nan))
            C += [dict(meta, fam=fam, who=who, value=v, bet=b, odds=o, ours=p, firm=f, sharp=s, age=age(firms[f][b], AT)) for who, (v, b, o, p, f, s) in best.items()]
        B += gifts(firms, uk, meta, n, lambda b: two('pinnacle', b, 'looks'))      # test B
    return n, *(pd.DataFrame(x) for x in (A, B, C, K))


def outcomes(said, ids):
    """{row of the draw: (sets from side 1's view, winner, aces of side 1, aces of side 2)}: the only place a result is read"""
    by, out = table('results'), {}
    for i in ids:
        r = ours_of(by, said, i)
        if r:
            r, one = r
            out[i] = ([tuple(map(int, s)) if one else (int(s[1]), int(s[0])) for s in r.sets], 1 if one else 2, *((r.w_ace, r.l_ace) if one else (r.l_ace, r.w_ace)))
    return out


def settled(bet, r):
    """1 won, -1 lost, 0 returned"""
    if bet[0] in ('ace', 'aces'):
        n = r[1 + bet[1]] if bet[0] == 'ace' else r[2] + r[3]
        return 0 if not np.isfinite(n) or n == bet[-1] else 1 if (n > bet[-1]) == (bet[-2] == 'over') else -1
    return price.settle(tuple(bet), r[0], 'done', 3, r[1])


def wide(v, g, level):
    """boot() at another width"""
    t = pd.DataFrame({'v': np.asarray(v, float), 'g': np.asarray(g)}).groupby('g').v.agg(['sum', 'size']).to_numpy(float)
    s = t[np.random.default_rng(4).integers(0, len(t), (4000, len(t)))].sum(1)
    return float(np.mean(v)), *np.quantile(s[:, 0] / s[:, 1], [(1 - level) / 2, (1 + level) / 2])


def weight(y, theirs, ours, g):
    """how much the distance of our chance from theirs tells beyond theirs: the weight and its 95% range"""
    X = np.c_[np.ones(len(y)), L(theirs), L(ours) - L(theirs)]
    def fit(k):
        w = np.array([0., 1., 0.])
        for _ in range(12):
            p = S(X[k] @ w)
            w = w + np.linalg.solve((X[k] * (p * (1 - p))[:, None]).T @ X[k] + 1e-6 * np.eye(3), X[k].T @ (y[k] - p))
        return w[2]
    weeks = [np.flatnonzero(g == z) for z in np.unique(g)]
    rng = np.random.default_rng(4)
    many = [fit(np.concatenate([weeks[z] for z in rng.integers(0, len(weeks), len(weeks))])) for _ in range(300)]
    return fit(np.arange(len(y))), *np.quantile(many, [.025, .975])


def score(said, A, B, C, K, say):
    res = outcomes(said, sorted({int(i) for d in (A, B, C, K) if len(d) for i in d.i}))
    say('results found for %d matches' % len(res))
    def add(d):
        d = d[d.i.isin(res)].copy()
        d['y'] = [settled(b, res[i]) for b, i in zip(d.bet, d.i)]
        d['week'] = pd.to_datetime(d.when).dt.strftime('%G%V')
        d['grp'] = d.level.map({'itf': 'ITF', 'chall': 'Challenger'}).fillna('main')
        return d
    A, B, C, K = (add(d) if len(d) else d for d in (A, B, C, K))
    say('\nTEST A: ours against Pinnacle on its most even line. Below zero: ours is better')
    for fam in FAMS[1:]:
        d = A[(A.fam == fam) & (A.y != 0)] if len(A) else A
        if len(d) < 100:
            say('  %-18s %d lines: not enough' % (NAMES[fam], len(d)))
            continue
        y = (d.y == 1).to_numpy(float)
        ll = lambda p: -np.log(np.where(y == 1, p, 1 - p))
        t, o = d.theirs.to_numpy(float), d.ours.to_numpy(float)
        m, w = boot(ll(o) - ll(t), d.week, 4000), weight(y, t, o, d.week.to_numpy())
        say('  %-18s %5d lines | Pinnacle %.4f ours %.4f | ours minus Pinnacle %+.4f [%+.4f %+.4f] A1 %s | weight on ours %+.2f [%+.2f %+.2f] A2 %s | said %.3f / %.3f happened %.3f' % (NAMES[fam], len(d), ll(t).mean(), ll(o).mean(), *m, 'HOLDS' if m[2] < 0 else 'fails', *w, 'HOLDS' if w[1] > 0 else 'fails', t.mean(), o.mean(), y.mean()))
    line = lambda d, level=.95: '%4d bets, won %.1f%% needed %.1f%%, return %+.1f%% [%+.1f %+.1f]' % (len(d), 100 * (d.y == 1).mean(), 100 * (1 / d.odds).mean(), *(100 * z for z in wide(np.where(d.y == 1, d.odds - 1, -1.), d.week, level)))
    ret = lambda d: np.where(d.y == 1, d.odds - 1, -1.)
    say('\nTEST B: a UK firm pays more than Pinnacle says is fair, at two looks running')
    if len(B):
        B = B[B.y != 0]
    d = B[B.who == 'both'] if len(B) else B
    if len(d) > 20:
        c = d[np.isfinite(d.close.astype(float))]
        b1, b2 = boot(c.close, c.week, 4000), wide(ret(d), d.week, .95)
        say('  B1 worth against Pinnacle at the start: %+.1f%% [%+.1f %+.1f] on %d: %s' % (*(100 * z for z in b1), len(c), 'HOLDS' if b1[1] > 0 else 'CLEARLY WRONG WAY' if b1[2] < 0 else 'fails'))
        say('  B2 money: %s: %s' % (line(d), 'not enough' if len(d) < 150 else 'HOLDS' if b2[1] > 0 else 'CLEARLY WRONG WAY' if b2[2] < 0 else 'fails'))
        z = c[c.age <= FRESH]
        b3 = boot(z.close, z.week, 4000) if len(z) >= 60 else None
        say('  B3 the same for prices the firm had set in the last %d minutes: %s' % (FRESH, '%+.1f%% [%+.1f %+.1f] on %d: %s; money: %s' % (*(100 * q for q in b3), len(z), 'HOLDS' if b3[1] > 0 else 'fails', line(z)) if b3 else '%d bets: not enough' % len(z)))
        say('  taken in the middle %.1f hours before the start, at a value of %+.1f%%' % (d.before.median() / 60, 100 * d.value.median()))
        for n, z in [('at ' + f, B[B.who == f]) for f in UK] + [(NAMES[f], d[d.fam == f]) for f in FAMS] + [(g, d[d.grp == g]) for g in ('main', 'Challenger', 'ITF')]:
            if len(z) >= 20:
                e = z.close.astype(float)
                say('     information, %-18s %s | against the start %+.1f%%' % (n, line(z), 100 * e.mean()))
    else:
        say('  %d bets: not enough' % len(d))
    say('\nTEST C: our own view against UK prices, 30 minutes before the start')
    for fam in NAMES:
        k = K[(K.fam == fam) & (K.y != 0)] if len(K) else K
        d = C[(C.fam == fam) & (C.y != 0)] if len(C) else C
        if len(k) >= 60:
            y = (k.y == 1).to_numpy(float)
            ll = lambda p: -np.log(np.where(y == 1, p, 1 - p))
            m = boot(ll(k.ours.to_numpy(float)) - ll(k.theirs.to_numpy(float)), k.week, 4000)
            say('  %-18s C1 ours minus the firm %+.4f [%+.4f %+.4f] on %d lines: %s' % (NAMES[fam], *m, len(k), 'HOLDS' if m[2] < 0 else 'fails'))
        else:
            say('  %-18s C1 %d lines: not enough' % (NAMES[fam], len(k)))
        z = d[d.who == 'both'] if len(d) else d
        if len(z) < 20:
            say('  %-18s C2 %d bets: not enough' % ('', len(z)))
            continue
        m, half = wide(ret(z), z.week, .99), [ret(z[q]).mean() if q.any() else np.nan for q in (z.when < '2026-07-01', z.when >= '2026-07-01')]
        say('  %-18s C2 %s (99%% range): %s | C3 halves %+.1f%% %+.1f%%: %s' % ('', line(z, .99), 'not enough' if len(z) < 150 else 'HOLDS' if m[1] > 0 else 'fails', *(100 * h for h in half), 'HOLDS' if min(half) > 0 else 'fails'))
        for n, q in [('at ' + f, d[d.who == f]) for f in UK] + [('value 8% or more', z[z.value >= .08]), ('set in last %d min' % FRESH, z[z.age <= FRESH])] + [(g, z[z.grp == g]) for g in ('main', 'Challenger', 'ITF')]:
            if len(q) >= 20:
                say('     information, %-18s %s' % (n, line(q)))
        s = z[np.isfinite(z.sharp.astype(float))]
        if len(s) >= 20:
            say('     information: Pinnacle quoted %d of the same lines and says they were worth %+.1f%%' % (len(s), 100 * (s.sharp.astype(float) * s.odds - 1).mean()))


def main(what):
    text = []
    def say(s):
        print(s, flush=True)
        text.append(s)
    if what == 'score' and OUT.exists():
        raise SystemExit('the results have been looked at once already: %s' % OUT)
    said, rows, why = load()
    n, A, B, C, K = work(said, rows)
    say('drawn %d | %s | in: %s' % (len(said['id']), dict(why), dict(n)))
    c = lambda d, *k: {} if not len(d) else {' '.join(map(str, a if isinstance(a, tuple) else (a,))): int(v) for a, v in d.groupby(list(k)).size().items()}
    say('test A lines: %s\ntest B bets, both firms: %s\ntest C lines: %s\ntest C bets, both firms: %s' % (c(A, 'fam'), c(B[B.who == 'both'], 'fam') if len(B) else {}, c(K, 'fam', 'firm'), c(C[C.who == 'both'], 'fam') if len(C) else {}))
    up = [p for i, firms in rows for p in [sorted((b[2], q) for b, e in firms.get('pinnacle', {}).items() if b[0] == 'hcap' and b[1] == 1 and ('hcap', 2, -b[2]) in firms['pinnacle'] for q in [float(fair(standing(e, [AT])[0], standing(firms['pinnacle'][('hcap', 2, -b[2])], [AT])[0]))] if np.isfinite(q))] if len(p) > 1]
    say('handicaps are read the right way round if side 1 is likelier to cover the larger line at Pinnacle: %d of %d matches' % (sum(p[-1][1] > p[0][1] for p in up), len(up)))
    for t, d in (('B', B), ('C', C)):
        if len(d):
            d = d[d.who == 'both']
            say('test %s: middle age of the price taken %.0f minutes; set in the last %d minutes: %d of %d bets' % (t, d.age.median(), FRESH, (d.age <= FRESH).sum(), len(d)))
    if len(A):
        say('how far ours is from Pinnacle, middle distance in points: %s' % {f: round(100 * float((d.ours - d.theirs).abs().median()), 1) for f, d in A.groupby('fam')})
    if what == 'score':
        score(said, A, B, C, K, say)
        OUT.write_text('\n'.join(text) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main(sys.argv[1])
