"""The scoring of the UK backtest on made-up matches: sides, settling and both answers, "nothing there" and "something there", must come out right"""
import numpy as np
import pytest

import price
import uk_score as u
from model import L, S


def test_prices_at_a_moment():
    e = [[600., 2.0], [100., 1.9], [40., None], [20., 1.8]]
    assert np.allclose(u.standing(e, [700, 600, 101, 100, 41, 40, 21, 20, 0]), [np.nan, 2, 2, 1.9, 1.9, np.nan, np.nan, 1.8, 1.8], equal_nan=True)
    assert u.last_standing(e) == 1.8 and u.last_standing([[600., 2.0], [300., None]]) != u.last_standing([[600., 2.0], [30., None]]) == 2.
    assert abs(float(u.fair(1.5, 2.7)) - price.fair(1.5, 2.7)) < 1e-6
    assert (u.age(e, 30), u.age(e, 500), u.age(e, 20)) == (10., 100., 0.) and np.isnan(u.age(e, 700))
    for b in (('win', 1), ('set', 1, 2), ('hcap', 1, -3.5), ('total', 'over', 21.5), ('ace', 1, 'over', 4.5), ('aces', 'under', 9.5)):
        assert u.other(u.other(b)) == b and u.turned(u.turned(b)) == b
    r = ([(6, 4), (3, 6), (6, 2)], 1, 7., 2.)                                  # side 1 won 15 games to 12
    assert [u.settled(b, r) for b in (('win', 1), ('set', 1, 2), ('hcap', 1, -3.5), ('hcap', 2, 3.5), ('hcap', 1, -3.), ('total', 'over', 26.5), ('set1total', 'under', 10.), ('ace', 1, 'over', 4.5), ('ace', 2, 'over', 2.), ('aces', 'under', 9.5))] == [1, -1, -1, 1, 0, 1, 0, 1, 0, 1]
    assert u.settled(('ace', 1, 'over', 4.5), (r[0], 1, np.nan, np.nan)) == 0


def world(gift, n=900):
    """Made-up matches: Pinnacle knows the truth, our side guesses near it; bet365 has a 5% cut, or pays `gift` more than fair on side 1 to win for some hours"""
    rng = np.random.default_rng(1)
    q = rng.uniform(.3, .7, n)
    lines = np.array(['set1 0', 'total 21.5', 'hcap -2.5'])
    move = np.array([-.9, 0, .9])
    said = {'id': np.arange(n), 'when': np.array([str(np.datetime64('2026-01-05T12:00:00') + np.timedelta64(int(k * 350 / n), 'D')) for k in range(n)]), 'level': np.array(['tour'] * n), 'tour': np.array(['atp'] * n), 'lines': lines, 'move': move,
            'said': S(L(q)[:, None, None] + move[None, :, None] + np.zeros(3)), 'winner': S(L(q) + rng.normal(0, .05, n)), 'start': q}
    rows, res = [], {}
    for i in range(n):
        two = lambda p, cut: ([[900., 1 / (p * cut)]], [[900., 1 / ((1 - p) * cut)]])
        firms = {f: {b: e for k, o in ((('win', 1), ('win', 2)), (('set', 1, 1), ('set', 1, 2))) for b, e in zip((k, o), two(q[i], c))} for f, c in (('pinnacle', 1.02), ('bet365', 1.05))}
        if gift:
            firms['bet365'][('win', 1)] = [[900., (1 + gift) / q[i]], [600., 1 / (q[i] * 1.05)]]
        rows.append((i, firms))
        one = rng.random() < q[i]
        res[i] = ([(6, 4), (6, 4)] if one else [(4, 6), (4, 6)], 1 if one else 2, np.nan, np.nan)
    return said, rows, res


@pytest.mark.parametrize('gift', [0, .12])
def test_the_answer_on_a_known_world(gift, monkeypatch):
    said, rows, res = world(gift)
    monkeypatch.setattr(u, 'outcomes', lambda said, ids: {i: res[i] for i in ids})
    n, A, B, C, K = u.work(said, rows)
    b = B[B.who == 'both'] if len(B) else B
    assert len(b) == (900 if gift else 0) and n['with Pinnacle'] == 900
    text = []
    u.score(said, A, B, C, K, text.append)
    text = '\n'.join(text)
    if gift:
        assert (b.before == 890).all() and np.allclose(b.close, gift, atol=.03) and 'B1 worth against Pinnacle at the start: +1' in text and 'on 900: HOLDS' in text and 'B3 the same for prices the firm had set in the last 60 minutes: +1' in text
    else:
        assert 'TEST B' in text and '0 bets: not enough' in text
    assert 'first set winner' in text and 'A1 HOLDS' not in text


