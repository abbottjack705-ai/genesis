"""Kalshi's set and game lines fetched so far: how many bets there would be. No result is read."""
import sys
sys.argv = ['bt1.py', 'count']
from bt1 import *
m = tables(); K = lines_kalshi(m); C = {j['ticker']: j['c'] for j in map(json.loads, open(O / 'kalshi_candles.jsonl')) if j['c']}; s = Said('strict'); K = K[K.key.isin(C)].copy(); K['strict'] = [s(i, f, x, o) for i, f, x, o in zip(K.id, K.fam, K.x, K.one)]; out = []
for r in K.itertuples():
    z = [q for q in C[r.key] if q[0] <= r.start.timestamp() - 600 and q[1] and q[2]]
    if not z or not np.isfinite(r.strict): continue
    b, a = float(z[-1][1]), float(z[-1][2])
    if not 0 < b < a < 1: continue
    for p, c in ((r.strict, a), (1 - r.strict, 1 - b)): c = c + .07 * c * (1 - c); out.append((r.id, r.fam, r.start >= CUT, a - b, p / c - 1, 1 / c))
d = pd.DataFrame(out, columns=['id', 'fam', 'shut', 'spread', 'e', 'o']); d['bet'] = d.e.between(.02, .15) & d.o.between(1.2, 5); print(d.groupby(['fam', 'shut']).agg(lines=('id', lambda v: len(v) // 2), matches=('id', 'nunique'), spread=('spread', 'median')).join(d[d.bet].groupby(['fam', 'shut']).id.nunique().rename('bets')).to_string())
