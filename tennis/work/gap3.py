"""Guard one, no result read: how far is Kalshi's middle price from Pinnacle's last price, minute by minute around the listed start?"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data, ratings
from model import L
K = data.STORE / 'kalshi'
q = pd.concat([pd.read_parquet(p) for p in K.glob('pairs_*.parquet')]).drop_duplicates('id').set_index('id'); m = pd.read_parquet(data.OUT / 'matches_2026.parquet', columns=['id', 'w_name', 'w_open', 'l_open', 'w_close', 'l_close']).set_index('id').loc[q.index]
q['pin'], q['pin0'] = ratings.fair2(m.w_close, m.l_close), ratings.fair2(m.w_open, m.l_open); w = (q.yes == q.winner); q['pin'], q['pin0'] = np.where(w, q.pin, 1 - q.pin), np.where(w, q.pin0, 1 - q.pin0)      # turned to Kalshi's "yes" player
OFF = [-140, -120, -90, -60, -45, -30, -20, -10, -5, 0, 5, 10, 15, 20, 30, 45, 60, 90]
def book(c, t):
    """last buying and selling price at or before t (seconds)"""
    b = [x for x in c if x[0] <= t]; return (float(b[-1][1] or 0), float(b[-1][2] or 0)) if b else (np.nan, np.nan)
def load():
    R = []
    for x in map(json.loads, open(K / 'candles.jsonl')):
        if x['id'] in q.index and x['c']:
            t = int(q.when[x['id']].timestamp()); R.append((x['id'], *[book(x['c'], t + 60 * o) for o in OFF]))
    return R
if __name__ == '__main__':
    R = load(); print(len(R), 'matches'); i = [r[0] for r in R]; pin = q.pin[i].to_numpy(); base = None
    for j, o in enumerate(OFF):
        b, a = np.array([r[j + 1] for r in R]).T; k = (b > 0) & (a > 0) & (a < 1) & (a - b < .1); d = np.abs(L((a + b)[k] / 2) - L(pin[k])); print('%+4d min: n %4d  middle distance %.3f  mean %.3f  over 0.5: %4.1f%%  spread %.3f' % (o, k.sum(), np.median(d), d.mean(), 100 * (d > .5).mean(), (a - b)[k].mean()))