def test_reads_the_files_this_computers_learner_writes(tmp_path, monkeypatch):
    """Nothing but what lean.store() leaves behind may be needed: the owner's computer has no matches.parquet"""
    import pandas as pd
    import data
    import lean
    (tmp_path / 'live' / 'season').mkdir(parents=True)
    monkeypatch.setattr(data, 'STORE', tmp_path)
    monkeypatch.setattr(lean, 'live', lambda: tmp_path / 'live')
    row = dict(tour='wta', level='tour', event='X', surface='hard', code=4, best_of=3, status='done', winner_hand='R', loser_hand='L', minutes=90., w_close=np.nan, l_close=np.nan)
    d = pd.DataFrame([dict(row, id=1, day='2026-05-01', w=10, l=11, w_name='Iga Swiatek', l_name='Coco Gauff', sets=((6, 4), (3, 6), (6, 2)), w_open=1.5, l_open=2.6, w_ace=3., l_ace=5., w_svpt=70., l_svpt=80.),
                      dict(row, id=2, day='2026-05-01', w=10, l=12, w_name='Iga Swiatek', l_name='Ann Li', sets=((6, 4), (6, 2)), w_open=1.2, l_open=4.6, w_ace=np.nan, l_ace=np.nan, w_svpt=np.nan, l_svpt=np.nan),
                      dict(row, id=3, day='2026-05-20', w=11, l=10, w_name='Coco Gauff', l_name='Iga Swiatek', sets=((7, 5), (6, 2)), w_open=2., l_open=1.8, w_ace=1., l_ace=2., w_svpt=70., l_svpt=80.),
                      dict(row, id=4, day='2026-06-20', w=11, l=12, w_name='Coco Gauff', l_name='Ann Li', sets=((3, 1),), status='ret', w_open=2., l_open=1.8, w_ace=1., l_ace=2., w_svpt=20., l_svpt=20.)])
    d['when'] = d['day'] = pd.to_datetime(d.day)
    lean.store(d, '2026')
    said = {'id': np.arange(4), 'tour': np.array(['wta'] * 4), 'when': np.array(['2026-05-02T09:00:00', '2026-05-01T09:00:00', '2026-06-20T09:00:00', '2026-07-01T09:00:00']), 'side1': np.array(['Coco Gauff', 'Iga Swiatek', 'Ann Li', 'Ann Li']), 'side2': np.array(['Iga Swiatek', 'Ann Li', 'Coco Gauff', 'Coco Gauff'])}
    s = u.starts(said)
    assert np.allclose(s[:3], [price.fair(2.6, 1.5), price.fair(1.2, 4.6), price.fair(1.8, 2.)]) and np.isnan(s[3])
    r = u.outcomes(said, range(4))
    assert set(r) == {0, 1} and r[0] == ([(4, 6), (6, 3), (2, 6)], 2, 5., 3.) and r[1][:2] == ([(6, 4), (6, 2)], 1) and np.isnan(r[1][2])      # a retired match is never settled as a finished one
    (tmp_path / 'live' / 'season' / 'aces_2026.parquet').unlink()
    assert np.isfinite(u.starts(said)[0])                                          # counting works before the aces are there
    with pytest.raises(FileNotFoundError):                                        # scoring does not
        u.outcomes(said, range(4))


def test_the_second_test_on_known_worlds(tmp_path, monkeypatch, capsys):
    import uk_confirm as c
    monkeypatch.setattr(c, 'NEED', 600)
    a, b = ('win', 1), ('win', 2)
    firms = {'pinnacle': {a: [[3000., 2.0], [500., 1.8]], b: [[3000., 1.9], [500., 2.1]]}, 'bet365': {a: [[1500., 1.95]], b: [[1500., 1.95]]}, 'unibet': {a: [[1200., 2.05], [1100., None]]}}
    (o,) = c.opening(firms, .53, {'i': 0})
    assert (o['bet'], o['firm'], o['odds'], o['before']) == (a, 'bet365', 1.95, 1490) and abs(o['value'] - (.53 * 1.95 - 1)) < 1e-9      # the second look at which it was there
    assert c.opening(firms, .49, {'i': 0}) == [] and c.opening({'bet365': firms['bet365']}, .53, {'i': 0}) == []
    late = {**firms, 'bet365': {a: [[480., 1.95]]}, 'unibet': {}}
    assert c.opening(late, .53, {'i': 0}) == []                                    # Pinnacle had moved away from its first price by then
    for gift, want in ((.12, 'PROVED ON PAST PRICES'), (0, '0 bets')):
        said, rows, res = world(gift, 700)
        monkeypatch.setattr(c, 'OUT', tmp_path / ('look%s.txt' % gift))
        monkeypatch.setattr(u, 'each', lambda s, which='a', rows=rows: s.update(why={}) or iter(rows))
        monkeypatch.setattr(u, 'outcomes', lambda said, ids, res=res: {i: res[i] for i in ids})
        monkeypatch.setattr(c.past_uk, 'draw', lambda name='x', said=said: dict(said))
        c.main('count')
        assert not c.OUT.exists() and want in (capsys.readouterr().out + want * bool(gift))
        if gift:
            c.main('score')
            text = c.OUT.read_text()
            assert 'ANSWER: ' + want in text and text.count('HOLDS') >= 4, text
            with pytest.raises(SystemExit, match='once already'):
                c.main('score')
    said, rows, res = world(.12, 700)
    rng = np.random.default_rng(3)
    bad = {i: ([(6, 4), (6, 4)], 1, 0., 0.) if rng.random() < said['start'][i] * .8 else ([(4, 6), (4, 6)], 2, 0., 0.) for i in res}      # the price looks good, the money is not there
    monkeypatch.setattr(u, 'outcomes', lambda said, ids: {i: bad[i] for i in ids})
    monkeypatch.setattr(u, 'each', lambda s, which='a': s.update(why={}) or iter(rows))
    monkeypatch.setattr(c, 'OUT', tmp_path / 'bad.txt')
    c.main('score')
    assert 'K1 money' in c.OUT.read_text() and 'PROVED' not in c.OUT.read_text() and 'K3 value against the start: +1' in c.OUT.read_text()
