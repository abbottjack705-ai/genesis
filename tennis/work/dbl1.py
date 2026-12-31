"""Doubles at Kalshi: hourly buying and selling prices of every listed match, from 20 hours before the market closed. No result is read. Public, keyless, kept outside the repository. usage: dbl1.py [N]"""
import json, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gap1
O = gap1.OUT.parent / 'odds'; F = O / 'doubles_hours.jsonl'
R = {}
for s in ('KXITFDOUBLES', 'KXITFWDOUBLES', 'KXATPCHALLENGERDOUBLES'):
    for x in map(json.loads, open(O / ('kalshi_%s.jsonl' % s))): R.setdefault(x['event_ticker'], []).append(x)
E = [(e, min(z, key=lambda x: x['ticker'])) for e, z in sorted(R.items()) if len(z) == 2]                 # the first of the two sides by name: no result decides it
have = {json.loads(x)['event'] for x in open(F)} if F.exists() else set()
todo = [(e, x) for e, x in E if e not in have]; np.random.default_rng(7).shuffle(todo); todo = todo[:int(sys.argv[1])] if len(sys.argv) > 1 else todo
num = lambda x, k: float((x.get(k) or {}).get('close_dollars') or (x.get(k) or {}).get('close') or 0)


def row(x, end, c):
    return {'event': x['event_ticker'], 'ticker': x['ticker'], 'close': end, 'c': [[z['end_period_ts'], num(z, 'yes_bid'), num(z, 'yes_ask'), float(z.get('volume_fp') or z.get('volume') or 0)] for z in c if end - 72000 <= z['end_period_ts'] <= end + 3600]}


stamp = lambda x: int(pd.Timestamp(x['close_time']).timestamp())


def one(x):
    end = stamp(x); q = 'start_ts=%d&end_ts=%d&period_interval=60' % (end - 72000, end)
    for path in ('/historical/markets/%s/candlesticks?' % x['ticker'], '/series/%s/markets/%s/candlesticks?' % (x['ticker'].split('-')[0], x['ticker'])):
        c = (gap1.get(path + q) or {}).get('candlesticks')
        if c: break
    return [row(x, end, c or [])]


def many(g):
    """Recent markets, 50 at a time; what Kalshi leaves out is asked singly."""
    x = gap1.get('/markets/candlesticks?market_tickers=%s&start_ts=%d&end_ts=%d&period_interval=60' % (','.join(z['ticker'] for z in g), stamp(g[0]) - 72000, stamp(g[-1]))) or {}
    got = {m['market_ticker']: m['candlesticks'] for m in x.get('markets') or [] if m.get('candlesticks')}
    return [row(z, stamp(z), got[z['ticker']]) if z['ticker'] in got else one(z)[0] for z in g]


t = time.time(); new = sorted((x for _, x in todo if x['close_time'] >= '2026-11-05'), key=lambda x: x['close_time']); old = [x for _, x in todo if x['close_time'] < '2026-11-05']; n = 0
with open(F, 'a') as h, ThreadPoolExecutor(4) as pool:
    for part, jobs in ((many, [new[i:i + 50] for i in range(0, len(new), 50)]), (one, old)):
        for r in pool.map(part, jobs):
            for z in r: h.write(json.dumps(z) + '\n'); n += 1
            if n % 200 < len(r): h.flush(); print(n, 'of', len(todo), '%.0f s' % (time.time() - t), flush=True)
