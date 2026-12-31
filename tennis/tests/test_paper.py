"""Prices, bets, settlement, the ledger, the guards, and one whole life of a bet with invented matches."""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data
import decide
import desk
import feeds
import ledger
import players
import price
import proof
import results

B = price.Book(.62, .63, .07)
ALL = [('win', 1), ('win', 2), ('set', 1, 1), ('set', 2, 2), ('score', 2, 0), ('score', 1, 2), ('sets', 'over', 2.5), ('sethcap', 1, -1.5), ('sethcap', 2, 1.5), ('total', 'over', 21.5), ('total', 'under', 22.0), ('hcap', 1, -3.5), ('hcap', 2, 3.0), ('player', 1, 'over', 12.5),
       ('player', 2, 'under', 9.5), ('set1total', 'over', 9.5), ('set1hcap', 1, -1.5), ('nil', 'yes'), ('odd', 'odd')]


@pytest.mark.parametrize('bet', ALL)
def test_every_bet_has_a_whole_set_of_chances_and_an_opposite(bet):
    c = B.chance(bet)
    assert abs(sum(c) - 1) < 1e-6 and min(c) >= 0
    o = feeds._other(bet)
    if o:
        x = B.chance(o)
        assert abs(x[0] - c[2]) < 1e-6 and abs(x[1] - c[1]) < 1e-6
        assert feeds._other(o) == bet
    assert price.mirror(price.mirror(bet)) == bet
    M = price.Book(.38, .63, .07).chance(price.mirror(bet))         # listed the other way round: the same bet, the same chance
    assert abs(M[0] - c[0]) < 3e-3
    assert isinstance(price.words(bet, 'A', 'B'), str)


@pytest.mark.parametrize('bet', ALL)
def test_settling_one_side_settles_the_other(bet):
    for sets, st in [([(6, 4), (3, 6), (7, 6)], 'done'), ([(6, 0), (6, 2)], 'done'), ([(4, 6), (6, 7)], 'done'), ([(6, 3), (2, 1)], 'ret'), ([(3, 2)], 'ret'), ([], 'wo')]:
        v = price.settle(bet, sets, st)
        turned = [(y, x) for x, y in sets]
        assert price.settle(price.mirror(bet), turned, st) == v
        if feeds._other(bet):
            assert price.settle(feeds._other(bet), sets, st) == -v
        if st == 'wo':
            assert v == 0


def test_settling_by_hand():
    s, done = [(6, 4), (3, 6), (7, 6)], 'done'                      # 16 games to 16
    say = lambda bet, sets=s, st=done, **k: price.settle(bet, sets, st, **k)
    assert say(('win', 1)) == 1 and say(('score', 2, 1)) == 1 and say(('score', 2, 0)) == -1
    assert say(('total', 'over', 31.5)) == 1 and say(('total', 'over', 32.0)) == 0 and say(('total', 'under', 31.5)) == -1
    assert say(('hcap', 1, -.5)) == -1 and say(('hcap', 2, .5)) == 1 and say(('hcap', 1, 0.0)) == 0
    assert say(('sets', 'over', 2.5)) == 1 and say(('sethcap', 1, -1.5)) == -1 and say(('player', 2, 'over', 15.5)) == 1
    assert say(('set', 3, 1)) == 1 and say(('set', 2, 1)) == -1 and say(('set1total', 'over', 9.5)) == 1 and say(('set1hcap', 1, -2.5)) == -1
    assert say(('odd', 'even')) == 1 and say(('nil', 'no')) == 1
    stopped = [(6, 3), (2, 1)]
    assert say(('win', 2), stopped, 'ret', winner=2) == 1             # the leader retired: the other player went through
    assert say(('win', 2), [(3, 2)], 'ret', winner=2) == 0            # no full set: returned
    assert say(('set', 1, 1), stopped, 'ret') == 1 and say(('set', 2, 1), stopped, 'ret') == 0
    assert say(('total', 'over', 18.5), stopped, 'ret') == 0


def test_fair_prices():
    assert abs(price.fair(1.9, 1.9) - .5) < 1e-9
    p = price.fair(1.25, 4.2)
    assert 1 / 1.25 / (1 / 1.25 + 1 / 4.2) < p < 1 / 1.25                # the cut falls harder on the outsider
    assert abs(p + price.fair(4.2, 1.25) - 1) < 1e-9
    assert abs(feeds.american(-150) - 1.66667) < 1e-4 and feeds.american(150) == 2.5
    s = price.strength(.62, 22.5, .5, .07)
    a, _, b = price.points.Joint(.62, s, .07).total(22.5)
    assert abs(a / (a + b) - .5) < 2e-3


def quote(venue, bet, odds, size=500., **k):
    return dict(venue=venue, event='1', bet=bet, odds=odds, raw=odds, size=size, ref='1|buy', receipt='x', seen='t', **k)


def facts(final=.5, now=.5, **k):
    m, o = price.Book(now, .63, .07), price.Book(final, .63, .07)
    return dict(dict(exact={}, market=m, ours=o, now=now, final=final, fresh=0., rated=True, level='tour', source='pinnacle', best_of=3, minutes=600, stop=False, reason=False, failed=()), **k)


