"""Rule AI: what its last reader sees, what its answer must look like, how a pick becomes a paper bet, and that it can touch nobody else's record. No AI is started here"""
import json
from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

import decide
import desk
import late
import proof
import tandem
import think

T = datetime(2027, 1, 6, 10, tzinfo=timezone.utc)
KEY = 'wta:1:2:2027-01-06'
M = {'key': KEY, 'names': ['Ann Bee', 'Cat Dee'], 'event': 'Auckland', 'level': 'tour', 'surface': 'hard', 'start': (T + timedelta(minutes=100)).isoformat(), 'side': 1, 'ours': .55, 'market': .5, 'c': .2}


def price_of(bet, venue='smarkets', odds=1.9, ours=.55, market=.5, **k):
    return {'bet': bet, 'venue': venue, 'group': decide.GROUP[venue], 'odds': odds, 'shown': odds, 'size': 100., 'ref': 'r', 'receipt': 'x', 'seen': T.isoformat(), 'basis': 'win', 'push': 0., 'ours': ours, 'market': market, 'decision': 'PASS', 'why': 'NOT_ENOUGH_VALUE', **k}


JUDGED = [price_of(['win', 1], odds=1.95), price_of(['win', 2]), price_of(['win', 1], 'pinnacle', 1.98), price_of(['win', 2], 'pinnacle', 1.88), price_of(['win', 1], 'kalshi', 3.), price_of(['total', 'over', 21.5], ours=.52, market=.51), price_of(['total', 'under', 21.5], odds=2., ours=.48, market=.49),
          price_of(['total', 'over', 22.5], 'pinnacle', market=.5), price_of(['total', 'over', 22.0], market=.5), price_of(['hcap', 2, -1.5], 'pinnacle', ours=.40, market=.42), {'bet': ['hcap', 1, 1.25], 'venue': 'pinnacle'}, price_of(['set', 2, 1]), price_of(['set', 1, 2], ours=.45, market=.48)]
ROW = {'match': KEY, 'names': M['names'], 'start': M['start'], 'source': 'pinnacle', 'open': .47, 'now': .5, 'sport': .61, 'final': .53, 'serve_ours': .56, 'serve_market': .57, 'aces': [4.5, 1.4], 'best_of': 3, 'judged': JUDGED}


@pytest.fixture
def pc(tmp_path, monkeypatch):
    monkeypatch.setattr(think, 'ROOT', tmp_path / 'think')
    monkeypatch.setattr(think.loop, 'LIVE', tmp_path)
    monkeypatch.setattr(think.loop, 'booted', lambda: 0.)
    monkeypatch.setattr(think, 'now_', lambda: T)
    monkeypatch.setattr(think, 'order', lambda t: ('claude',))
    monkeypatch.setattr(think.subprocess, 'Popen', lambda *a, **k: None)
    think.ROOT.mkdir()
    (think.ROOT / 'on').write_text('x')
    (tmp_path / 'view.json').write_text(json.dumps([ROW]))
    (tmp_path / 'desk.json').write_text(json.dumps({'learnt_through': '2026-12-24 00:00:00'}))
    return tmp_path


FACT = {'about': 'Ann Bee', 'fact': 'She retired hurt.', 'source': 'https://www.wtatennis.com/news/1', 'published': '2027-01-05', 'kind': 'FACT'}
VIEW = {'who': 'A Preview', 'source': 'https://preview.example/1', 'published': '2027-01-06', 'side': 2, 'chance': 58, 'reason': 'She serves better indoors.'}
NOTE = {'facts': [FACT], 'views': [VIEW, dict(VIEW, source='https://never.seen/1'), dict(VIEW, source='https://www.flashscore.com/x')], 'summary': 'even', 'case1': 'one', 'case2': 'two', 'own': 44}


def reader(monkeypatch, answer):
    asked = {}

    def ask(who, what, prompt):
        asked[what] = prompt
        x = {'research': NOTE, 'own': {'code': (prompt.split('PAGE CODE ') + [''])[1][:6], 'thinking': 'secret first thought', 'chances': [{'line': i, 'chance': c} for i, c in (('WIN', 60), ('LONG', 45), ('M1', 60))]}, 'against': {'verdict': 'FINE', 'lean': 0, 'why': 'nothing new', 'against': 'she may be hurt', 'doubts': 'the first is old', 'facts': []}}.get(what) or answer(prompt)
        return x, {'wtatennis.com/news/1', 'preview.example/1', 'flashscore.com/x'}, set(), {'searches': 1, 'cost': .1}
    monkeypatch.setattr(think, 'ask', ask)
    return asked


