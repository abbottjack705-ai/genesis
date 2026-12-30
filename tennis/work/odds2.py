"""Kalshi's minute prices before the start for sets, games, handicaps, aces: matched to our table, fetched in a random order fixed by a seed, so that stopping early still leaves a fair sample. No result is read here."""
import json, sys, time
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gap1, gap2
OUT = gap1.OUT.parent / 'odds'
FAM = {'KXATPGTOTAL': 'total', 'KXWTAGTOTAL': 'total', 'KXATPGSPREAD': 'hcap', 'KXATPSETWINNER': 'set', 'KXWTASETWINNER': 'set', 'KXATPCHALLENGERSETWINNER': 'set', 'KXWTACHALLENGERSETWINNER': 'set', 'KXITFSETWINNER': 'set', 'KXITFWSETWINNER': 'set', 'KXATPACES': 'aces', 'KXATPTOTALSETS': 'sets', 'KXATPSSPREAD': 'sethcap'}
if __name__ == '__main__':
    q = gap2.pairs()
    q['code'] = q.ticker.str.split('-').str[1]
    q['name1'], q['code2'] = q.yes, q.ticker.str.split('-').str[2]
    at, out = q.drop_duplicates(['code', 'tour'], keep=False).set_index(['tour', 'code']), []
    for s, fam in FAM.items():
        f = OUT / ('kalshi_%s.jsonl' % s)
        if not f.exists():
            print('no list yet for', s)
            continue
        tour, n, lost = 'wta' if s.startswith(('KXWTA', 'KXITFW')) else 'atp', 0, 0
        for m in map(json.loads, open(f)):
            z = m['ticker'].split('-')
            if fam == 'set' and z[2] != '1':
                continue
            if (tour, z[1]) not in at.index:
                lost += 1
                continue
            r = at.loc[(tour, z[1])]
            out.append({'ticker': m['ticker'], 'series': s, 'fam': fam, 'id': int(r.id), 'when': r.when, 'level': r.level, 'tour': tour, 'strike': m['floor_strike'], 'yes': m['yes_sub_title'], 'title': m['title'], 'volume': float(m['volume_fp'] or 0), 'result': m['result'], 'closed': m['close_time'], 'first': r.yes, 'first_code': r.code2, 'part': z[-1]})
            n += 1
        print('%-26s %5d lines placed, %5d without a match of ours' % (s, n, lost))
    d = pd.DataFrame(out)
    d['match'] = d.series + d.id.astype(str)
    if (d.fam == 'set').any():                                    # the two sides of a set mirror each other: one is enough
        d = d[(d.fam != 'set') | ~d.duplicated('match')]
    d = d[d.volume > 0]
    d.to_parquet(OUT / 'kalshi_lines.parquet')
    print(d.groupby('fam').agg(lines=('ticker', 'size'), matches=('match', 'nunique'), first=('when', 'min'), last=('when', 'max')))
    p = OUT / 'kalshi_candles.jsonl'
    have = {json.loads(x)['ticker'] for x in open(p)} if p.exists() else set()
    order = d.match.drop_duplicates().sample(frac=1, random_state=5)
    todo = d.set_index('match').loc[order].reset_index()
    todo = todo[~todo.ticker.isin(have)]
    print(len(todo), 'to fetch', flush=True)
    t0, n = time.time(), 0
    with open(p, 'a') as h:
        for r in todo.itertuples():
            t, old = int(r.when.timestamp()), r.closed < '2026-11-23'
            x = gap1.get((('/historical/markets/%s/candlesticks' % r.ticker) if old else '/series/%s/markets/%s/candlesticks' % (r.series, r.ticker)) + '?start_ts=%d&end_ts=%d&period_interval=1' % (t - 6 * 3600, t + 300))
            c, last = [], None
            for k in (x or {}).get('candlesticks') or []:
                b, a = (k['yes_bid'] or {}), (k['yes_ask'] or {})
                v = (b.get('close') or b.get('close_dollars'), a.get('close') or a.get('close_dollars'))
                if v != last:                                     # only changes are kept
                    c.append([k['end_period_ts'], *v])
                    last = v
            h.write(json.dumps({'ticker': r.ticker, 'c': c}) + '\n')
            h.flush()
            n += 1
            if n % 250 == 0:
                print(n, 'of', len(todo), '%.0f s' % (time.time() - t0), flush=True)
    print('done', flush=True)
