"""The AI layer: what it may ask, what an answer must look like, when it steps aside, and that it cannot touch rule LATE. No AI is started here"""
import json
import os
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
    monkeypatch.setattr(think, 'CLAUDE_FROM', T - timedelta(days=99))               # the ordinary days, from 5 January 2027 on
    return started


def match(key='wta:1:2:2027-01-05', level='tour', minutes=100, now=.5, c=.2, odds=1.9, venue='smarkets', side=1):
    return {'key': key, 'names': ['Ann Bee', 'Cat Dee'], 'event': 'Auckland', 'level': level, 'surface': 'hard', 'start': (T + timedelta(minutes=minutes)).isoformat(), 'minutes': minutes, 'now': now, 'c': c, 'source': 'pinnacle',
            'quotes': [{'venue': venue, 'bet': ('win', side), 'odds': odds, 'size': 100.}]}


def test_the_nfl_goes_first(root, monkeypatch):
    t = lambda *a: datetime(*a, tzinfo=timezone.utc)
    assert think.order(T) == ('claude', 'gpt')
    for x in (t(2026, 12, 31, 18), t(2027, 1, 1, 4), t(2027, 1, 2, 10), t(2027, 1, 3, 3), t(2027, 1, 3, 12), t(2027, 1, 4, 4), t(2027, 1, 4, 20)):       # its list missing: Thursday night, Saturday, Sunday, Monday night
        assert think.order(x) == ('gpt',), x
    for x in (t(2026, 12, 31, 16), t(2027, 1, 1, 12), t(2027, 1, 2, 7), t(2027, 1, 4, 10), t(2027, 3, 7, 12)):
        assert think.order(x)[0] == 'claude', x
    k = think.kickoffs('next: nothing\n2026_17_BAL_CIN Fri 01:15 note 29 h old\n2026_17_WAS_JAX Sat 21:30 note none\nx Sun 9\n', t(2026, 12, 31, 14))
    assert k == [t(2027, 1, 1, 1, 15), t(2027, 1, 2, 21, 30)] and think.kickoffs('a_b_c Fri 01:15 z', t(2027, 1, 1, 3)) == k[:1]
    need = lambda x: think.nfl_needs_it(x, False, k)
    assert need(t(2026, 12, 31, 19, 15)) and need(t(2027, 1, 1, 1, 30)) and not need(t(2026, 12, 31, 19, 14)) and not need(t(2027, 1, 1, 1, 31)) and not need(t(2027, 1, 2, 10))
    assert think.nfl_needs_it(T, True, []) and think.nfl_needs_it(t(2027, 1, 3, 12), False, [])


def test_until_the_fifth_only_chatgpt_is_asked(root, monkeypatch):
    monkeypatch.setattr(think, 'CLAUDE_FROM', think.tandem.FULL_FROM)
    t = lambda *a: datetime(*a, tzinfo=timezone.utc)
    for x in (t(2026, 12, 31, 16), t(2027, 1, 1, 12), t(2027, 1, 3, 12), t(2027, 1, 5, 11, 59)):
        assert think.order(x) == ('gpt',)
    assert think.order(t(2027, 1, 5, 12))[0] == 'claude'
    asked, day = [], think.ROOT / '20270101'
    day.mkdir()
    monkeypatch.setattr(think, 'ask', lambda who, *a: (asked.append(who), ({}, set(), set(), {}))[1])
    for n, x, ok in ((2, t(2027, 1, 1, 12), True), (3, t(2027, 1, 1, 12), False), (3, t(2027, 1, 1, 4), False), (0, t(2027, 1, 3, 14, 59), True), (0, t(2027, 1, 3, 15), False), (0, t(2027, 1, 3, 21, 59), False), (0, t(2027, 1, 3, 22), True)):       # three a day, and none while the NFL's Sunday is read
        for f in day.glob('*.out'):
            f.unlink()
        for i in range(n):
            think.write(day / ('check_%d.out' % i), {'asked_of': ['gpt']})
        asked.clear()
        if ok:
            think.either('brief', 'x', x)
        else:
            with pytest.raises(think.Spent):
                think.either('brief', 'x', x)
        assert asked == (['gpt'] if ok else [])


