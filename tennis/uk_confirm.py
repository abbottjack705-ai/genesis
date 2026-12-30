"""The second UK test, on matches never looked at, by UK_CONFIRM_RULES.md. Runs on the owner's computer. Prints counts, averages and ranges, never a price.
   python -X utf8 -B uk_confirm.py count     how many matches and bets there are. Reads no result
   python -X utf8 -B uk_confirm.py score     the one look; writes results/backtest/uk_confirm.txt and will not run again while that file is there"""
import sys
from collections import Counter

import numpy as np
import pandas as pd

import data
import past_uk
import uk_score as u
from model import boot

OUT = data.HERE / 'results' / 'backtest' / 'uk_confirm.txt'
WANT, NEED, EARLY = 8000, 2000, np.arange(2880, 9, -10)          # matches; bets K1 needs; the looks of S2, minutes before the start
FIRMS = u.UK


def first(entries):
    return next((e[1] for e in entries if e[1] is not None and e[1] > 1), np.nan)


def opening(firms, final, meta):
    """S2 for one match: our winner chance (it rests on Pinnacle's first price) against a UK firm's, while Pinnacle is within a point of that first price"""
    pin = firms.get('pinnacle', {})
    a, b = ('win', 1), ('win', 2)
    if a not in pin or b not in pin:
        return []
    start, q = float(u.fair(first(pin[a]), first(pin[b]))), u.fair(u.standing(pin[a], EARLY), u.standing(pin[b], EARLY))
    best = None
    for f in FIRMS:
        for bet, p, sharp in ((a, final, q), (b, 1 - final, 1 - q)):
            if bet in firms.get(f, ()):
                o = u.standing(firms[f][bet], EARLY)
                v = p * o - 1
                good = (np.abs(q - start) <= .01) & (v >= .02) & (v <= u.TOP) & (o >= u.ODDS[0]) & (o <= u.ODDS[1])
                j = np.flatnonzero(good[1:] & good[:-1]) + 1
                if len(j) and (best is None or (j[0], -v[j[0]]) < best[0]):
                    j = int(j[0])
                    end = float(u.fair(u.last_standing(pin[bet]), u.last_standing(pin[u.other(bet)])))
                    best = (j, -v[j]), dict(meta, who='both', fam='win', bet=bet, odds=float(o[j]), value=float(v[j]), before=int(EARLY[j]), age=u.age(firms[f][bet], EARLY[j]), firm=f, close=end * float(o[j]) - 1)
    return [best[1]] if best else []


def find(said):
    """the bets of the rule and of S2, still without a result"""
    n, B, O = Counter(), [], []
    for i, firms in u.each(said):
        meta = dict(i=i, level=str(said['level'][i]), when=str(said['when'][i]))
        n['matches'] += 1
        for f in ('pinnacle', *FIRMS):
            n['with ' + f] += f in firms
        pin = firms.get('pinnacle', {})
        kept = {}
        def looks(b):
            if b not in kept:
                o = u.other(b)
                kept[b] = u.fair(u.standing(pin[b], u.LOOKS), u.standing(pin[o], u.LOOKS))
                kept[o] = 1 - kept[b]
            return kept[b]
        B += u.gifts(firms, FIRMS, meta, n, looks)
        O += opening(firms, float(said['winner'][i]), meta)
    B = pd.DataFrame(B)
    return n, B[B.who == 'both'].reset_index(drop=True) if len(B) else B, pd.DataFrame(O)


def add(said, d):
    """the results, and what each bet brought"""
    res = u.outcomes(said, sorted({int(i) for i in d.i}))
    d = d[d.i.isin(res)].copy()
    d['y'] = [u.settled(b, res[i]) for b, i in zip(d.bet, d.i)]
    d = d[d.y != 0]
    d['ret'] = np.where(d.y == 1, d.odds - 1, -1.)
    d['week'] = pd.to_datetime(d.when).dt.strftime('%G%V')
    d['close'] = d.close.astype(float)
    return d


