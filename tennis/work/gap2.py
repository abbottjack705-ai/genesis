"""Match past Kalshi markets to our table, then fetch Kalshi's prices around the start, in a random order fixed by a seed. No result is read here. usage: gap2.py LEVELS N..."""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gap1
import data
SER = {'KXATPMATCH': 'atp', 'KXWTAMATCH': 'wta', 'KXATPCHALLENGERMATCH': 'atp', 'KXWTACHALLENGERMATCH': 'wta', 'KXITFMATCH': 'atp', 'KXITFWMATCH': 'wta'}


def pairs():
    m = pd.read_parquet(data.OUT / 'matches_2026.parquet', columns=['id', 'when', 'day', 'timed', 'w_name', 'l_name', 'tour', 'level', 'status', 'w_close', 'l_close', 'w_open'])
    m = m[(m.day >= '2025-06-01') & m.w_close.notna() & m.timed]
    at = {}
    for r in m.itertuples():
        at.setdefault((r.tour, *sorted((data.name_key(r.w_name), data.name_key(r.l_name)))), []).append(r)
    ev = {}
    for f in gap1.OUT.glob('list_*.jsonl'):
        for x in map(json.loads, open(f)):
            ev.setdefault(x['event_ticker'], {})[x['ticker']] = x
    out, miss = [], 0
    for e, z in ev.items():
        z = [z[k] for k in sorted(z)]
        s = e.split('-')[0]
        if len(z) != 2 or s not in SER:
            continue
        k = [data.name_key(x['yes_sub_title']) for x in z]
        end = pd.Timestamp(z[0]['close_time']).tz_localize(None)
        c = [r for r in at.get((SER[s], *sorted(k)), []) if -pd.Timedelta('30h') < end - r.when < pd.Timedelta('40h')]
        if len(c) != 1:
            miss += 1
            continue
        r = c[0]
        out.append({'id': r.id, 'ticker': z[0]['ticker'], 'yes': k[0], 'winner': data.name_key(r.w_name), 'when': r.when, 'level': r.level, 'tour': r.tour, 'closed': end, 'volume': float(z[0]['volume_fp'] or 0), 'old': end < pd.Timestamp('2026-11-23')})
    q = pd.DataFrame(out).drop_duplicates('id', keep=False)
    print('Kalshi matches %d, found in our table %d, not found %d' % (len(ev), len(q), miss), flush=True)
    return q


if __name__ == '__main__':
    q = pairs()
    q['grp'] = q.level.map({'itf': 'itf', 'chall': 'chall'}).fillna('main')
    q = q.sample(frac=1, random_state=5)
    q.to_parquet(gap1.OUT / ('pairs_%s.parquet' % sys.argv[1]))
    print(q.grp.value_counts().to_dict())
    if len(sys.argv) > 2:
        f = gap1.OUT / 'candles.jsonl'
        have = {json.loads(x)['id'] for x in open(f)} if f.exists() else set()
        z = q[q.grp == sys.argv[1]].head(int(sys.argv[2]))


        def one(r):
            t = int(r.when.timestamp())
            p = ('/historical/markets/%s/candlesticks' % r.ticker) if r.old else '/series/%s/markets/%s/candlesticks' % (r.ticker.split('-')[0], r.ticker)
            x = gap1.get(p + '?start_ts=%d&end_ts=%d&period_interval=1' % (t - 9000, t + 9000))
            c = [] if x is None else [[k['end_period_ts'], (k['yes_bid'] or {}).get('close') or k['yes_bid'].get('close_dollars'), (k['yes_ask'] or {}).get('close') or k['yes_ask'].get('close_dollars'), k.get('volume') or k.get('volume_fp')] for k in x.get('candlesticks') or []]
            return {'id': int(r.id), 'ticker': r.ticker, 'c': c}


        todo = [r for r in z.itertuples() if r.id not in have]
        with ThreadPoolExecutor(3) as ex, open(f, 'a') as h:          # three patient workers, written in the order of the draw
            for x in ex.map(one, todo):
                h.write(json.dumps(x) + '\n')
                h.flush()
        print('done', sys.argv[1:], len(todo), 'fetched', flush=True)