def test_decisions():
    j = lambda q, f: (lambda r: (r['decision'], r.get('rule'), r['why']))(decide.judge(q, f))
    assert j(quote('pinnacle', ('win', 1), 2.0), facts(.515, fresh=1.))[:2] == ('BET', 'OPEN')
    assert j(quote('pinnacle', ('win', 1), 2.0), facts(.512, fresh=.5)) == ('PASS', None, 'NOT_ENOUGH_VALUE')
    assert j(quote('smarkets', ('win', 1), 2.05), facts()) == ('WATCH', 'GAP', 'RULE_FAILED_THE_BACKTEST')
    assert j(quote('smarkets', ('win', 1), 2.05), facts(.48))[0] == 'PASS'                          # a good price that our own view is against
    assert j(quote('smarkets', ('win', 1), 2.05), facts(source='smarkets', final=.49))[0] == 'PASS'   # a venue cannot be better than itself
    assert j(quote('smarkets', ('win', 1), 2.05, size=5.), facts())[2] == 'NOT_ENOUGH_MONEY_ON_OFFER'
    assert j(quote('smarkets', ('win', 1), 2.6), facts())[2] == 'PRICE_TOO_GOOD'
    assert j(quote('smarkets', ('win', 1), 2.05), facts(stop=True))[2] == 'STOPPED_BY_RESEARCH'
    assert j(quote('smarkets', ('win', 1), 2.05), facts(minutes=1))[2] == 'TOO_CLOSE_TO_START'
    assert j(quote('smarkets', ('total', 'over', 22.5), 2.6), facts(best_of=5))[0] == 'PASS'
    assert j(quote('smarkets', ('total', 'over', 21.25), 2.0), facts())[2] == 'QUARTER_LINE'
    assert j(quote('smarkets', ('odd', 'odd'), 2.2), facts())[2] == 'KIND_NOT_BET'
    assert j(quote('pinnacle', ('win', 1), 2.0), facts(.53, fresh=1., level='itf'))[0] == 'PASS'         # our own view failed the exam at ITF level
    assert j(quote('smarkets', ('win', 1), 2.05), facts(level='itf'))[:2] == ('WATCH', 'GAP')              # a better price than the sharp one is not our view
    s1 = ('set1total', 'over', 9.5)
    assert j(quote('smarkets', s1, 2.7), facts(failed={'set1total'}))[0] == 'PASS' and j(quote('smarkets', s1, 2.1), facts(failed={'set1total'}, exact={s1: .5}))[:2] == ('WATCH', 'GAP')
    a = [decide.judge(quote(v, b, o), facts()) for v, b, o in [('smarkets', ('win', 1), 2.05), ('smarkets', ('set', 1, 1), 2.13), ('smarkets', ('total', 'over', 21.5), 2.6), ('kalshi', ('win', 1), 2.06), ('polymarket', ('win', 1), 2.07)]]
    got = [(x['venue'], x['bet'][0]) for x in decide.choose(a) if x['decision'] == 'WATCH']
    assert got.count(('smarkets', 'win')) == 1 and ('smarkets', 'set') not in got and ('polymarket', 'win') in got and ('kalshi', 'win') not in got
    assert not [x for x in decide.choose([decide.judge(quote('smarkets', ('win', 1), 2.05), facts())], {('uk', 'winner')}) if x['decision'] != 'PASS']
    a, b = {'decision': 'WATCH', 'rule': 'GAP', 'basis': 'win', 'edge': .09, 'group': 'uk', 'family': 'winner'}, {'decision': 'BET', 'rule': 'MODEL', 'basis': 'win', 'edge': .04, 'group': 'uk', 'family': 'winner'}
    assert [x['decision'] for x in decide.choose([dict(a), dict(b)])] == ['WATCH', 'BET'] and decide.choose([dict(b)], (), {('uk', 'winner')})[0]['decision'] == 'BET'      # watching never stands in the way of a bet
    assert decide.choose([dict(a)], (), {('uk', 'winner')})[0]['decision'] == 'PASS'                      # and nothing is watched twice


def test_ledger_can_only_grow(tmp_path):
    p = tmp_path / 'l.jsonl'
    ledger.add([('note', {'x': 1}), ('note', {'x': 'é'})], p)
    ledger.add([('note', {'x': 3})], p)
    assert [r['x'] for r in ledger.read(p)] == [1, 'é', 3] and [r['n'] for r in ledger.read(p)] == [1, 2, 3]
    lines = p.read_text(encoding='utf-8').splitlines()
    for bad in ([lines[0], lines[2]], [lines[0].replace('"x": 1', '"x": 2'), *lines[1:]], [lines[1], lines[0], lines[2]]):
        q = tmp_path / 'bad.jsonl'
        q.write_text('\n'.join(bad) + '\n', encoding='utf-8')
        with pytest.raises(ValueError):
            ledger.read(q)
        with pytest.raises(ValueError):
            ledger.add([('note', {})], q)


def test_the_real_ledger_is_whole():
    book = ledger.read()
    starts = {}
    for r in book:
        if r['kind'] in ('forecast', 'bet'):
            assert feeds.when(r['at']) < feeds.when(r['start']) or (r['kind'] == 'forecast' and r['at'] < '2026-12-30T05:06'), 'written after the start'      # a few forecasts, seconds late, before desk.in_time() went onto the PC; never scored
            starts[r['match']] = r['start']
        if r['kind'] == 'bet':
            assert r['stake'] == 1 and r['odds'] <= r['shown'] + 1e-6 and r['receipt']


def test_exam_years_are_shut_without_the_lock(tmp_path, monkeypatch):
    monkeypatch.setattr(data, 'HERE', tmp_path)
    monkeypatch.delenv('GENESIS_TENNIS_LIVE', raising=False)
    data.allowed(2024)
    with pytest.raises(PermissionError):
        data.allowed(2025)
    assert 'sealed' in str(data.folder('vbt', 2025)) and 'sealed' not in str(data.folder('vbt', 2024))


def test_scores_are_read_correctly():
    assert data.parse('6-4 3-6 7-6(5)') == (((6, 4), (3, 6), (7, 6)), 'done')
    assert data.parse('6-4 2-1 RET')[1] == 'ret' and data.parse('W/O') == ((), 'wo')
    assert data.legal([(6, 4), (3, 6), (10, 8)], 3) is False and data.legal([(6, 4), (7, 6)], 3) and not data.legal([(6, 4), (4, 6)], 3)


def people():
    day = pd.Timestamp('2026-12-01')
    names = [(10, 'Carlos Alcaraz'), (11, 'Alexander Zverev'), (12, 'Mischa Zverev'), (13, 'Tomas Martin Etcheverry'), (14, 'Alejandro Davidovich Fokina'), (15, 'Jan-Lennard Struff'), (16, 'Li Wang'), (17, 'Li Wang')]
    d = pd.DataFrame([dict(tour='atp', day=day, w=a, l=b, w_name=n, l_name=m) for (a, n) in names for (b, m) in names if a != b])
    return players.Players(d)


def test_serve_strength_has_one_meaning():
    """s and 1 - s are the same match, so ours must stay on the real side of one half before it is averaged with the market's"""
    import brain
    a, b = price.points.match(.49, .43, 2, 7), price.points.match(.57, .51, 2, 7)
    assert abs(a[0] - b[0]).max() < 1e-12
    assert brain.Strength.FLOOR == .5 and price.strength(.6, 21.5, .30, .08) >= .5
    if brain.FILE.exists():
        assert min(brain.pickle.loads(brain.FILE.read_bytes())['level'].start.values()) >= .5


