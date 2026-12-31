"""every signed fact alone, next to the price: score z by week. usage: single.py C F"""
import sys
import numpy as np, pandas as pd
import bench
from history import S
f = bench.base(); y = f.y.to_numpy()
tr = te = np.arange(len(f))
o = bench.level(f, tr, te, 'lc')[1]; p = S(o); v = p * (1 - p)
wk = f.week.to_numpy()
def z(x, k=None):
    k = np.isfinite(x) & (np.ones(len(x), bool) if k is None else k)
    x = x[k] - o[k] * (x[k] * o[k] * v[k]).sum() / (o[k] ** 2 * v[k]).sum()
    s = pd.Series(x * (y[k] - p[k])).groupby(wk[k]).sum().to_numpy()
    return s.sum() / np.sqrt((s ** 2).sum()), (x * (y[k] - p[k])).sum() / (x * x * v[k]).sum() * x.std()
if __name__ == '__main__':
    for n in sys.argv[1:]:
        X, sg, c = bench.matrix(f, n)
        r = sorted([(z(X[:, i].astype(float)), c[i]) for i in np.flatnonzero(sg < 0)], key=lambda a: -abs(a[0][0]))
        print(n, ' '.join('%s %+.1f (%+.3f)' % (m[2:], a, b) for (a, b), m in r[:16]))
