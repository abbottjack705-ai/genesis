"""Live prices from seven public, keyless sources. Read only: nothing here can log in, place, or pay.

Every reply is kept unchanged (compressed) with its SHA-256, so any paper bet can be traced to the bytes it came from.
Each source becomes the same plain row, a Quote: who plays, what the bet is, the price after that venue's fees, the money available.

    pinnacle    the sharpest price; does not take UK customers      evidence
    smarkets    UK exchange, 2% of winnings                         could be taken in the UK
    unibet      UK bookmaker, prices made by Kambi                  could be taken in the UK (UK_RULES.md)
    ladbrokes   UK bookmaker; Coral shows the same prices           could be taken in the UK
    matchbook   UK exchange, 2% of winnings, often empty            could be taken in the UK
    kalshi      US exchange, fee .07 x p x (1-p) a contract         evidence
    polymarket  fee .05 x p x (1-p) a share, from its own reply     evidence

Bets are written from the point of view of the venue's first-listed player (side 1):
    ('win', side)  ('set', n, side)  ('score', sets1, sets2)  ('sets', 'over'|'under', line)  ('sethcap', side, line)
    ('total', 'over'|'under', line)  ('hcap', side, line)  ('player', side, 'over'|'under', line)
    ('set1total', 'over'|'under', line)  ('set1hcap', side, line)  ('nil', 'yes'|'no')  ('odd', 'odd'|'even')"""
import gzip
import hashlib
import json
import re
import time
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

import data

LIVE = data.STORE / 'live'
HEAD = {'User-Agent': 'private-research/1', 'Accept-Encoding': 'gzip'}
UK = {'smarkets', 'unibet', 'ladbrokes', 'matchbook'}
MAX_BYTES = 40_000_000
PIN = 'https://guest.api.arcadia.pinnacle.com/0.1/sports/33/'
SMK = 'https://api.smarkets.com/v3/'
KAL = 'https://api.elections.kalshi.com/trade-api/v2/markets?limit=1000&status=open&series_ticker='
POL = 'https://gamma-api.polymarket.com/events?tag_slug=tennis&closed=false&limit=100&order=startTime&ascending=true&offset=%d&start_time_min=%s'
SERIES = {'KXATPMATCH': 'atp', 'KXWTAMATCH': 'wta', 'KXUNITEDCUPMATCH': '', 'KXATPCHALLENGERMATCH': 'atp', 'KXWTACHALLENGERMATCH': 'wta', 'KXITFMATCH': 'atp', 'KXITFWMATCH': 'wta', 'KXSIXKINGSMATCH': 'atp', 'KXTENNISEXHIBITION': '',
          'KXATPSETWINNER': 'atp', 'KXWTASETWINNER': 'wta', 'KXATPCHALLENGERSETWINNER': 'atp', 'KXATPGTOTAL': 'atp', 'KXWTAGTOTAL': 'wta', 'KXATPGSPREAD': 'atp', 'KXATPEXACTMATCH': 'atp'}


def now():
    return datetime.now(timezone.utc)


def when(s):
    return datetime.fromisoformat(re.sub(r'\+00$', '+00:00', str(s).strip().replace('Z', '+00:00').replace(' ', 'T', 1)))


@dataclass
class Quote:
    venue: str
    event: str                   # the venue's own number for the match
    a: str                       # first-listed player
    b: str
    start: str
    bet: tuple
    odds: float                  # decimal, after fees
    raw: float                   # decimal, as shown
    size: float                  # most that could be staked at this price, in the venue's money
    tour: str = ''
    comp: str = ''               # competition text, as the venue writes it
    ref: str = ''                # the venue's number for this exact bet
    receipt: str = ''            # SHA-256 of the reply
    seen: str = ''
    info: dict = field(default_factory=dict)

    def row(q):
        return asdict(q)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def ask(url, name, tries=2):
    """One polite request. The bytes are stored before anybody reads them."""
    for n in range(tries):
        try:
            with urllib.request.build_opener(NoRedirect).open(urllib.request.Request(url, headers=HEAD), timeout=40) as r:
                raw = r.read(MAX_BYTES)
                raw = gzip.decompress(raw) if raw[:2] == b'\x1f\x8b' else raw
            break
        except urllib.error.HTTPError as e:
            if e.code != 429 or n + 1 == tries:
                raise
            time.sleep(6)
    sha, t = hashlib.sha256(raw).hexdigest(), now()
    d = LIVE / 'raw' / t.strftime('%Y%m%d')
    d.mkdir(parents=True, exist_ok=True)
    p = d / ('%s_%s_%s.json.gz' % (t.strftime('%H%M%S'), name, sha[:12]))
    if not p.exists():
        p.write_bytes(gzip.compress(raw, mtime=0))
    return json.loads(raw), sha, t.isoformat(timespec='seconds')