def test_players_are_found_or_left_alone():
    p = people()
    assert p.find('Alcaraz, Carlos', 'atp') == 10 and p.find('C. Alcaraz', 'atp') == 10 and p.find('Tomas Etcheverry', 'atp') == 13 and p.find('Alejandro Davidovich-Fokina', 'atp') == 14 and p.find('Jan Lennard Struff', 'atp') == 15
    assert p.find('A. Zverev', 'atp') == 11 and p.find('Zverev', 'atp') is None
    assert p.find('Li Wang', 'atp') is None                             # two people of one name, both playing
    assert p.find('Maria Alcaraz', 'atp') is None and p.find('Carlos Alcaraz', 'wta') is None
    assert p.pair('Carlos Alcaraz', 'Alexander Zverev') == ('atp', 10, 11)


def test_competitions():
    e = pd.DataFrame([('atp', 'itf', 'hard', 'M25 Bali', 'm bali', '2026-12-20'), ('wta', 'chall', 'clay', 'W35 Pune', 'w pune', '2026-01-20'), ('atp', 'tour', 'clay', 'Argentina Open - Buenos Aires', 'buenos aires', '2026-02-10'), ('atp', 'chall', 'clay', 'Buenos Aires Challenger', 'buenos aires challenger', '2026-09-10'),
                      ('atp', 'tour', 'hard', 'United Cup - Australia', 'australia', '2026-01-05')], columns=['tour', 'level', 'surface', 'event', 'city', 'day']).assign(day=lambda x: pd.to_datetime(x.day))
    c = lambda t, tour: (lambda r: (r['level'], r['code'], r['surface'], r['rated']))(players.competition(t, tour, e))
    assert c(['ITF Men Bali - R1', 'M25 Bali Round of 32'], 'atp') == ('itf', 4, 'hard', True)
    assert c(['ITF Women Pune - QF'], 'wta') == ('chall', 9, 'clay', True)
    assert c(['ATP Challenger Buenos Aires - SF'], 'atp') == ('chall', 10, 'clay', True) and c(['ATP Buenos Aires - R16'], 'atp') == ('tour', 7, 'clay', True)
    assert c(['United Cup Men Singles - Round Robin'], 'atp') == ('tour', 8, 'hard', True)
    assert c(['Exhibition Six Kings Slam'], 'atp')[3] is False and c(['ATP Nowhere - R1'], 'atp')[3] is False


def test_smarkets_contracts():
    k = lambda n, c, p=None, cp=None, name='': feeds._smk_bet({'market_type': {'name': n, 'param': p}}, {'contract_type': {'name': c, 'param': cp}, 'name': name})
    assert k('WINNER_2_WAY', 'PLAYER_B') == ('win', 2) and k('WINNER_SET', 'PLAYER_A', '2') == ('set', 2, 1) and k('CORRECT_SCORE', 'SCORE', cp='1-2') == ('score', 1, 2)


def test_a_whole_life():
    """forecast, bet, close, result: what the page says about it"""
    st = '2026-12-01T12:00:00+00:00'
    f = dict(kind='forecast', match='atp:1:2:x', names=['A', 'B'], start=st, open=.5, final=.55, sport=.6, fresh=1., level='tour', best_of=3)
    b = dict(kind='bet', match='atp:1:2:x', words='A to win', uk=True, rule='GAP')
    c = dict(kind='close', match='atp:1:2:x', start=st, now=.56, source='pinnacle', minutes_before=5)
    r = dict(kind='result', match='atp:1:2:x', status='done', winner=1, bets=[dict(uk=True, rule='GAP', outcome=1, profit=1., against_close=.12)])
    G = proof.gather([f, b, c, r])
    assert len(G['marks']) == 1 and G['marks'][0]['ours'] < G['marks'][0]['open'] and G['marks'][0]['sharp']
    assert 'too early' in proof.verdict(G['done']) and '+1.00' in proof.group_line('x', G['done'])
    good = [dict(outcome=1 if i % 5 < 3 else -1, profit=1. if i % 5 < 3 else -1., against_close=.03 + .001 * (i % 3), start='2026-%02d-15T00:00:00+00:00' % (1 + i % 12)) for i in range(300)]
    assert proof.verdict(good) == 'passes the live marks' and proof.verdict([dict(z, against_close=-.02, profit=-.1) for z in good]).startswith('losing')


def test_an_old_price_is_not_a_closing_price():
    """a computer that was off leaves an hours-old last price: the bet still counts for money, never for the closing test"""
    st = '2026-12-01T12:00:00+00:00'
    f = dict(kind='forecast', match='atp:1:2:x', names=['A', 'B'], start=st, open=.5, final=.55, sport=.6, fresh=1., level='tour', best_of=3)
    r = dict(kind='result', match='atp:1:2:x', status='done', winner=1, bets=[dict(uk=True, rule='GAP', outcome=1, profit=1., against_close=.12)])
    c = lambda **k: dict(dict(kind='close', match='atp:1:2:x', start=st, now=.56, source='pinnacle', minutes_before=5), **k)
    for close, good in ((c(), True), (c(minutes_before=30), True), (c(minutes_before=31), False), (c(minutes_before=319), False), (c(minutes_before=-3), False), (c(source='smarkets'), False), (c(now=None, minutes_before=None, source=None), False)):
        G = proof.gather([f, close, r])
        assert (G['done'][0]['against_close'] is not None) == good and G['done'][0]['profit'] == 1. and proof.group_line('x', G['done']).endswith('| %d of 1 |' % good)
        assert [m['sharp'] for m in G['marks']] == ([good] if close['now'] is not None else [])
    assert r['bets'][0]['against_close'] == .12                              # the record itself is never touched
    z = [dict(outcome=1 if i % 5 < 3 else -1, profit=1. if i % 5 < 3 else -1., against_close=.03 if i < 240 else None, start='2026-%02d-15T00:00:00+00:00' % (1 + i % 12)) for i in range(300)]
    assert proof.verdict(z) == 'not proved'                                  # 300 settled, but only 240 with a true closing price