def test_it_reads_the_nfl_desk(root, tmp_path, monkeypatch):
    n = tmp_path / 'nfl'
    (n / 'live').mkdir(parents=True)
    (think.ROOT / 'settings.json').write_text(json.dumps({'nfl': str(n), 'nfl_python': 'py'}))
    ran = []
    monkeypatch.setattr(think.subprocess, 'run', lambda c, **k: (ran.append(c), type('R', (), {'returncode': 0, 'stdout': 'a_b_c Sat 21:30 note none'}))[1])
    now = think.now_()
    beat = lambda **k: (n / 'live' / 'desk.json').write_text(json.dumps({'at': now.isoformat(), 'researching': [], 'reading': False, 'ai': 'claude', **k}))
    beat()
    busy, games, on_gpt = think.nfl(now)
    assert (busy, on_gpt) == (False, False) and len(games) == 1 and ran == [['py', '-B', '-X', 'utf8', 'desk.py', 'plan']]
    beat(researching=['x'])
    assert think.nfl(now)[0] and len(ran) == 1 and think.order(now) == ('gpt',)     # its list is asked once in three hours
    beat(reading=True, ai='gpt')
    assert think.order(now) == ('claude',)                                          # the owner has set the NFL to the other one
    assert think.nfl(now + timedelta(hours=1))[::2] == (False, False)               # an old sign of life counts for nothing


def test_the_programs_get_no_files_and_no_commands(root, monkeypatch, tmp_path):
    monkeypatch.setattr(think.shutil, 'which', lambda n: '/x/' + n)
    c, g = think.command('claude', 'against', tmp_path, tmp_path), think.command('gpt', 'brief', tmp_path, tmp_path)
    assert c[c.index('--tools') + 1] == 'WebSearch,WebFetch' == c[c.index('--allowedTools') + 1] and {'--safe-mode', '--strict-mcp-config', '--no-session-persistence'} <= set(c) and c[c.index('--permission-mode') + 1] == 'dontAsk' and 'WebFetch(domain:bet365.com)' in c[c.index('--disallowedTools') + 1]
    assert not any('dangerous' in x or 'bypass' in x for x in c + g) and g[g.index('--sandbox') + 1] == 'read-only' and {'shell_tool', 'unified_exec', 'computer_use', 'apps'} <= {g[i + 1] for i, x in enumerate(g) if x == '--disable'} and '--model' not in c and '-m' not in g
    (think.ROOT / 'settings.json').write_text(json.dumps({'models': {'claude': {'against': 'strong'}, 'gpt': 'other'}}))
    assert think.command('claude', 'against', tmp_path, tmp_path)[-1] and 'strong' in think.command('claude', 'against', tmp_path, tmp_path) and 'strong' not in think.command('claude', 'brief', tmp_path, tmp_path) and 'other' in think.command('gpt', 'brief', tmp_path, tmp_path)
    for k in ('ODDSPAPI_KEY', 'ANTHROPIC_API_KEY', 'claude_x', 'GENESIS_TENNIS_LEDGER', 'MY_PASSWORD'):
        assert think.PRIVATE.search(k)
    assert not think.PRIVATE.search('PATH') and not think.PRIVATE.search('USERPROFILE')
    monkeypatch.setattr(think.shutil, 'which', lambda n: None)
    with pytest.raises(FileNotFoundError):
        think.command('gpt', 'brief', tmp_path, tmp_path)


def program(monkeypatch, lines, answer=None, code=0):
    """a stand-in for either program"""
    class P:
        returncode, pid = code, 1

        def __init__(self, c, **k):
            self.c, self.env = c, k['env']

        def communicate(self, text, timeout):
            if answer is not None:
                think.Path(self.c[self.c.index('-o') + 1]).write_text(answer)
            return '\n'.join(x if isinstance(x, str) else json.dumps(x) for x in lines), ''
    monkeypatch.setattr(think.subprocess, 'Popen', P)
    monkeypatch.setattr(think.shutil, 'which', lambda n: '/x/' + n)


