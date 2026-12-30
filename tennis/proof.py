"""Is it working? Counted only from the ledger. Writes paper/PAGE.md, the one page to read.

Every match we price is a small test of the forecasts whether or not we bet, so knowledge builds much faster than from bets alone."""
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

import ledger

HERE = Path(__file__).resolve().parent
PAGE = HERE / 'paper' / 'PAGE.md'
STEPS = (100, 250, 500, 1000)
LATE = 30                       # a last price older than this many minutes at the start is not a closing price (the computer was off, or the match moved)
UKT = lambda s: datetime.fromisoformat(s.replace('Z', '+00:00')).astimezone(timezone.utc).strftime('%a %d %b %H:%M')


def failed_kinds():
    """bet kinds whose own exam line failed (results/exam_real.json): never bet live until mended"""
    p = HERE / 'results' / 'failed_kinds.json'
    return set(json.loads(p.read_text())['kinds']) if p.exists() else set()


def boot(v, g, n=4000):
    """(mean, low, high) drawing whole weeks; the range is empty below 20 values or 3 weeks"""
    v, g = np.asarray(v, float), np.asarray(g)
    if len(v) == 0:
        return (None, None, None)
    w = np.unique(g)
    if len(v) < 20 or len(w) < 3:
        return (float(v.mean()), None, None)
    s, c = np.array([v[g == x].sum() for x in w]), np.array([(g == x).sum() for x in w])
    i = np.random.default_rng(1).integers(0, len(w), (n, len(w)))
    r = s[i].sum(1) / c[i].sum(1)
    return (float(v.mean()), float(np.quantile(r, .025)), float(np.quantile(r, .975)))


