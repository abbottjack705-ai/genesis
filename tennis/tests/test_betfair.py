"""Betfair, prices only: that it can never touch a bet, that nothing the owner types is kept, and that an old price cannot flatter the record. Nobody is asked here"""
import io
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import betfair
import decide
import desk
import feeds
import late
import price
import proof

T = datetime(2027, 1, 5, 10, tzinfo=timezone.utc)
at = lambda m, s=0: (T + timedelta(minutes=m, seconds=s)).isoformat(timespec='seconds')


@pytest.fixture
def box(tmp_path, monkeypatch):
    monkeypatch.setattr(betfair, 'BOX', tmp_path / 'betfair.bin')
    monkeypatch.setattr(feeds, 'LIVE', tmp_path)
    monkeypatch.setattr(betfair, '_windows', lambda raw, lock: bytes(b ^ 90 for b in raw))
    monkeypatch.setattr(betfair.time, 'sleep', lambda s: None)
    return tmp_path


def market(i, a, b, back=(1.9, 2.1), **k):
    c = {'marketId': '1.%d' % i, 'marketStartTime': at(60), 'eventType': {'name': 'Tennis'}, 'event': {'id': str(i)}, 'competition': {'name': 'WTA Auckland'}, 'runners': [{'selectionId': 10 * i + 1, 'runnerName': a}, {'selectionId': 10 * i + 2, 'runnerName': b}]}
    m = {'marketId': '1.%d' % i, 'isMarketDataDelayed': True, 'status': 'OPEN', 'inplay': False, 'runners': [{'selectionId': 10 * i + s, 'status': 'ACTIVE', 'ex': {'availableToBack': [{'price': o, 'size': 50.}, {'price': o - .02, 'size': 900.}] if o else []}} for s, o in zip((2, 1), back[::-1])], **k}
    return c, m


def betting(monkeypatch, ms, login=None, keep='SUCCESS'):
    asked = []

    def post(url, head, body=b'', name=None):
        assert url in betfair.ADDRESSES
        asked.append((url.rstrip('/').rsplit('/', 1)[1], head, body))
        w = asked[-1][0]
        r = {'login': login or {'status': 'SUCCESS', 'token': 'PASS'}, 'keepAlive': {'status': keep, 'error': 'NO_SESSION'}, 'logout': {'status': 'SUCCESS'}, 'listMarketCatalogue': [c for c, _ in ms]}.get(w) or [m for _, m in ms if m['marketId'] in json.loads(body)['marketIds']]
        return r, 'sha', at(0)
    monkeypatch.setattr(betfair, 'post', post)
    return asked


def test_it_cannot_touch_a_bet():
    t = Path(betfair.__file__).read_text(encoding='utf-8')
    assert not re.search(r'(place|cancel|replace|update)\s*_?orders|SportsAPING|listCurrentOrders|account/', t, re.I)
    assert {a.rstrip('/').rsplit('/', 1)[1] for a in betfair.ADDRESSES} == {'login', 'keepAlive', 'logout', 'listMarketCatalogue', 'listMarketBook'} and t.count('urllib.request.Request(') == 1
    for u in (betfair.READ + 'placeOrders/', betfair.READ, 'http://identitysso.betfair.com/api/login', betfair.READ + 'listMarketBook/../placeOrders/'):
        with pytest.raises(ValueError):
            betfair.post(u, {})


def test_prices(box, monkeypatch):
    betfair.put({'key': 'K', 'pass': 'P', 'kept': time.time()})
    ms = [market(1, 'Ann Bee', 'Cat Dee'), market(2, 'X/Y', 'Z/W'), market(3, 'In Play', 'No Go', inplay=True), market(4, 'Not Open', 'No Go', status='SUSPENDED'), market(5, 'Half', 'Empty', back=(1.5, 0))]
    asked = betting(monkeypatch, ms)
    q = betfair.prices()
    assert [(x.a, x.bet, x.raw, x.size) for x in q] == [('Ann Bee', ('win', 2), 2.1, 50.), ('Ann Bee', ('win', 1), 1.9, 50.), ('Half', ('win', 1), 1.5, 50.)]
    assert abs(q[1].odds - 1.855) < 1e-9 and q[0].tour == 'wta' and q[0].info['delayed'] and [a[0] for a in asked] == ['listMarketCatalogue', 'listMarketBook']
    assert not any('P' == v or 'K' == v for x in q for v in x.row().values())
    many = [market(i, 'A %d' % i, 'B %d' % i) for i in range(1, 96)]
    asked = betting(monkeypatch, many)
    betfair.prices()
    assert [len(json.loads(b)['marketIds']) for w, _, b in asked if w == 'listMarketBook'] == [40, 40, 15]