def american(x):
    return 1 + (x / 100 if x > 0 else 100 / -x)


# ---------------------------------------------------------------- Pinnacle
def pinnacle():
    m, _, _ = ask(PIN + 'matchups?withSpecials=false&brandId=0', 'pinnacle_matchups')
    s, sha, seen = ask(PIN + 'markets/straight?primaryOnly=false&withSpecials=false', 'pinnacle_prices')
    info = {x['id']: x for x in m}
    out = []
    for k in s:
        x = info.get(k['matchupId'])
        if x is None or k.get('status') != 'open' or x.get('isLive') or x.get('type') != 'matchup':
            continue
        name = {p['alignment']: re.sub(r'\s*\((Games|Sets)\)\s*$', '', p['name']) for p in x['participants']}
        if set(name) != {'home', 'away'} or '/' in name['home'] or 'Tie Winner' in x['league']['name']:
            continue
        games, lim = x.get('units') == 'Games', max([l['amount'] for l in k.get('limits', []) if l.get('type') == 'maxRiskStake'] or [0])
        for p in k['prices']:
            side, line = {'home': 1, 'away': 2}.get(p.get('designation')), p.get('points')
            key = (k['type'], k['period'], games)
            ou = p.get('designation')
            bet = {('moneyline', 0, False): ('win', side), ('moneyline', 1, False): ('set', 1, side), ('spread', 0, True): ('hcap', side, line), ('total', 0, True): ('total', ou, line),
                   ('spread', 0, False): ('sethcap', side, line), ('total', 0, False): ('sets', ou, line), ('spread', 1, True): ('set1hcap', side, line), ('total', 1, True): ('set1total', ou, line),
                   ('spread', 1, False): ('set1hcap', side, line), ('total', 1, False): ('set1total', ou, line),
                   ('team_total', 0, True): ('player', {'home': 1, 'away': 2}.get(k.get('side')), ou, line)}.get(key)
            if bet is None or None in bet:
                continue
            o = american(p['price'])
            out.append(Quote('pinnacle', str(x.get('parentId') or x['id']), name['home'], name['away'], x['startTime'], bet, o, o, lim, 'wta' if 'Women' in x['league']['name'] or 'WTA' in x['league']['name'] else 'atp',
                             x['league']['name'], '%s|%s|%s' % (k['matchupId'], k['key'], ou), sha, seen, {'alt': bool(k.get('isAlternate')), 'best_of': x.get('bestOfX') if not games else None}))
    return out


# ---------------------------------------------------------------- Smarkets
def _chunks(x, n):
    return [x[i:i + n] for i in range(0, len(x), n)]


