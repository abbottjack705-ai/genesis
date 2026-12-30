"""The marks of MARKET_RULES.md applied to the letter to the 2025-26 scores of work/mk3.py: every line, to two decimals."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data
from model import L, S
Z, N = np.load(data.OUT / 'mk_all.npz'), np.load(data.OUT / 'mk_new.npz'); f = pd.read_parquet(data.OUT / 'mk_f.parquet', columns=['day']); te = f.day.dt.year.isin([2025, 2026]).to_numpy(); nm = Z['names'].tolist()
def slope(x, y):
    a, b = 0., 1.
    for _ in range(20): q = S(a + b * x); W = q * (1 - q); d = np.linalg.solve([[W.sum(), (W * x).sum()], [(W * x).sum(), (W * x * x).sum()]], [(y - q).sum(), ((y - q) * x).sum()]); a += d[0]; b += d[1]
    return b
for k in ('set1', 'sets', 'total', 'hcap', 's1g'):
    c = [i for i, n in enumerate(nm) if n.split()[0] == k]; P = Z['Q'][:, c] if k == 'sets' else N[k]
    for who, M in (('present', Z['Q'][:, c]), ('new', P)):
        o = []
        for j, i in enumerate(c):
            x = float(nm[i].split()[1]); y = Z['A'][:, i]; r = te & np.isfinite(y) & np.isfinite(M[:, j])
            if k == 'total' and not 18.5 <= x <= 26.5: continue
            o.append((x, 100 * (y[r].mean() - M[r, j].mean()), slope(L(M[r, j].clip(1e-4, 1 - 1e-4)), y[r])))
        g, b = max(o, key=lambda z: abs(z[1])), max(o, key=lambda z: abs(z[2] - 1)); print('%-6s %-8s worst gap %+.2f points at %g | worst slope %.3f at %g | HONEST: %s' % (k, who, g[1], g[0], b[2], b[0], all(abs(z[1]) < 1.5 and .9 <= z[2] <= 1.1 for z in o)), '' if k != 'hcap' or who != 'new' else '| all: ' + ' '.join('%g:%+.2f' % z[:2] for z in o))