def test_a_live_key_is_refused_and_forgotten(box, monkeypatch):
    betfair.put({'key': 'K', 'pass': 'P', 'kept': time.time()})
    asked = betting(monkeypatch, [market(1, 'Ann Bee', 'Cat Dee', isMarketDataDelayed=False)])
    with pytest.raises(betfair.SignIn, match='NOT_THE_DELAYED'):
        betfair.prices()
    assert asked[-1][0] == 'logout' and betfair.state() == 'sign in again' and betfair.box()['pass'] is None and 'key' not in betfair.box()


def test_the_pass_is_renewed_and_runs_out(box, monkeypatch):
    assert betfair.state() == 'never' and betfair.sources() is feeds.SOURCES
    betfair.put({'key': 'K', 'pass': 'P', 'kept': time.time() - 4000})
    asked = betting(monkeypatch, [])
    assert betfair.state() == 'on' and set(betfair.sources()) == set(feeds.SOURCES) | {'betfair'} and 'betfair' not in feeds.SOURCES
    betfair.prices(), betfair.prices()
    assert [a[0] for a in asked] == ['keepAlive', 'listMarketCatalogue', 'listMarketCatalogue']
    betfair.put({'key': 'K', 'pass': 'P', 'kept': 0})
    betting(monkeypatch, [], keep='FAIL')
    with pytest.raises(betfair.SignIn):
        betfair.prices()
    assert betfair.state() == 'sign in again' and betfair.sources() is feeds.SOURCES
    betfair.BOX.write_bytes(b'rubbish')
    assert betfair.state() == 'sign in again'


def test_nothing_typed_is_kept_or_shown(box, monkeypatch, capsys):
    typed = iter(['the-key', 'the-name', 'the-word', '123456'])
    monkeypatch.setattr(betfair.getpass, 'getpass', lambda q: next(typed))
    monkeypatch.setattr(betfair.os, 'name', 'nt')
    asked = betting(monkeypatch, [market(1, 'Ann Bee', 'Cat Dee')])
    betfair.signin()
    monkeypatch.undo()
    raw = b''.join(p.read_bytes() for p in box.rglob('*') if p.is_file())
    x, seen = json.loads(bytes(b ^ 90 for b in (box / 'betfair.bin').read_bytes())), capsys.readouterr().out
    assert asked[0][2] == b'username=the-name&password=the-word123456' and x['key'] == 'the-key' and x['pass'] == 'PASS' and set(x) == {'key', 'pass', 'kept'}
    for w in ('the-name', 'the-word', '123456', 'the-key', 'PASS'):
        assert w not in seen and w.encode() not in raw
    assert '1 matches' in seen


def test_a_refusal_says_only_its_code(box, monkeypatch):
    def reply(code, body):
        class O:
            def open(self, q, timeout):
                raise betfair.urllib.error.HTTPError(q.full_url, code, 'x', {}, io.BytesIO(body))
        monkeypatch.setattr(betfair.urllib.request, 'build_opener', lambda *a: O())
    reply(400, json.dumps({'detail': {'APINGException': {'errorCode': 'INVALID_SESSION_INFORMATION', 'errorDetails': 'secret'}}}).encode())
    with pytest.raises(betfair.SignIn, match='^INVALID_SESSION_INFORMATION$'):
        betfair.post(betfair.READ + 'listMarketBook/', {'X-Authentication': 'secret'})
    reply(503, b'<html>')
    with pytest.raises(RuntimeError, match='^HTTP_503$'):
        betfair.post(betfair.READ + 'listMarketBook/', {})


@pytest.mark.skipif(os.name != 'nt', reason='Windows only')
def test_windows_locks_the_box():
    z = betfair._windows(b'invented words', True)
    assert b'invented' not in z and betfair._windows(z, False) == b'invented words'


def quote(odds, seen, side=1, size=50., a='Ann Bee', b='Cat Dee', start=60):
    return feeds.Quote('betfair', '1', a, b, at(start), ('win', side), odds, odds, size, 'wta', '', 'r', 'sha', seen, {'delayed': True})


def test_late_prices_stay_apart():
    m = {'wta:1:2': {'start': at(60), 'quotes': [], 'starts': {'pinnacle': at(60)}}}
    turn = lambda b: price.mirror(b)
    betfair.beside(m, [quote(1.9, at(0)), quote(2.5, at(0), a='Else', b='Who')], lambda q: ('wta:1:2', True) if q.a == 'Ann Bee' else ('wta:8:9', False), turn)
    assert [q['bet'] for q in m['wta:1:2']['delayed']] == [('win', 2)] and m['wta:1:2']['quotes'] == [] and list(m) == ['wta:1:2']
    m = {'wta:1:2': {'start': at(60 * 60)}}
    betfair.beside(m, [quote(1.9, at(0))], lambda q: ('wta:1:2', False), turn)
    assert 'delayed' not in m['wta:1:2']


