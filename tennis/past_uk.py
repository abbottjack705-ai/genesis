"""The only place that asks OddsPapi for past tennis prices. Free plan, finished matches of 2026 only (PAST_PRICE_APPROVAL.json). Runs on the owner's computer.
Replies stay in tennis-data/oddspapi, outside this public repository. One request at a time, no retry. This provider takes the key only in the address,
so addresses are never stored, printed or logged, and a reply that holds the key is cleaned before it is stored. What is printed never holds a price.
   python -X utf8 -B past_uk.py look       which firms and markets there are, from 8 matches (3 counted requests)"""
import hashlib
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone

import data

STORE = data.STORE / 'oddspapi'
BASE = 'https://api.oddspapi.io/v4/'
CAP, LEAVE = 50, 60                                             # the owner's limit on counted requests; and stop when the month has fewer than this left for his other projects
FREE = ('historical-odds', 'account')                           # the provider does not count these
WAIT = {'historical-odds': 3.4}
MAX_BYTES = 80_000_000
FIRMS = ['bet365', 'ladbrokes', 'coral', 'unibet', 'unibet.uk', 'williamhill', 'paddypower', 'skybet', 'betfred', 'betvictor', 'betway', 'betfair', 'betfair-ex', 'smarkets', 'matchbook', 'pinnacle']


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _key():
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Environment') as k:
        return winreg.QueryValueEx(k, 'ODDSPAPI_API_KEY')[0].strip()


def _log():
    f = STORE / 'requests.jsonl'
    return [json.loads(s) for s in f.read_text(encoding='utf-8').splitlines()] if f.exists() else []


def counted():
    return sum(p['path'] not in FREE for p in _log())


def _fetch(path, params, key):
    """(status, bytes, trouble). Kept apart so that it can be tested without a network."""
    q = urllib.request.Request(BASE + path + '?' + urllib.parse.urlencode({**params, 'apiKey': key}), headers={'User-Agent': 'private-research/1', 'Accept': 'application/json'})
    try:
        with urllib.request.build_opener(NoRedirect()).open(q, timeout=60) as r:
            return r.status, r.read(MAX_BYTES + 1), None
    except urllib.error.HTTPError as e:
        return e.code, e.read(5000), None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return 0, b'', type(e).__name__                         # never the message: it could hold the address


def ask(path, name, params=None):
    """One request -> (status, reply or None). A reply already stored is not asked for again."""
    STORE.mkdir(parents=True, exist_ok=True)
    f, params = STORE / (name + '.json'), params or {}
    if path != 'account' and f.exists():
        return 200, json.loads(f.read_text(encoding='utf-8'))
    if path not in FREE and counted() >= CAP:
        raise SystemExit('the limit of %d counted requests has been reached: stopping' % CAP)
    same = [p['t'] for p in _log() if p['path'] == path]
    if same:
        time.sleep(min(10, max(0, WAIT.get(path, 1) - (time.time() - same[-1]))))
    key = _key()
    st, raw, trouble = _fetch(path, params, key)
    raw = raw.replace(key.encode(), b'REMOVED')
    note = {'t': time.time(), 'at': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'path': path, 'name': name, 'params': params, 'http': st, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(), 'trouble': trouble}
    if st != 200:
        note['reply'] = raw[:300].decode('utf-8', 'replace')
    with open(STORE / 'requests.jsonl', 'a', encoding='utf-8') as g:
        g.write(json.dumps(note) + '\n')
    if st in (401, 402, 403, 429):
        raise SystemExit('refused (%d %s): stopping, not trying again' % (st, note.get('reply', '')[:160]))
    if st != 200 or len(raw) > MAX_BYTES:
        return st, None
    if path != 'account':
        f.write_bytes(raw)
    return st, json.loads(raw)


def plan():
    """What the plan allows and has left; stops if little is left"""
    _, v = ask('account', 'account')
    s = next((x for x in (v or {}).get('subscriptions', []) if x.get('is_active')), None)
    if s is None:
        raise SystemExit('no active plan found: stopping')
    if float(s.get('price') or 0) > 0:
        raise SystemExit('this is not the free plan: stopping')
    left = (s.get('request_limit') or 0) - (s.get('request_count') or 0)
    print('free plan: %s a month, %d left; tennis included: %s; firms in the plan: %d' % (s.get('request_limit'), left, 12 in (s.get('sport_ids') or [12]), len(s.get('bookmakers') or {})))
    if left < LEAVE:
        raise SystemExit('fewer than %d requests are left this month: leaving them for the other projects' % LEAVE)
    return s