def test_close_and_settlement(monkeypatch):
    """from the last picture to the settled bet, with both sources of scores and an exchange that has its own verdict"""
    import desk
    import results
    from datetime import timedelta
    now = feeds.now()
    start = (now - timedelta(hours=8)).isoformat(timespec='seconds')
    k = 'atp:10:11:x'
    fair = {json.dumps(('win', 2)): [.55, 0., 'exact'], json.dumps(('hcap', 1, 2.0)): [.5, .1, 'table']}
    st = {k: {'names': ['A', 'B'], 'start': start, 'last': {'at': (now - timedelta(hours=8, minutes=4)).isoformat(timespec='seconds'), 'now': .45, 'source': 'pinnacle', 'serve': .6, 'fair': fair}},
          'atp:1:2:y': {'names': ['C', 'D'], 'start': (now + timedelta(hours=1)).isoformat(), 'last': {}}}
    old = dict(kind='forecast', match='atp:5:6:z', names=['E', 'F'], start=start, at=start, open=.4, source='pinnacle', fresh=1., sport=.5, final=.4)
    lost = {}
    desk.remember(lost, [old], now)                                          # a wiped computer: the match comes back from the ledger
    assert lost['atp:5:6:z']['open'] == .4 and lost['atp:5:6:z']['a'] == 5
    c = desk.closes(lost, {'atp:5:6:z': 1}, set(), now)
    assert c[0]['now'] is None and proof.gather([old, dict(c[0], kind='close'), dict(kind='result', match='atp:5:6:z', status='done', winner=1, bets=[])])['marks'] == []
    c = desk.closes(st, {k: 1, 'atp:1:2:y': 1}, set(), now)
    assert len(c) == 1 and c[0]['minutes_before'] == 4 and desk.closes(st, {k: 1}, {k}, now) == []
    bet = lambda n, venue, b, odds: dict(kind='bet', n=n, match=k, venue=venue, ref='9|buy', bet=list(b), odds=odds, words='w', group=decide.GROUP[venue], rule='GAP', uk=venue == 'smarkets')
    book = [dict(kind='forecast', match=k, level='tour', best_of=3), dict(c[0], kind='close'), bet(1, 'pinnacle', ('win', 2), 2.0), bet(2, 'smarkets', ('win', 2), 2.1), bet(3, 'pinnacle', ('hcap', 1, 2.0), 1.9), bet(4, 'kalshi', ('win', 2), 2.2)]
    monkeypatch.setattr(results, 'espn', lambda days, tour: [dict(a='Alexander Zverev', b='Carlos Alcaraz', sets=[(6, 4), (6, 4)], status='done', winner=1, when=start, source='espn', receipt='r')])
    monkeypatch.setattr(results, 'table', lambda: pd.DataFrame())
    monkeypatch.setattr(results, 'verdict', lambda b: None if b['venue'] == 'smarkets' else .5)
    (kind, r), = desk.settle_all(book, set(), people(), now)                 # one exchange has spoken: its bet is settled; the rest waits for the other
    assert kind == 'settled' and [x['n'] for x in r['bets']] == [4] and abs(r['bets'][0]['profit'] - .1) < 1e-9
    then = book + [dict(r, kind='settled')]
    assert desk.settle_all(then, set(), people(), now) == []                 # once
    G = proof.gather([dict(book[0], source='pinnacle', start=start), *then[1:]])
    assert [x['n'] for x in G['done']] == [4] and G['known'] == {4} and not G['res']
    monkeypatch.setattr(results, 'verdict', lambda b: 1 if b['venue'] == 'smarkets' else .5)
    (kind, r), = desk.settle_all(then, set(), people(), now)
    assert kind == 'result' and sorted(x['n'] for x in r['bets']) == [1, 2, 3]      # never settled twice
    scores = results.espn
    monkeypatch.setattr(results, 'espn', lambda days, tour: [])              # nobody knows the score: the exchanges are enough for their own bets
    (kind, r), = desk.settle_all(book, set(), people(), now)
    assert kind == 'settled' and [x['n'] for x in r['bets']] == [2, 4] and desk.settle_all(book + [dict(r, kind='settled')], set(), people(), now) == []
    (kind, r), = desk.settle_all(book, set(), people(), now + timedelta(days=13))
    assert kind == 'result' and r['status'] == 'never found' and [x['n'] for x in r['bets']] == [2, 4]
    monkeypatch.setattr(results, 'espn', scores)
    monkeypatch.setattr(results, 'verdict', lambda b: 1 if b['venue'] == 'smarkets' else .5)
    (kind, r), = desk.settle_all(book, set(), people(), now)
    assert kind == 'result' and r['winner'] == 2 and r['sets'] == [[4, 6], [4, 6]]      # turned to our own order of players
    b = {x['n']: x for x in r['bets']}
    assert b[1]['profit'] == 1. and abs(b[1]['against_close'] - .1) < 1e-9 and b[2]['settled_by'] == 'smarkets' and abs(b[2]['profit'] - 1.1) < 1e-9
    assert b[3]['outcome'] == -1 and abs(b[3]['against_close'] - .9 * (.5 * 1.9 - 1)) < 1e-4 and abs(b[4]['profit'] - .1) < 1e-9
    assert desk.settle_all(book, {k}, people(), now) == []


def test_nothing_is_written_once_a_match_may_have_started():
    now = feeds.when('2026-12-30T04:30:08+00:00')
    f, b = lambda s: ('forecast', {'start': s}), lambda s, seen: ('bet', {'start': s, 'seen': seen})
    late, soon = '2026-12-30T04:30:00+00:00', '2026-12-30T05:00:00+00:00'
    w = [f(late), f(soon), b(late, '2026-12-30T04:29:50+00:00'), b(soon, '2026-12-30T04:29:50+00:00'), b(soon, '2026-12-30T04:26:00+00:00'), ('close', {'start': late}), ('result', {})]
    assert desk.in_time(w, now) == [w[1], w[3], w[5], w[6]]
    book = [{'kind': 'forecast', 'match': 'x', 'at': '2026-12-30T04:30:08+00:00', 'start': late, 'sport': .5}, {'kind': 'result', 'match': 'x', 'status': 'done', 'winner': 1, 'bets': []}, {'kind': 'close', 'match': 'x', 'start': late, 'now': .5}]
    g = proof.gather(book)
    assert not g['first'] and not g['marks']


@pytest.fixture(scope='module')
def corrected():
    import mend
    import model
    m = mend.models()
    r = np.random.default_rng(5)
    x = r.normal(0, 1, len(m['columns']))
    sg = model.signs(m['columns'])
    def make(p, turned=False, anchor=None):
        return mend.Mended(price.Book(1 - p if turned else p, .64, .075), 1 - p if turned else p, .64, x * sg if turned else x, sg, 'atp', 1 - p if turned else p, anchor)
    return make


