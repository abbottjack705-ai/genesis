"""The exam, run once. Marks are in TEST_RULES.md, written first.

    python exam.py dry      the same code on 2023 and 2024 (seen before: proves the program works, proves nothing about the idea)
    python exam.py real     2025 and 2026; refuses to start unless LOCKED.json matches this code and no real result exists yet"""
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

import data
import level
import model
import points
import ratings
from model import L, S, bets, boot, loss

HERE = Path(__file__).resolve().parent
FROZEN = ['data.py', 'ratings.py', 'model.py', 'level.py', 'points.py', 'exam.py', 'TEST_RULES.md']
EDGE, LO, HI = .02, 1.2, 5.


def hashes():
    return {n: hashlib.sha256((HERE / n).read_bytes()).hexdigest() for n in FROZEN}


def r3(t, k=1.):
    return [round(float(x) * k, 5) for x in t]


def money(b):
    if len(b) < 2:
        return {'bets': len(b)}
    return {'bets': len(b), 'return_pct': r3(boot(b.ret, b.week), 100), 'close_pct': r3(boot(b.clv.dropna(), b.week[b.clv.notna()]), 100) if b.clv.notna().sum() > 2 else None,
            'by_year_pct': {int(y): round(100 * float(z.ret.mean()), 2) for y, z in b.groupby('y')}}


def winners(q):
    out = {}
    q = q.assign(week=q.day.dt.strftime('%G%V'), move_seen=(L(q.p_close) - L(q.p_open)).abs())
    for grp, v in [('all', q)] + list(q.groupby('grp')):
        c = v[v.p_close.notna()]
        P = S(v.final)
        b = bets(v, P, lo=LO, hi=HI)
        b = b[b.edge >= EDGE]
        calm = bets(v[~(v.move_seen > .4)], S(v[~(v.move_seen > .4)].final), lo=LO, hi=HI)
        calm = calm[calm.edge >= EDGE]
        shut = bets(c, S(L(c.p_close) + .5 * (c.final - L(c.p_close))), 'close', LO, HI)
        out[grp] = {'matches': len(v), 'loss': {'sport': round(float(loss(S(v.sport), v.win).mean()), 5), 'open': round(float(loss(v.p_open, v.win).mean()), 5), 'final': round(float(loss(P, v.win).mean()), 5)},
                    'final_minus_open': r3(boot(loss(P, v.win) - loss(v.p_open, v.win), v.week)),
                    'loss_with_close': {'close': round(float(loss(c.p_close, c.win).mean()), 5), 'final': round(float(loss(S(c.final), c.win).mean()), 5)},
                    'final_minus_close': r3(boot(loss(S(c.final), c.win) - loss(c.p_close, c.win), c.week)),
                    'share_of_predicted_move_that_came': round(float(np.polyfit(c.move, L(c.p_close) - L(c.p_open), 1)[0]), 3),
                    'bets': money(b), 'bets_calm': money(calm), 'bets_1.5_to_2.5': money(b[b.odds.between(1.5, 2.5)]), 'bets_at_close': money(shut[shut.edge >= EDGE]),
                    **({t: money(b[b.id.isin(v.id[v.tour == t])]) for t in ('atp', 'wta')})}
    return out