def line(d, level):
    m = u.wide(d.ret, d.week, level)
    return '%d bets, won %.1f%% needed %.1f%%, return %+.1f%% [%+.1f %+.1f] (%g%% range)' % (len(d), 100 * (d.y == 1).mean(), 100 * (1 / d.odds).mean(), *(100 * z for z in m), 100 * level), m


def verdicts(new, old, side, say):
    """new, old: the rule's bets with their results; side: S2's"""
    t90, m90 = line(new, .90)
    t95, m95 = line(new, .95)
    k1 = len(new) >= NEED and m90[1] > 0
    say('K1 money, new matches: %s; [%+.1f %+.1f] (95%% range): %s' % (t90, 100 * m95[1], 100 * m95[2], 'HOLDS' if k1 else 'not enough bets' if len(new) < NEED else 'CLEARLY WRONG WAY' if m95[2] < 0 else 'fails'))
    text, m = line(pd.concat([old, new]), .95)
    k2 = m[1] > 0
    say('K2 both tests together: %s: %s' % (text, 'HOLDS' if k2 else 'fails'))
    c = new[np.isfinite(new.close)]
    f = c[c.age <= u.FRESH]
    v, w = boot(c.close, c.week, 4000), boot(f.close, f.week, 4000) if len(f) >= 60 else None
    k3 = v[1] > 0 and w is not None and w[1] > 0
    say('K3 value against the start: %+.1f%% [%+.1f %+.1f] on %d; prices set within the hour: %s: %s' % (*(100 * z for z in v), len(c), '%+.1f%% [%+.1f %+.1f] on %d' % (*(100 * z for z in w), len(f)) if w else 'too few', 'HOLDS' if k3 else 'fails'))
    say('ANSWER: %s' % ('PROVED ON PAST PRICES' if k1 and k2 and k3 else 'dropped' if m95[2] < 0 else 'good value, money still not proved' if k3 else 'not proved'))
    for n, d in (('S1 match winner alone', new[new.fam == 'win']), ('S2 our winner forecast at a UK price while Pinnacle has not moved', side)):
        if len(d) < 150:
            say('%s: %d bets: not enough' % (n, len(d)))
            continue
        text, m = line(d, .975)
        say('%s: %s; against the start %+.1f%%: %s' % (n, text, 100 * d.close.mean(), 'HOLDS' if m[1] > 0 else 'fails'))
    say('taken in the middle %.1f hours before the start, at a value of %+.1f%%; middle age of the price %.0f minutes' % (new.before.median() / 60, 100 * new.value.median(), new.age.median()))
    main = new.level != 'chall'
    for n, d in [('at ' + f, new[new.firm == f]) for f in FIRMS] + [(u.NAMES[f], new[new.fam == f]) for f in u.FAMS] + [('main tour', new[main]), ('Challenger', new[~main]), ('12 hours or more before', new[new.before >= 720]), ('less than 12 hours', new[new.before < 720]), ('price set within the hour', new[new.age <= u.FRESH]), ('January to June', new[new.when < '2026-07-01']), ('July to December', new[new.when >= '2026-07-01'])]:
        if len(d) >= 20:
            say('   information, %-26s %s | against the start %+.1f%%' % (n, line(d, .95)[0], 100 * d.close.mean()))


def main(what):
    text = []
    def say(s):
        print(s, flush=True)
        text.append(s)
    if what == 'score' and OUT.exists():
        raise SystemExit('the results have been looked at once already: %s' % OUT)
    said = past_uk.draw('uk_rest')
    n, B, O = find(said)
    say('drawn %d | %s | in: %s' % (len(said['id']), dict(said['why']), dict(n)))
    say("the rule's bets: %d %s, %d at a price set within the hour | S2: %d bets" % (len(B), B.fam.value_counts().to_dict() if len(B) else {}, (B.age <= u.FRESH).sum() if len(B) else 0, len(O)))
    if what == 'score':
        first_said = past_uk.draw('uk_said')
        verdicts(add(said, B), add(first_said, find(first_said)[1]), add(said, O) if len(O) else O, say)
        OUT.write_text('\n'.join(text) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main(sys.argv[1])
