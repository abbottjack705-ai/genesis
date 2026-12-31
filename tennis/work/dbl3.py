"""Doubles: how good are the four at singles, known the evening before? Two questions without an answer (a1-b1, a2-b2) are put into the singles walk on the day the market closed; a question teaches nothing.
Kalshi's closing day in UTC can be a day after the match was played: to be safe the ratings stand one day earlier still. Writes built/dbl_facts.parquet: one row a match and player place."""
import sys, time
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); import data, ratings
s = time.time(); d = pd.read_parquet(data.OUT / 'matches_2026.parquet'); d = d[d.day >= sys.argv[1] if len(sys.argv) > 1 else d.day == d.day].reset_index(drop=True)
w = pd.read_parquet(data.OUT / 'dbl_who.parquet').reset_index(drop=True); w['no'] = w.index
import re
town = lambda e: ' '.join(sorted(data.name_key(re.sub(r'\b[MW]\d+\b|\d+|ATP Challenger|\(.*?\)', ' ', str(e))).split()))
z = d[d.day >= '2026-06-20'][['event', 'day', 'surface', 'tour']]; z = z.assign(town=z.event.map({e: town(e) for e in z.event.unique()})); surf = {}
for t, g in z.groupby('town'): surf[t] = g[['day', 'surface']].sort_values('day')
def ground(r):
    g = surf.get(town(r.place))
    if g is None: return None
    k = g[(g.day - r.closed.normalize()).abs() <= pd.Timedelta('9D')]
    return k.surface.mode().iloc[0] if len(k) else None
w['ground'] = [ground(r) for r in w.itertuples()]; print('surface known', w.ground.notna().mean().round(3), w.ground.value_counts().to_dict())
w['surface'] = w.ground.fillna('hard'); w['day'] = w.closed.dt.normalize() - pd.Timedelta('1D'); q = []
for k, (a, b) in enumerate((('a1', 'b1'), ('a2', 'b2'))):
    x = pd.DataFrame({'id': 10 ** 9 + 2 * w.no + k, 'day': w.day, 'when': w.day, 'timed': False, 'tour': w.tour, 'level': np.where(w.series.str.contains('CHALL'), 'chall', 'itf'), 'event': w.place, 'surface': w.surface, 'best_of': 3, 'status': 'wo', 'w': w[a], 'l': w[b], 'code': 0})
    x.loc[x.w == 0, 'w'] = -(4 * w.no + 2 * k + 1); x.loc[x.l == 0, 'l'] = -(4 * w.no + 2 * k + 2); q.append(x)          # nobody we know: a new player of this kind of event
q = pd.concat(q); q['sets'] = [()] * len(q); d['one'] = ratings.coin(d); q['one'] = True
for c in ('winner_hand', 'loser_hand'): q[c] = None
a = pd.concat([d, q], ignore_index=True).sort_values(['day', 'when', 'id'], kind='stable').reset_index(drop=True); a['one'] = a.one.astype(bool)
f = ratings.run(a); f = f[f.id >= 10 ** 9]; f['no'], f['k'] = (f.id - 10 ** 9) // 2, (f.id - 10 ** 9) % 2; keep = [n for n in ratings.NAMES if n not in ('inev',)]; o = []
for side, S in ((1, 'a'), (2, 'b')):
    x = f[[n + str(side) for n in keep]].set_axis(keep, axis=1); x['no'], x['place'] = f.no.to_numpy(), [S + str(i + 1) for i in f.k]; o.append(x)
o = pd.concat(o); o['known'] = o.n > 0; o.to_parquet(data.OUT / 'dbl_facts.parquet'); w[['no', 'event', 'surface', 'ground', 'day']].to_parquet(data.OUT / 'dbl_ground.parquet')
print(len(o), 'rows', o.known.mean().round(3), 'known', o[o.known][['elo', 'mk', 'n', 'gr', 'gap', 'rank']].describe().round(2).to_string(), '%.0f s' % (time.time() - s))
