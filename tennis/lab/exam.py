"""The lab's exam, by LAB_RULES.md. usage:
   LAB_END=2026-12-31 python families.py A B C D E F S
   exam.py make K ALL|A|...      corrections for 2025-26, nothing scored, nothing printed but the time
   exam.py score                 the one look; refuses if results/lab_exam.json is there"""
import json
import sys
import time

import numpy as np
import pandas as pd

import bench
import team
from history import S, OUT
from bench import data_here

YEARS = (2025, 2025.5, 2026, 2026.5)
FAM = {'K': ['S', 'C', 'F', 'I', 'D', 'A', 'B', 'E'], 'O': ['C', 'F', 'S', 'A', 'E', 'D']}
F = data_here / 'results' / 'lab_exam.json'


def make(which, name):
    s = time.time()
    f = bench.base(2026)
    X, sg, _ = bench.matrix(f, name, '_all')
    c, w, b0 = bench.correct(f, X, sg, which, YEARS)
    np.savez_compressed(OUT / ('lab_x_%s_%s.npz' % (which, name)), id=f.id.to_numpy(), c=c, w=w, b0=b0)
    print(which, name, 'made, %.0f s' % (time.time() - s), flush=True)


def money(f, q, col, edge=.02):
    y, wk = f.y.to_numpy(), f.week.to_numpy()
    s = pd.concat([pd.DataFrame({'wk': wk, 'odds': f['o%d_%s' % (i, col)], 'p': q if i == 1 else 1 - q, 'won': y if i == 1 else 1 - y, 'fair': S(f.lc) if i == 1 else 1 - S(f.lc), 'yr': f.yr // 1}) for i in (1, 2)])
    s['edge'], s['ret'], s['clv'] = s.p * s.odds - 1, s.odds * s.won - 1, s.odds * s.fair - 1
    b = s[s.odds.between(1.2, 5) & (s.edge >= edge)]
    r = lambda v: [round(100 * x, 2) for x in bench.boot(v, b.wk, 4000)]
    return dict(bets=len(b), ret=r(b.ret), against_last=r(b.clv), by_year={int(k): round(100 * v, 1) for k, v in b.groupby('yr').ret.mean().items()}, expected=round(100 * b.edge.mean(), 2))


def score():
    if F.exists():
        raise SystemExit('looked at once already')
    out = dict(at=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
    f = bench.base(2026)
    new = f.yr.to_numpy() >= 2025
    for which in ('K', 'O'):
        ref = f['lc' if which == 'K' else 'final'].to_numpy()
        got, b0 = {}, None
        for n in FAM[which] + ['ALL']:
            z, d = np.load(OUT / ('lab_x_%s_%s.npz' % (which, n))), np.load(OUT / ('lab_c_%s_%s.npz' % (which, n)))
            old = pd.Series(d['c'], index=d['id']).reindex(f.id).to_numpy()
            c = pd.Series(z['c'], index=z['id']).reindex(f.id).to_numpy()
            got[n] = np.where(new, c, old), pd.Series(z['w'], index=z['id']).reindex(f.id).to_numpy()
            b0 = pd.Series(z['b0'], index=z['id']).reindex(f.id).to_numpy() if b0 is None else b0
        if 'I' not in got:
            z, d = np.load(OUT / ('lab_x_%s_I.npz' % which)), np.load(OUT / ('lab_c_%s_I.npz' % which))
            got['I'] = np.where(new, pd.Series(z['c'], index=z['id']).reindex(f.id).to_numpy(), pd.Series(d['c'], index=d['id']).reindex(f.id).to_numpy()), pd.Series(z['w'], index=z['id']).reindex(f.id).to_numpy()
        c, W = team.stack(f, [got['ALL'][0], got['I'][0]], which, YEARS)
        g = f[new].reset_index(drop=True)
        J = lambda c, w: bench.judge(g, c[new], w[new], b0[new], which)
        r = {'TEAM': J(c, np.ones(len(f)))}
        r['TEAM']['weights'] = {str(k): v for k, v in W.items()}
        for n in FAM[which] + ['ALL']:
            r[n] = J(*got[n])
        k = np.isfinite(c[new]) & np.isfinite(ref[new])
        h, q = g[k].reset_index(drop=True), S(ref[new][k] + c[new][k])
        r['money'] = {'TEAM': money(h, q, 'close' if which == 'K' else 'open')}
        if which == 'O':
            r['money']['present'] = money(h, S(ref[new][k]), 'open')
        y, wk = h.y.to_numpy(), h.week.to_numpy()
        ll = lambda p: -np.where(y == 1, np.log(p), np.log(1 - p))
        gain = ll(S(ref[new][k])) - ll(q)
        r['gain_low_1.25%'] = round(1e4 * float(low(gain, wk)), 2)
        r['where'] = {n: [int(m.sum())] + [round(1e4 * v, 1) for v in bench.boot(gain[m], wk[m])] for n, m in [(n, (h.grp % 3 == i).to_numpy()) for i, n in enumerate(('ITF', 'Challenger', 'main tour'))] + [('men', (h.tour == 'atp').to_numpy()), ('women', (h.tour == 'wta').to_numpy()), ('2025', (h.yr < 2026).to_numpy()), ('2026', (h.yr >= 2026).to_numpy())]}
        out[which] = r
    F.write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


def low(v, g, q=.0125, n=8000):
    t = pd.DataFrame({'v': v, 'g': g}).groupby('g').v.agg(['sum', 'size']).to_numpy(float)
    s = t[np.random.default_rng(6).integers(0, len(t), (n, len(t)))].sum(1)
    return np.quantile(s[:, 0] / s[:, 1], q)


if __name__ == '__main__':
    if sys.argv[1] == 'make':
        for n in sys.argv[3:]:
            make(sys.argv[2], n)
    else:
        score()
