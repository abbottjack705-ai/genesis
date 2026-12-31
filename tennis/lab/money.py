"""development years: what a correction is worth in money and where it sits. usage: money.py K|O NAME[+NAME]"""
import sys
import numpy as np, pandas as pd
import bench
from history import S, L, OUT
sys.path.insert(0, '..'); sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[1]))
from model import boot
which, names = sys.argv[1], sys.argv[2].split('+')
f = bench.base(); z = [np.load(OUT / ('lab_c_%s_%s.npz' % (which, n))) for n in names]
c, w = np.mean([a['c'] for a in z], 0), np.mean([a['w'] for a in z], 0)
ref = f.lc.to_numpy() if which == 'K' else f.final.to_numpy()
k = np.isfinite(c) & np.isfinite(ref); f, c, w, ref = f[k].reset_index(drop=True), c[k], w[k], ref[k]
b0 = ref; r = bench.judge(f, c, w, b0 if which == 'K' else f.lo.to_numpy(), which); print(which, '+'.join(names), {a: r[a] for a in ('weight', 'lo', 'hi', 'z', 'gain', 'gain_lo', 'gain_hi')}, 'used %.2f' % r['used'])
q = S(ref + w * c); y = f.y.to_numpy(); wk = f.week.to_numpy(); ll = lambda p: -np.where(y == 1, np.log(p), np.log(1 - p)); g = ll(S(ref)) - ll(q)
for n, m in [(n, (f.grp % 3 == i).to_numpy()) for i, n in enumerate(('ITF', 'Challenger', 'main tour'))] + [('men', (f.tour == 'atp').to_numpy()), ('women', (f.tour == 'wta').to_numpy())] + [(s, (f.surface == s).to_numpy()) for s in ('hard', 'clay', 'indoor', 'grass')] + [(str(Y), (f.yr // 1 == Y).to_numpy()) for Y in (2022, 2023, 2024)] + [('near level', np.abs(ref) < .5), ('clear favourite', np.abs(ref) > 1.2)]:
    if m.sum(): print('  %-16s n %6d gain %+.1f [%+.1f %+.1f] /10,000' % (n, m.sum(), *(1e4 * v for v in boot(g[m], wk[m]))))
for col in ('close', 'open'):
    s = pd.concat([pd.DataFrame({'wk': wk, 'odds': f['o%d_%s' % (i, col)], 'p': q if i == 1 else 1 - q, 'won': y if i == 1 else 1 - y, 'fair': S(f.lc) if i == 1 else 1 - S(f.lc), 'lev': f.grp % 3}) for i in (1, 2)])
    s['edge'], s['ret'], s['clv'] = s.p * s.odds - 1, s.odds * s.won - 1, s.odds * s.fair - 1; s = s[s.odds.between(1.2, 5)]
    for e in (0, .02, .05):
        b = s[s.edge >= e]
        if len(b) > 60: print('  at the %s price, edge over %2.0f%%: %5d bets, return %+.1f%% [%+.1f %+.1f], expected %+.1f%%, against last price %+.1f%%' % ({'close': 'last', 'open': 'first'}[col], 100 * e, len(b), *(100 * v for v in boot(b.ret, b.wk)), 100 * b.edge.mean(), 100 * b.clv.mean()))