def smarkets(hours=96, commission=.02):
    e, _, _ = ask(SMK + 'events/?type_domain=tennis&state=upcoming&type_scope=single_event&limit=100&sort=start_datetime,id', 'smarkets_events')
    ev = {x['id']: x for x in e['events'] if ' vs ' in x['name'] and '/' not in x['name'] and (when(x['start_datetime']) - now()).total_seconds() < hours * 3600}
    out, bets, market = [], {}, {}
    for ids in _chunks(list(ev), 20):
        for k in ask(SMK + 'events/%s/markets/' % ','.join(ids), 'smarkets_markets')[0]['markets']:
            if k['state'] == 'open':
                market[k['id']] = k
        time.sleep(.3)
    for ids in _chunks(list(market), 40):
        for c in ask(SMK + 'markets/%s/contracts/' % ','.join(ids), 'smarkets_contracts')[0]['contracts']:
            b = _smk_bet(market[c['market_id']], c)
            if b:
                bets[c['id']] = (c, b)
        time.sleep(.3)
    for ids in _chunks(list(market), 40):
        q, sha, seen = ask(SMK + 'markets/%s/quotes/' % ','.join(ids), 'smarkets_quotes')
        for cid, book in q.items():
            if cid not in bets:
                continue
            c, bet = bets[cid]
            k = market[c['market_id']]
            x = ev[k['event_id']]
            a, b = x['name'].split(' vs ', 1)
            slug = x['full_slug'].split('/')
            comp = ' '.join(slug[3:5]).replace('-', ' ')
            tour = 'wta' if re.search(r'\b(women|wta|ladies)\b', comp) else 'atp' if re.search(r'\b(men|atp)\b', comp) else ''
            add = lambda bet, price, qty, ref: out.append(Quote('smarkets', x['id'], a.strip(), b.strip(), x['start_datetime'], bet, 1 + (1e4 / price - 1) * (1 - commission), 1e4 / price, round(qty * price / 1e8, 2), tour, comp, ref, sha, seen))
            if book['offers']:
                f = min(book['offers'], key=lambda z: z['price'])
                add(bet, f['price'], f['quantity'], cid + '|buy')
            against = _other(bet)
            if book['bids'] and against:                        # betting against a two-way contract is the same as backing the other side
                f = max(book['bids'], key=lambda z: z['price'])
                add(against, 10000 - f['price'], f['quantity'], cid + '|sell')
        time.sleep(.3)
    return out


def _other(bet):
    turn = {'over': 'under', 'under': 'over', 'yes': 'no', 'no': 'yes', 'odd': 'even', 'even': 'odd'}
    if bet[0] in ('win', 'set'):
        return (*bet[:-1], 3 - bet[-1])
    if bet[0] in ('total', 'sets', 'set1total'):
        return (bet[0], turn[bet[1]], bet[2])
    if bet[0] in ('hcap', 'sethcap', 'set1hcap'):
        return (bet[0], 3 - bet[1], -bet[2])
    if bet[0] == 'player':
        return (bet[0], bet[1], turn[bet[2]], bet[3])
    if bet[0] in ('nil', 'odd'):
        return (bet[0], turn[bet[1]])
    return None                                                 # exact scores have no single opposite


def _smk_bet(k, c):
    t, ct = k['market_type'], c['contract_type']
    n, p, cn = t['name'], t.get('param'), ct['name']
    side = {'PLAYER_A': 1, 'PLAYER_B': 2}.get(cn) or (1 if cn.startswith('PLAYER_A') else 2 if cn.startswith('PLAYER_B') else None)
    num = lambda s: float(re.findall(r'[-+]?\d+(?:\.\d+)?', str(s))[-1])
    try:
        if n == 'WINNER_2_WAY' and side:
            return ('win', side)
        if n == 'WINNER_SET' and side:
            return ('set', int(p), side)
        if n == 'CORRECT_SCORE' and ct.get('param'):
            return ('score', *(int(z) for z in ct['param'].split('-')))
        ou = 'over' if 'OVER' in cn else 'under' if 'UNDER' in cn else None
        if n in ('GAMES_OVER_UNDER', 'TOTAL_GAMES') and ou:
            return ('total', ou, num(p or ct.get('param') or c['name']))
        if n in ('PLAYER_A_TOTAL_GAMES', 'PLAYER_B_TOTAL_GAMES') and ou:
            return ('player', 1 if '_A_' in n else 2, ou, num(p or ct.get('param') or c['name']))
        if n in ('HANDICAP', 'GAMES_HANDICAP', 'SETS_HANDICAP') and side:
            return ('sethcap' if n[0] == 'S' else 'hcap', side, num(c['name']))   # the contract's own name carries its own sign
        if n == 'ODD_EVEN' and cn in ('ODD', 'EVEN'):
            return ('odd', cn.lower())
        if n == 'ANY_SET_TO_NIL' and cn in ('YES', 'NO'):
            return ('nil', cn.lower())
    except (ValueError, IndexError, TypeError):
        pass
    return None


