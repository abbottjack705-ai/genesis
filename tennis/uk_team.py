"""The lab's TEAM at UK bookmakers' past prices, by UK_TEAM_RULES.md. Runs on the owner's computer. Prints counts, averages and ranges, never a price.
   python -X utf8 -B uk_team.py count     how many matches and bets. Reads no result
   python -X utf8 -B uk_team.py score     the one look; writes results/backtest/uk_team.txt and will not run again while that file is there"""
import sys
from collections import Counter

import numpy as np
import pandas as pd

import data
import past_uk
import uk_confirm as uc
import uk_score as u
from model import L, S

OUT, NEED, LOOKS = data.HERE / 'results' / 'backtest' / 'uk_team.txt', 1000, np.arange(600, 9, -10)      # bets T1 needs; looks, minutes before the start: every match of an earlier day is over by then
A, B = ('win', 1), ('win', 2)


def one(firms, c, meta, which):
    """the first bet of a match: Pinnacle's fair chance of the moment moved by our correction c, against a UK firm's price, at two looks running"""
    pin = firms.get('pinnacle', {})
    if A not in pin or B not in pin or not np.isfinite(c):
        return None
    q = u.fair(u.standing(pin[A], LOOKS), u.standing(pin[B], LOOKS))
    p, end, best = S(L(q) + c), float(u.fair(u.last_standing(pin[A]), u.last_standing(pin[B]))), None
    for f in u.UK:
        for bet, ours, sharp, last in ((A, p, q, end), (B, 1 - p, 1 - q, 1 - end)):
            if bet in firms.get(f, ()):
                o = u.standing(firms[f][bet], LOOKS)
                v = ours * o - 1
                good = (v >= .02) & (v <= u.TOP) & (o >= u.ODDS[0]) & (o <= u.ODDS[1])
                j = np.flatnonzero(good[1:] & good[:-1]) + 1
                if len(j) and (best is None or (j[0], -v[j[0]]) < best[0]):
                    j = int(j[0])
                    best = (j, -v[j]), dict(meta, who=which, fam='win', bet=bet, odds=float(o[j]), value=float(v[j]), before=int(LOOKS[j]), age=u.age(firms[f][bet], LOOKS[j]), firm=f, plain=float(sharp[j] * o[j] - 1), close=last * float(o[j]) - 1)
    return best and best[1]


def find(name, corr):
    said, n, T, P = past_uk.draw(name), Counter(), [], []
    for i, firms in u.each(said):
        c = corr.get(int(said['id'][i]), np.nan)
        meta = dict(i=i, level=str(said['level'][i]), when=str(said['when'][i]), set=name)
        n['matches'] += 1
        n['with a correction'] += np.isfinite(c)
        if np.isfinite(c):
            T.append(one(firms, c, meta, 'team'))
            P.append(one(firms, 0., meta, 'price alone'))
    return said, n, *(pd.DataFrame([b for b in x if b]) for x in (T, P))


def verdicts(t, p, say):
    if not len(t):
        return say('T1 money: no bets')
    text, m = uc.line(t, .95)
    ok = len(t) >= NEED and m[1] > 0
    say('T1 money: %s: %s' % (text, 'HOLDS' if ok else 'not enough bets' if len(t) < NEED else 'CLEARLY WRONG WAY' if m[2] < 0 else 'fails'))
    own = t[t.plain < .02]
    text, m = uc.line(own, .95) if len(own) else ('no bets', (0, 0, 0))
    say("T2 only bets Pinnacle's price alone would not make: %s: %s" % (text, 'HOLDS' if len(own) >= 300 and m[1] > 0 else 'fails'))
    say('   information, price alone, same looks:      %s' % (uc.line(p, .95)[0] if len(p) >= 20 else '%d bets' % len(p)))
    say("   TEAM said %.1f%% of its bets would win; worth against Pinnacle's last price %+.1f%%; taken in the middle %.1f hours before the start; middle age of the price %.0f minutes" % (100 * ((1 + t.value) / t.odds).mean(), 100 * t.close.mean(), t.before.median() / 60, t.age.median()))
    main = t.level != 'chall'
    for n, d in [('first test', t[t.set == 'uk_said']), ('second test', t[t.set == 'uk_rest'])] + [('at ' + f, t[t.firm == f]) for f in u.UK] + [('main tour', t[main]), ('Challenger', t[~main]), ('price set within the hour', t[t.age <= u.FRESH]), ('value 5% or more', t[t.value >= .05])]:
        if len(d) >= 20:
            say('   information, %-26s %s | against the start %+.1f%%' % (n, uc.line(d, .95)[0], 100 * d.close.mean()))


def main(what):
    text = []
    def say(s):
        print(s, flush=True)
        text.append(s)
    if what == 'score' and OUT.exists():
        raise SystemExit('the results have been looked at once already: %s' % OUT)
    z = np.load(data.HERE / 'past' / 'uk_team.npz')
    corr, T, P = dict(zip(z['id'].tolist(), z['c'].tolist())), [], []
    for name in ('uk_said', 'uk_rest'):
        said, n, t, p = find(name, corr)
        say('%s: %s | bets: TEAM %d, price alone %d' % (name, dict(n), len(t), len(p)))
        T.append(uc.add(said, t) if what == 'score' and len(t) else t)
        P.append(uc.add(said, p) if what == 'score' and len(p) else p)
    if what == 'score':
        verdicts(pd.concat(T), pd.concat(P), say)
        OUT.write_text('\n'.join(text) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main(sys.argv[1])
