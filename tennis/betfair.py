"""Betfair Exchange, prices only (BETFAIR_RULES.md). It knows five addresses; none of them can touch a bet.

    betfair.py signin | signout | state        for the owner, on their own computer; the password is typed there, used once and kept nowhere"""
import getpass
import gzip
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import timedelta

import feeds

LOGIN = 'https://identitysso.betfair.com/api/'
READ = 'https://api.betfair.com/exchange/betting/rest/v1.0/'
ADDRESSES = {LOGIN + 'login', LOGIN + 'keepAlive', LOGIN + 'logout', READ + 'listMarketCatalogue/', READ + 'listMarketBook/'}
BOX = feeds.LIVE / 'betfair.bin'                                 # the key and the pass, locked for this Windows user
COMMISSION, HOURS, RENEW, SURE = .05, 24, 3600, 181              # of winnings; look ahead; renew the pass this often; a reading this many seconds later was taken after we asked
GONE = ('INVALID_SESSION_INFORMATION', 'NO_SESSION', 'INVALID_APP_KEY', 'NO_APP_KEY', 'ACCESS_DENIED')


class SignIn(Exception):
    """the owner has to sign in again"""


# ---------------------------------------------------------------- the box
def _windows(raw, lock):
    """Windows' own protection (DPAPI): only this Windows user, on this computer, can open it"""
    import ctypes
    from ctypes import wintypes
    if os.name != 'nt':
        raise OSError('only on the owner\'s Windows computer')

    class Blob(ctypes.Structure):
        _fields_ = [('n', wintypes.DWORD), ('p', ctypes.c_void_p)]
    buf, out = ctypes.create_string_buffer(raw, len(raw)), Blob()
    one = Blob(len(raw), ctypes.cast(buf, ctypes.c_void_p))
    f = getattr(ctypes.WinDLL('crypt32', use_last_error=True), 'CryptProtectData' if lock else 'CryptUnprotectData')
    f.argtypes, f.restype = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)], wintypes.BOOL
    if not f(ctypes.byref(one), None, None, None, None, 1, ctypes.byref(out)):
        raise OSError('Windows would not %s the box' % ('lock' if lock else 'open'))
    try:
        return ctypes.string_at(out.p, out.n)
    finally:
        free = ctypes.WinDLL('kernel32').LocalFree
        free.argtypes, free.restype = [ctypes.c_void_p], ctypes.c_void_p
        free(out.p)


def put(x):
    BOX.parent.mkdir(parents=True, exist_ok=True)
    tmp = BOX.with_suffix('.part')
    tmp.write_bytes(_windows(json.dumps(x).encode(), True))
    os.replace(tmp, BOX)


def box():
    return json.loads(_windows(BOX.read_bytes(), False)) if BOX.exists() else None


def state():
    """'never', 'on' or 'sign in again'"""
    try:
        x = box()
    except (OSError, ValueError):
        return 'sign in again'
    return 'never' if x is None else 'on' if x.get('pass') else 'sign in again'


# ---------------------------------------------------------------- asking
def post(url, head, body=b'', name=None):
    """One request to one of the five addresses. A reply about matches and prices is stored before anybody reads it; a reply about the sign-in never is"""
    if url not in ADDRESSES:
        raise ValueError('not one of the five addresses')
    q = urllib.request.Request(url, data=body, method='POST', headers={**feeds.HEAD, 'Accept': 'application/json', **head})
    try:
        with urllib.request.build_opener(feeds.NoRedirect).open(q, timeout=40) as r:
            raw = r.read(feeds.MAX_BYTES)
    except urllib.error.HTTPError as e:
        try:
            raw = e.read(20000)
            raw = gzip.decompress(raw) if raw[:2] == b'\x1f\x8b' else raw
            code = json.loads(raw)['detail']['APINGException']['errorCode']
        except Exception:
            code = 'HTTP_%d' % e.code
        raise (SignIn if code in GONE else RuntimeError)(str(code)[:60]) from None
    raw = gzip.decompress(raw) if raw[:2] == b'\x1f\x8b' else raw
    sha, t = hashlib.sha256(raw).hexdigest(), feeds.now()
    if name:
        d = feeds.LIVE / 'raw' / t.strftime('%Y%m%d')
        d.mkdir(parents=True, exist_ok=True)
        (d / ('%s_%s_%s.json.gz' % (t.strftime('%H%M%S'), name, sha[:12]))).write_bytes(gzip.compress(raw, mtime=0))
    return json.loads(raw), sha, t.isoformat(timespec='seconds')