# ---------------------------------------------------------------- Kalshi
def kalshi():
    out, bad = [], 0
    for ser, tour in SERIES.items():
        time.sleep(1.2)
        try:
            m, sha, seen = ask(KAL + ser, 'kalshi_' + ser)
        except urllib.error.HTTPError as e:                      # one kind of market missing is not a reason to lose the rest
            bad += e.code != 404
            if bad > 4:
                raise
            continue
        for k in m.get('markets') or []:
            f = re.search(r'the (.+?) vs\.? (.+?) (?:professional|match|tennis|:|:?\s*[Ss]et)', k.get('rules_primary', ''))
            if not f or k.get('status') != 'active' or '/' in f[1]:
                continue
            a, b = f[1].strip(), f[2].strip()
            who = data.name_key(k.get('yes_sub_title', ''))
            side = 1 if who == data.name_key(a) else 2 if who == data.name_key(b) else None
            comp = re.search(r'\b(20\d\d) (.+?)(?:,| then|, then)', k['rules_primary'])
            bet = None
            if 'SETWINNER' in ser and side:
                n = re.search(r'set (\d)|(first|second|third)', k['rules_primary'].lower())
                bet = ('set', int(n[1]) if n and n[1] else {'first': 1, 'second': 2, 'third': 3}[n[2]], side) if n else None
            elif 'GTOTAL' in ser and k.get('floor_strike') is not None:
                bet = ('total', 'over', float(k['floor_strike']))
            elif ser.endswith('MATCH') and 'EXACT' not in ser and side or ser == 'KXTENNISEXHIBITION' and side:
                bet = ('win', side)
            if bet is None:
                continue
            for b2, price, size in ((bet, k.get('yes_ask_dollars'), k.get('yes_ask_size_fp')), (_other(bet), k.get('no_ask_dollars'), k.get('yes_bid_size_fp'))):
                p = float(price or 0)
                if .01 <= p <= .99:
                    out.append(Quote('kalshi', k['event_ticker'].split('-', 1)[1], a, b, k.get('occurrence_datetime') or k['expected_expiration_time'], b2, 1 / (p + .07 * p * (1 - p)), 1 / p, round(float(size or 0) * p, 2), tour, comp[2] if comp else '',
                                     k['ticker'] + ('|yes' if b2 == bet else '|no'), sha, seen))
    return out


