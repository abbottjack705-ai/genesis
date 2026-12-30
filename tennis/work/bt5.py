"""The one look at the shut period for sets, games and handicaps. usage: bt5.py polymarket|kalshi     (bt5.py polymarket open: the same table on the open period, for comparison)"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent)); venue = sys.argv[1]; part = sys.argv[2] if len(sys.argv) > 2 else 'shut'; sys.argv = ['bt2.py', part, venue]
from bt2 import *


def boot2(v, g, wide=False, n=4000):
    t = pd.DataFrame({'v': np.asarray(v, float), 'g': np.asarray(g)}).groupby('g').v.agg(['sum', 'size']).to_numpy(float); s = t[np.random.default_rng(4).integers(0, len(t), (n, len(t)))].sum(1); return (float(np.mean(v)), *np.quantile(s[:, 0] / s[:, 1], [.005, .995] if wide else [.025, .975]))


print(venue, part, 'from', d.when.min(), 'to', d.when.max())
for fam, z in d.groupby('fam'):
    one = z.drop_duplicates('key'); one = one[one.mid.between(.02, .98)]; y = one.y.to_numpy(float); f = lambda c: ll(one[c].to_numpy(), y)
    if len(one) < 60: print('\n%s: only %d lines, not scored' % (fam, len(one))); continue
    k = boot2(f('strict') - f('mid'), one.week); kl = boot2(f('late') - f('mid'), one.week); print('\n%s: %d lines, %d matches. Log loss venue %.4f ours %.4f' % (fam, len(one), one.id.nunique(), f('mid').mean(), f('strict').mean())); print('  K %-4s %+.4f [%+.4f %+.4f]   (late %+.4f [%+.4f %+.4f])' % (('YES' if k[2] < 0 else 'NO' if k[1] > 0 else 'no'), *k, *kl))
    b = bets(z, 'strict', .02)
    if len(b) < 20: print('  M not enough: %d bets' % len(b)); continue
    m = boot2(b.ret, b.week, True); c = b.when.median(); h = b.ret[b.when < c].mean(), b.ret[b.when >= c].mean(); print('  M %-10s %d bets, return %+.1f%%, 99%% range [%+.1f %+.1f], won %.1f%% needed %.1f%%, said %.1f%%' % ('YES' if m[1] > 0 and len(b) >= 150 else 'not enough' if len(b) < 150 else 'no', len(b), *(100 * x for x in m), 100 * b.won.mean(), 100 * (1 / b.o).mean(), 100 * b.p.mean())); print('  C %-4s halves %+.1f%% and %+.1f%%' % ('YES' if min(h) > 0 else 'no', 100 * h[0], 100 * h[1]))
    e = bets(z, 'strict', .08); print('  desk bar 8%%+: %d bets, return %+.1f%%' % (len(e), 100 * e.ret.mean()) if len(e) else '  desk bar 8%+: no bets')