def renew(x):
    """the pass lasts a day; asked for again once an hour, without the password"""
    if time.time() - x['kept'] > RENEW:
        r = post(LOGIN + 'keepAlive', {'X-Application': x['key'], 'X-Authentication': x['pass']})[0]
        if r.get('status') != 'SUCCESS':
            raise SignIn(str(r.get('error'))[:60])
        x['kept'] = time.time()
        put(x)
    return x


def forget():
    """the pass is of no more use; the key goes with it"""
    put({'pass': None, 'since': feeds.now().isoformat(timespec='seconds')})


def look(x, hours):
    """(the matches with their winner market, their prices)"""
    head, t = {'X-Application': x['key'], 'X-Authentication': x['pass'], 'Content-Type': 'application/json'}, feeds.now()
    utc = lambda z: z.strftime('%Y-%m-%dT%H:%M:%SZ')
    ask = {'filter': {'eventTypeIds': ['2'], 'marketTypeCodes': ['MATCH_ODDS'], 'marketStartTime': {'from': utc(t), 'to': utc(t + timedelta(hours=hours))}}, 'maxResults': '400', 'sort': 'FIRST_TO_START', 'marketProjection': ['COMPETITION', 'EVENT', 'EVENT_TYPE', 'RUNNER_DESCRIPTION', 'MARKET_START_TIME']}
    k = post(READ + 'listMarketCatalogue/', head, json.dumps(ask).encode(), 'betfair_matches')[0]
    if any(m['eventType']['name'] != 'Tennis' for m in k):
        raise RuntimeError('not tennis')
    k = {m['marketId']: m for m in k if len(m.get('runners', [])) == 2 and not any('/' in r['runnerName'] for r in m['runners'])}
    out = []
    for ids in feeds._chunks(list(k), 40):                       # 40 markets at 5 points each is the most one request may ask
        b, sha, seen = post(READ + 'listMarketBook/', head, json.dumps({'marketIds': ids, 'priceProjection': {'priceData': ['EX_BEST_OFFERS'], 'virtualise': True}}).encode(), 'betfair_prices')
        if any(m.get('isMarketDataDelayed') is not True for m in b):
            try:
                post(LOGIN + 'logout', {'X-Application': x['key'], 'X-Authentication': x['pass']})
            finally:
                forget()
            raise SignIn('THAT_WAS_NOT_THE_DELAYED_KEY')
        out += [(k[m['marketId']], m, sha, seen) for m in b]
        time.sleep(.3)
    return out


def prices(hours=HOURS):
    """the best price to back each player, after commission. Only markets that are open and not in play"""
    x = box()
    if not x or not x.get('pass'):
        raise SignIn('NO_PASS')
    try:
        rows = look(renew(x), hours)
    except SignIn:
        forget()
        raise
    out = []
    for k, m, sha, seen in rows:
        if m.get('status') != 'OPEN' or m.get('inplay') is not False:
            continue
        a, b = (r['runnerName'].strip() for r in k['runners'])
        side, comp = {r['selectionId']: i for i, r in enumerate(k['runners'], 1)}, (k.get('competition') or {}).get('name', '')
        for r in m['runners']:
            offers = (r.get('ex') or {}).get('availableToBack') or []
            if r.get('status') == 'ACTIVE' and offers and r['selectionId'] in side:
                o = max(offers, key=lambda z: z['price'])
                out.append(feeds.Quote('betfair', str(k['event']['id']), a, b, k['marketStartTime'], ('win', side[r['selectionId']]), 1 + (o['price'] - 1) * (1 - COMMISSION), o['price'], round(o['size'], 2), feeds._tour(comp), comp, '%s|%s' % (m['marketId'], r['selectionId']), sha, seen, {'delayed': True}))
    return out


