"""Rule LATE: the arithmetic of a bet, both sides alike, the marks on invented seasons, and the facts from a few players' files equal to those from everybody's"""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import decide
import late

L, S = late.L, late.S


def quote(venue, side, odds, size=500.):
    return {'venue': venue, 'bet': ('win', side), 'odds': odds, 'raw': odds, 'size': size, 'ref': 'r', 'receipt': 'x', 'seen': '2027-01-05T11:40:00+00:00'}


def test_a_bet_is_what_the_rule_says():
    now, c = .5, .2                                              # we say 55.0% for side 1
    p, b = late.decide([quote('pinnacle', 1, 1.9), quote('pinnacle', 2, 1.9), quote('kalshi', 1, 1.95), quote('smarkets', 1, 1.8), quote('matchbook', 1, 1.99)], now, c, decide.GROUP)
    assert abs(p - S(.2)) < 1e-9 and {(x['venue'], x['decision'], x['bet'][1]) for x in b} == {('pinnacle', 'BET', 1), ('kalshi', 'WATCH', 1), ('matchbook', 'BET', 1)}
    assert all(x['rule'] == 'LATE' and x['family'] == 'late' and abs(x['edge'] - (S(.2) * x['odds'] - 1)) < 1e-4 for x in b)
    none = lambda q, **k: late.decide([q], now, c, decide.GROUP, **k)[1]
    assert not none(quote('pinnacle', 1, 1.85)) and not none(quote('pinnacle', 1, 2.2)) and not none(quote('pinnacle', 1, 1.9, 5.)) and not none(quote('unibet', 1, 1.9)) and not none({**quote('pinnacle', 1, 1.9), 'bet': ('set', 1, 1)})
    assert none(quote('pinnacle', 1, 1.9), stop={'uk', 'pinnacle'})[0]['decision'] == 'WATCH' and none(quote('pinnacle', 1, 1.9), stop={'uk'})[0]['decision'] == 'BET'
    assert (lambda x: (x['decision'], x['why']))(none(quote('smarkets', 1, 1.9), stop={'uk'})[0]) == ('WATCH', 'STOPPED_BY_W2')
    _, m = late.decide([quote('pinnacle', 2, 1.9)], 1 - now, -c, decide.GROUP)                  # the players the other way round
    assert m[0]['bet'][1] == 2 and abs(m[0]['edge'] - (S(.2) * 1.9 - 1)) < 1e-4


def test_the_model_is_the_one_that_was_learned(tmp_path, monkeypatch):
    o = late.model()
    X = pd.DataFrame(np.random.default_rng(1).normal(0, 1, (50, len(o['cols']))), columns=o['cols'])
    assert np.allclose(late.ask(X), -late.ask(X * np.array(o['sign'])), atol=1e-9)            # swapped players, opposite answer
    z = json.loads((late.HERE / 'late' / 'model.json').read_text())
    z['b'][0] += .001
    (tmp_path / 'late').mkdir()
    (tmp_path / 'late' / 'model.json').write_text(json.dumps(z))
    monkeypatch.setattr(late, 'HERE', tmp_path)
    late.model.cache_clear()
    with pytest.raises(ValueError, match='not the file'):
        late.model()
    late.model.cache_clear()


def book(true, n=4600, edge=0.):
    r, t = np.random.default_rng(5), datetime(2027, 1, 2, tzinfo=timezone.utc)
    out = []
    for i in range(n):
        p, c = float(S(r.normal(0, .8))), float(r.normal(0, .3))
        y, when = r.random() < S(L(p) + c * true), (t + timedelta(hours=1.5 * i)).isoformat()
        out.append({'kind': 'late', 'match': 'm%d' % i, 'start': when, 'now': p, 'correction': c})
        b = [] if i % 2 else [{'n': i, 'rule': 'LATE', 'venue': 'pinnacle', 'outcome': 1 if (w := r.random() < .5 * (1 + edge)) else -1, 'profit': 1. if w else -1.}, {'n': -i, 'rule': 'LATE', 'venue': 'kalshi', 'watch': True, 'outcome': 1, 'profit': 9.}, {'n': 10 ** 6 + i, 'rule': 'OPEN', 'venue': 'pinnacle', 'outcome': 1, 'profit': 9.}]
        out.append({'kind': 'result', 'match': 'm%d' % i, 'status': 'done', 'winner': 1 if y else 2, 'bets': b})
    return out


