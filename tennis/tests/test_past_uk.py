"""Past prices: the key never leaves the machine or reaches a file, the owner's limit holds, and replies are read the right way round"""
import json

import pytest

import past_uk

KEY = '11111111-aaaa'


@pytest.fixture
def fake(tmp_path, monkeypatch):
    calls = []
    reply = {'account': {'api_key': KEY, 'subscriptions': [{'is_active': True, 'price': 0, 'request_limit': 250, 'request_count': 10, 'bookmakers': {'bet365': {}, 'ladbrokes': {}}, 'sport_ids': [12]}]},
             'bookmakers': [{'slug': 'bet365', 'cloneOf': None}, {'slug': 'ladbrokes', 'cloneOf': None}, {'slug': 'coral', 'cloneOf': 'ladbrokes'}],
             'markets': [{'marketId': 121, 'sportId': 12, 'marketType': 'moneyline', 'period': 'fulltime'}, {'marketId': 5, 'sportId': 10}],
             'fixtures': [dict(fixtureId='id%d' % i, statusId=2, participant1Name=a, participant2Name='B', startTime='2026-10-06T10:00:00Z', trueStartTime=None, categoryName='ATP', tournamentName='X') for i, a in enumerate(('A', 'C', 'D / E'))],
             'historical-odds': {'bookmakers': {'bet365+30': {'markets': {'121': {'outcomes': {'121': {'players': {'0': [{'createdAt': '2026-10-06T09:50:00Z', 'price': 1.9, 'active': True}, {'createdAt': '2026-10-05T10:00:00Z', 'price': 2.0, 'active': True}, {'createdAt': '2026-10-06T10:30:00Z', 'price': 1.2, 'active': True}]}}}}}}}}}
    monkeypatch.setattr(past_uk, 'STORE', tmp_path)
    monkeypatch.setattr(past_uk, '_key', lambda: KEY)
    monkeypatch.setattr(past_uk.time, 'sleep', lambda s: None)
    monkeypatch.setattr(past_uk, '_fetch', lambda path, params, key: (calls.append((path, params)), (200, json.dumps(reply[path]).encode(), None))[1])
    return calls, reply, tmp_path


def test_a_look_prints_no_price_and_stores_no_key(fake, capsys):
    calls, _, at = fake
    past_uk.look()
    said = capsys.readouterr().out
    assert KEY not in said and '1.9' not in said and 'entries after the start 2' in said and 'last price before the start 10 min' in said and 'first price 24 h' in said
    assert all(KEY not in f.read_text() for f in at.iterdir()) and past_uk.counted() == 3 and '3 of 50' in said
    n = len(calls)
    past_uk.look()
    assert [c[0] for c in calls[n:]] == ['account']                       # nothing stored is asked for twice
    assert past_uk.prices('id0', ['bet365', 'ladbrokes', 'coral'])['bet365']['121']['121'][0][:2] == ('2026-10-05T10:00:00Z', 2.0)


def test_the_limits_hold(fake, monkeypatch):
    calls, reply, at = fake
    (at / 'requests.jsonl').write_text('\n'.join(json.dumps({'t': 0, 'path': 'fixtures'}) for _ in range(past_uk.CAP)) + '\n')
    with pytest.raises(SystemExit, match='limit'):
        past_uk.fixtures('2026-01-01', '2026-01-10')
    assert not calls
    for change in ({'request_count': 200}, {'price': 49}):
        monkeypatch.setitem(reply, 'account', {'subscriptions': [dict(reply['account']['subscriptions'][0], **change)]})
        with pytest.raises(SystemExit):
            past_uk.plan()
    monkeypatch.setattr(past_uk, '_fetch', lambda *a: (404, b'{"error": {"code": "FIXTURE_NOT_FOUND"}}', None))
    (at / 'requests.jsonl').unlink()
    with pytest.raises(SystemExit, match='FIXTURE_NOT_FOUND'):                # an empty answer is never taken for "no matches"
        past_uk.fixtures('2026-01-01', '2026-01-10')
    monkeypatch.setattr(past_uk, '_fetch', lambda *a: (429, b'{"error": {"code": "RATE_LIMITED"}}', None))
    with pytest.raises(SystemExit, match='refused'):
        past_uk.ask('historical-odds', 'x')


def test_the_price_on_offer_at_a_moment():
    from datetime import datetime, timezone
    at = lambda h, m=0: datetime(2026, 10, 6, h, m, tzinfo=timezone.utc)
    e = [('2026-10-06T08:00:00Z', 2.0, True, None), ('2026-10-06T09:00:00Z', 1.9, True, None), ('2026-10-06T09:40:00Z', 1.9, False, None), ('2026-10-06T10:30:00Z', 1.2, True, None)]
    assert past_uk.before(e, at(9, 30)) == (1.9, 30) and past_uk.before(e, at(8, 30)) == (2.0, 30)
    assert past_uk.before(e, at(9, 50)) is None and past_uk.before(e, at(7)) is None               # taken down, and not yet up


def test_sharp_and_list_run_and_a_refusal_is_not_an_empty_shelf(fake, monkeypatch, capsys):
    calls, reply, at = fake
    monkeypatch.setitem(reply, 'fixtures', [dict(x, trueStartTime='2026-10-06T10:20:00Z') for x in reply['fixtures']])
    past_uk.sharp()
    said = capsys.readouterr().out
    assert '1.9' not in said and 'bet365 moneyline/fulltime | 6 (0) in 2 | 0 | 1410' in said, said      # 09:50 is after the cut at 09:30, so the price of the day before counts (the pretend server answers all three calls alike)
    past_uk.listing()
    said = capsys.readouterr().out
    w = past_uk.windows()
    assert len(w) == 37 and w[0][0].startswith('2026-01-01') and all(a[1] == b[0] for a, b in zip(w, w[1:])) and past_uk.counted() <= past_uk.CAP, (len(w), said)
    assert 'true start known for 2' in said
    monkeypatch.setattr(past_uk, '_fetch', lambda *a: (400, b'{"error": {"code": "INVALID_PARAMETER"}}', None))
    with pytest.raises(SystemExit, match='INVALID_PARAMETER'):
        past_uk.prices('new', ['betfair-ex', 'pinnacle'])