def says(prompt, chance=57, **k):
    code = prompt.split('PAGE CODE ')[1][:6]
    return {'code': code, 'thinking': 'secret thought', 'moved': 'the injury', 'chances': [{'line': i, 'chance': chance} for i in ('WIN', 'TOTAL', 'GAMES', 'SET1', 'NOT_A_LINE')], 'picks': [{'line': 'WIN', 'side': 1, 'strength': 3, 'why': 'secret reason', 'loses': 'x'}, {'line': 'SET1', 'side': 1, 'strength': 1, 'why': 'again', 'loses': 'x'}, {'line': 'TOTAL', 'side': 2, 'strength': 9, 'why': 'short', 'loses': 'x'}], **k}


def test_one_line_of_each_kind():
    x = tandem.lines(JUDGED, .5, .55)
    assert list(x) == ['WIN', 'SET1', 'GAMES', 'TOTAL']
    assert x['WIN']['odds'] == {'smarkets': [1.95, 1.9], 'pinnacle': [1.98, 1.88]} and x['WIN']['genesis'] == .55      # Kalshi is not a firm it may bet at
    assert x['TOTAL']['bet'] == ['total', 'over', 21.5] and x['TOTAL']['odds'] == {'smarkets': [1.9, 2.]}              # a UK firm's line before a more even one elsewhere
    assert x['GAMES']['bet'] == ['hcap', 1, 1.5] and x['GAMES']['genesis'] == .6 and x['GAMES']['odds'] == {'pinnacle': [0., 1.9]} and x['SET1']['genesis'] == .55
    for b in (('win', 1), ('set', 1, 2), ('hcap', 1, -3.5), ('total', 'over', 20.5), ('sethcap', 2, 1.5)):
        assert tandem.turned(tandem.turned(b)) == b and tandem.first_side(b) != tandem.first_side(tandem.turned(b))
    assert list(tandem.lines([], .5, .55)) == ['WIN']


def test_the_last_reader_sees_everything_and_the_researcher_no_number(pc, monkeypatch):
    asked = reader(monkeypatch, says)
    f = think.start('check_wta_1_2_2027_01_06', {'job': 'check', 'match': M, 'brief': [], 'about': {'1': {'rank': 33}, '2': {'rank': 55}}}, T)
    think.run(f)
    out = json.loads(f.with_suffix('.out').read_text())
    assert not out.get('failed') and not out.get('pick_failed') and out['verdict'] == 'FINE' and out['doubts'] == 'the first is old'
    for w in ('55%', '50%', '47', 'Genesis', '1.9'):
        assert w not in asked['research'].split('Now it is')[1], w
    assert '44' not in asked['against'].split('\n')[-1] and '"own"' not in asked['against']          # the blind chance is not shown to the sceptic
    first = asked['own'].split('PAGE CODE')[1]
    for w in ('Genesis', '61.0%', '55.0%', '50.0%', '47.0%', '1.95', 'smarkets', 'our numbers like', '44.0%', 'results rating', 'bookmakers', 'over 21.5'):
        assert w not in first, w                                                                       # no price, no number of ours, not even the researcher's chance
    for w in ('She retired hurt.', 'She serves better indoors.', 'gives that player 58%', '"rank": 33', 'the first is old', 'more than 22.5 games', 'The two ranks alone would give Ann Bee 58%'):
        assert w in first, w
    for w in ('YOUR OWN OPINION, given before you saw any number: Ann Bee wins 60.0%', 'secret first thought', 'your own 60.0%, Genesis 55.0%', 'She retired hurt.', 'She serves better indoors.', 'gives that player 58%', '44.0%', '61.0%', '55.0%', 'the first is old', '"rank": 33', 'over 21.5 games', 'smarkets 1.95', 'first price 47.0%, now 50.0%', 'results up to 2026-12-24', 'matchbook and smarkets, open to the UK', 'WIN, SET1, GAMES, TOTAL'):
        assert w in asked['pick'], w
    assert len(out['found']['views']) == 1                                                            # one page was never seen, one is a site we do not read
    z = out['pick']['matches'][KEY]
    assert (z['now'], z['genesis'], z['own'], z['p']) == (.5, round(float(late.S(.2)), 4), .6, .57) and len(z['chances']) == 4
    assert [(p['bet'], p['p'], p['strength']) for p in z['picks']] == [(['win', 1], .57, 3), (['total', 'under', 21.5], .43, 1)]        # one on who wins, one on how long


