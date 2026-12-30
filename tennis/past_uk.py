"""The only place that asks OddsPapi for past tennis prices. Free plan, finished matches of 2026 only (PAST_PRICE_APPROVAL.json). Runs on the owner's computer.
Replies stay in tennis-data/oddspapi, outside this public repository. One request at a time, no retry. This provider takes the key only in the address,
so addresses are never stored, printed or logged, and a reply that holds the key is cleaned before it is stored. What is printed never holds a price.
   python -X utf8 -B past_uk.py look       which firms and markets there are, from 8 matches (3 counted requests)
   python -X utf8 -B past_uk.py sharp      the same 8 at Pinnacle, how markets are written, and what is on offer half an hour before the start (free)
   python -X utf8 -B past_uk.py list       every finished singles match of 2026 (37 counted requests)"""
import gzip
import hashlib
import json
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

import data

STORE = data.STORE / 'oddspapi'
BASE = 'https://api.oddspapi.io/v4/'
CAP, LEAVE = 50, 60                                             # the owner's limit on counted requests; and stop when the month has fewer than this left for his other projects
FREE = ('historical-odds', 'account')                           # the provider does not count these
WAIT = {'historical-odds': 3.2, 'fixtures': 2.2}
MAX_BYTES = 80_000_000
FIRMS = ['bet365', 'ladbrokes', 'coral', 'unibet', 'unibet.uk', 'williamhill', 'paddypower', 'skybet', 'betfred', 'betvictor', 'betway', 'smarkets', 'matchbook', 'pinnacle']       # not betfair-ex: it can only be asked for alone, one outcome at a time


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
    q = urllib.request.Request(BASE + path + '?' + urllib.parse.urlencode({**params, 'apiKey': key}), headers={'User-Agent': 'private-research/1', 'Accept': 'application/json', 'Accept-Encoding': 'gzip'})
    try:
        with urllib.request.build_opener(NoRedirect()).open(q, timeout=60) as r:
            b = r.read(MAX_BYTES + 1)
            return r.status, gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b, None
    except urllib.error.HTTPError as e:
        b = e.read(5000)
        return e.code, gzip.decompress(b) if b[:2] == b'\x1f\x8b' else b, None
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
    full = lambda s: s if 'T' in s else s + 'T00:00:00Z'
    st, v = ask('fixtures', 'fixtures_%s_%s' % (start.replace(':', ''), end.replace(':', '')), {'sportId': 12, 'from': full(start), 'to': full(end), 'statusId': 2})      # not hasOdds: it seems to mean on offer now, and a finished match has none
    if v is None:
        raise SystemExit('the list of matches was not given (%d %s): stopping' % (st, _log()[-1].get('reply', '')[:200]))
    return [x for x in v or [] if x.get('statusId') == 2 and '/' not in (x.get('participant1Name') or '/') + (x.get('participant2Name') or '/')]


def prices(fixture, firms):
    """{firm: {market number: {outcome number: [(time, price, active, limit)] oldest first}}}: a free call for up to three firms"""
    st, v = ask('historical-odds', 'odds_%s_%s' % (fixture, '-'.join(firms)), {'fixtureId': fixture, 'bookmakers': ','.join(firms)})
    if v is None:                                               # refused is not the same as "no prices"
        raise SystemExit('prices were not given for %s (%d %s): stopping' % ('+'.join(firms), st, _log()[-1].get('reply', '')[:200]))
    out = {}
    for b, z in ((v or {}).get('bookmakers') or {}).items():
        out[b.split('+')[0]] = {m: {o: sorted((e['createdAt'], e.get('price'), e.get('active'), e.get('limit')) for p in y['players'].values() for e in (p if isinstance(p, list) else [p])) for o, y in w['outcomes'].items()} for m, w in z['markets'].items()}
    return out


def kind(x):
    c = ' '.join(str(x.get(k) or '') for k in ('categoryName', 'tournamentName')).lower()
    return next((k for k in ('challenger', 'itf', 'utr', 'wta', 'atp') if k in c), 'other')


def before(entries, cut):
    """(price, minutes since it was set) on offer at the moment `cut`, or None if there was none or it had been taken down"""
    old = [e for e in entries if _t(e[0]) <= cut]
    return (old[-1][1], (cut - _t(old[-1][0])).total_seconds() / 60) if old and old[-1][2] and old[-1][1] else None


