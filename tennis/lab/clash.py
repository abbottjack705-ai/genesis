"""how alike are the corrections of the families, and what does each add once the others are there?  usage: clash.py K A B C ..."""
import sys
import numpy as np, pandas as pd
import bench
from history import S, OUT
which, names = sys.argv[1], sys.argv[2:]
f = bench.base(); C = []
for n in names:
    z = np.load(OUT / ('lab_c_%s_%s.npz' % (which, n))); assert (z['id'] == f.id.to_numpy()).all(); C.append(z['c'])
C = np.stack(C, 1); k = np.isfinite(C).all(1); C = C[k]; y = f.y.to_numpy()[k]; ref = f.lc.to_numpy()[k] if which == 'K' else f.final.to_numpy()[k]
if which == 'O': g = np.isfinite(ref); C, y, ref = C[g], y[g], ref[g]; wk = f.week.to_numpy()[k][g]
else: wk = f.week.to_numpy()[k]
print(pd.DataFrame(np.corrcoef(C.T), names, names).round(2).to_string())
D = np.c_[ref, C]; b = bench.newton(D, y, ref); p = S(ref + D @ b); H = np.linalg.inv((D * (p * (1 - p))[:, None]).T @ D)
g = pd.DataFrame(D * (y - p)[:, None]).groupby(wk).sum().to_numpy(); V = H @ (g.T @ g) @ H
print('together: ' + ' '.join('%s %+.2f (z %+.1f)' % (n, b[i + 1], b[i + 1] / V[i + 1, i + 1] ** .5) for i, n in enumerate(names)))