def test_an_answer_that_breaks_the_form_is_no_forecast(pc, monkeypatch):
    L_, OWN = tandem.lines(JUDGED, .5, .55), dict.fromkeys(('WIN', 'SET1', 'GAMES', 'TOTAL'), .6)
    good = says('PAGE CODE abc123.')
    assert tandem.answer(good, 'abc123', L_, OWN)[0] == {'WIN': .57, 'TOTAL': .57, 'GAMES': .57, 'SET1': .57}
    for bad in (dict(good, code='zzz'), dict(good, chances=[]), dict(good, chances=[{'line': 'TOTAL', 'chance': 50}]), dict(good, chances=[{'line': 'WIN', 'chance': float('nan')}]), dict(good, chances=[{'line': 'WIN', 'chance': .57}]), dict(good, chances='x')):
        with pytest.raises(ValueError):
            tandem.answer(bad, 'abc123', L_, OWN)
    assert tandem.answer(dict(good, picks=[{'line': 'TOTAL1', 'side': 1}, {'line': 'WIN', 'side': 3}, 'x']), 'abc123', L_, OWN)[1] == []
    reader(monkeypatch, lambda p: says(p, code='nope'))
    f = think.start('check_a', {'job': 'check', 'match': M, 'brief': []}, T)
    think.run(f)
    out = json.loads(f.with_suffix('.out').read_text())
    assert 'page code' in out['pick_failed'] and out['verdict'] == 'FINE' and tandem.new([], think.ROOT, T) == []         # the verdict stands without it
    (pc / 'view.json').write_text(json.dumps([dict(ROW, source='kalshi')]))
    think.run(f)
    assert 'no price any more' in json.loads(f.with_suffix('.out').read_text())['pick_failed']


def test_from_a_pick_to_a_bet_and_back(pc, monkeypatch):
    reader(monkeypatch, says)
    f = think.start('check_wta_1_2_2027_01_06', {'job': 'check', 'match': M, 'brief': []}, T)
    think.run(f)
    rows = tandem.new([], think.ROOT, T)
    assert len(rows) == 1 and rows[0][0] == 'ai' and rows[0][1]['deep'] and not {'p', 'picks', 'chances'} & set(rows[0][1]) and 'secret' not in json.dumps(rows)
    book = [dict(rows[0][1], kind='ai', n=1)]
    assert tandem.new(book, think.ROOT, T) == [] and tandem.new([], think.ROOT, T + timedelta(minutes=101)) == []
    wait = lambda m, b=book: tandem.waiting(b, think.ROOT, T + timedelta(minutes=m))
    assert len(wait(0)[KEY]) == 2 and wait(39) and not wait(41)
    late_one = [dict(book[0], start=(T + timedelta(minutes=5)).isoformat())]
    assert wait(1, late_one) and not wait(3, late_one)
    picks = wait(5)[KEY]
    got = tandem.decide(picks, JUDGED)
    assert [(j['venue'], j['bet'], j['odds'], j['edge']) for j in got] == [('smarkets', ['win', 1], 1.95, .1115), ('pinnacle', ['win', 1], 1.98, .1286)]          # .43 x 2.00 is not worth it, and Kalshi is not asked
    assert all(j['rule'] == 'AI' and j['family'] == 'ai' and j['decision'] == 'BET' and j['genesis'] == round(float(late.S(.2)), 4) for j in got)
    assert tandem.decide(picks, [dict(j, odds=1.78) for j in JUDGED]) == [] and tandem.decide(picks, [dict(j, odds=2.1) for j in JUDGED if j.get('odds')]) == [] and tandem.decide(picks, [dict(j, size=5.) for j in JUDGED if j.get('odds')]) == []
    assert [j['decision'] for j in tandem.decide(picks, JUDGED, stop=True)] == ['WATCH'] * 2
    assert tandem.decide([dict(p, own=.52) for p in picks], JUDGED)[0]['venue'] == 'pinnacle' and tandem.decide([dict(p, own=.51) for p in picks], JUDGED) == []       # .52 x 1.95 is not worth 2% by its first opinion, .52 x 1.98 is
    assert tandem.decide([{k: v for k, v in p.items() if k != 'own'} for p in picks], JUDGED) == [] and all(j['own'] == .6 for j in got)       # a pick of the old kind, without a first opinion, is no bet
    bets = [dict(j, kind='bet', match=KEY, n=i + 2) for i, j in enumerate(got)]
    assert tandem.decide(picks, JUDGED, tandem.taken(book + bets)[KEY]) == []                          # once a match
    over = book + bets + [{'kind': 'result', 'match': KEY, 'status': 'done', 'winner': 1, 'bets': []}]
    z = tandem.opened(over, think.ROOT)
    assert tandem.opened(book + bets, think.ROOT) == [] and len(z) == 1 and z[0][1]['p'] == .57 and 'secret' not in json.dumps(z) and 'names' not in z[0][1]
    assert tandem.opened(over + [dict(z[0][1], kind='aisaid')], think.ROOT) == []
    n = f.with_suffix('.out')
    n.write_text(n.read_text().replace('0.57', '0.67'))                                                # touched after it was sealed: worth nothing
    assert tandem.opened(over, think.ROOT) == [] and tandem.waiting(book, think.ROOT, T) == {}
    assert tandem.read(think.ROOT, dict(book[0], file='../../x/check_a.out')) is None
    n.write_text('{half')
    assert tandem.new([], think.ROOT, T) == []


