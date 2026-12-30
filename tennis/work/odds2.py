"""Kalshi's minute prices before the start for sets, games, handicaps, aces: matched to our table, fetched in a random order fixed by a seed, so that stopping early still leaves a fair sample. No result is read here."""
import json, sys, time
from concurrent.futures import ThreadPoolExecutor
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
    d = d.set_index('match').loc[order].reset_index()
    d['at'] = [int(w.timestamp()) for w in d.when]


    def changes(cs, t):
        c, last = [], None
        for k in cs or []:
            if t - 6 * 3600 <= k['end_period_ts'] <= t + 300:
                b, a = (k['yes_bid'] or {}), (k['yes_ask'] or {})
                v = (b.get('close') or b.get('close_dollars'), a.get('close') or a.get('close_dollars'))
                if v != last:                                     # only changes are kept
                    c.append([k['end_period_ts'], *v])
                    last = v
        return c


    def single(r):
        x = gap1.get((('/historical/markets/%s/candlesticks' % r.ticker) if r.closed < '2026-11-23' else '/series/%s/markets/%s/candlesticks' % (r.series, r.ticker)) + '?start_ts=%d&end_ts=%d&period_interval=1' % (r.at - 6 * 3600, r.at + 300))
        return [(r.ticker, changes((x or {}).get('candlesticks'), r.at))]


    def many(g):
        x = gap1.get('/markets/candlesticks?market_tickers=%s&start_ts=%d&end_ts=%d&period_interval=1' % (','.join(r.ticker for r in g), g[0].at - 6 * 3600, g[-1].at + 300))
        m = {k['market_ticker']: k['candlesticks'] for k in x['markets']}
        return [(r.ticker, changes(m.get(r.ticker), r.at)) for r in g]


    def groups(rows):
        """newest markets, those starting close together in one question: Kalshi allows 10,000 minutes in all"""
        g = []
        for r in sorted(rows, key=lambda r: r.at):
            if g and (len(g) + 1) * ((r.at - g[0].at) // 60 + 367) > 9900:
                yield g
                g = []
            g.append(r)
        if g:
            yield g


    if len(sys.argv) > 1 and sys.argv[1] == 'same':               # are batches the same as single questions?
        old = {j['ticker']: j['c'] for j in map(json.loads, open(p))}
        z = [r for r in d.itertuples() if r.closed >= '2026-11-23' and r.ticker in old]
        g = max(groups(z), key=len)
        r = many(g)
        print('batch of', len(g), 'the same:', sum([list(q) for q in c] == [list(q) for q in old[k]] for k, c in r))
        raise SystemExit
    todo = d[~d.ticker.isin(have)]
    shut = todo.when >= '2026-09-01'                              # the period that is scored comes first, all of it; the open one after, in the same random order
    new = [r for r in todo[shut].itertuples() if r.closed >= '2026-11-23']
    jobs = [(many, g) for g in groups(new)] + [(single, r) for r in todo[shut].itertuples() if r.closed < '2026-11-23'] + [(single, r) for r in todo[~shut].itertuples()]
    print('shut period %d to fetch, open %d; %d questions' % (shut.sum(), (~shut).sum(), len(jobs)), flush=True)
    t0, n, left = time.time(), 0, int(shut.sum())
    with ThreadPoolExecutor(3) as ex, open(p, 'a') as h:
        for out in ex.map(lambda j: j[0](j[1]), jobs):
            for k, c in out:
                h.write(json.dumps({'ticker': k, 'c': c}) + '\n')
                n += 1
                if n == left:
                    h.flush()
                    print('SHUT PERIOD COMPLETE %.0f s' % (time.time() - t0), flush=True)
                if n % 250 == 0:
                    print(n, 'of', len(todo), '%.0f s' % (time.time() - t0), flush=True)
            h.flush()
