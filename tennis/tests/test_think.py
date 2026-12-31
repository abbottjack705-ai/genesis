"""The AI layer: what it may ask, what an answer must look like, when it steps aside, and that it cannot touch rule LATE. No AI is started here"""
import json
import time
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

import decide
import desk
import late
import think

T = datetime(2027, 1, 5, 10, tzinfo=timezone.utc)                                 # a Tuesday
FACT = {'about': 'Ann Bee', 'fact': 'She retired hurt.', 'source': 'https://www.wtatennis.com/news/1', 'published': '2027-01-04', 'kind': 'FACT'}


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setattr(think, 'ROOT', tmp_path / 'think')
    think.ROOT.mkdir()
    started = []
    monkeypatch.setattr(think.subprocess, 'Popen', lambda *a, **k: started.append(a[0]))
    monkeypatch.setattr(think.loop, 'booted', lambda: 0.)
    return started


def match(key='wta:1:2:2027-01-05', level='tour', minutes=100, now=.5, c=.2, odds=1.9, venue='smarkets', side=1):
    return {'key': key, 'names': ['Ann Bee', 'Cat Dee'], 'event': 'Auckland', 'level': level, 'surface': 'hard', 'start': (T + timedelta(minutes=minutes)).isoformat(), 'minutes': minutes, 'now': now, 'c': c,
            'quotes': [{'venue': venue, 'bet': ('win', side), 'odds': odds, 'size': 100.}]}


def test_the_nfl_goes_first():
    t = lambda *a: datetime(*a, tzinfo=timezone.utc)
    assert think.order(T) == ('claude', 'gpt')
    for x in (t(2026, 12, 31, 18), t(2027, 1, 1, 4), t(2027, 1, 2, 10), t(2027, 1, 3, 3), t(2027, 1, 3, 12), t(2027, 1, 4, 4), t(2027, 1, 4, 20)):       # Thursday night, Saturday, Sunday, Monday night
        assert think.order(x) == ('gpt',), x
    for x in (t(2026, 12, 31, 16), t(2027, 1, 1, 12), t(2027, 1, 2, 7), t(2027, 1, 4, 10), t(2027, 3, 7, 12)):
        assert think.order(x)[0] == 'claude', x


def test_the_programs_get_no_files_and_no_commands(monkeypatch):
    monkeypatch.setattr(think.shutil, 'which', lambda n: '/x/' + n)
    c, g = think.command('claude', 'o'), think.command('gpt', 'o')
    assert c[c.index('--tools') + 1] == 'WebSearch,WebFetch' == c[c.index('--allowedTools') + 1] and {'--restricted', '--strict-mcp-config', '--no-session-persistence'} <= set(c) and not any('dangerous' in x or 'bypass' in x for x in c + g)
    assert g[g.index('--sandbox') + 1] == 'read-only'
    monkeypatch.setattr(think.shutil, 'which', lambda n: None)
    with pytest.raises(FileNotFoundError):
        think.command('gpt', 'o')


def test_a_refused_ai_hands_over(monkeypatch):
    def ask(who, *a):
        if who == 'claude':
            raise think.Spent()
        return 'answer', None
    monkeypatch.setattr(think, 'ask', ask)
    assert think.either('q', 1, T) == ('gpt', 'answer', None)
    monkeypatch.setattr(think, 'ask', lambda who, *a: (_ for _ in ()).throw(think.Spent()))
    with pytest.raises(think.Spent):
        think.either('q', 1, T)


