"""Do the two roads give the same forecasts? brain.teach()/features() hold everything in memory (4 GB); lean.py does it in pieces.
Both must have learnt from the same files.   python work/same.py PLAIN_STORE LEAN_STORE"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pickle
import brain
import data
import lean

plain, thin = Path(sys.argv[1]) / 'live', Path(sys.argv[2]) / 'live'
A, B = (pickle.loads((x / 'brain.pkl').read_bytes()) for x in (plain, thin))
d = pd.read_parquet(plain / 'matches.parquet')
print('matches', A['matches'], B['matches'], '| newest', A['through'], B['through'])
view = json.load(open(plain / 'view.json'))
rows = []
for r in view:
    t, a, b, _ = r['match'].split(':')
    if r['sport'] is not None:
        rows.append(dict(key=r['match'], start=r['start'], tour=t, level=r['level'], code=r['round'], surface=r['surface'], best_of=r['best_of'], event=r['event'], a=int(a), b=int(b)))
# and three hundred pairs of well-known players on every surface and level, asked for tomorrow
top = d[(d.day >= '2026-06-01') & (d.status == 'done')].sample(300, random_state=1)
for i, r in enumerate(top.itertuples()):
    rows.append(dict(key='x%d' % i, start='2026-12-30T12:00:00+00:00', tour=r.tour, level=r.level, code=int(r.code), surface=r.surface, best_of=int(r.best_of), event=r.event, a=int(r.w), b=int(r.l)))
data.STORE = thin.parent
import os
os.environ['GENESIS_TENNIS_DATA'] = str(thin.parent)
f, g = brain.features(d, rows).set_index('key'), lean.features(rows).set_index('key')
g = g.loc[f.index]
import ratings
names = [k + s for s in '12' for k in ratings.NAMES] + ratings.SHARED
x, y = f[names].to_numpy(float), g[names].to_numpy(float)
gap = np.abs(np.nan_to_num(x, nan=-9) - np.nan_to_num(y, nan=-9))
print('questions', len(rows), '| players and matches: identical facts %.3f%%, widest gap %.2g in %s' % (100 * (gap == 0).mean(), gap.max(), names[gap.max(0).argmax()]))
print('facts that differ on some row:', {n: '%d rows, max %.2g' % ((gap[:, i] > 0).sum(), gap[:, i].max()) for i, n in enumerate(names) if (gap[:, i] > 1e-6).any()})
p = np.random.default_rng(0).uniform(.15, .85, len(rows))
one = np.ones(len(rows))
for what, u, v in (('same facts, both models', brain.answer(A, f.reset_index(), p, p, one), brain.answer(B, f.reset_index(), p, p, one)), ('all the way through', brain.answer(A, f.reset_index(), p, p, one), brain.answer(B, g.reset_index(), p, p, one))):
    print(what + ':', {c: 'max gap %.5f, average %.6f' % (np.abs(u[c] - v[c]).max(), np.abs(u[c] - v[c]).mean()) for c in ('sport', 'settle', 'final', 'serve')})