def test_the_morning_starts_on_the_day_agreed(pc, monkeypatch):
    before, after = tandem.FULL_FROM - timedelta(minutes=1), T
    for t in (before, after):
        day = think.ROOT / t.strftime('%Y%m%d')
        day.mkdir()
        think.write(day / 'brief.json', {'matches': [{k: v for k, v in dict(M, start=(t + timedelta(minutes=100)).isoformat()).items() if k not in ('side', 'ours', 'market', 'c')}]})
        think.write(day / 'brief.out', {'facts': [FACT], 'views': [dict(VIEW, match=KEY, chance=.58)]})
        think.turn([], late, set(), set(), t, lambda k: {'1': {'rank': 7}, '2': {'rank': 8}})
        assert (day / 'picks.json').exists() == (t is after)
    most = lambda t: int(think.research_prompt(M, [], t).split('At most ')[1].split()[0])
    assert most(before) == 25 and most(after) == 45 and think.effort('research', before) == 'medium' and think.effort('research', after) == 'high'
    assert 'views, leave it empty' in think.brief_prompt([M], before) and 'at most 24' in think.brief_prompt([M], after)
    assert 'to its end' in think.research_prompt(M, [], after)
    asked = reader(monkeypatch, lambda p: dict(says(p), chances=[{'line': 'M1', 'chance': 57}], picks=[{'line': 'M1', 'side': 1, 'strength': 2, 'why': 'w', 'loses': 'l'}]))
    think.run(day / 'picks.json')
    out = json.loads((day / 'picks.out').read_text())
    assert 'Genesis' not in asked['own'].split('PAGE CODE')[1] and '1.95' not in asked['own'] and 'She retired hurt.' in asked['own'] and 'before any number: 60.0%' in asked['pick']
    assert not out.get('failed') and '"rank": 7' in asked['pick'] and 'She retired hurt.' in asked['pick'] and 'She serves better' in asked['pick'] and 'smarkets 1.95' in asked['pick']
    rows = tandem.new([], think.ROOT, T)
    assert [r['deep'] for _, r in rows] == [False] and out['pick']['matches'][KEY]['genesis'] == .53
    assert [j['venue'] for j in tandem.decide(tandem.waiting([dict(r, kind=k) for k, r in rows], think.ROOT, T)[KEY], JUDGED)] == ['smarkets', 'pinnacle']
    (day / 'picks.json').unlink(), (day / 'picks.out').unlink()
    think.write(day / 'brief.out', {'failed': 'x'})
    think.turn([], late, set(), set(), T)
    assert not (day / 'picks.json').exists()                                                           # no briefing, no morning picks


def test_the_last_reader_has_no_tools(pc, monkeypatch, tmp_path):
    monkeypatch.setattr(think.shutil, 'which', lambda n: n)
    for what in ('own', 'pick'):
        c = think.command('claude', what, tmp_path, tmp_path)
        assert c[c.index('--tools') + 1] == '' and '--allowedTools' not in c and 'WebSearch' not in ' '.join(c) and c[c.index('--effort') + 1] == 'high'
        c = think.command('gpt', what, tmp_path, tmp_path)
        assert 'web_search="disabled"' in c and 'read-only' in c
    assert 'web_search="live"' in think.command('gpt', 'research', tmp_path, tmp_path)
    for f in think.FORM.values():                                                                      # both programs want every field named and none added
        assert f['additionalProperties'] is False and set(f['required']) == set(f['properties'])