@pytest.mark.parametrize('bet', [('set', 1, 1), ('total', 'over', 22.5), ('total', 'under', 22.), ('hcap', 1, -3.5), ('hcap', 2, -2.), ('hcap', 1, 4.5), ('hcap', 2, 0.), ('set1total', 'over', 9.5), ('set1total', 'under', 10.), ('set1total', 'over', 11.5), ('win', 1), ('sets', 'over', 2.5)])
def test_corrected_chances_are_whole_and_mirror(corrected, bet):
    a, b = corrected(.63).chance(bet), corrected(.63, True).chance(price.mirror(bet))
    assert abs(sum(a) - 1) < 1e-9 and min(a) >= 0 and a == pytest.approx(b, abs=1e-6)
    assert (a[1] > .01) == (bet[-1] in (22., -2., 0., 10.)) or bet[-1] == 0.
    assert a == pytest.approx(price.Book(.63, .64, .075).chance(bet), abs=.12)


def test_corrected_lines_never_cross_and_agree_with_the_sharp_total(corrected):
    m = corrected(.7)
    t = [m.chance(('total', 'over', x + .5))[0] for x in range(17, 28)]
    h = [m.chance(('hcap', 1, x + .5))[0] for x in range(-7, 7)]
    assert t == sorted(t, reverse=True) and h == sorted(h)
    b = price.Book(.7, .64, .075)
    assert corrected(.7, anchor=21.5).chance(('total', 'over', 21.5))[0] == pytest.approx(b.chance(('total', 'over', 21.5))[0], abs=1e-9)


def test_untested_lines_are_not_bet():
    import mend
    assert mend.tested(('total', 'over', 22.5)) and mend.tested(('total', 'over', 22.)) and not mend.tested(('total', 'over', 30.5)) and not mend.tested(('total', 'over', 17.)) and not mend.tested(('hcap', 1, -7.5)) and not mend.tested(('set1total', 'over', 7.5))
    q = quote('smarkets', ('total', 'under', 30.5), 1.30)
    assert decide.judge(q, facts(mended='x'))['why'] in ('LINE_NOT_TESTED', 'NOT_ENOUGH_VALUE')
    assert decide.judge(quote('smarkets', ('total', 'over', 30.5), 5.), facts(mended='x', market=price.Book(.5, .70, .07), ours=price.Book(.5, .70, .07)))['decision'] == 'PASS'


def test_only_the_sharp_book_can_move_a_start_it_has_named():
    s, m = {}, {'start': '2026-12-30T04:00:00+00:00', 'starts': {'pinnacle': '2026-12-30T04:00:00Z', 'kalshi': '2026-12-30T07:00:00Z'}}
    desk.keep_start(m, s, None)
    gone = {'start': '2026-12-30T07:00:00+00:00', 'starts': {'kalshi': '2026-12-30T07:00:00Z'}}
    desk.keep_start(gone, s, None)
    assert gone['start'] == '2026-12-30T04:00:00+00:00'                    # taken down by the sharp book: play has begun, whatever Kalshi says
    moved = {'start': 'x', 'starts': {'pinnacle': '2026-12-30T09:30:00Z'}}
    desk.keep_start(moved, s, None)
    assert moved['start'] == s['pin_start'] == '2026-12-30T09:30:00+00:00'
    fresh, old = {'start': '2026-12-30T07:00:00+00:00', 'starts': {'kalshi': '2026-12-30T07:00:00Z'}}, {}
    desk.keep_start(fresh, old, '2026-12-30T04:00:00+00:00')                 # a desk that was already running learns it from the ledger
    assert fresh['start'] == '2026-12-30T04:00:00+00:00'
    fresh2, old2 = {'start': '2026-12-30T07:00:00+00:00', 'starts': {'kalshi': '2026-12-30T07:00:00Z'}}, {'start': '2026-12-30T05:12:00+00:00', 'last': {'source': 'pinnacle', 'at': '2026-12-30T05:00:11+00:00'}}
    desk.keep_start(fresh2, old2, '2026-12-30T04:00:00+00:00')
    assert fresh2['start'] == '2026-12-30T05:00:11+00:00'                    # quoted an hour after the start in the ledger, now gone: begun after that quote, whatever Kalshi says
    never = {'start': 'y', 'starts': {'kalshi': 'z'}}
    desk.keep_start(never, {}, None)
    assert never['start'] == 'y'


def test_sets_and_games_are_scored_from_the_ledger():
    says = [[['set', 1, 1], .6, .5], [['total', 'over', 21.5], .4, .5], [['hcap', 2, -3.5], .3, .3], [['set1total', 'over', 9.5], .7, .5]]
    row = {'kind': 'forecast', 'match': 'x', 'at': '2026-12-30T04:00:00+00:00', 'start': '2026-12-30T05:00:00+00:00', 'sport': .5, 'source': 'pinnacle', 'says': says}
    late = dict(row, at='2026-12-30T04:30:00+00:00', source='kalshi', says=[[['set', 1, 1], .99, .99]])
    z = proof.others(proof.gather([row, late, {'kind': 'result', 'match': 'x', 'status': 'done', 'winner': 1, 'bets': [], 'sets': [[6, 4], [6, 4]]}]))
    assert z['set'][0][0] == pytest.approx(-math.log(.6)) and z['total'][0][3] is False and z['hcap'][0][3] is False and z['set1total'][0][1] == pytest.approx(-math.log(.5))


def test_markets_that_failed_the_backtest_are_watched_not_bet():
    far = dict(market=price.Book(.5, .70, .07), ours=price.Book(.5, .70, .07), exact={}, now=.5, final=.5)
    for bet, kalshi in ((('total', 'over', 22.5), 'WATCH'), (('set', 1, 1), 'WATCH'), (('sets', 'over', 2.5), 'WATCH'), (('set1total', 'over', 9.5), 'BET')):      # only first-set games may still be bet on our own view, and only at an exchange
        c = price.Book(.5, .70, .07).chance(bet)[0]
        f = dict(far, ours=price.Book(.56, .72, .07), final=.56, source='smarkets')
        got = {v: decide.judge(quote(v, bet, 1.10 / f['ours'].chance(bet)[0]), dict(facts(**f), source='pinnacle')) for v in ('polymarket', 'kalshi', 'smarkets')}
        assert all(x['rule'] in ('GAP', 'MODEL') for x in got.values()), got
        for v, x in got.items():
            want = 'WATCH' if x['rule'] == 'GAP' else kalshi
            assert x['decision'] == want, (bet, v, x)


