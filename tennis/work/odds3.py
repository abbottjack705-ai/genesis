"""Polymarket's past tennis markets: the list, then every trade in the set, games and handicap markets. Public, keyless. Of a trade only its time, price, size, side and outcome are kept: nothing about who made it.
usage: odds3.py list | trades | winner     (winner: match-winner markets that bt_poly.py placed on our matches, only trades from 6 hours before the start to 15 minutes after)"""
import gzip, json, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data
OUT = data.STORE / 'odds'
OUT.mkdir(exist_ok=True)
G, H = 'https://gamma-api.polymarket.com/', 'https://data-api.polymarket.com/v2/'
un = lambda b: gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b


def get(u):
    for t in range(12):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'private-research/1', 'Accept-Encoding': 'gzip'}), timeout=40) as r:
                return json.loads(un(r.read()))
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504):
                raise RuntimeError('%d %s' % (e.code, un(e.read())[:200]))
        except (OSError, ValueError):
            pass
        time.sleep(1 + 2 * t)
    raise RuntimeError('still refused: ' + u[:120])


def day(d):
    out, o = [], 0
    while True:
        x = get(G + 'events?tag_slug=tennis&closed=true&limit=100&offset=%d&end_date_min=%sT00:00:00Z&end_date_max=%sT23:59:59Z' % (o, d, d))
        for e in x:
            for m in e.get('markets') or []:
                if m.get('gameStartTime') and m.get('sportsMarketType'):
                    out.append({'id': m['conditionId'], 'event': e.get('title'), 'slug': e.get('slug'), 'q': m.get('question'), 'type': m['sportsMarketType'], 'line': m.get('line'), 'start': m['gameStartTime'], 'names': m.get('outcomes'), 'tokens': m.get('clobTokenIds'), 'ended': m.get('outcomePrices'), 'volume': float(m.get('volumeNum') or 0), 'fee': m.get('feesEnabled'), 'made': m.get('createdAt')})
        if len(x) < 100:
            return out
        o += 100


def trades(ids):
    out, cur = [], None
    while True:
        x = get(H + 'trades?condition_id=%s&limit=1000%s' % (','.join(ids), '&cursor=' + cur if cur else ''))
        out += [[t['condition_id'], t['timestamp'], t['outcome_index'], t['side'], round(t['price'], 4), round(t['size'], 2)] for t in x['data']]
        cur = x['pagination'].get('next_cursor')
        if not cur:
            return ids, out


if __name__ == '__main__':
    t0 = time.time()
    if sys.argv[1] == 'list':
        ds = [str(d.date()) for d in pd.date_range('2025-09-01', '2026-12-30')]
        with ThreadPoolExecutor(6) as ex:
            r = [m for v in ex.map(day, ds) for m in v]
        f = pd.DataFrame(r).drop_duplicates('id')
        f.to_parquet(OUT / 'poly_list.parquet')
        f['month'] = f.start.str[:7]
        f['traded'] = f.volume > 0
        print(f.pivot_table(index='type', columns='month', values='traded', aggfunc='sum', fill_value=0).to_string(), '\n%d markets, %.0f s' % (len(f), time.time() - t0))
    elif sys.argv[1] == 'winner':
        f = pd.read_parquet(OUT / 'poly_placed.parquet')
        f = f[(f.volume > 0) & f.type.eq('moneyline') & f.id.isin(pd.read_parquet(data.OUT / 'mk_f.parquet', columns=['id']).id)].sort_values('volume')
        at = {c: min(a, b).timestamp() for c, a, b in zip(f.cid, f['when'], f.poly_when)}
        p = OUT / 'poly_win.jsonl'
        have = {i for x in open(p) for i in json.loads(x)['ids']} if p.exists() else set()
        ids = [i for i in f.cid if i not in have]
        n1 = int((f.volume < 20000).sum()) - len(have)                 # quiet markets ten at a time, busy ones alone
        z = [ids[i:i + 10] for i in range(0, max(n1, 0), 10)]
        z += [[i] for i in ids[sum(map(len, z)):]]
        import random
        random.Random(3).shuffle(z)                                   # so that a part of the download is a fair sample
        print(len(f), 'markets,', len(z), 'requests or more to go', flush=True)
        with ThreadPoolExecutor(6) as ex, open(p, 'a') as h:
            for n, (i, r) in enumerate(ex.map(trades, z)):
                h.write(json.dumps({'ids': i, 't': [q for q in r if -21600 <= q[1] - at[q[0]] <= 900]}) + '\n')
                if n % 200 == 0:
                    h.flush()
                    print(n, '%.0f s' % (time.time() - t0), flush=True)
        print('done %.0f s' % (time.time() - t0))
    else:
        f = pd.read_parquet(OUT / 'poly_list.parquet')
        f = f[(f.volume > 0) & f.type.ne('moneyline') & f.type.ne('tennis_completed_match')]
        p = OUT / 'poly_trades.jsonl'
        have = {i for x in open(p) for i in json.loads(x)['ids']} if p.exists() else set()
        ids = [i for i in f.id if i not in have]
        z = [ids[i:i + 10] for i in range(0, len(ids), 10)]
        print(len(f), 'markets,', len(z), 'requests to go', flush=True)
        with ThreadPoolExecutor(5) as ex, open(p, 'a') as h:
            for n, (i, r) in enumerate(ex.map(trades, z)):
                h.write(json.dumps({'ids': i, 't': r}) + '\n')
                if n % 200 == 0:
                    print(n, '%.0f s' % (time.time() - t0), flush=True)
        print('done %.0f s' % (time.time() - t0))