def week(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')).strftime('%G-%V')


def true_close(c):
    """Was this really the closing price? Only the sharp book's, taken in the last half hour before the start."""
    return bool(c) and c.get('now') is not None and c.get('source') == 'pinnacle' and c.get('minutes_before') is not None and 0 <= c['minutes_before'] <= LATE


def gather(book):
    first, last, bets, close, res = {}, {}, [], {}, {}
    for r in book:
        if r['kind'] == 'forecast':
            first.setdefault(r['match'], r)
            last[r['match']] = r
        elif r['kind'] == 'bet':
            bets.append(r)
        elif r['kind'] == 'close':
            close[r['match']] = r
        elif r['kind'] == 'result':
            res[r['match']] = r
    done = [dict(b, start=close[r['match']]['start'] if r['match'] in close else first[r['match']]['start'], match=r['match'], against_close=b['against_close'] if true_close(close.get(r['match'])) else None) for r in res.values() for b in r['bets']]      # the ledger keeps every figure; only the scoring leaves the old ones out
    marks = []
    for k, r in res.items():
        if r['status'] != 'done' or k not in close or first[k]['sport'] is None or close[k]['now'] is None:
            continue
        f, c = first[k], close[k]
        y = lambda p: -np.log(max(p if r['winner'] == 1 else 1 - p, 1e-6))
        marks.append({'week': week(c['start']), 'open': y(f['open']), 'ours': y(f['final']), 'close': y(c['now']), 'sport': y(f['sport']), 'fresh': f['fresh'], 'sharp': true_close(c)})
    return dict(first=first, last=last, bets=bets, close=close, res=res, done=done, marks=marks)


def pct(x):
    return '-' if x is None else '%+.1f%%' % (100 * x)


def group_line(name, z):
    act = [b for b in z if b['outcome'] != 0]
    m, lo, hi = boot([b['profit'] for b in act], [week(b['start']) for b in act])
    c = [b for b in z if b['against_close'] is not None]
    a, la, ha = boot([b['against_close'] for b in c], [week(b['start']) for b in c])
    rng = lambda l, h: '' if l is None else ' (%s to %s)' % (pct(l), pct(h))
    return '| %s | %d | %d | %+.2f | %s%s | %s%s | %d of %d |' % (name, len(z), sum(b['outcome'] == 1 for b in z), sum(b['profit'] for b in z), pct(m), rng(lo, hi), pct(a), rng(la, ha), len(c), len(z))


def verdict(z):
    """in plain words, by the marks in TEST_RULES.md"""
    act = [b for b in z if b['outcome'] != 0]
    if len(act) < STEPS[0]:
        return 'too early: %d of the %d settled bets needed before a first look' % (len(act), STEPS[0])
    c = [b for b in z if b['against_close'] is not None]
    a, p = boot([b['against_close'] for b in c], [week(b['start']) for b in c]), boot([b['profit'] for b in act], [week(b['start']) for b in act])
    if len(act) >= 250 and len(c) >= 250 and a[1] is not None and p[1] is not None and a[1] > 0 and p[1] > 0:
        return 'passes the live marks'
    if a[2] is not None and a[2] < 0:
        return 'losing against the closing price: this is not working'
    return 'not proved'


def elsewhere(b):
    """what the venues other than the sharp one think of a winner bet; when they disagree with it, the bet is only as good as the sharp price"""
    x = b.get('other_venues_say')
    return '-' if x is None or b['bet'][0] != 'win' else '%.0f%%' % (100 * (x if b['bet'][1] == 1 else 1 - x))


def publish(view, beat, book=None, page=PAGE):
    book = ledger.read() if book is None else book
    G = gather(book)
    out = ['# Genesis Tennis - paper', '', 'Paper only. **Nothing here is a proven winner.** Every line below comes from the ledger, which can only grow.', '',
           'Last round %s UTC: %d prices read, %d matches priced, %d matches with a player we do not know. Learnt from results up to %s.' % (UKT(beat['at']), beat['prices'], beat['matches_priced'], sum(beat['matches_unknown'].values()), str(beat['learnt_through'])[:10])]
    if beat['failed']:
        out.append('**Failed this round (tried again next round):** ' + ', '.join(beat['failed']) + '.')
    waiting = [b for b in G['bets'] if b['match'] not in G['res']]
    out += ['', '## Bets waiting', '']
    if waiting:
        out += ['| Starts (UTC) | Match | Bet | Odds after fees | Where | Can be taken in the UK | Sharp price says | Other venues say | We say | Worth | Rule |', '|---|---|---|---|---|---|---|---|---|---|---|']
        out += ['| %s | %s v %s | **%s** | %.2f | %s | %s | %.0f%% | %s | %.0f%% | %s | %s |' % (UKT(b['start']), *b['names'], b['words'], b['odds'], b['venue'], 'yes' if b['uk'] else 'no', 100 * b['market'], elsewhere(b), 100 * b['ours'], pct(b['edge']), b['rule']) for b in sorted(waiting, key=lambda b: b['start'])]
    else:
        out.append('None. No price beats the marks right now.')
    out += ['', '`OPEN` is the rule that was tested on past seasons. `GAP` is a price better than the sharp one, after fees. `MODEL` is our own view and is unproved. Where the other venues say less than the sharp price, the bet is only right if the sharp price is.', '', '## How the bets have done', '']
    if G['done']:
        out += ['| Group | Settled | Won | Units | Return | Against the closing price | Bets with a true closing price |', '|---|---|---|---|---|---|---|']
        for n, f in [('**Could be taken in the UK**', lambda b: b['uk']), ('Everything else (evidence only)', lambda b: not b['uk'])] + [('rule ' + r, lambda b, r=r: b['rule'] == r) for r in ('OPEN', 'GAP', 'MODEL')]:
            z = [b for b in G['done'] if f(b)]
            if z:
                out.append(group_line(n, z))
        out += ['', 'Verdict, UK-takeable bets: %s.' % verdict([b for b in G['done'] if b['uk']]), '', 'Verdict, everything else: %s.' % verdict([b for b in G['done'] if not b['uk']])]
    else:
        out.append('Nothing has been settled yet.')
    out += ['', '## How the forecasts have done, bet or no bet', '']
    M = G['marks']
    if M:
        w = [m['week'] for m in M]
        out.append('%d finished matches. Lower is better: first price %.4f, ours %.4f, our sport model alone %.4f.' % (len(M), *(np.mean([m[k] for m in M]) for k in ('open', 'ours', 'sport'))))
        Z = [m for m in M if m['sharp']]
        out += ['', 'Against the closing price, on the %d of them where one was taken within %d minutes of the start%s' % (len(Z), LATE, ': closing price %.4f, ours %.4f.' % tuple(np.mean([m[k] for m in Z]) for k in ('close', 'ours')) if Z else '.')]
        d = boot([m['ours'] - m['open'] for m in M], w)
        out += ['', 'Ours minus the first price: %+.5f%s. Below zero is good.' % (d[0], '' if d[1] is None else ' (%+.5f to %+.5f)' % d[1:])]
    else:
        out.append('No finished matches yet.')
    out += ['', '## Matches ahead', '', '| Starts (UTC) | Match | Where | First price | Price now | We say | Sport only | |', '|---|---|---|---|---|---|---|---|']
    for r in view[:40]:
        out.append('| %s | %s v %s | %s | %.0f%% | %.0f%% | **%.0f%%** | %s | %s |' % (UKT(r['start']), *r['names'], r['event'][:28], 100 * r['open'], 100 * r['now'], 100 * r['final'], '-' if r['sport'] is None else '%.0f%%' % (100 * r['sport']), '' if r['sport'] is not None else 'price only: not a match our data can judge'))
    out += ['', 'Chances are for the first-named player. %d matches in all.' % len(view), '', 'Ledger: %d lines, last fingerprint `%s`.' % (len(book), book[-1]['sha'][:16] if book else '-'), '']
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text('\n'.join(out), encoding='utf-8')
    return page


if __name__ == '__main__':
    print(PAGE.read_text(encoding='utf-8') if PAGE.exists() else 'no page yet')