# ---------------------------------------------------------------- Polymarket
def polymarket(hours=96, pages=4):
    out = []
    for page in range(pages):
        e, sha, seen = ask(POL % (100 * page, now().strftime('%Y-%m-%dT%H:%M:%SZ')), 'polymarket_%d' % page)
        for x in e:
            if not x.get('gameId') or not x.get('startTime') or not (0 < (when(x['startTime']) - now()).total_seconds() < hours * 3600):
                continue
            t = re.sub(r'^[^:]+:\s*', '', x['title'])
            if '/' in t or not re.search(r'\bvs\.? ', t):
                continue
            a, b = re.split(r'\s+vs\.?\s+', t, maxsplit=1)
            comp = (re.search(r' in the (.+?), originally', x.get('description', '')) or [0, x['title'].split(':')[0]])[1]
            ser = x.get('seriesSlug') or ''
            for k in x['markets']:
                if k.get('closed') or not k.get('acceptingOrders') or k.get('bestAsk') is None or k.get('bestBid') is None:
                    continue
                o, line, kind = json.loads(k['outcomes']), k.get('line'), str(k.get('sportsMarketType'))
                side = {data.name_key(a): 1, data.name_key(b): 2}.get(data.name_key(o[0]))
                if kind == 'moneyline' and side is None and len(o) == 2:
                    side = 1 if data.name_key(o[0]).split()[-1:] == data.name_key(a).split()[-1:] else None
                bet = ('win', side) if kind == 'moneyline' and side else ('set', 1, side) if kind == 'tennis_first_set_winner' and side else ('total', o[0].lower().split()[0], float(line)) if kind == 'tennis_match_totals' and line and o[0].lower()[:4] in ('over', 'unde') \
                    else ('sets', o[0].lower().split()[0], float(line)) if kind == 'tennis_set_totals' and line and o[0].lower()[:4] in ('over', 'unde') else ('set1total', o[0].lower().split()[0], float(line)) if kind == 'tennis_first_set_totals' and line and o[0].lower()[:4] in ('over', 'unde') else None
                if bet is None:
                    continue
                rate = float((k.get('feeSchedule') or {}).get('rate', .05)) if k.get('feesEnabled') else 0.
                for b2, p in ((bet, float(k['bestAsk'])), (_other(bet), 1 - float(k['bestBid']))):
                    if .01 <= p <= .99:
                        out.append(Quote('polymarket', str(x['id']), a.strip(), b.strip(), x['startTime'], b2, 1 / (p + rate * p * (1 - p)), 1 / p, float(k.get('liquidityNum') or 0) * .05, 'wta' if ser.startswith('wta') else 'atp' if ser.startswith('atp') else '', comp,
                                         str(k['id']) + ('|0' if b2 == bet else '|1'), sha, seen, {'size_is_a_guess': True, 'kind': kind}))
        if len(e) < 100:
            break
        time.sleep(.5)
    return out


# ---------------------------------------------------------------- UK bookmakers: Unibet (prices made by Kambi), Ladbrokes (Coral shows the same), and Matchbook, an exchange
UNI = 'https://eu-offering-api.kambicdn.com/offering/v2018/ubuk/'
UNQ = '.json?lang=en_GB&market=GB&client_id=2&channel_id=1&ncid=1'
LAD = 'https://ss-aka-ori.ladbrokes.com/openbet-ssviewer/Drilldown/2.31/EventToOutcomeForClass/266?translationLang=en&responseFormat=json&simpleFilter=event.isStarted:isFalse&simpleFilter=market.isActive:isTrue'
MBK = 'https://api.matchbook.com/edge/rest/events?sport-ids=9&per-page=50&offset=%d&include-prices=true&states=open&odds-type=DECIMAL&exchange-type=back-lay&currency=GBP&price-depth=1'
NO_SIZE = 100.                                                  # a bookmaker does not say how much it would take


def _tour(s):
    s = s.lower()
    return 'wta' if re.search(r'\b(women|womens|wta|ladies)\b', s) else 'atp' if re.search(r'\b(men|mens|atp|challenger)\b', s) else ''


def _soon(start, hours):
    return 0 < (when(start) - now()).total_seconds() < hours * 3600


def _uni_bet(o, z, a, b):
    """o: one Unibet market, z: one side of it -> our words for the bet, or None"""
    k, side, ou = o['criterion'].get('englishLabel') or '', {'OT_ONE': 1, 'OT_TWO': 2}.get(z.get('type')), {'OT_OVER': 'over', 'OT_UNDER': 'under'}.get(z.get('type'))
    line = z['line'] / 1000 if isinstance(z.get('line'), int) else None
    if side and z.get('participant') not in (None, (a, b)[side - 1]):
        return None
    if k == 'Match Odds' and side:
        return ('win', side)
    if re.fullmatch(r'Set [1-5]', k) and side:
        return ('set', int(k[-1]), side)
    if k == 'Set Betting' and str(z.get('homeScore', '')).isdigit() and str(z.get('awayScore', '')).isdigit():
        return ('score', int(z['homeScore']), int(z['awayScore']))
    if line is None:
        return None
    if k in ('Game Handicap', 'Set Handicap') and side:
        return ('hcap' if k[0] == 'G' else 'sethcap', side, line)
    if k in ('Total Games', 'Total Sets', 'Total Games - Set 1') and ou:
        return ({'Total Games': 'total', 'Total Sets': 'sets'}.get(k, 'set1total'), ou, line)
    if k.startswith('Total games won by ') and ou and k[19:] in (a, b) and a != b:
        return ('player', 1 if k[19:] == a else 2, ou, line)
    return None