def test_a_bet_counts_only_when_it_was_really_there():
    ask = {'n': 7, 'kind': 'asked', 'at': at(0), 'prev': 'p', 'sha': 's', 'match': 'm', 'names': ['A', 'B'], 'start': at(28), 'bet': ['win', 1], 'odds': 1.9, 'venue': 'betfair', 'rule': 'LATE', 'edge': .05, 'then': 'bet', 'stake': 0, 'seen': at(0), 'receipt': 'old'}
    see = lambda book=(ask,), now=T + timedelta(minutes=4), start=28, **k: betfair.taken(list(book), {'m': {'start': at(start), 'delayed': [dict(quote(**{'odds': 1.9, 'seen': at(4), **k}).row(), bet=('win', k.get('side', 1)))]}}, now)
    (kind, r), = see(odds=2.2)
    assert kind == 'bet' and r['odds'] == 1.9 and r['stake'] == 1 and r['asked'] == 7 and r['seen'] == at(4) and r['receipt'] == 'sha' and not {'n', 'at', 'prev', 'sha', 'then', 'kind'} & set(r)
    assert see(odds=1.89) == [] and see(size=19.) == [] and see(side=2) == [] and see(seen=at(3, 0)) == [] and see(seen=at(3, 1)) and see(start=4) == []
    assert see(book=(ask, {'kind': 'bet', 'venue': 'betfair', 'match': 'm'})) == [] and betfair.taken([ask], {}, T) == [] and see(book=(dict(ask, then='watch'),))[0][1]['stake'] == 0
    assert desk.in_time([('asked', {'start': at(28), 'seen': at(0)}), ('asked', {'start': at(-1), 'seen': at(0)}), ('asked', {'start': at(28), 'seen': at(-4)})], T) == [('asked', {'start': at(28), 'seen': at(0)})]


def book(n, there=1., smk=.05, bf=.08):
    """n matches; Betfair asked in each and there in a share of them; Smarkets had a price in each"""
    out, k = [], 0
    for i in range(n):
        m, start, bets = 'm%d' % i, (T + timedelta(hours=8 * i)).isoformat(), []
        out.append({'kind': 'late', 'match': m, 'start': start, 'now': .5, 'correction': 0.})
        for v, e, kind in (('smarkets', smk, 'bet'), ('betfair', bf, 'asked'), ('betfair', bf, 'bet')):
            if v == 'betfair' and kind == 'bet' and i % 100 >= 100 * there:
                continue
            k += 1
            out.append({'n': k, 'kind': kind, 'match': m, 'venue': v, 'rule': 'LATE', 'edge': e})
            if kind == 'bet':
                bets.append({'n': k, 'venue': v, 'rule': 'LATE', 'outcome': 1, 'profit': 1. if v == 'betfair' else .5})
        out.append({'kind': 'result', 'match': m, 'status': 'done', 'winner': 1, 'bets': bets})
    return out


def test_one_uk_bet_a_match_chosen_without_hindsight():
    get = lambda b: [round(sum(x[0] == v for x in late.record(b, late.UK)[1]), 0) for v in (1., .5)]
    assert get(book(100)) == [100, 0] and get(book(100, bf=.03)) == [0, 100]
    assert get(book(100, there=.7)) == [70, 0]                                      # asked and not had: no UK bet, though Smarkets had one
    assert len(late.record(book(100), ('smarkets',))[1]) == 100
    assert get(book(300, there=.4)) == [0, 300] and get(book(300, there=.6)) == [180, 0]      # B1: too seldom there, Smarkets goes first
    line = lambda n, z: '| %s | %d |' % (n, len(z))
    page = '\n'.join(late.uk_page(book(300, there=.4), [{'venue': 'betfair', 'match': 'm1'}, {'venue': 'smarkets', 'match': 'm1'}], line))
    assert 'asked 300 times, really there 120 times' in page and 'B1 on the first 200: **fails' in page and '| **UK** | 1 |' in page and '| Betfair, every bet there | 1 |' in page


def test_the_page_says_when_to_sign_in(tmp_path):
    beat = {'at': at(0), 'prices': 1, 'matches_priced': 0, 'matches_unknown': {}, 'learnt_through': 'x', 'failed': {}, 'betfair': 'sign in again'}
    proof.publish([], beat, book=[], page=tmp_path / 'p.md')
    assert 'Betfair: signed out' in (tmp_path / 'p.md').read_text(encoding='utf-8')
    proof.publish([], dict(beat, betfair='never'), book=[], page=tmp_path / 'p.md')
    assert 'Betfair' not in (tmp_path / 'p.md').read_text(encoding='utf-8')
    assert decide.GROUP['betfair'] == 'uk' and 'betfair' in feeds.UK and 'betfair' in late.UK