def book(n, skill, copy=0., odds=1.95, seed=3):
    """an invented season: the true chance, the price a little off it, Genesis a little nearer, the AI by its skill nearer still"""
    r, out, t = np.random.default_rng(seed), [], datetime(2027, 1, 6, tzinfo=timezone.utc)
    for i in range(n):
        k, start = 'wta:%d:0:x' % i, (t + timedelta(hours=2 * i)).isoformat()
        q, e, u = r.normal(0, .7), r.normal(0, .3), r.normal(0, .3)
        g = q + .5 * e
        true, ai = q + e + u, g + skill * u + copy * r.normal(0, .3)
        win = r.random() < late.S(true)
        out += [{'kind': 'ai', 'n': 3 * i, 'match': k, 'start': start, 'by': 'claude', 'deep': True}, {'kind': 'result', 'n': 3 * i + 1, 'match': k, 'status': 'done', 'winner': 1 if win else 2, 'bets': [{'n': 3 * i, 'rule': 'AI', 'venue': 'smarkets', 'outcome': 1 if win else -1, 'profit': odds - 1 if win else -1., 'words': 'A to win', 'uk': True, 'against_close': None}]},
                {'kind': 'aisaid', 'n': 3 * i + 2, 'match': k, 'start': start, 'ai': 3 * i, 'by': 'claude', 'deep': True, 'p': float(late.S(ai)), 'now': float(late.S(q)), 'genesis': float(late.S(g)), 'own': None}]
    return out


def test_its_marks_on_invented_seasons():
    text = lambda b: '\n'.join(tandem.show(b, [], [], proof.group_line))
    good = text(book(1000, 1.))
    assert 'P1, does it know something the price does not' in good and good.count('**holds**') == 2 and 'P3, money in the UK' in good
    noise = text(book(1000, 0., 1.))
    assert 'something Genesis does not, on the first 1000' in noise and '**fails**' in noise.split('P2,')[1].split('\n')[0]
    assert tandem.stopped(book(299, 0., odds=1.2)) == 0 and tandem.stopped(book(300, 0., odds=1.2)) == 300 and tandem.stopped(book(300, 0., odds=2.3)) == 0
    b = book(3, 0.)
    b.append(dict(b[2], deep=False, p=.9, n=99))
    assert tandem.record(b)[0][0][0] == b[2]['p'] and tandem.show([], [], [], proof.group_line) == []      # the check's forecast counts, not the morning's


def test_it_touches_nobody_elses_record():
    r = {'kind': 'result', 'match': KEY, 'status': 'done', 'winner': 1, 'sets': [[6, 4], [6, 4]], 'bets': []}
    line = lambda n, rule: {'n': n, 'rule': rule, 'venue': 'smarkets', 'group': 'uk', 'words': 'Ann Bee to win', 'uk': True, 'odds': 1.95, 'outcome': 1, 'profit': .95, 'against_close': .01}
    f = {'kind': 'forecast', 'match': KEY, 'names': M['names'], 'start': M['start'], 'source': 'pinnacle', 'open': .5, 'final': .5, 'sport': None, 'fresh': 1.}
    l8 = {'kind': 'late', 'match': KEY, 'names': M['names'], 'start': M['start'], 'now': .5, 'correction': .1, 'says': .52}
    with_ai, without = [f, l8, dict(r, bets=[line(1, 'LATE'), line(2, 'AI'), line(3, 'OPEN')])], [f, l8, dict(r, bets=[line(1, 'LATE'), line(3, 'OPEN')])]
    a, b = proof.gather(with_ai), proof.gather(without)
    assert a['done'] == b['done'] and a['late'] == b['late'] and len(a['ai']) == 1 and b['ai'] == []
    assert late.record(with_ai, late.UK) == late.record(without, late.UK) and late.record(with_ai) == late.record(without)
    ai = {'kind': 'ai', 'n': 9, 'match': KEY, 'start': M['start'], 'by': 'claude', 'deep': True}
    out = '\n'.join(tandem.show([ai, *with_ai], a['ai'], a['late'], proof.group_line))
    assert "LATE's bets on a side the AI took too | 1" in out and '**AI, at firms open to the UK** | 1' in out
    rows = [('ai', dict(ai, start=(T + timedelta(minutes=m)).isoformat())) for m in (5, -1)]
    assert len(desk.in_time(rows, T)) == 1