def test_our_own_view_of_the_winner_is_not_bet_where_it_failed():
    see = lambda v, **k: decide.judge(quote(v, ('win', 1), 2.0), facts(exact={}, **k))
    ours = dict(now=.45, final=.53, fresh=.1, source='pinnacle')
    for v, d in (('polymarket', 'WATCH'), ('kalshi', 'WATCH'), ('smarkets', 'WATCH'), ('pinnacle', 'WATCH'), ('unibet', 'WATCH')):
        assert (see(v, **ours)['rule'], see(v, **ours)['decision']) == ('MODEL', d)
    assert see('polymarket', **ours)['why'] == 'MARKET_FAILED_THE_BACKTEST'
    assert see('smarkets', **dict(ours, now=.53))['why'] == 'RULE_FAILED_THE_BACKTEST'


def test_the_watch_list_is_settled_but_never_counted_as_bets():
    f = {'kind': 'forecast', 'match': 'x', 'at': '2026-12-30T04:00:00+00:00', 'start': '2026-12-30T05:00:00+00:00', 'sport': .5}
    row = lambda n, **k: dict({'n': n, 'words': 'w', 'group': 'us', 'rule': 'GAP', 'uk': False, 'odds': 2., 'outcome': 1, 'profit': 1., 'against_close': None}, **k)
    G = proof.gather([f, {'kind': 'watch', 'match': 'y', 'n': 3}, {'kind': 'result', 'match': 'x', 'status': 'done', 'winner': 1, 'sets': [[6, 4], [6, 4]], 'bets': [row(1), row(2, watch=True)]}])
    assert [b['n'] for b in G['done']] == [1] and [b['n'] for b in G['watched']] == [2] and [b['n'] for b in G['watching']] == [3] and not G['bets']
    late = ('watch', {'start': '2026-12-30T04:30:00+00:00', 'seen': '2026-12-30T04:29:50+00:00'})
    assert not desk.in_time([late], feeds.when('2026-12-30T04:30:08+00:00'))


def test_the_duel_uses_the_sharp_books_most_even_line(corrected):
    exact = {('total', 'over', 21.5): .47, ('total', 'under', 21.5): .53, ('total', 'over', 22.5): .40, ('total', 'over', 30.5): .5, ('hcap', 1, -3.5): .52, ('hcap', 2, 3.5): .48, ('set1total', 'over', 9.5): .51, ('set', 1, 1): .58, ('set', 2, 1): .6, ('win', 1): .63, ('player', 1, 'over', 12.5): .5}
    z = desk.duel(exact, corrected(.63))
    assert sorted((b[0], b[-1], p) for b, p, _ in z) == [('hcap', -3.5, .52), ('set', 1, .58), ('set1total', 9.5, .51), ('total', 21.5, .47)] and all(abs(o - p) < .15 for _, p, o in z)
    row = {'kind': 'forecast', 'match': 'x', 'at': '2026-12-30T04:00:00+00:00', 'start': '2026-12-30T05:00:00+00:00', 'sport': .5, 'source': 'pinnacle', 'says': [], 'duel': [[['total', 'over', 21.5], .47, .40], [['set1total', 'over', 10.0], .5, .6]]}
    G = proof.gather([row, {'kind': 'result', 'match': 'x', 'status': 'done', 'winner': 1, 'bets': [], 'sets': [[6, 4], [6, 4]]}])
    d = proof.duels({**G, 'sharp': {'x': row}})
    assert d['total'][0][0] == pytest.approx(-math.log(.6)) and d['total'][0][1] == pytest.approx(-math.log(.53)) and 'set1total' not in d      # ten games on a line of ten: stake back, not scored


def test_unibet_lines_are_read_from_the_right_side():
    k = lambda label, **z: feeds._uni_bet({'criterion': {'englishLabel': label}}, z, 'Ann One', 'Bea Two')
    assert k('Match Odds', type='OT_TWO', participant='Bea Two') == ('win', 2) and k('Set 2', type='OT_ONE', participant='Ann One') == ('set', 2, 1)
    assert k('Match Odds', type='OT_ONE', participant='Bea Two') is None                          # the name and the side disagree: left alone
    assert k('Game Handicap', type='OT_ONE', participant='Ann One', line=-1500) == ('hcap', 1, -1.5) and k('Set Handicap', type='OT_TWO', participant='Bea Two', line=1500) == ('sethcap', 2, 1.5)
    assert k('Total Games', type='OT_OVER', line=23500) == ('total', 'over', 23.5) and k('Total Sets', type='OT_UNDER', line=2500) == ('sets', 'under', 2.5)
    assert k('Total Games - Set 1', type='OT_UNDER', line=9500) == ('set1total', 'under', 9.5) and k('Total games won by Bea Two', type='OT_OVER', line=11500) == ('player', 2, 'over', 11.5)
    assert k('Set Betting', type='OT_UNTYPED', homeScore='1', awayScore='2') == ('score', 1, 2)
    for label in ('Correct Score - Set 1', 'Most Games', 'Total Break Points', 'Total Games - Set 2', 'Tie Winner', 'Ann One to win their first Service Game'):
        assert k(label, type='OT_ONE', homeScore='6', awayScore='1', line=1500) is None, label


def test_the_uk_rule_needs_the_sharp_books_own_line_and_two_looks():
    from datetime import datetime, timedelta, timezone
    s1, t = ('set1total', 'under', 9.5), datetime(2026, 12, 30, 9, tzinfo=timezone.utc)
    for v in ('unibet', 'ladbrokes'):
        j = decide.judge(quote(v, ('win', 1), 2.05), facts())
        assert (j['decision'], j['rule'], j['group'], v in feeds.UK) == ('BET', 'UK', 'uk', True)
        assert decide.judge(quote(v, s1, 2.1), facts(exact={s1: .5}))['rule'] == 'UK' and decide.judge(quote(v, s1, 2.04), facts(exact={s1: .5}))['decision'] == 'PASS'
        far = price.Book(.5, .63, .07).chance(('total', 'over', 22.5))[0]
        assert decide.judge(quote(v, ('total', 'over', 22.5), 1.07 / far), facts())['decision'] == 'PASS'                   # never from our own table alone
        assert decide.judge(quote(v, ('win', 1), 2.05), facts(.48))['decision'] == 'PASS'                                 # our own view is against it
        assert decide.judge(quote(v, ('win', 1), 2.05), facts(source='smarkets', final=.49))['decision'] == 'PASS'      # no sharp price, no rule
    assert decide.judge(quote('matchbook', ('win', 1), 2.05), facts())['decision'] == 'WATCH'                              # an exchange: that is GAP
    look = lambda odds, before, at: (lambda j: (decide.twice(j, before, at), j[0]))([decide.judge(quote('unibet', ('win', 1), odds), facts())])
    seen, j = look(2.05, {}, t)
    assert (j['decision'], j['why']) == ('PASS', 'SEEN_ONCE') and list(seen) == ['unibet|win|1']
    assert look(2.05, seen, t + timedelta(minutes=2))[1]['why'] == 'SEEN_ONCE' and look(2.05, seen, t + timedelta(minutes=9))[1]['decision'] == 'BET'
    assert look(2.0, seen, t + timedelta(minutes=9))[0] == {}                                                              # gone at the second look: it starts again
    a = decide.choose([decide.judge(quote(v, ('win', 1), o), facts()) for v, o in (('unibet', 2.05), ('ladbrokes', 2.10))])
    assert [x['decision'] for x in a] == ['PASS', 'BET']                                                                   # the best UK price, once