def test_reading_claude(root, monkeypatch):
    use = lambda i, name, u: {'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'id': i, 'name': name, 'input': {'url': u} if u else {'query': 'q'}}]}}
    back = lambda i, c, **k: {'type': 'user', 'message': {'content': [{'type': 'tool_result', 'tool_use_id': i, 'content': c, **k}]}}
    lines = ['not json', {'type': 'user', 'message': 'a string'}, use(1, 'WebFetch', 'https://www.a.com/x/'), back(1, 'see https://evil.com/z'), use(2, 'WebFetch', 'https://b.com/y'), back(2, 'gone', is_error=True), use(3, 'WebSearch', ''), back(3, [{'type': 'text', 'text': '{"url":"https://c.com/w"}'}])]
    program(monkeypatch, lines + [{'type': 'result', 'subtype': 'success', 'structured_output': {'facts': []}, 'total_cost_usd': .2}])
    assert think.ask('claude', 'brief', 'q') == ({'facts': []}, {'a.com/x'}, {'c.com/w'}, {'searches': 1, 'cost': .2})
    program(monkeypatch, [{'type': 'result', 'subtype': 'success', 'is_error': True, 'result': "You've hit your 5-hour limit"}])
    with pytest.raises(think.Spent):
        think.ask('claude', 'brief', 'q')
    program(monkeypatch, [{'type': 'result', 'result': 'I found the usual'}])
    with pytest.raises(RuntimeError):
        think.ask('claude', 'brief', 'q')


def test_reading_chatgpt(root, monkeypatch):
    item = lambda **k: {'type': 'item.completed', 'item': k}
    good = [item(type='reasoning'), item(type='web_search', action={'type': 'open_page', 'url': 'https://a.com/x'}), item(type='web_search', results=[{'ref_id': 'turn1search4', 'url': 'https://b.com/y'}, {'ref_id': 'turn3view0', 'url': 'https://c.com/w'}]), {'type': 'turn.completed'}]
    program(monkeypatch, good, '{"facts": []}')
    assert think.ask('gpt', 'brief', 'q') == ({'facts': []}, {'a.com/x', 'c.com/w'}, {'b.com/y'}, {'searches': 2, 'cost': None})
    program(monkeypatch, good + [item(type='command_execution')], '{"facts": []}')
    with pytest.raises(RuntimeError, match='may not'):
        think.ask('gpt', 'brief', 'q')
    program(monkeypatch, [{'type': 'turn.failed', 'error': {'message': 'You have reached your usage limit'}}], '')
    with pytest.raises(think.Spent):
        think.ask('gpt', 'brief', 'q')


def test_a_refused_ai_hands_over(root, monkeypatch):
    def ask(who, *a):
        if who == 'claude':
            raise think.Spent()
        return {}, set(), set(), None
    monkeypatch.setattr(think, 'ask', ask)
    assert think.either('brief', 'q', T)[0] == 'gpt'
    monkeypatch.setattr(think, 'ask', lambda who, *a: (_ for _ in ()).throw(think.Spent()))
    with pytest.raises(think.Spent):
        think.either('brief', 'q', T)
    monkeypatch.setattr(think, 'ask', ask)
    d = think.ROOT / '20270105'
    d.mkdir()
    for i in range(think.GPT_JOBS):
        assert think.either('brief', 'q', T)[0] == 'gpt'
        think.write(d / ('check_%d.out' % i), {'asked_of': ['claude', 'gpt'], 'failed': 'TimeoutError'})        # one that came to nothing counts as well
    with pytest.raises(think.Spent, match='enough for today'):
        think.either('brief', 'q', T)


def test_an_answer_is_cut_to_the_agreed_form():
    seen = {'wtatennis.com/news/1', 'wtatennis.com/other', 'bbc.co.uk/sport/1'}
    v = lambda opened=seen, shown=(), **k: think.verdict({'verdict': 'LEAVE', 'lean': 0, 'why': 'w', 'facts': [FACT], **k}, opened, shown)
    two = [FACT, {**FACT, 'source': 'https://www.bbc.co.uk/sport/1'}]
    assert v(opened=(), shown=seen)['verdict'] == 'FINE' and len(v(opened=(), shown=seen)['facts']) == 1 and v(verdict='LEAN', lean=float('nan'), facts=two)['verdict'] == 'FINE'
    assert v()['verdict'] == 'LEAVE' and v(facts=[])['verdict'] == 'FINE' and v(facts=[{**FACT, 'kind': 'OPINION'}])['cut_from'] == 'LEAVE'
    assert v(verdict='LEAN', lean=.9, facts=two)['lean'] == .3 and v(verdict='LEAN', lean=-.1, facts=two)['lean'] == -.1
    assert v(verdict='LEAN', lean=.1)['verdict'] == 'FINE' and v(verdict='LEAN', lean=.1, facts=[FACT, {**FACT, 'source': 'https://wtatennis.com/other'}])['lean'] == 0. and v(verdict='LEAN', lean='x', facts=two)['verdict'] == 'FINE'
    assert v(verdict='FINE', lean=.2)['lean'] == 0.
    for bad in ({'source': 'ftp://x.y/z'}, {'source': 'somewhere'}, {'published': 'last week'}, {'kind': 'RUMOUR'}, {'fact': ''}):
        assert think.facts([{**FACT, **bad}], seen) == []
    assert think.facts([FACT], {'bbc.co.uk/sport/1'}) == [] and think.facts([FACT], {'wtatennis.com/news/1'})[0]['read'] and think.facts('no', seen) == []
    tour = {**FACT, 'source': 'https://www.atptour.com/en/news/1'}
    assert think.facts([tour], {'atptour.com/en/news/1'}) == [] and think.closed('m.bet365.com/x') and not think.closed('notbet365.com/x')
    for w in ('I found no injury report for him.', 'No news of an injury was found.', 'There is no evidence of a problem.', 'She did not report anything; nothing was found.'):
        assert think.facts([{**FACT, 'fact': w}], seen) == [], w
    for w in ('She has not played since a knee injury in October.', 'He withdrew from Brisbane with no replacement named.', 'He said he could not serve at full speed.', 'He is under treatment, the tour reports.', 'She has not recovered, says the injury report.'):
        assert think.facts([{**FACT, 'fact': w}], seen), w
    assert '|' not in v(why='a|b\n`c` <script>')['why'] and len(v(why='x' * 999)['why']) == 240
    with pytest.raises(ValueError):
        v(verdict='BET')
    assert think.the_json('Here: {"a": 1} and then ```json\n{"verdict": "FINE", "facts": [{"x": {}}]}\n```')['verdict'] == 'FINE'
    with pytest.raises(ValueError):
        think.the_json('nothing {here')


def test_only_matches_near_a_bet_get_a_check():
    keys = lambda *ms: [m['key'] for m in think.nearest(list(ms), late)]
    assert keys(match()) and not keys({**match(), 'source': 'polymarket'}) and not keys(match(level='itf')) and not keys(match(minutes=44)) and not keys(match(minutes=181)) and not keys(match(c=None)) and not keys(match(odds=1.80)) and not keys(match(odds=2.2)) and not keys(match(venue='kalshi'))
    assert keys(match('a', odds=1.83), match('b', odds=1.95), match('c', odds=1.88)) == ['b', 'c', 'a']
    m = think.nearest([match(side=2, c=-.2)], late)[0]
    assert m['side'] == 2 and abs(m['ours'] - late.S(.2)) < 1e-3 and 'quotes' not in m


def test_half_the_checks_go_to_the_big_matches():
    big = lambda *ms, about=lambda k: None: [m['key'] for m in think.biggest(list(ms), late, T, about)]
    far = dict(match('far', c=-.1, odds=1.7), code=4)                               # nowhere near a bet of ours
    assert think.nearest([far], late) == [] and big(far) == ['far']
    m = think.biggest([far], late, T, lambda k: None)[0]
    assert m['side'] == 2 and m['ours'] > m['market'] and 'quotes' not in m
    for bad in (dict(far, code=2), dict(far, level='chall'), dict(far, rated=False), dict(far, source='kalshi'), dict(far, c=None), match(minutes=50), match(minutes=181), match(venue='pinnacle'), match(odds=3.2)):
        assert big(bad) == [], bad                                                  # qualifying, small events, no price a UK bet could be made at
    ranks = {'x': 90, 'y': 4}
    assert big(dict(far, key='x'), dict(far, key='y'), dict(far, key='s', level='slam'), about=lambda k: {'1': {'rank': ranks.get(k, 300)}, '2': {'rank': 50}}) == ['s', 'y', 'x']
    near, today = match('near', 'chall', odds=1.95), dict(far, key='later', minutes=300, start=(T + timedelta(minutes=300)).isoformat())
    pick = lambda ms, had, free=lambda m: True: (lambda m: m and (m['key'], m['chosen']))(think.next_check(ms, late, T, lambda k: None, free, had))
    assert pick([near, far], []) == ('far', 'big') and pick([near, far], ['big']) == ('near', 'near') and pick([near, far], ['big', 'near']) == ('far', 'big')
    assert pick([near], []) == ('near', 'near') and pick([near, today], ['near'] * 3) is None and pick([near], ['near'] * 3) == ('near', 'near')
    assert pick([near, today], ['near'] * 3, lambda m: m['key'] != 'later') == ('near', 'near')
    assert pick([far], ['big'] * 3) is None and pick([far, near], ['big'] * 3 + ['near'] * 2) == ('near', 'near')


def test_a_day_of_the_desk(root):
    turn = lambda ms, t=T, decided=frozenset(), done=frozenset(): think.turn(ms, late, set(decided), set(done), t)
    assert turn([match()]) == [] and not root                                      # off: nothing
    (think.ROOT / 'on').write_text('x')
    assert turn([{**match(), 'source': 'polymarket'}, {**match(), 'rated': False}, match(level='itf')]) == [] and not root        # nothing LATE may judge: no briefing
    ms = [match('c%d' % i, 'chall', 60 + i) for i in range(9)] + [match('t%d' % i, 'tour', 600 + i) for i in range(9)]
    think.start('trial', {}, T), root.clear()
    assert turn(ms) == [] and len(root) == 0                                       # one job at a time
    (think.ROOT / '20270105' / 'trial.json').unlink()
    turn(ms)
    q = json.loads((think.ROOT / '20270105' / 'brief.json').read_text())['matches']
    assert len(q) == think.BRIEF_MATCHES and [m['level'] for m in q] == ['tour'] * 9 + ['chall'] * 3 and 'for each of the 24 players' in think.brief_prompt(q, T)
    (think.ROOT / '20270105' / 'brief.json').unlink(), root.clear()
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
    assert {r['match'][4] for _, r in rows} == {'2', '3', '4', '5'} and all(k == 'check' for k, _ in rows)
    for w in ('secret', 'wtatennis', 'LEAVE', 'verdict', 'lean'):
        assert w not in json.dumps(rows)                                            # before the match nothing but the fingerprint is public
    book = [dict(r, kind=k, n=i) for i, (k, r) in enumerate(rows)]
    assert think.opened(book) == []
    over = book + [{'kind': 'result', 'match': r['match']} for r in book[:3]]
    (day / book[1]['file'].split('/')[1]).write_text('{"verdict": "FINE"}')          # touched afterwards: it says nothing
    z = think.opened(over)
    assert [(k, r['check'], r['verdict']) for k, r in z] == [('verdict', 0, 'LEAVE'), ('verdict', 2, 'LEAVE')] and 'secret' not in json.dumps(z) and 'names' not in z[0][1]
    assert think.opened(over + [dict(r, kind=k) for k, r in z]) == [] and think.opened([dict(over[0], file='../../x/check_a.out'), over[-3]]) == []
    assert turn([], t=T + timedelta(minutes=101)) == []                             # started: too late
    (day / 'check_broken.out').write_text('{half')
    assert turn([]) and turn([], t=T + timedelta(minutes=101)) == []                # a damaged note stops nobody else
    assert len(desk.in_time([(k, dict(r, start=(T + timedelta(minutes=m)).isoformat())) for k, r in rows[:1] for m in (5, -1)], T)) == 1


def test_a_failed_job_says_nothing(root, monkeypatch):
    (think.ROOT / 'on').write_text('x')
    monkeypatch.setattr(think, 'order', lambda t: ('claude', 'gpt'))
    monkeypatch.setattr(think, 'ask', lambda *a: (_ for _ in ()).throw(RuntimeError('broken')))
    m = {**{k: v for k, v in match().items() if k not in ('quotes', 'c')}, 'side': 1, 'ours': .55, 'market': .5}
    f = think.start('check_x', {'job': 'check', 'match': m, 'brief': []}, T)
    think.run(f)
    assert 'broken' in json.loads(f.with_suffix('.out').read_text())['failed'] and think.turn([], late, set(), set(), T) == [] and think.used(f)
    answers, asked = iter([{'facts': [FACT], 'summary': 's'}, {'verdict': 'LEAVE', 'why': 'hurt', 'facts': [FACT]}]), []
    monkeypatch.setattr(think, 'ask', lambda who, what, prompt: (asked.append(prompt), (next(answers), {'wtatennis.com/news/1'}, set(), {'searches': 3, 'cost': .1}))[1])
    think.run(f)
    r = json.loads(f.with_suffix('.out').read_text())
    assert r['verdict'] == 'LEAVE' and len(r['by']) == 2 and '55%' not in asked[0] and 'like Ann Bee better' in asked[1] and 'She retired hurt.' in asked[1]
    monkeypatch.setattr(think, 'ask', lambda *a: (_ for _ in ()).throw(think.Spent('You have hit your usage limit. Try again at 4 Jan 00:13')))
    think.run(f)
    assert json.loads(f.with_suffix('.out').read_text())['failed'].startswith('Spent: claude: Spent You have hit your usage limit. Try again at 4 Jan 00:13')
    o = f.with_suffix('.out')
    assert think.used(f)
    os.utime(o, (time.time() - 3700,) * 2)
    assert not think.used(f)                                                        # a spent allowance does not use up a check
    o.unlink()
    f.touch()
    assert think.running() == [f]


def book(stopped_wins, others_win, n=1200, true=0.):
    r, out = np.random.default_rng(4), []
    for i in range(n):
        k, start, v = 'm%d' % i, (T + timedelta(hours=6 * i)).isoformat(), ('LEAVE', 'LEAN', 'FINE', 'FINE')[i % 4]
        lean = float(r.choice([-.2, .2])) if v == 'LEAN' else 0.
        out += [{'kind': 'check', 'match': k, 'start': start}, {'kind': 'late', 'match': k, 'start': start, 'now': .5, 'correction': 0., 'says': .5}]
        w = r.random() < (stopped_wins if v == 'LEAVE' else others_win)
        b = [{'n': i, 'rule': 'LATE', 'venue': z, 'outcome': 1 if w else -1, 'profit': 1. if w else -1.} for z in ('smarkets', 'pinnacle')]
        out.append({'kind': 'result', 'match': k, 'status': 'done', 'winner': 1 if r.random() < late.S(true * lean) else 2, 'bets': b})
        out.append({'kind': 'verdict', 'match': k, 'start': start, 'verdict': v, 'lean': lean})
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
    assert late.record(book(.5, .5, 40))[0] == late.record([r for r in book(.5, .5, 40) if r['kind'] not in ('check', 'verdict')])[0] and late.decide(q, .5, .2, decide.GROUP)[1]