def fixtures(start, end):
    """Finished singles between two dates less than ten days apart: one counted request"""
    st, v = ask('fixtures', 'fixtures_%s_%s' % (start, end), {'sportId': 12, 'from': start + 'T00:00:00Z', 'to': end + 'T00:00:00Z', 'statusId': 2})      # not hasOdds: it seems to mean on offer now, and a finished match has none
    if v is None:
        raise SystemExit('the list of matches was not given (%d %s): stopping' % (st, _log()[-1].get('reply', '')[:200]))
    return [x for x in v or [] if x.get('statusId') == 2 and '/' not in (x.get('participant1Name') or '/') + (x.get('participant2Name') or '/')]


def prices(fixture, firms):
    """{firm: {market number: {outcome number: [(time, price, active, limit)] oldest first}}}: a free call for up to three firms"""
    _, v = ask('historical-odds', 'odds_%s_%s' % (fixture, '-'.join(firms)), {'fixtureId': fixture, 'bookmakers': ','.join(firms)})
    out = {}
    for b, z in ((v or {}).get('bookmakers') or {}).items():
        out[b.split('+')[0]] = {m: {o: sorted((e['createdAt'], e.get('price'), e.get('active'), e.get('limit')) for p in y['players'].values() for e in (p if isinstance(p, list) else [p])) for o, y in w['outcomes'].items()} for m, w in z['markets'].items()}
    return out


def kind(x):
    c = ' '.join(str(x.get(k) or '') for k in ('categoryName', 'tournamentName')).lower()
    return next((k for k in ('challenger', 'itf', 'utr', 'wta', 'atp') if k in c), 'other')


def look():
    """Which firms, which markets, how early and how late. No price is printed."""
    s = plan()
    have = set(s.get('bookmakers') or {})
    _, names = ask('bookmakers', 'bookmakers')
    slugs = {b['slug']: b for b in names or []}
    uk = [f for f in FIRMS if f in slugs or f in have]
    also = sorted(x for x in slugs if any(w in x for w in ('unibet', 'ladbrokes', 'coral', 'williamhill', 'paddy', 'skybet', 'betfair', 'betfred')) and x not in uk)
    print('firms looked for and known:', uk, '| in the plan:', sorted(have & set(uk)) or 'the plan does not say', '| also named like them:', also)
    print('copies of another firm:', {f: slugs[f].get('cloneOf') for f in uk if f in slugs and slugs[f].get('cloneOf')})
    _, mk = ask('markets', 'markets')
    mk = {str(m['marketId']): m for m in mk or [] if m.get('sportId') == 12}
    print('tennis markets known:', {t: ' '.join(sorted({str(m.get('period')) for m in mk.values() if str(m.get('marketType')) == t})) for t in sorted({str(m.get('marketType')) for m in mk.values()})})
    fx = fixtures('2026-10-05', '2026-10-14')
    by = defaultdict(list)
    for x in fx:
        by[kind(x)].append(x)
    print('finished singles 5-13 October 2026:', {k: len(v) for k, v in by.items()}, '| said to have odds: %d of %d' % (sum(bool(x.get('hasOdds')) for x in fx), len(fx)))
    if not fx:
        raise SystemExit('no match listed: stopping')
    pick = [v[i] for k in ('atp', 'wta', 'challenger', 'itf') for v in [sorted(by.get(k, []), key=lambda x: x['fixtureId'])] for i in sorted({len(v) // 3, 2 * len(v) // 3}) if v]
    seen, mkts, first, last, after = Counter(), defaultdict(Counter), defaultdict(list), defaultdict(list), Counter()
    for x in pick:
        start = datetime.fromisoformat((x.get('trueStartTime') or x['startTime']).replace('Z', '+00:00'))
        for i in range(0, len(uk), 3):
            for firm, z in prices(x['fixtureId'], uk[i:i + 3]).items():
                seen[firm] += 1
                for m, o in z.items():
                    mkts[firm]['%s / %s' % (mk.get(m, {}).get('marketType'), mk.get(m, {}).get('period'))] += 1
                    t = [(start - datetime.fromisoformat(e[0].replace('Z', '+00:00'))).total_seconds() / 60 for q in o.values() for e in q]
                    before = [q for q in t if q > 0]
                    after[firm] += len(t) - len(before)
                    if before:
                        first[firm].append(max(before))
                        last[firm].append(min(before))
    mid = lambda v: sorted(v)[len(v) // 2] if v else float('nan')
    print('%d matches asked for: %s' % (len(pick), [kind(x) for x in pick]))
    for f in uk:
        print('%-12s in %d of %d | first price %.0f h before | last price before the start %.0f min before | entries after the start %d | %s' % (f, seen[f], len(pick), mid(first[f]) / 60, mid(last[f]), after[f], ', '.join('%s x%d' % k for k in mkts[f].most_common(60))))
    print('counted requests used so far: %d of %d' % (counted(), CAP))


if __name__ == '__main__':
    {'look': look}[sys.argv[1]]()