def derived(f, m, start):
    """scores, totals and handicaps, priced from the closing chance so that only the scoring engine is on trial"""
    f = f[(f.status == 'done') & f.level.ne('team') & (f.best_of == 3) & (f.day >= '2021-01-01')].reset_index(drop=True)
    p = np.where(f.p_close.notna(), f.p_close, f.p_open)
    f, p = f[np.isfinite(p)].reset_index(drop=True), p[np.isfinite(p)]
    LL = level.table(f, p)
    tr, ok = (f.day < start).to_numpy(), np.isfinite(LL).all(1)
    g = level.Level().fit(f[tr].reset_index(drop=True), p[tr], LL[tr])
    s = g(f, p)
    flat = np.array([g.start.get(k, .6) for k in (f.tour == 'wta').to_numpy() * 10 + f.surface.map(ratings.SURF).to_numpy()])
    k = ~tr & ok
    d = level.at(LL, s) - level.at(LL, flat)
    wk = f.day.dt.strftime('%G%V')
    grp = f.level.map({'itf': 'itf', 'chall': 'chall'}).fillna('main')
    out = {'exact_score_gain': {'all': r3(boot(d[k], wk[k])), **{n: r3(boot(d[k & (grp == n)], wk[k & (grp == n)])) for n in ('main', 'chall', 'itf')}}}
    R = []
    pick = np.flatnonzero(k)
    pick = np.sort(np.random.default_rng(1).choice(pick, min(20000, len(pick)), replace=False))
    for i in pick:
        J = points.Joint(p[i], s[i], level.FORM[f.tour[i]])
        z = [(x, y) if f.win[i] else (y, x) for x, y in f.sets[i]]
        a, b = sum(x for x, _ in z), sum(y for _, y in z)
        R += [(n, q, bool(y), wk[i]) for n, q, y in [('set one', J.first_set(), z[0][0] > z[0][1]), ('2-0', J.score(2, 0), len(z) == 2 and z[0][0] > z[0][1]), ('three sets', J.sets_over(2.5), len(z) == 3), ('tie-break', J.tb, any(x + y == 13 for x, y in z)),
              *[('total %.1f' % l, J.total(l)[0], a + b > l) for l in (19.5, 20.5, 21.5, 22.5, 23.5)], *[('handicap %+.1f' % h, J.cover(h)[0], a - b + h > 0) for h in (-4.5, -2.5, 2.5, 4.5)], ('player 11.5', J.player(1, 11.5)[0], a > 11.5)]]
    R = pd.DataFrame(R, columns=['market', 'p', 'y', 'week'])
    out['sample'] = len(pick)
    out['markets'] = {}
    for n, z in R.groupby('market', sort=False):
        x, y = L(z.p).to_numpy(), z.y.to_numpy(float)
        a, b = 0., 1.
        for _ in range(15):
            q = S(a + b * x)
            W = q * (1 - q)
            a, b = np.array([a, b]) + np.linalg.solve(np.array([[W.sum(), (W * x).sum()], [(W * x).sum(), (W * x * x).sum()]]), [(y - q).sum(), ((y - q) * x).sum()])
        out['markets'][n] = {'said': round(float(z.p.mean()), 4), 'was': round(float(y.mean()), 4), 'was_minus_said': r3(boot(y - z.p, z.week)), 'slope': round(float(b), 3)}
    return out


def main(kind):
    years, last = ((2023, 2024), 2024) if kind == 'dry' else ((2025, 2026), 2026)
    path = HERE / 'results' / ('exam_%s.json' % kind)
    if kind == 'real':
        lock = json.loads((HERE / 'LOCKED.json').read_text())['files']
        if lock != hashes():
            raise SystemExit('the code is not the code that was locked')
        if path.exists():
            raise SystemExit('the exam has been taken; there is no second go')
        path.parent.mkdir(exist_ok=True)
        path.write_text('{"started": "%s"}' % pd.Timestamp.now('UTC'))      # a crash after this point still counts as the look
        data.build(last)
    t = time.time()
    d = data.matches(last)
    d = d[d.day >= '2009-01-01'].reset_index(drop=True)
    out = {'kind': kind, 'years': years, 'code': hashes() if (HERE / 'TEST_RULES.md').exists() else None}
    for name, f in (('results_a_day_late', ratings.late(d, 1, pd.Timestamp('2021-01-01'))), ('as_dated', ratings.run(d))):
        f = f[f.day >= '2012-01-01']
        y, Q = f.day.dt.year, []
        for Y in years:
            m = model.Winner().fit(f[y < Y], verbose=True)
            q = f[(y == Y) & (f.status == 'done') & f.level.ne('team') & f.p_open.notna()].copy()
            Q.append(pd.concat([q, m(q, q.p_open)], axis=1))
        q = pd.concat(Q)
        q['grp'] = q.level.map({'itf': 'itf', 'chall': 'chall'}).fillna('main')
        q.drop(columns=['sets']).to_parquet(data.OUT / ('exam_%s_%s.parquet' % (kind, name)))
        out[name] = winners(q)
        print(name, 'done, %.0f s' % (time.time() - t), flush=True)
    out['derived'] = derived(f, None, pd.Timestamp('%d-01-01' % years[0]))
    out['seconds'] = round(time.time() - t)
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main(sys.argv[1])
