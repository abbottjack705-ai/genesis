"""TEAM's correction for the matches of the two UK tests, from side 1's view, into past/uk_team.npz: our own number, no price, no result. usage: uk_make.py"""
import numpy as np, pandas as pd
import bench
from other_market import forecasts
P = bench.data_here / 'past'
f = forecasts('K').set_index('id')
E = pd.read_parquet(bench.OUT / 'matches_2026.parquet', columns=['id', 'w_name', 'l_name']).drop_duplicates('id').set_index('id')
ids, c = [], []
for n in ('uk_said', 'uk_rest'):
    z = np.load(P / (n + '.npz'))
    i, g = z['id'], f.reindex(z['id'])
    nm = E.reindex(i)
    one = np.where(g.y == 1, nm.w_name, nm.l_name)                                       # the player our correction speaks for
    same, turned = one == z['side1'], one == z['side2']
    k = (same | turned) & np.isfinite(g.c.to_numpy())
    ids.append(i[k]); c.append(np.where(same, g.c, -g.c)[k])
    print(n, len(i), 'with a correction', k.sum(), 'side 1 is our player in %.3f' % same[k].mean())
np.savez_compressed(P / 'uk_team.npz', id=np.concatenate(ids).astype(np.int32), c=np.concatenate(c).astype(np.float32))