# ---------------------------------------------------------------- the desk's side
def sources():
    """every price reader of this round; Betfair among them only while the owner is signed in"""
    return {**feeds.SOURCES, 'betfair': prices} if state() == 'on' else feeds.SOURCES


def beside(m_all, quotes, pair, turn):
    """Betfair's prices, each laid beside a match the other firms gave us, in a place of their own that no other rule looks at. pair: quote -> (pair key, turned) or None"""
    for q in quotes:
        z = pair(q)
        m = m_all.get(z[0]) if z else None
        if m and abs((feeds.when(q.start) - feeds.when(m['start'])).total_seconds()) < 36 * 3600:
            r = q.row()
            r['bet'] = tuple(turn(q.bet) if z[1] else q.bet)
            m.setdefault('delayed', []).append(r)


def taken(book, by_key, now):
    """The second step: what was asked, and is still there in a reading taken after we asked. Counted at the price we asked"""
    had, out = {r['match'] for r in book if r['kind'] in ('bet', 'watch') and r['venue'] == 'betfair'}, []
    for r in book:
        m = by_key.get(r['match']) if r['kind'] == 'asked' and r['match'] not in had else None
        if m is None or feeds.when(m['start']) <= now:
            continue
        q = [q for q in m.get('delayed', []) if tuple(q['bet']) == tuple(r['bet']) and q['odds'] >= r['odds'] - 1e-3 and q['size'] >= 20 and (feeds.when(q['seen']) - feeds.when(r['seen'])).total_seconds() >= SURE]
        if q:
            j = {k: v for k, v in r.items() if k not in ('n', 'kind', 'at', 'prev', 'sha', 'then')}
            out.append((r['then'], {**j, 'start': m['start'], 'stake': int(r['then'] == 'bet'), 'asked': r['n'], 'seen': q[0]['seen'], 'receipt': q[0]['receipt']}))
            had.add(r['match'])
    return out


# ---------------------------------------------------------------- the owner's side
def signin():
    if os.name != 'nt':
        raise SystemExit('Only on the owner\'s Windows computer.')
    print('Betfair, prices only. This program cannot place a bet.\nNothing you type is shown. The password is used once and not kept.\n')
    key = getpass.getpass('Your DELAYED app key: ').strip()
    who = getpass.getpass('Betfair username: ').strip()
    word = getpass.getpass('Betfair password: ')
    code = getpass.getpass('Six-digit code, if you use two-step sign-in (otherwise just Enter): ').strip()
    try:
        r = post(LOGIN + 'login', {'X-Application': key, 'Content-Type': 'application/x-www-form-urlencoded'}, urllib.parse.urlencode({'username': who, 'password': word + code}).encode())[0]
    finally:
        del word, who, code
    if r.get('status') != 'SUCCESS' or not r.get('token'):
        raise SystemExit('Betfair said no: %s' % str(r.get('error') or r.get('status'))[:60])
    put({'key': key, 'pass': r['token'], 'kept': time.time()})
    try:
        q = prices()
    except SignIn as e:
        raise SystemExit('Not signed in: %s' % e)
    print('Signed in. %d matches with prices in the next %d hours. You can close this window.' % (len({x.event for x in q}), HOURS))


def signout():
    x = box()
    if x and x.get('pass'):
        try:
            post(LOGIN + 'logout', {'X-Application': x['key'], 'X-Authentication': x['pass']})
        finally:
            forget()
    BOX.unlink(missing_ok=True)
    print('Signed out. Key and pass are gone from this computer.')


if __name__ == '__main__':
    what = sys.argv[1] if len(sys.argv) > 1 else 'state'
    {'signin': signin, 'signout': signout, 'state': lambda: print(state())}[what]()