def test_an_answer_is_cut_to_the_agreed_form():
    v = lambda **k: think.verdict({'verdict': 'LEAVE', 'lean': 0, 'why': 'w', 'facts': [FACT], **k})
    two = [FACT, {**FACT, 'source': 'https://www.bbc.co.uk/sport/1'}]
    assert v()['verdict'] == 'LEAVE' and v(facts=[])['verdict'] == 'FINE' and v(facts=[{**FACT, 'kind': 'OPINION'}])['cut_from'] == 'LEAVE'
    assert v(verdict='LEAN', lean=.9, facts=two)['lean'] == .3 and v(verdict='LEAN', lean=-.1, facts=two)['lean'] == -.1
    assert v(verdict='LEAN', lean=.1)['verdict'] == 'FINE' and v(verdict='LEAN', lean=.1, facts=[FACT, {**FACT, 'source': 'https://wtatennis.com/other'}])['lean'] == 0. and v(verdict='LEAN', lean='x', facts=two)['verdict'] == 'FINE'
    assert v(verdict='FINE', lean=.2)['lean'] == 0.
    for bad in ({'source': 'ftp://x.y/z'}, {'source': 'somewhere'}, {'published': 'last week'}, {'kind': 'RUMOUR'}, {'fact': ''}):
        assert think.facts([{**FACT, **bad}]) == []
    assert think.facts([FACT], {'bbc.co.uk/sport/1'}) == [] and think.facts([FACT], {'wtatennis.com/news/1'}) and think.facts('no') == []
    assert '|' not in v(why='a|b\n`c` <script>')['why'] and len(v(why='x' * 999)['why']) == 240
    with pytest.raises(ValueError):
        v(verdict='BET')
    assert think.the_json('Here: {"a": 1} and then ```json\n{"verdict": "FINE", "facts": [{"x": {}}]}\n```')['verdict'] == 'FINE'
    with pytest.raises(ValueError):
        think.the_json('nothing {here')


def test_only_matches_near_a_bet_get_a_check():
    keys = lambda *ms: [m['key'] for m in think.nearest(list(ms), late)]
    assert keys(match()) and not keys(match(level='itf')) and not keys(match(minutes=44)) and not keys(match(minutes=181)) and not keys(match(c=None)) and not keys(match(odds=1.80)) and not keys(match(odds=2.2)) and not keys(match(venue='kalshi'))
    assert keys(match('a', odds=1.83), match('b', odds=1.95), match('c', odds=1.88)) == ['b', 'c', 'a']
    m = think.nearest([match(side=2, c=-.2)], late)[0]
    assert m['side'] == 2 and abs(m['ours'] - late.S(.2)) < 1e-3 and 'quotes' not in m


def test_a_day_of_the_desk(root):
    turn = lambda ms, t=T, decided=frozenset(), done=frozenset(): think.turn(ms, late, set(decided), set(done), t)
    assert turn([match()]) == [] and not root                                      # off: nothing
    (think.ROOT / 'on').write_text('x')
    assert turn([match()]) == [] and len(root) == 1                                # the briefing first
    assert turn([match()]) == [] and len(root) == 1                                # it is still at work
    day = think.ROOT / '20270105'
    think.write(day / 'brief.out', {'job': 'brief', 'facts': [FACT]})
    for i in range(9):
        turn([match('wta:%d:2:2027-01-05' % i)])
        f = next((x for x in day.glob('check_*.json') if not x.with_suffix('.out').exists()), None)
        if f:
            q = json.loads(f.read_text())
            assert q['brief'] == [FACT] and 'quotes' not in q['match']
            think.write(f.with_suffix('.out'), {'match': q['match']['key'], 'names': q['match']['names'], 'start': q['match']['start'], 'side': 1, 'verdict': 'LEAVE', 'lean': 0., 'why': 'secret reason', 'facts': [FACT], 'by': ['claude', 'claude'], 'done': 'z'})
    assert len(list(day.glob('check_*.json'))) == think.CHECKS and len(root) == 1 + think.CHECKS
    rows = turn([], decided={'wta:0:2:2027-01-05'}, done={'wta:1:2:2027-01-05'})
    assert {r['match'][4] for _, r in rows} == {'2', '3', '4', '5'} and all(k == 'check' for k, _ in rows) and 'secret' not in json.dumps(rows) and 'wtatennis' not in json.dumps(rows)
    assert turn([], t=T + timedelta(minutes=101)) == []                             # started: too late
    assert len(desk.in_time([(k, dict(r, start=(T + timedelta(minutes=m)).isoformat())) for k, r in rows[:1] for m in (5, -1)], T)) == 1


