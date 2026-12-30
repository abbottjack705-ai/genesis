"""Polymarket's markets placed on our matches: full names from the match-winner question of the same event. No result is read. Writes odds/poly_placed.parquet: one row for every market, with the side of our table its first outcome is."""
import json, re, sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data
O = data.STORE / 'odds'
f = pd.read_parquet(O / 'poly_list.parquet')
f = f[f.start >= '2025-09'].copy()
f['when'] = pd.to_datetime(f.start, utc=True, format='mixed').dt.tz_localize(None)
base = lambda s: re.sub(r'(-\d{4}-\d\d-\d\d).*$', r'\1', s or '')
f['game'] = f.slug.map(base)
w = f[f.type == 'moneyline']
def pair(q):
    q = re.sub(r'^.*?: ', '', q or '')
    x = re.split(r' vs\.? ', q)
    return [data.name_key(z) for z in x] if len(x) == 2 and '/' not in q else None
who = {g: p for g, q in zip(w.game, w.q) if (p := pair(q))}
m = pd.concat([pd.read_parquet(data.OUT / 'matches_2026.parquet', columns=['id', 'when', 'w_name', 'l_name', 'tour', 'level'])])
m = m[m.when >= '2025-08-25']
at = {}
for r in m.itertuples():
    at.setdefault(tuple(sorted((data.name_key(r.w_name), data.name_key(r.l_name)))), []).append(r)
out, lost = [], {}
for g, z in f.groupby('game'):
    p = who.get(g)
    if not p:
        continue
    t = z['when'].iloc[0]
    c = [r for r in at.get(tuple(sorted(p)), []) if abs(r.when - t) < pd.Timedelta('30h')]
    if len(c) != 1:
        lost[g] = len(c)
        continue
    r = c[0]
    for x in z.itertuples():
        out.append({'cid': x.id, 'id': r.id, 'game': g, 'type': x.type, 'line': x.line, 'q': x.q, 'names': x.names, 'a': p[0], 'b': p[1], 'winner_key': data.name_key(r.w_name), 'when': r.when, 'poly_when': x.when, 'volume': x.volume, 'level': r.level, 'tour': r.tour, 'fee': x.fee})
d = pd.DataFrame(out)
d.to_parquet(O / 'poly_placed.parquet')
print('events with two full names', len(who), 'placed', d.id.nunique(), 'not placed', len(lost)); print(d[d.volume > 0].groupby('type').agg(markets=('cid', 'size'), matches=('id', 'nunique')).to_string())
x = d.drop_duplicates('id'); h = (x.poly_when - x.when).dt.total_seconds() / 3600; print('their start minus ours, hours:', h.describe().round(2).to_dict(), 'same within 10 min: %.2f' % (h.abs() < .17).mean()); print(x.level.value_counts().to_dict()); print('sample not placed:', list(lost)[:8])
print(d[d.type.isin(['tennis_set_handicap', 'tennis_game_handicap', 'tennis_set_winner', 'tennis_set_games_totals', 'tennis_set_totals'])].drop_duplicates('type')[['type', 'line', 'q', 'names', 'a', 'b']].to_string())