def _t(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00'))


def picked():
    fx, by = fixtures('2026-10-05', '2026-10-14'), defaultdict(list)
    for x in fx:
        by[kind(x)].append(x)
    return fx, by, [v[i] for k in ('atp', 'wta', 'challenger', 'itf') for v in [sorted(by.get(k, []), key=lambda x: x['fixtureId'])] for i in sorted({len(v) // 3, 2 * len(v) // 3}) if v]


def sharp():
    """No price is printed."""
    _, mk = ask('markets', 'markets')
    mk = {str(m['marketId']): m for m in mk if m.get('sportId') == 12}
    print('how markets are written (number, name, line, outcomes):')
    shown = Counter()
    for m in sorted(mk.values(), key=lambda m: (str(m.get('marketType')), str(m.get('period')), abs((m.get('handicap') or 0) - 1.5))):
        k = (m.get('marketType'), m.get('period'))
        if k[1] in ('result', 'p1') and any(w in str(k[0]) for w in ('moneyline', 'games', 'spreads-sets', 'totals-sets', 'winaset', 'correctscore', 'exactsets', 'aces', 'handicap')) and shown[k] < 2:
            shown[k] += 1
            print('  ', *k, '|', m['marketId'], '|', m.get('marketName'), '|', m.get('handicap'), '|', [(o['outcomeId'], o['outcomeName']) for o in m.get('outcomes', [])][:6])
    pick = picked()[2]
    lines, games, both, off, still = Counter(), defaultdict(set), Counter(), Counter(), defaultdict(list)
    for x in pick:
        if not x.get('trueStartTime'):
            print('no true start:', kind(x))
            continue
        cut = min(_t(x['startTime']), _t(x['trueStartTime'])) - timedelta(minutes=30)
        print(kind(x), 'true start minus listed start: %.0f minutes' % ((_t(x['trueStartTime']) - _t(x['startTime'])).total_seconds() / 60))
        for firms in (['bet365', 'ladbrokes', 'coral'], ['unibet', 'unibet.uk', 'williamhill'], ['pinnacle', 'matchbook', 'skybet']):
            if 'unibet.uk' in firms:                            # as stored by the first look, so that nothing is asked for twice
                firms = next(([*f.stem.split('_')[-1].split('-')] for f in STORE.glob('odds_%s_*unibet*.json' % x['fixtureId'])), ['unibet'])
            for firm, z in prices(x['fixtureId'], firms).items():
                for m, o in z.items():
                    k = (firm, '%s/%s' % (mk.get(m, {}).get('marketType'), mk.get(m, {}).get('period')))
                    p = [before(e, cut) for e in o.values()]
                    lines[k] += any(p)
                    both[k] += len(p) > 1 and all(p)
                    off[k] += not any(p) and any(_t(e[0]) <= cut for q in o.values() for e in q)
                    if any(p):
                        games[k].add(x['fixtureId'])
                        still[k] += [q[1] for q in p if q]
    print('on offer 30 minutes before the start: firm market | lines (every side priced) in matches | taken down by then | middle age of the price in minutes')
    for k in sorted(lines):
        if lines[k] or off[k]:
            print('  ', *k, '| %d (%d) in %d | %d | %.0f' % (lines[k], both[k], len(games[k]), off[k], sorted(still[k])[len(still[k]) // 2] if still[k] else -1))
    print('counted requests used so far: %d of %d' % (counted(), CAP))


def windows():
    """2026 up to 29 December in pieces of 9 days and 23 hours: the provider allows less than ten days"""
    a, end, out = datetime(2026, 1, 1, tzinfo=timezone.utc), datetime(2026, 12, 29, tzinfo=timezone.utc), []
    while a < end:
        b = min(a + timedelta(days=9, hours=23), end)
        out.append((a.strftime('%Y-%m-%dT%H:%M:%SZ'), b.strftime('%Y-%m-%dT%H:%M:%SZ')))
        a = b
    return out


def year():
    """{fixture number: match} for the whole year; what is stored is not asked for again"""
    return {x['fixtureId']: x for a, b in windows() for x in fixtures(a, b)}


def listing():
    plan()
    n = sum(not (STORE / ('fixtures_%s_%s.json' % (a.replace(':', ''), b.replace(':', '')))).exists() for a, b in windows())
    if counted() + n > CAP:
        raise SystemExit('%d requests are needed and only %d are left under the limit: stopping' % (n, CAP - counted()))
    v = year()
    c, true, late = Counter(), Counter(), defaultdict(list)
    for x in v.values():
        k = kind(x)
        c[k, x['startTime'][:7]] += 1
        if x.get('trueStartTime'):
            true[k] += 1
            late[k].append((_t(x['trueStartTime']) - _t(x['startTime'])).total_seconds() / 60)
    for k in sorted({k for k, _ in c}):
        q = sorted(late[k])
        print('%-10s %5d finished singles, by month %s | true start known for %d; true minus listed, minutes: %s' % (k, sum(n for (a, _), n in c.items() if a == k), [c[k, '2026-%02d' % m] for m in range(1, 13)], true[k], [round(q[int(len(q) * z)]) for z in (.05, .25, .5, .75, .95)] if q else None))
    print('competitions, the 40 largest:', Counter('%s: %s' % (x.get('categoryName'), x.get('tournamentName')) for x in v.values()).most_common(40))
    print('counted requests used so far: %d of %d' % (counted(), CAP))


# ---------------------------------------------------------------- the large download (UK_BACKTEST_RULES.md)
CALLS = {'a': ['pinnacle', 'bet365', 'unibet'], 'b': ['ladbrokes', 'betway', 'paddypower']}
WANT = 3000
ROOM = 25e9                     # bytes that must stay free on the disk


def words(s):
    """'Alcaraz, Carlos' and 'Carlos Alcaraz' alike -> ('alcaraz', 'carlos')"""
    return tuple(data.name_key(s).split())


def same(a, b):
    """The same player? a, b: words of a name. All of the shorter name must be in the longer one, an initial counting for a first name; and at least one whole word of 3 letters or more."""
    a, b = sorted((a, b), key=len)
    left, whole = list(b), 0
    for w in sorted(a, key=len, reverse=True):
        hit = w if w in left else next((z for z in left if min(len(w), len(z)) == 1 and w[0] == z[0]), None)
        if hit is None:
            return False
        left.remove(hit)
        whole += hit == w and len(w) > 2
    return whole > 0


def match(said, fx):
    """our drawn matches -> the provider's: {row: (fixture, is our side 1 their first player)}. Both names and the day must fit, and only one of theirs may."""
    by = defaultdict(list)                                          # (day, a whole word of a name) -> their matches: same() needs such a word anyway
    for n, x in enumerate(fx):
        p, q = words(x['participant1Name']), words(x['participant2Name'])
        for w in {w for w in p + q if len(w) > 2}:
            by[x['startTime'][:10], w].append((n, x, p, q))
    out, why = {}, Counter()
    for i in range(len(said['id'])):
        when, a, b, hits = datetime.fromisoformat(str(said['when'][i])).replace(tzinfo=timezone.utc), words(said['side1'][i]), words(said['side2'][i]), []
        for d in (-1, 0, 1):
            day = (when + timedelta(days=d)).strftime('%Y-%m-%d')
            for x, p, q in {n: (x, p, q) for w in a if len(w) > 2 for n, x, p, q in by.get((day, w), ())}.values():
                if abs((_t(x['startTime']) - when).total_seconds()) < 36 * 3600:
                    hits += [(x, True)] * (same(a, p) and same(b, q)) + [(x, False)] * (same(a, q) and same(b, p))
        if len(hits) != 1:
            why['not listed' if not hits else 'more than one fits'] += 1
        elif not hits[0][0].get('trueStartTime'):
            why['no true start'] += 1
        else:
            out[i] = hits[0]
            why['found'] += 1
    return out, why


def written(m):
    """The provider's market -> our bets {outcome: bet}, their first player being player 1. {} for markets we do not price here."""
    t, z, x = str(m.get('marketType')), m.get('period'), m.get('handicap')
    o = {str(q['outcomeName']).strip().lower(): str(q['outcomeId']) for q in m.get('outcomes', [])}
    two, ou = ('1', '2'), ('over', 'under')
    if t == 'moneyline' and set(o) == set(two) and z in ('result', 'p1'):
        return {o[k]: ('win', int(k)) if z == 'result' else ('set', 1, int(k)) for k in two}
    if x is None or float(x) * 2 % 1:
        return {}
    x = float(x)
    if t == 'totals-games' and set(o) == set(ou) and z in ('result', 'p1'):
        return {o[k]: ('total' if z == 'result' else 'set1total', k, x) for k in ou}
    if t == 'spreads-games' and set(o) == set(two) and z == 'result':
        return {o['1']: ('hcap', 1, x), o['2']: ('hcap', 2, -x)}   # the line is their first player's; uk_score.py count checks that on Pinnacle's prices
    if t == 'totals-aces' and set(o) == set(ou) and z == 'result':
        return {o[k]: ('aces', k, x) for k in ou}
    if t in ('teamtotals-aces-team1', 'teamtotals-aces-team2') and set(o) == set(ou) and z == 'result':
        return {o[k]: ('ace', int(t[-1]), k, x) for k in ou}
    return {}


def draw(name='uk_said'):
    import numpy as np
    z = np.load(data.HERE / 'past' / (name + '.npz'))
    return {k: z[k] for k in z.files}


def start_of(x):
    return min(_t(x['startTime']), _t(x['trueStartTime']))


def slim(v, x, wanted):
    """Of one reply only what was set before the start, in the markets we price: {firm: {market: {outcome: [[minutes before the start, price or None when taken down], ...] oldest first}}}"""
    s, out = start_of(x), {}
    for b, z in ((v or {}).get('bookmakers') or {}).items():
        for m, w in z['markets'].items():
            if m in wanted:
                for o, y in w['outcomes'].items():
                    e = sorted(((s - _t(e['createdAt'])).total_seconds() / 60, e['price'] if e.get('active') else None) for p in y['players'].values() for e in (p if isinstance(p, list) else [p]) if _t(e['createdAt']) <= s) if y.get('players') else []
                    if e:
                        out.setdefault(b.split('+')[0], {}).setdefault(m, {})[o] = [[round(t, 2), q] for t, q in reversed(e)]
    return out


def fetch(which, minutes, want=WANT, name='uk_said'):
    """name: which list of matches in past/, uk_said (first test) or uk_rest (second). Goes down the draw until `want` matches are in or the time is up. What is in is not asked for again; a match the provider has no prices for is remembered as empty. Free calls only."""
    plan()
    firms, at = CALLS[which], STORE / 'uk'
    at.mkdir(parents=True, exist_ok=True)
    said = draw(name)
    found, why = match(said, list(year().values()))
    print('of the %d drawn:' % len(said['id']), dict(why))
    _, mk = ask('markets', 'markets')
    wanted = {str(m['marketId']) for m in mk if m.get('sportId') == 12 and written(m)}
    todo = list(found.items())[:int(want)]
    done = new = trouble = 0
    until = time.time() + 60 * float(minutes)                       # getting ready does not count
    for i, (x, _) in todo:
        f = at / ('%s_%s.json.gz' % (x['fixtureId'], which))
        if f.exists():
            done += 1
            continue
        if time.time() > until:
            break
        if shutil.disk_usage(at).free < ROOM:
            raise SystemExit('less than %.0f GB free on the disk: stopping; %d in' % (ROOM / 1e9, done))
        st, raw, bad = _fetch('historical-odds', {'fixtureId': x['fixtureId'], 'bookmakers': ','.join(firms)}, _key())
        if st in (401, 402, 403, 429):
            raise SystemExit('refused (%d %s): stopping, not trying again; %d in' % (st, raw[:160].decode('utf-8', 'replace').replace(_key(), 'REMOVED'), done))
        if st not in (200, 404):
            trouble += 1
            if trouble > 5:
                raise SystemExit('five troubles in a row (%s %s): stopping; %d in' % (st, bad, done))
            time.sleep(10)
            continue
        trouble = 0
        v = slim(json.loads(raw), x, wanted) if st == 200 else {}
        part = f.with_suffix('.part')
        part.write_bytes(gzip.compress(json.dumps({'fixture': x['fixtureId'], 'http': st, 'at': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw), 'firms': v}, separators=(',', ':')).encode(), mtime=0))
        part.replace(f)
        done, new = done + 1, new + 1
        if new % 100 == 0:
            print('%s  %d of %d in' % (datetime.now(timezone.utc).strftime('%H:%M'), done, len(todo)), flush=True)
        time.sleep(WAIT['historical-odds'])                          # the provider's limit is 3 s; counted from the end of a reply, as from its start was refused once as too quick
    print('call %s: %d of %d in, %d new; %.0f MB on the disk' % (which, done, len(todo), new, sum(f.stat().st_size for f in at.glob('*.gz')) / 1e6))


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
    fx, by, pick = picked()
    print('finished singles 5-13 October 2026:', {k: len(v) for k, v in by.items()}, '| said to have odds: %d of %d' % (sum(bool(x.get('hasOdds')) for x in fx), len(fx)))
    if not fx:
        raise SystemExit('no match listed: stopping')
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
    {'look': look, 'sharp': sharp, 'list': listing, 'fetch': fetch}[sys.argv[1]](*sys.argv[2:])
