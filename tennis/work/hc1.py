"""Where does the handicap go wrong? 2022-24 only. Favourite's margin: what the engine says for every line, by tour, level, price band and year."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data
Z = np.load(data.OUT / 'mk_all.npz'); f = pd.read_parquet(data.OUT / 'mk_f.parquet', columns=['day', 'tour', 'level', 'surface']); nm = Z['names'].tolist(); yr = f.day.dt.year.to_numpy(); c = [i for i, n in enumerate(nm) if n.startswith('hcap')]; ln = [float(nm[i].split()[1]) for i in c]
Q, A = Z['Q'][:, c], Z['A'][:, c]; ok = np.isfinite(A).all(1) & np.isfinite(Q).all(1) & np.isin(yr, (2022, 2023, 2024)); pf = np.where(Z['fav'], Z['p'], 1 - Z['p']); g = f.level.map({'itf': 'itf', 'chall': 'chall'}).fillna('main')
def row(n, k): d = 100 * (A[k] - Q[k]).mean(0); s = 100 * (A[k] - Q[k]).std(0) / k.sum() ** .5; print('%-16s %6d ' % (n, k.sum()), ' '.join('%+5.1f%s' % (x, '*' if abs(x) > 2.5 * e else ' ') for x, e in zip(d, s)))
print('happened minus said, points  ', ' '.join('%6g' % x for x in ln))
row('all', ok)
for y in (2022, 2023, 2024): row(str(y), ok & (yr == y))
for t in ('atp', 'wta'):
    for l in ('main', 'chall', 'itf'): row(t + ' ' + l, ok & (f.tour == t).to_numpy() & (g == l).to_numpy())
for a, b in ((.5, .55), (.55, .6), (.6, .65), (.65, .7), (.7, .75), (.75, .8), (.8, .85), (.85, .9), (.9, .97)): row('price %.2f-%.2f' % (a, b), ok & (pf >= a) & (pf < b))
for s in ('hard', 'clay', 'grass', 'indoor'): row(s, ok & (f.surface == s).to_numpy())
s = Z['s']; q = np.nanquantile(s[ok], [.2, .4, .6, .8])
for i in range(5): row('serve fifth %d' % (i + 1), ok & (np.digitize(s, q) == i))