def test_bookmakers_bets_are_settled_from_the_score(monkeypatch):
    assert not {'unibet', 'ladbrokes', 'matchbook', 'betfair', 'pinnacle'} & results.SETTLES and set(feeds.SOURCES) | set(feeds.NOT_READ) | {'ladbrokes', 'betfair'} == set(decide.GROUP) and 'betfair' not in feeds.SOURCES and feeds.UK == {v for v, g in decide.GROUP.items() if g == 'uk'}
    monkeypatch.setattr(feeds, 'ask', lambda *a, **k: 1 / 0)
    assert results.verdict(dict(venue='unibet', ref='1|2')) is None


def test_no_uk_firm_is_read_until_the_owner_has_decided():
    assert set(feeds.SOURCES) == {'pinnacle', 'smarkets', 'kalshi', 'polymarket'} and not hasattr(feeds, 'ladbrokes')


def test_the_sharp_line_is_the_only_view_where_ours_added_nothing():
    s1, ours = ('set1total', 'over', 9.5), dict(ours=price.Book(.62, .72, .07), final=.62)
    for bet in (s1, ('total', 'over', 22.5), ('hcap', 1, -2.5), ('set', 1, 1)):
        got = decide.judge(quote('pinnacle', bet, 1.95), facts(exact={bet: .5}, **ours))
        assert got['ours'] == got['market'] == .5 and got['decision'] == 'PASS'                                             # our table says more; it no longer counts
        assert decide.judge(quote('unibet', bet, 2.1), facts(exact={bet: .5}, **ours))['rule'] == 'UK'
    x = ('player', 1, 'over', 12.5)
    assert decide.judge(quote('pinnacle', x, 1.95), facts(exact={x: .5}, **ours))['ours'] != .5                              # not tested on past prices: still said, only watched
    assert decide.judge(quote('pinnacle', ('win', 1), 2.0), facts(.515, fresh=1.))['decision'] == 'BET'                      # the rule that passed the exam stays
    for v, d in (('polymarket', 'BET'), ('kalshi', 'BET'), ('unibet', 'WATCH')):
        c = price.Book(.56, .72, .07).chance(s1)[0]
        j = decide.judge(quote(v, s1, 1.10 / c), dict(facts(.56), market=price.Book(.5, .70, .07), ours=price.Book(.56, .72, .07)))
        assert (j['rule'], j['decision']) == ('MODEL', d), (v, j)


def test_a_shorter_season_file_does_not_wipe_newer_days(tmp_path):
    import keep
    f = tmp_path / '2026.csv'
    head, row = b'\xef\xbb\xbfmatch_id;date;x\n', lambda n, d: b'%d;"2026-12-%02d 10:00:00";"A"\n' % (n, d)
    f.write_bytes(head + row(1, 22) + row(2, 23) + row(3, 28) + row(4, 29))
    with keep.newer(f, tmp_path / 'none.csv'):
        f.write_bytes(head + row(1, 22) + row(9, 23))
    assert f.read_bytes() == head + row(1, 22) + row(9, 23) + row(3, 28) + row(4, 29)
    with keep.newer(f):
        f.write_bytes(head + row(1, 22) + row(5, 30))
    assert f.read_bytes() == head + row(1, 22) + row(5, 30)                    # newer: taken as it is, whatever it left out
    with pytest.raises(OSError), keep.newer(f):
        raise OSError('no connection')
    assert f.read_bytes() == head + row(1, 22) + row(5, 30) and keep.last(b'') == b''


