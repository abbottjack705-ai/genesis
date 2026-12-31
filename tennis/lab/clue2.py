"""development years only: every family's own direction, in plain numbers: when the family says the price is too low by this much, what happened?  usage: clue2.py K NAME ..."""
import sys
import numpy as np, pandas as pd
import bench
from history import S, OUT
which = sys.argv[1]; f = bench.base(); ref = f.lc.to_numpy() if which == 'K' else f.final.to_numpy()
for n in sys.argv[2:]:
    z = np.load(OUT / ('lab_c_%s_%s.npz' % (which, n))); c = z['c']; k = np.isfinite(c) & np.isfinite(ref); s = np.sign(c[k]); y, p = f.y.to_numpy()[k], S(ref[k]); q = S(ref[k] + z['w'][k] * c[k])
    got, said, new = np.where(s > 0, y, 1 - y), np.where(s > 0, p, 1 - p), np.where(s > 0, q, 1 - q); a = np.abs(c[k]); e = np.quantile(a, [0, .5, .8, .95, 1])
    print(n, ' | '.join('%s: price %.1f, we said %.1f, happened %.1f (n %d)' % (t, 100 * said[m].mean(), 100 * new[m].mean(), 100 * got[m].mean(), m.sum()) for t, m in ((t, (a > lo) & (a <= hi)) for t, lo, hi in (('weak half', e[0], e[1]), ('next 30%', e[1], e[2]), ('next 15%', e[2], e[3]), ('strongest 5%', e[3], e[4])))))