def test_a_failed_job_says_nothing(root, monkeypatch):
    (think.ROOT / 'on').write_text('x')
    monkeypatch.setattr(think, 'ask', lambda *a: ('I could not find anything.', None))
    f = think.start('check_x', {'job': 'check', 'match': {**{k: v for k, v in match().items() if k not in ('quotes', 'c')}, 'side': 1, 'ours': .55, 'market': .5}, 'brief': []}, T)
    think.run(f)
    assert 'ValueError' in json.loads(f.with_suffix('.out').read_text())['failed'] and think.turn([], late, set(), set(), T) == []
    answers = iter([json.dumps({'facts': [FACT], 'summary': 's'}), json.dumps({'verdict': 'LEAVE', 'why': 'hurt', 'facts': [FACT]})])
    asked = []
    monkeypatch.setattr(think, 'ask', lambda who, prompt, minutes: (asked.append(prompt), (next(answers), None))[1])
    think.run(f)
    r = json.loads(f.with_suffix('.out').read_text())
    assert r['verdict'] == 'LEAVE' and len(r['by']) == 2 and '55%' not in asked[0] and 'bet on Ann Bee' in asked[1] and 'She retired hurt.' in asked[1]
    f.touch()
    f.with_suffix('.out').unlink()
    assert think.running() == [f] and (time.sleep(0) or True)


def book(stopped_wins, others_win, n=1200, true=0.):
    r, out = np.random.default_rng(4), []
    for i in range(n):
        k, start, v = 'm%d' % i, (T + timedelta(hours=6 * i)).isoformat(), ('LEAVE', 'LEAN', 'FINE', 'FINE')[i % 4]
        lean = float(r.choice([-.2, .2])) if v == 'LEAN' else 0.
        out += [{'kind': 'check', 'match': k, 'start': start, 'verdict': v, 'lean': lean}, {'kind': 'late', 'match': k, 'start': start, 'now': .5, 'correction': 0., 'says': .5}]
        w = r.random() < (stopped_wins if v == 'LEAVE' else others_win)
        b = [{'n': i, 'rule': 'LATE', 'venue': z, 'outcome': 1 if w else -1, 'profit': 1. if w else -1.} for z in ('smarkets', 'pinnacle')]
        out.append({'kind': 'result', 'match': k, 'status': 'done', 'winner': 1 if r.random() < late.S(true * lean) else 2, 'bets': b})
    return out


def test_its_marks_on_invented_seasons():
    good, bad = '\n'.join(think.page(book(.35, .55))), '\n'.join(think.page(book(.7, .45)))
    assert 'first 200 stopped' in good and good.count('**holds**') == 1 and 'A3' not in good and think.advice(book(.35, .55))
    assert 'A3: the stopped ones did better' in bad and not think.advice(book(.7, .45)) and think.advice([]) and think.page([]) == []
    a, b, _ = think.record(book(.5, .5))
    assert len(a) == 1200 and len(b) == 300
    assert think.leans(think.record(book(.5, .5, true=6.))[1])[1] > 0 > think.leans(think.record(book(.5, .5, true=-6.))[1])[1]


def test_it_cannot_change_rule_late():
    import inspect
    assert 'think' not in inspect.getsource(late) and 'check' not in inspect.getsource(late.decide)
    q = [{'venue': 'smarkets', 'bet': ('win', 1), 'odds': 1.9, 'raw': 1.9, 'size': 100., 'ref': '', 'receipt': '', 'seen': ''}]
    assert late.record(book(.5, .5, 40))[0] == late.record([r for r in book(.5, .5, 40) if r['kind'] != 'check'])[0] and late.decide(q, .5, .2, decide.GROUP)[1]