def test_the_marks_on_invented_seasons():
    good, bad = '\n'.join(late.page(book(1, edge=.12))), '\n'.join(late.page(book(0, edge=-.12)))
    assert 'on the first 4000' in good and good.count('**holds**') == 2 and 'Stopped' not in good
    assert bad.count('**fails**') == 2 and 'Stopped by its own rule L3 after' in bad and late.stopped(book(0, edge=-.12)) % 500 == 0
    few = '\n'.join(late.page(book(1, 300)))
    assert 'holds' not in few and 'Far too early' in few and late.page([]) == []


def test_the_lowest_price_is_the_rules_own_limit():
    r = np.random.default_rng(2)
    for p in r.uniform(.05, .97, 400):
        z = late.least(p)
        bets = lambda o: bool(late.decide([quote('smarkets', 1, o)], p, 0., decide.GROUP)[1])
        if z is None:
            assert not any(bets(o) for o in np.arange(1.2, 5.005, .01).round(2))
        else:
            assert bets(z[0]) and bets(z[1]) and not bets(round(z[0] - .01, 2)) and not bets(round(z[1] + .01, 2))


def uk_book(edge, n=1100):
    r, t, out = np.random.default_rng(6), datetime(2027, 1, 2, tzinfo=timezone.utc), []
    for i in range(n):
        when = (t + timedelta(hours=3 * i)).isoformat()
        w = r.random() < .5 * (1 + edge)
        out.append({'kind': 'late', 'match': 'm%d' % i, 'start': when, 'now': .5, 'correction': .1})
        out.append({'kind': 'settled', 'match': 'm%d' % i, 'bets': [{'n': 2 * i, 'rule': 'LATE', 'venue': 'smarkets', 'outcome': 1 if w else -1, 'profit': 1. if w else -1.}, {'n': 2 * i + 1, 'rule': 'LATE', 'venue': 'pinnacle', 'outcome': 1 if i % 2 else -1, 'profit': 1. if i % 2 else -1.}]})
    return out


def test_the_uk_record_stands_alone():
    lose, win = uk_book(-.2), uk_book(.2, 2100)
    assert late.halted(lose) == {'uk'} and late.halted(win) == set() == late.halted([]) and late.halted(book(0, edge=-.12)) == {'uk', 'pinnacle'}
    line = lambda n, z: '| %s | %d |' % (n, len(z))
    page = '\n'.join(late.uk_page(win, [{'venue': 'smarkets'}, {'venue': 'pinnacle'}, {'venue': 'pinnacle'}], line))
    assert '2100 settled UK bets' in page and 'first 2000 bets' in page and '**holds**' in page and '| **UK** | 1 |' in page and 'yardstick (not open to the UK) | 2 |' in page
    assert 'stopped by W2' in '\n'.join(late.uk_page(lose, [], line)) and late.uk_page([], [], line) == []
    assert len(late.record(win, late.UK)[1]) == 2100 == len(late.record(win)[1])


def test_only_matches_not_started_are_worth_taking():
    row = lambda m, start, c: {'kind': 'late', 'match': m, 'names': ['Ann ' + m, 'Bea ' + m], 'start': start, 'correction': c, 'least': [late.least(.55), late.least(.45)]}
    b = [row('x', '2027-01-05T12:20:00+00:00', .1), row('y', '2027-01-05T12:10:00Z', -.1), row('gone', '2027-01-05T11:59:00+00:00', .1), {'kind': 'late', 'match': 'old', 'start': '2027-01-05T13:00:00+00:00'}]
    page = late.now_page(b, '2027-01-05T12:00:00+00:00', lambda s: s[11:16])
    rows = [z for z in page if z.startswith('| 1')]
    assert len(rows) == 2 and rows[0].startswith('| 12:10 | Ann y v Bea y | **Bea y** | 2.27 | 2.55 | Ann y | 1.86 | 2.09') and '**Ann x** | 1.86 | 2.09' in rows[1]
    assert 'No match is that close' in '\n'.join(late.now_page(b, '2027-01-05T14:00:00+00:00', str))


def test_nothing_is_written_after_the_start():
    import desk
    now = datetime(2027, 1, 5, 12, tzinfo=timezone.utc)
    row = lambda m, s: ('late', {'start': (now + timedelta(minutes=m)).isoformat(), 'seen': (now - timedelta(minutes=s)).isoformat()})
    assert len(desk.in_time([row(5, 1), row(-1, 1), row(5, 4)], now)) == 1


