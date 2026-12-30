"""Past Kalshi markets for sets, games, handicaps and aces: the list. Public, keyless, kept outside the repository. usage: odds1.py SERIES..."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gap1
OUT = gap1.OUT.parent / 'odds'
OUT.mkdir(exist_ok=True)
KEEP = ('ticker', 'event_ticker', 'title', 'yes_sub_title', 'floor_strike', 'cap_strike', 'strike_type', 'rules_primary', 'open_time', 'close_time', 'result', 'volume_fp')
for s in sys.argv[1:]:
    got = {}
    for path in ('/historical/markets?limit=1000&series_ticker=' + s, '/markets?limit=1000&status=settled&series_ticker=' + s):
        cur = ''
        while True:
            x = gap1.get(path + ('&cursor=' + cur if cur else '')) or {}
            for m in x.get('markets') or []:
                got[m['ticker']] = {k: m.get(k) for k in KEEP}
            cur = x.get('cursor')
            if not cur:
                break
    with open(OUT / ('kalshi_%s.jsonl' % s), 'w') as h:
        for m in got.values():
            h.write(json.dumps(m) + '\n')
    c = sorted(m['close_time'][:10] for m in got.values()) or ['-']
    print('%-26s %6d markets, %5d matches, %6d traded, %s to %s' % (s, len(got), len({m['event_ticker'] for m in got.values()}), sum(float(m['volume_fp'] or 0) > 0 for m in got.values()), c[0], c[-1]), flush=True)
