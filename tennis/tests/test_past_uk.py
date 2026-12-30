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