def test_names_and_sides():
    w = past_uk.words
    assert past_uk.same(w('Alcaraz, Carlos'), w('Carlos Alcaraz Garfia')) and past_uk.same(w('C. Alcaraz'), w('Alcaraz, Carlos'))
    assert not past_uk.same(w('Zverev, A.'), w('Mischa Zverev')) and not past_uk.same(w('Wang Xinyu'), w('Wang Xiyu')) and not past_uk.same(w('Ma R'), w('Martina M'))
    said = {'id': [1, 2, 3], 'when': ['2026-05-01T10:00:00', '2026-05-01T10:00:00', '2026-05-09T10:00:00'], 'side1': ['Carlos Alcaraz', 'Iga Swiatek', 'Ann Li'], 'side2': ['Jannik Sinner', 'Coco Gauff', 'Coco Gauff']}
    x = lambda a, b, t, true='same': dict(participant1Name=a, participant2Name=b, startTime=t, trueStartTime=t if true == 'same' else true)
    found, why = past_uk.match(said, [x('Sinner, Jannik', 'Alcaraz, Carlos', '2026-05-01T12:00:00Z'), x('Swiatek, Iga', 'Gauff, Coco', '2026-05-02T09:00:00Z', None), x('Li, Ann', 'Gauff, Coco', '2026-05-13T09:00:00Z')])
    assert list(found) == [0] and found[0][1] is False and dict(why) == {'found': 1, 'no true start': 1, 'not listed': 1}
    o = lambda *n: [{'outcomeId': k, 'outcomeName': v} for k, v in enumerate(n, 1)]
    m = lambda t, z, h, *n: past_uk.written({'marketType': t, 'period': z, 'handicap': h, 'outcomes': o(*n)})
    assert m('moneyline', 'p1', 0., '1', '2') == {'1': ('set', 1, 1), '2': ('set', 1, 2)} and m('moneyline', 'result', 0., '1', 'X', '2') == {} and m('moneyline-aces', 'result', 0., '1', '2') == {}
    assert m('spreads-games', 'result', -3.5, '1', '2') == {'1': ('hcap', 1, -3.5), '2': ('hcap', 2, 3.5)} and m('spreads-games', 'p1', -1.5, '1', '2') == {} and m('totals-games', 'result', 21.25, 'Over', 'Under') == {}
    assert m('teamtotals-aces-team2', 'result', 4.5, 'Over', 'Under') == {'1': ('ace', 2, 'over', 4.5), '2': ('ace', 2, 'under', 4.5)}


def test_the_large_download_keeps_only_what_was_there_before_the_start(fake, monkeypatch, capsys):
    calls, reply, at = fake
    fx = [dict(reply['fixtures'][0], trueStartTime='2026-10-06T10:20:00Z'), dict(reply['fixtures'][1], trueStartTime='2026-10-06T10:20:00Z')]
    reply['markets'] = [{'marketId': 121, 'sportId': 12, 'marketType': 'moneyline', 'period': 'result', 'handicap': 0., 'outcomes': [{'outcomeId': 121, 'outcomeName': '1'}, {'outcomeId': 122, 'outcomeName': '2'}]}]
    monkeypatch.setattr(past_uk, 'year', lambda: {x['fixtureId']: x for x in fx})
    monkeypatch.setattr(past_uk, 'match', lambda said, f: ({0: (fx[0], True), 1: (fx[1], False)}, {'found': 2}))
    monkeypatch.setattr(past_uk, 'draw', lambda name: {'id': [1, 2]})
    monkeypatch.setattr(past_uk, 'WANT', 2)
    past_uk.fetch('a', 1, 1)
    asked = lambda: [c for c in calls if c[0] == 'historical-odds']
    assert len(asked()) == 1 and asked()[0][1]['bookmakers'] == 'pinnacle,bet365,unibet'
    f = next((at / 'uk').glob('*.gz'))
    z = json.loads(past_uk.gzip.decompress(f.read_bytes()))
    assert z['firms'] == {'bet365': {'121': {'121': [[1440., 2.0], [10., 1.9]]}}} and KEY not in json.dumps(z)      # 10:30 was after the start
    past_uk.fetch('a', 1, 2)
    assert len(asked()) == 2 and len(list((at / 'uk').glob('*.gz'))) == 2 and not list((at / 'uk').glob('*.part'))   # the first is not asked for again
    monkeypatch.setattr(past_uk, 'ROOM', 1e30)
    f.unlink()
    with pytest.raises(SystemExit, match='free on the disk'):
        past_uk.fetch('a', 1, 2)
    monkeypatch.setattr(past_uk, 'ROOM', 0)
    monkeypatch.setattr(past_uk, '_fetch', lambda *a: (429, b'{"error": "%s"}' % KEY.encode(), None) if a[0] == 'historical-odds' else (200, json.dumps(reply[a[0]]).encode(), None))
    with pytest.raises(SystemExit, match='refused') as e:
        past_uk.fetch('a', 1, 2)
    assert KEY not in str(e.value) + capsys.readouterr().out