def test_our_own_figures_in_words():
    r = {'elo1': 57.8, 'eloS1': 9.3, 'gap1': 6., 'm71': 2., 'm141': 3., 'm601': 12., 'm3651': 48., 'gm71': 39., 'mi31': 0., 'inev1': 2., 'ret1': 1., 'swS1': 0., 'formq1': -.07, 'rank1': 712., 'age1': 24.94, 'ht1': 183., 'left1': 0., 'rank2': float('nan'), 'left2': float('nan'), 'h2hn': 0.}
    k = tandem.known(r)
    assert k['1']['rank'] == 712 and k['1']['retired hurt in the last 30 days'] == 'yes' and k['1']['plays left-handed'] == 'no' and 'rank' not in k['2'] and 'plays left-handed' not in k['2'] and k['meetings in our files'] == 0
    json.dumps(k)


def test_the_last_matches(tmp_path):
    import pandas as pd
    row = dict(id=1, day=pd.Timestamp('2026-12-20'), tour='wta', level='chall', event='Dubai', surface='hard', status='done', w=1, l=5, w_name='Ann Bee', l_name='Eve Eff', sets=[[6, 4], [4, 6], [7, 5]], w_close=1.8, l_close=2.1, w_open=None, l_open=None, w_1stWon=30., w_2ndWon=20., w_svpt=80., w_bpSaved=3., w_bpFaced=5., l_1stWon=None, l_2ndWon=None, l_svpt=None, l_bpSaved=None, l_bpFaced=None)
    d = pd.DataFrame([row, dict(row, id=2, day=pd.Timestamp('2026-11-01'), w=2, w_name='Cat Dee', l=1, l_name='Ann Bee', status='ret', sets=[[3, 2]], w_close=None), dict(row, id=3, status='wo')])
    d.to_parquet(tmp_path / 'facts_2026.parquet')
    p = tandem.past(tmp_path, 1, 2, ['Ann Bee', 'Cat Dee'])
    assert p['Ann Bee'][0] == '2026-12-20 Dubai (chall, hard) beat Eve Eff 6-4 4-6 7-5, price gave 54%, won 62% of serve points, saved 3 of 5 break points' and len(p['Ann Bee']) == 2
    assert p['Ann Bee'][1].startswith('2026-11-01 Dubai (chall, hard) lost to Cat Dee 2-3, cut short') and p["meetings, from Ann Bee's side"] == p['Ann Bee'][1:] and len(p['Cat Dee']) == 1


def test_only_prices_it_can_have_and_never_above_three():
    """its first pick, 31 December 2026: 3.45 with 0.80 behind it, on Genesis's own number and nothing else"""
    J = [price_of(['win', 2], odds=3.4502, size=.8, ours=.2987, market=.279), price_of(['win', 2], odds=2.9, size=125., ours=.2987, market=.279), price_of(['win', 2], 'pinnacle', 3.31, ours=.2987, market=.279), price_of(['win', 1], 'pinnacle', 1.36, ours=.7013, market=.721),
         price_of(['set', 1, 2], odds=2.4, size=19.9, ours=.4, market=.38), price_of(['total', 'over', 21.5], odds=1.9)]
    x = tandem.lines(J, .721, .7013)
    assert x['WIN']['odds'] == {'smarkets': [0., 2.9], 'pinnacle': [1.36, 0.]} and 'SET1' not in x and 'TOTAL' in x
    assert 'smarkets 2.90' in tandem.line_text('WIN', x['WIN'], M['names']) and '3.' not in tandem.line_text('WIN', x['WIN'], M['names']).split('odds after fees')[2]
    pick = lambda p, bet=('win', 2): [{'line': 'WIN', 'bet': list(bet), 'p': p, 'own': .5, 'genesis': .2987, 'strength': 1}]
    assert tandem.decide(pick(.2987), J) == [] and [(j['venue'], j['odds']) for j in tandem.decide(pick(.36), J)] == [('smarkets', 2.9)]        # 3.31 at Pinnacle is above three too
    at = lambda **k: len(tandem.decide(pick(.35), [price_of(['win', 2], market=.33, **k)]))
    assert at(odds=3.) == 1 and at(odds=3.01) == 0 and at(odds=2.99, shown=3.04) == 0                  # the price as the firm shows it, before the fee
    assert late.ODDS == (1.2, 5.)                                                                      # nobody else's limit moved
    for q in (tandem.ask_one('PAGE', x), tandem.ask_day('abc', [], T, {})):
        assert 'at most 80 characters' in q and 'never above 3.00' in q and 'before you saw a number' in q and '%' not in q.split('YOUR ANSWER')[1]
    assert 'the event and the surface' in think.research_prompt(M, [], T)