def unibet(hours=96):
    e, _, _ = ask(UNI + 'listView/tennis' + UNQ + '&useCombined=true', 'unibet_events')
    ids = [str(x['event']['id']) for x in e['events'] if x['event'].get('state') == 'NOT_STARTED' and x['event'].get('homeName') and x['event'].get('awayName') and '/' not in x['event']['name'] and _soon(x['event']['start'], hours)]
    out = []
    for some in _chunks(ids, 20):
        time.sleep(1)
        r, sha, seen = ask(UNI + 'betoffer/event/%s' % ','.join(some) + UNQ + '&includeParticipants=true', 'unibet_prices')
        ev = {x['id']: x for x in r['events'] if x.get('state') == 'NOT_STARTED'}
        for o in r['betOffers']:
            x = ev.get(o['eventId'])
            if x is None or o.get('suspended'):
                continue
            a, b, comp = x['homeName'], x['awayName'], ' '.join(p.get('englishName') or p['name'] for p in x.get('path', [])[1:])
            for z in o['outcomes']:
                bet = _uni_bet(o, z, a, b) if z.get('status') == 'OPEN' and isinstance(z.get('odds'), int) and z['odds'] > 1000 else None
                if bet:
                    out.append(Quote('unibet', str(x['id']), a.strip(), b.strip(), x['start'], bet, z['odds'] / 1000, z['odds'] / 1000, NO_SIZE, _tour(comp), comp, '%s|%s' % (o['id'], z['id']), sha, seen, {'size_is_a_guess': True}))
    return out


def _lad_bet(k, o, p, a, b):
    """k: one Ladbrokes market, o: one side of it, p: its price -> our words for the bet, or None"""
    t, n, minor = k.get('templateMarketName'), o['name'].strip(), o.get('outcomeMeaningMinorCode')
    side = {a: 1, b: 2}.get(n) if a != b else None
    if side and minor in ('H', 'A') and side != {'H': 1, 'A': 2}[minor]:
        return None                                             # the name and the code disagree: left alone
    ou = {'Over': 'over', 'Under': 'under'}.get(n)
    line = re.fullmatch(r'([-+]?\d+(?:\.\d+)?),?', str(p.get('handicapValueDec', '')))
    line = float(line[1]) if line else None
    nth = re.match(r'Set (\d)\b', k.get('name', ''))
    if t == 'Match Betting' and side:
        return ('win', side)
    if t == 'Current Set Winner' and side and nth:
        return ('set', int(nth[1]), side)
    if t == 'Correct score' and k.get('name') == 'Set Betting' and re.fullmatch(r'\d,\d,?', o.get('outcomeMeaningScores') or ''):
        return ('score', *(int(z) for z in o['outcomeMeaningScores'].strip(',').split(',')))
    if t == 'Total Sets' and n in ('2 Sets', '3 Sets') and {z['outcome']['name'].strip() for z in k['children'] if 'outcome' in z} == {'2 Sets', '3 Sets'}:
        return ('sets', 'under' if n[0] == '2' else 'over', 2.5)
    if line is None:
        return None
    if t in ('Games Handicap', 'Set Handicap') and side:
        return ('hcap' if t[0] == 'G' else 'sethcap', side, line)
    if t == 'Games Total' and ou:
        return ('total', ou, line)
    if t == 'Set 1 Games Total' and ou:
        return ('set1total', ou, line)
    if t in ('Player 1 Total Games', 'Player 2 Total Games') and ou:
        return ('player', int(t[7]), ou, line)
    return None


