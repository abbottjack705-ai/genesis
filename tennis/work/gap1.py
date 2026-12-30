"""Past Kalshi markets for tennis match winners: the list. Public, keyless. Stored outside the repository."""
import gzip, json, random, sys, time, urllib.error, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import data
B, OUT = 'https://api.elections.kalshi.com/trade-api/v2', data.STORE / 'kalshi'
OUT.mkdir(exist_ok=True)
wait = [.1]


def get(p):
    """Kalshi says in every answer how much of its allowance is left and when it is full again: wait for exactly that. The allowance is shared with everyone at this address."""
    for t in range(400):
        time.sleep(wait[0])
        try:
            with urllib.request.urlopen(urllib.request.Request(B + p, headers={'User-Agent': 'private-research/1', 'Accept-Encoding': 'gzip'}), timeout=30) as r:
                b, h = r.read(), r.headers
                left, cost = float(h.get('x-ratelimit-remaining') or 600), float(h.get('x-ratelimit-cost') or 10)
                wait[0] = .05 if left > 2 * cost else .4
                return json.loads(gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code not in (429, 500, 502, 503, 504):
                raise
            time.sleep(min(float(e.headers.get('x-ratelimit-reset') or 2) * random.uniform(.2, .6), 5) + (1 if e.code != 429 else 0))
        except (TimeoutError, urllib.error.URLError, ConnectionError):
            time.sleep(2)
    raise SystemExit('still refused after 400 tries')


if __name__ == '__main__':
    for s in sys.argv[1:]:
        for kind, path in (('old', '/historical/markets?limit=1000&series_ticker=' + s), ('new', '/markets?limit=1000&status=settled&series_ticker=' + s)):
            f, cur, n = OUT / ('list_%s_%s.jsonl' % (s, kind)), '', 0
            with open(f, 'w') as h:
                while True:
                    x = get(path + ('&cursor=' + cur if cur else ''))
                    for m in (x or {}).get('markets') or []:
                        h.write(json.dumps({k: m.get(k) for k in ('ticker', 'event_ticker', 'yes_sub_title', 'rules_primary', 'open_time', 'close_time', 'occurrence_datetime', 'expected_expiration_time', 'result', 'volume_fp')}) + '\n')
                        n += 1
                    cur = (x or {}).get('cursor')
                    if not cur:
                        break
            print(s, kind, n, flush=True)