def test_bets_genesis_would_not_have_made_are_counted_apart():
    b = book(4, 1.)
    genesis = [.55, .53, .54, .5]
    b += [{'kind': 'bet', 'n': 3 * i, 'match': 'wta:%d:0:x' % i, 'rule': 'AI', 'group': 'uk', 'bet': ['win', 1], 'odds': 1.9, 'ours': .56, 'genesis': g} for i, g in enumerate(genesis)]
    done = [{'n': 3 * i, 'rule': 'AI', 'match': 'wta:%d:0:x' % i, 'venue': 'smarkets', 'words': 'Ann Bee to win', 'uk': True, 'odds': 1.9, 'outcome': 1, 'profit': .9, 'against_close': None, 'start': T.isoformat()} for i in range(4)]
    page = '\n'.join(tandem.show(b, done, [], proof.group_line))
    row = lambda words: next(r for r in page.split('\n') if words in r).split('|')[2].strip()
    assert row('would not have bet') == '2' and row('would have bet too') == '2' and row('at firms open to the UK**') == '4'


def test_the_first_question_hides_prices_and_what_our_numbers_like():
    q = tandem.quiet
    assert q('She won 62% of her points. Bookmakers have her at 1.40. She is fit.') == 'She won 62% of her points. She is fit.' and q('The price already knows it.') == '' and q(None) == ''
    assert q('The clay result is stale. They give her 74%. Our numbers know that.', False) == 'The clay result is stale.'
    about = {'1': {'rank': 80, 'results rating (100 points more is about 64% to 36%)': 700, 'more or less on this surface': 12, 'lately better (+) or worse (-) than the ratings expected, wins a match': .1, 'age': 25}, '2': {'rank': 20}, 'meetings in our files': 3}
    found = {'facts': [FACT, dict(FACT, fact='The odds moved to 1.50.')], 'views': [dict(VIEW, chance=.58, reason='Bookmakers like her.')], 'summary': 'The market has her at 40%. She looked tired.', 'case1': '-', 'case2': '-', 'own': .44}
    text = tandem.ask_own('abc123', M, 3, about, {'Ann Bee': ['2027-01-02 beat Eve']}, found, {'doubts': 'Old news. Your side at 55% is thin.', 'why': 'our side is right', 'verdict': 'FINE', 'against': 'x'}, T, '2026-12-24')
    page = text.split('PAGE CODE')[1]
    for w in ('700', 'more or less', 'lately better', '1.50', 'market', 'Bookmakers', '55%', 'our side', '44'):
        assert w not in page, w
    for w in ('She looked tired.', 'Old news.', '"age": 25', 'beat Eve', 'no reason but a price', 'She retired hurt.', 'would give Ann Bee 30%'):
        assert w in page, w


def test_its_opinion_of_who_wins_and_how_long_fits_every_line():
    L_ = tandem.lines(JUDGED + [price_of(['sethcap', 1, -1.5], market=.3)], .5, .55)
    one = lambda p, over, m=M, sets=3: tandem.opinion(p, over, m, sets, L_)
    x = one(.6, .45)
    assert set(x) == set(L_) and x['WIN'] == .6 and .5 < x['SET1'] < .6 and x['SETS'] < x['WIN'] < x['GAMES'] + .1 and x['TOTAL'] > .45      # more matches pass 21.5 games than 22.5
    assert one(.6, .25)['TOTAL'] < one(.6, .36)['TOTAL'] < x['TOTAL'] < one(.6, .6)['TOTAL']                                               # also below the shortest match the table knows
    assert all(.02 <= v <= .98 for p in (.02, .98) for o in (.02, .98) for v in one(p, o).values())
    assert one(.7, .4, dict(M, key='atp:1:2:x', level='slam'), 5)['WIN'] == .7