def ladbrokes(hours=96):
    r, sha, seen = ask(LAD, 'ladbrokes')
    out = []
    for x in (c['event'] for c in r['SSResponse']['children'] if 'event' in c):
        if x.get('eventSortCode') != 'MTCH' or x['name'].count(' v ') != 1 or '/' in x['name'] or x.get('eventStatusCode') != 'A' or not _soon(x['startTime'], hours):
            continue
        a, b = (z.strip() for z in x['name'].split(' v '))
        comp = x.get('typeName', '')
        for k in (c['market'] for c in x.get('children', []) if 'market' in c):
            if k.get('marketStatusCode') != 'A':
                continue
            for o in (c['outcome'] for c in k.get('children', []) if 'outcome' in c):
                p = next((c['price'] for c in o.get('children', []) if 'price' in c and c['price'].get('priceType') == 'LP'), None)
                bet = _lad_bet(k, o, p, a, b) if p and o.get('outcomeStatusCode') == 'A' and float(p['priceDec']) > 1 else None
                if bet:
                    odds = 1 + int(p['priceNum']) / int(p['priceDen'])      # the fraction is the real price; the decimal beside it is rounded
                    out.append(Quote('ladbrokes', x['id'], a, b, x['startTime'], bet, odds, odds, NO_SIZE, _tour(comp), comp, '%s|%s' % (k['id'], o['id']), sha, seen, {'size_is_a_guess': True}))
    return out


def matchbook(hours=96, commission=.02):
    out, at, total = [], 0, 1
    while at < min(total, 200):
        r, sha, seen = ask(MBK % at, 'matchbook')
        total, at = r['total'], at + 50
        for x in r['events']:
            if x['name'].count(' vs ') != 1 or '/' in x['name'] or x.get('in-running-flag') or not _soon(x['start'], hours):
                continue
            a, b = (z.strip() for z in x['name'].split(' vs '))
            comp = ' '.join(t['name'] for t in x.get('meta-tags', []) if t.get('type') == 'COMPETITION')
            for k in x['markets']:
                if k.get('status') != 'open' or k.get('in-running-flag'):
                    continue
                for u in k['runners']:
                    n, line = u['name'].strip(), u.get('handicap')
                    bet = ('win', {a: 1, b: 2}[n]) if k['market-type'] == 'money_line' and n in (a, b) and a != b else \
                        ('total', n.split()[0].lower(), float(line)) if k['market-type'] == 'total' and line and line > 12 and n.split()[0] in ('OVER', 'UNDER') else None
                    if bet is None or u.get('status') != 'open':
                        continue
                    for p in u['prices']:
                        o, qty = p['odds'], p['available-amount']
                        if p['side'] == 'back':
                            out.append(Quote('matchbook', str(x['id']), a, b, x['start'], bet, 1 + (o - 1) * (1 - commission), o, round(qty, 2), _tour(comp), comp, '%s|buy' % u['id'], sha, seen))
                        elif o > 1.001:                         # laying one side is backing the other
                            o2 = o / (o - 1)
                            out.append(Quote('matchbook', str(x['id']), a, b, x['start'], _other(bet), 1 + (o2 - 1) * (1 - commission), o2, round(qty * (o - 1), 2), _tour(comp), comp, '%s|sell' % u['id'], sha, seen))
        time.sleep(.5)
    return out


SOURCES = {'pinnacle': pinnacle, 'smarkets': smarkets, 'kalshi': kalshi, 'polymarket': polymarket, 'unibet': unibet, 'ladbrokes': ladbrokes, 'matchbook': matchbook}


def capture(names=SOURCES):
    """Everything on offer now. One source failing never stops the others; the failure is reported."""
    from concurrent.futures import ThreadPoolExecutor
    out, failed = [], {}
    with ThreadPoolExecutor(len(names)) as pool:
        jobs = {n: pool.submit(SOURCES[n]) for n in names}
        for n, j in jobs.items():
            try:
                out += j.result()
            except Exception as e:
                failed[n] = repr(e)[:200]
    return out, failed


if __name__ == '__main__':
    from collections import Counter
    t = time.time()
    q, bad = capture()
    print(len(q), 'prices, %.0f s' % (time.time() - t), 'failed:', bad)
    for v in SOURCES:
        z = [x for x in q if x.venue == v]
        print(v, len({x.event for x in z}), 'matches', dict(Counter(x.bet[0] for x in z)))
        if z:
            print('   ', z[0])