def test_a_few_players_files_give_everybodys_facts(tmp_path, monkeypatch):
    live = late.lab()
    import history as h
    r, n = np.random.default_rng(3), 3000
    two = np.array([r.choice(60, 2, replace=False) for _ in range(n)]) + 100
    day = pd.Timestamp('2025-01-01') + pd.to_timedelta(np.sort(r.integers(0, 400, n)), 'D')
    d = pd.DataFrame({'id': np.arange(n), 'day': day, 'when': day + pd.Timedelta('14h'), 'tour': 'atp', 'level': r.choice(['itf', 'chall', 'tour'], n), 'event': r.choice(['Rome', 'Paris', 'Lyon'], n), 'surface': r.choice(['hard', 'clay'], n), 'best_of': 3, 'status': r.choice(['done', 'ret'], n, p=[.95, .05]),
                      'w': two[:, 0], 'l': two[:, 1], 'w_name': 'a', 'l_name': 'b', 'sets': [[[6, int(r.integers(0, 5))], [7, 6]] for _ in range(n)], 'winner_hand': 'R', 'loser_hand': None, 'winner_ht': 180. + two[:, 0] % 9, 'loser_ht': np.nan, 'winner_age': 25., 'loser_age': np.nan, 'winner_rank': two[:, 0] * 1., 'loser_rank': two[:, 1] * 1.})
    p = r.uniform(.3, .7, n)
    d['w_open'], d['l_open'], d['w_close'], d['l_close'] = 1 / p, 1 / (1 - p), 1 / (p + .02), 1 / (.98 - p)
    for s in ('w_', 'l_'):
        sv = r.integers(50, 90, n)
        for k, q in (('ace', .06), ('df', .04), ('svpt', 1), ('1stIn', .6), ('1stWon', .42), ('2ndWon', .2), ('bpSaved', .05), ('bpFaced', .09)):
            d[s + k] = np.round(sv * q * r.uniform(.9, 1.1, n) if q < 1 else sv).astype(float)
    d.to_parquet(tmp_path / 'facts_2025.parquet')
    who = live.people(d)
    who.to_parquet(tmp_path / 'people.parquet')
    assert late.history(tmp_path, {100, 101}).shape[0] == (d[['w', 'l']].isin([100, 101])).any(axis=1).sum()
    ask = [dict(key=str(i), start='2026-03-01T12:00:00+00:00', tour='atp', level='tour', surface='hard', best_of=3, event='Rome', a=a, b=b, opened=q) for i, (a, b, q) in enumerate([(100, 101, .6), (102, 103, .4), (101, 100, .4)])]
    monkeypatch.setattr(live, 'sport', lambda f: pd.DataFrame({'d_x_S': np.zeros(len(f))}))
    sport = pd.DataFrame({'key': ['0', '1', '2']})
    x = late.facts(tmp_path, ask, sport)
    monkeypatch.setattr(late, 'history', lambda where, players: d)                       # everybody
    y = late.facts(tmp_path, ask, sport)
    cols = [c for c in x if c.endswith('_P')]
    assert len(cols) > 100 and np.allclose(x[cols].to_numpy(float), y[cols].to_numpy(float), atol=1e-5, equal_nan=True)
    f = np.array([-1. if c.startswith('d_') else 1. for c in cols])
    assert np.allclose(x[cols].iloc[0].to_numpy(float), x[cols].iloc[2].to_numpy(float) * f, atol=1e-5, equal_nan=True)      # asked the other way round
    assert str(x.last1[0].date()) == str(d[(d.w == 100) | (d.l == 100)].day.max().date())


def test_the_facts_are_made_early_only_for_the_reader():
    assert late.make_now([(61, 'itf'), (60, 'itf')], False) and not late.make_now([(61, 'tour'), (179, 'itf')], False) and not late.make_now([], True)
    assert late.make_now([(170, 'chall')], True) and not late.make_now([(61, 'itf')], True)
    made = {'c': .1, 'brain': 'b1', 'open': .5}
    assert late.stale({'open': .5}, 'b1') and late.stale({'open': .5, 'late': made}, 'b2') and late.stale({'open': .55, 'late': made}, 'b1')
    assert not late.stale({'open': .5, 'late': made}, 'b1') and not late.stale({'open': .5, 'late': {'c': .1, 'brain': 'b1'}}, 'b1')
