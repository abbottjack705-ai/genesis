"""Past Kalshi markets for tennis match winners: the list. Public, keyless. Stored outside the repository."""
import gzip, json, sys, time, urllib.error, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import data
B, OUT = 'https://api.elections.kalshi.com/trade-api/v2', data.STORE / 'kalshi'
OUT.mkdir(exist_ok=True)
wait = [.6]


def get(p):
    for t in range(40):
        time.sleep(wait[0])
        try:
            with urllib.request.urlopen(urllib.request.Request(B + p, headers={'User-Agent': 'private-research/1', 'Accept-Encoding': 'gzip'}), timeout=30) as r:
                b = r.read()
                return json.loads(gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code != 429:
                raise
            time.sleep(min(2 + 2 * t, 30))
    raise SystemExit('still refused after 40 tries')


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