def test_smarkets_is_asked_only_for_what_is_used(tmp_path, monkeypatch):
    """no aces or faults, and each market's contracts once in six hours; a refusal waits as long as they ask for"""
    import json
    import os
    import time
    import urllib.error
    import feeds
    monkeypatch.setattr(feeds, 'LIVE', tmp_path)
    monkeypatch.setattr(feeds.time, 'sleep', lambda s: slept.append(s))
    slept, asked = [], []
    start = feeds.datetime.fromtimestamp(time.time() + 18000, feeds.timezone.utc).isoformat()
    kind = lambda i, n, **k: {'id': i, 'event_id': 'e', 'state': 'open', 'market_type': {'name': n, **k}}
    markets = [kind('1', 'WINNER_2_WAY'), kind('2', 'PLAYER_SET_X_ACES'), kind('3', 'GAMES_OVER_UNDER', param='21.5'), dict(kind('4', 'WINNER_SET', param='1'), state='halted')]
    contracts = {'1': [('11', 'PLAYER_A'), ('12', 'PLAYER_B')], '3': [('31', 'OVER'), ('32', 'UNDER')], '5': [('51', 'PLAYER_A'), ('52', 'PLAYER_B')]}

    def ask(url, name, tries=2):
        asked.append((name, url.split('/')[-3]))
        ids = url.split('/')[-3].split(',')
        x = {'smarkets_events': lambda: {'events': [{'id': 'e', 'name': 'A Bee vs C Dee', 'start_datetime': start, 'full_slug': '/sport/tennis/women-wta/x/y'}]}, 'smarkets_markets': lambda: {'markets': markets},
             'smarkets_contracts': lambda: {'contracts': [{'id': c, 'market_id': m, 'name': n, 'contract_type': {'name': n}, 'state_or_outcome': 'new'} for m in ids for c, n in contracts[m]]},
             'smarkets_quotes': lambda: {c: {'offers': [{'price': 5000, 'quantity': 10 ** 6}], 'bids': []} for m in ids for c, _ in contracts[m]}}[name]()
        return x, 'sha', 'now'
    monkeypatch.setattr(feeds, 'ask', ask)
    one = feeds.smarkets()
    assert {q.bet for q in one} == {('win', 1), ('win', 2), ('total', 'over', 21.5), ('total', 'under', 21.5)}
    assert [a for a in asked if a[0] == 'smarkets_contracts'] == [('smarkets_contracts', '1,3')] and ('smarkets_quotes', '1,3') in asked
    asked.clear()
    assert [(q.bet, q.odds) for q in feeds.smarkets()] == [(q.bet, q.odds) for q in one] and not [a for a in asked if a[0] == 'smarkets_contracts']
    markets.append(kind('5', 'WINNER_SET', param='1'))
    asked.clear()
    assert len(feeds.smarkets()) == 6 and ('smarkets_contracts', '5') in asked                       # only the new one is asked for
    f = tmp_path / 'smarkets_contracts.json'
    old = json.loads(f.read_text())
    f.write_text(json.dumps({k: dict(v, at=time.time() - 7 * 3600) for k, v in old.items()}))
    asked.clear()
    assert len(feeds.smarkets()) == 6 and ('smarkets_contracts', '1,3,5') in asked
    f.write_text('{broken')
    assert len(feeds.smarkets()) == 6
    monkeypatch.undo()
    monkeypatch.setattr(feeds, 'LIVE', tmp_path)
    monkeypatch.setattr(feeds.time, 'sleep', lambda s: slept.append(s))
    for header, wait, away in (({'Retry-After': '17'}, [17], 300), ({'Retry-After': '900'}, [], 900), ({'Retry-After': 'Fri, 01 Jan'}, [6], 300), ({}, [6], 300)):
        slept.clear()
        monkeypatch.setattr(feeds.urllib.request, 'build_opener', lambda *a: type('O', (), {'open': lambda s, r, timeout: (_ for _ in ()).throw(urllib.error.HTTPError('u', 429, 'x', header, None))})())
        with pytest.raises(urllib.error.HTTPError):
            feeds.smarkets()
        assert slept == wait and abs(float((tmp_path / 'smarkets_wait.txt').read_text()) - time.time() - away) < 5
        with pytest.raises(RuntimeError, match='asked us to wait'):                                  # and the next round does not knock
            feeds.smarkets()
        assert slept == wait
        (tmp_path / 'smarkets_wait.txt').unlink()


def test_the_city_comes_before_the_country():
    """31 December 2026: 'wta brisbane australia women singles' was taken for the United Cup, whose place our files call Australia"""
    import pandas as pd
    import late
    row = lambda tour, level, surface, event, day, city: dict(tour=tour, level=level, surface=surface, event=event, day=pd.Timestamp(day), city=city)
    e = pd.DataFrame([row('wta', 'tour', 'hard', 'Hobart International - Hobart', '2026-01-10', 'hobart'), row('wta', 'tour', 'hard', 'Brisbane International - Brisbane', '2026-01-11', 'brisbane'), row('wta', 'chall', 'hard', 'W40 Mexico City', '2026-03-01', 'w mexico city'),
                      row('wta', 'tour', 'hard', 'Abierto Mexicano - Acapulco', '2026-02-20', 'acapulco'), row('wta', 'chall', 'clay', 'Montevideo Open - Uruguay', '2026-11-01', 'uruguay'), row('wta', 'tour', 'hard', 'United Cup - Australia', '2026-12-29', 'australia')])
    name = lambda *t: players.competition(list(t), 'wta', e)['event']
    smk = 'wta wta brisbane australia women singles'
    assert name('WTA Brisbane - Qualifiers', smk, 'Brisbane International, Qualification') == name(smk) == 'Brisbane International - Brisbane'
    assert name('united cup united cup') == name('United Cup Women Singles - Round Robin') == 'United Cup - Australia'
    assert name('wta wta hobart australia women singles') == 'Hobart International - Hobart' and name('wta wta acapulco mexico women singles') == 'Abierto Mexicano - Acapulco'
    assert name('challenger montevideo uruguay') == 'Montevideo Open - Uruguay'                      # the country alone still finds an event our files know by it
    r = players.competition(['wta wta canberra australia women singles'], 'wta', e)
    assert not r['rated'] and r['event'].startswith('wta wta canberra')                              # a place we do not know is not guessed
    s = {'open': .5, 'feat_event': 'B', 'late': {'brain': 'x', 'open': .5, 'event': 'A'}}
    assert late.stale(s, 'x') and not late.stale(dict(s, feat_event='A'), 'x')


def test_only_the_owner_of_the_ledger_can_start_a_round(tmp_path, monkeypatch, capsys):
    """31 December 2026: 'desk.py --help' ran a real round on a computer that was not the desk"""
    ran = []
    monkeypatch.setattr(desk, 'round_once', lambda *a: ran.append(1) or ([], {}))
    monkeypatch.setattr(desk, 'ready_brain', lambda: ())
    monkeypatch.setattr(desk, 'fresh_notes', lambda: None)
    monkeypatch.setattr(desk, 'push', lambda: None)
    monkeypatch.setattr(desk.loop, 'busy', lambda: False)
    monkeypatch.setattr(desk.loop, 'NEXT', tmp_path / 'next')
    monkeypatch.setattr(feeds, 'LIVE', tmp_path)
    monkeypatch.setattr(desk, 'DESK', 'cloud')
    monkeypatch.setattr(desk, 'PUSH', False)

    def go(*words):
        ran.clear()
        monkeypatch.setattr(sys, 'argv', ['desk.py', *words])
        try:
            desk.main()
        except SystemExit as e:
            return len(ran), e.code
        return len(ran), 0
    monkeypatch.setattr(ledger, 'FILE', desk.HERE / 'paper' / 'ledger.jsonl')
    assert go('--help') == go('-h') == go('help') == go('once', '--dry') == (0, 2)
    assert go() == go('once') == (0, desk.loop.OVER)                      # not the owner: refused
    assert go('once', '--desk=pc') == go('once', '--inside', '--desk=pc') == (1, 0)
    monkeypatch.setattr(desk, 'DESK', 'cloud')
    monkeypatch.setattr(ledger, 'FILE', tmp_path / 'copy.jsonl')
    assert go('once') == (1, 0)                                           # a copy is anybody's
