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
    first, last, sharp, bets, close, res, early = {}, {}, {}, [], {}, {}, []
    for r in book:
        if r['kind'] == 'forecast':
            if r.get('at') and datetime.fromisoformat(r['at'].replace('Z', '+00:00')) >= datetime.fromisoformat(r['start'].replace('Z', '+00:00')):                             # written seconds after the start (30 December 2026, twice): kept in the ledger, never scored
                continue
            first.setdefault(r['match'], r)
            last[r['match']] = r
            if r.get('source') == 'pinnacle' and r.get('says'):   # only a price from the sharp book is surely from before the match
                sharp[r['match']] = r
        elif r['kind'] == 'bet':
            bets.append(r)
        elif r['kind'] == 'close':
            close[r['match']] = r
        elif r['kind'] == 'result':
            res[r['match']] = r
        elif r['kind'] == 'settled':                              # by the exchange, before the score was known
            early.append(r)
    every = [dict(b, start=close[r['match']]['start'] if r['match'] in close else first[r['match']]['start'], match=r['match'], against_close=b['against_close'] if true_close(close.get(r['match'])) else None) for r in [*early, *res.values()] for b in r['bets']]      # the ledger keeps every figure; only the scoring leaves the old ones out
    known = {b.get('n') for b in every} - {None}
    marks = []
    for k, r in res.items():
        if r['status'] != 'done' or k not in close or k not in first or first[k]['sport'] is None or close[k]['now'] is None:
            continue
        f, c = first[k], close[k]
        y = lambda p: -np.log(max(p if r['winner'] == 1 else 1 - p, 1e-6))
        marks.append({'week': week(c['start']), 'open': y(f['open']), 'ours': y(f['final']), 'close': y(c['now']), 'sport': y(f['sport']), 'fresh': f['fresh'], 'sharp': true_close(c)})
    return dict(first=first, last=last, sharp=sharp, bets=bets, close=close, res=res, done=[b for b in every if not b.get('watch') and b['rule'] not in ('LATE', 'AI')], watched=[b for b in every if b.get('watch')], late=[b for b in every if b['rule'] == 'LATE' and not b.get('watch')], ai=[b for b in every if b['rule'] == 'AI' and not b.get('watch')], watching=[r for r in book if r['kind'] == 'watch' and r['match'] not in res and r.get('n') not in known], known=known, marks=marks)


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


NAMES = {'set': 'First set winner', 'total': 'Total games over 21.5', 'hcap': 'Favourite -3.5 games', 'set1total': 'First set over 9.5 games'}


def others(G):
    """The forecasts for sets and games against what happened: the corrected models beside the plain engine, on the last forecast before each match that rested on the sharp book's price"""
    import price
    out = {}
    for k, r in G['res'].items():
        f = G['sharp'].get(k)
        if r['status'] != 'done' or f is None:
            continue
        for bet, new, old in f['says']:
            v = price.settle(tuple(bet), [tuple(z) for z in r['sets']], 'done', 3, r['winner'])
            if v:
                y = lambda p: -np.log(max(p if v == 1 else 1 - p, 1e-6))
                out.setdefault(bet[0], []).append((y(new), y(old), new, v == 1, week(f['start'])))
    return out


def duels(G):
    """Ours against the sharp book's own price for the same line at the same moment"""
    import price
    out = {}
    for k, r in G['res'].items():
        f = G['sharp'].get(k)
        if r['status'] == 'done' and f and f.get('duel'):
            for bet, theirs, ours in f['duel']:
                v = price.settle(tuple(bet), [tuple(z) for z in r['sets']], 'done', 3, r['winner'])
                if v:
                    y = lambda p: -np.log(max(p if v == 1 else 1 - p, 1e-6))
                    out.setdefault(bet[0], []).append((y(ours), y(theirs), week(f['start'])))
    return out


def uk_look(view):
    """How far UK prices are from paying: every line a UK firm and the sharp book both quote now. Worth 1.00 would be a fair price; what is missing is the firm's cut."""
    kinds = {'win': 'match winner', 'set': 'set winner', 'total': 'total games', 'hcap': 'games handicap', 'set1total': 'first-set games', 'sets': 'total sets', 'sethcap': 'set handicap', 'player': "one player's games"}
    rows, best = {}, {}
    for r in view:
        for j in r['judged']:
            if j.get('uk_firm') and j.get('basis') in ('win', 'exact') and r['source'] == 'pinnacle' and 1.2 <= j['odds'] <= 5 and abs(j['edge_market']) < .3:
                rows.setdefault((j['bet'][0], j['venue']), []).append(j['edge_market'])
                k = (r['match'], tuple(j['bet']))
                best[k] = max(best.get(k, -9), j['edge_market'])
    for (_, bet), e in best.items():
        rows.setdefault((bet[0], 'the best of them'), []).append(e)
    if not rows:
        return []
    firms = [f for f in ('unibet', 'ladbrokes', 'smarkets', 'matchbook', 'the best of them') if any(k[1] == f for k in rows)]
    cell = lambda v: '%.3f (%d of %d)' % (1 + np.mean(v), sum(x > 0 for x in v), len(v)) if v else ''
    out = ['', '## UK prices now, measured by the sharp price', '', 'What one unit is worth on average at each firm, on lines Pinnacle quotes too, odds 1.20 to 5.00: 1.000 would be fair, less is the cut. In brackets: how many pay more than fair. Prices only; no result is used.', '',
           '| | ' + ' | '.join(firms) + ' |', '|---' * (len(firms) + 1) + '|']
    return out + ['| %s | %s |' % (n, ' | '.join(cell(rows.get((k, f))) for f in firms)) for k, n in kinds.items() if any((k, f) in rows for f in firms)]


def ace_page(view, page):
    """fair odds only: no public source shows a bookmaker's ace prices, so nothing here is a bet or can be proved against a price"""
    o = lambda p: '-' if p < .02 else '%.2f' % (1 / p)
    rows = [r for r in view if r.get('ace')]
    out = ['# Aces: our fair odds', '', 'Not bets. A price is only interesting when it is clearly **higher** than the fair odds below. Best of three only. Tested on 2025-26: every line within 0.7 points of what happened.', '']
    if rows:
        out += ['| Starts (UTC) | Player | Against | Expected | 3+ | 5+ | 7+ | 10+ | 15+ | Match 10+ | Match 15+ | Match 20+ |', '|---|---|---|---|---|---|---|---|---|---|---|---|']
        for r in rows[:120]:
            c, ex = r['ace']
            for i, j in ((0, 1), (1, 0)):
                p, t = c[str(i + 1)], c['both']
                out.append('| %s | %s | %s | %.1f | %s | %s |' % (UKT(r['start']), r['names'][i], r['names'][j], ex[i], ' | '.join(o(p[k]) for k in (3, 5, 7, 10, 15)), ' | '.join(o(t[k]) if i == 0 else '' for k in (10, 15, 20))))
    else:
        out.append('No match ahead that we can judge.')
    page.write_text('\n'.join(out) + '\n', encoding='utf-8')


def publish(view, beat, book=None, page=PAGE):
    book = ledger.read() if book is None else book
    G = gather(book)
    out = ['# Genesis Tennis - paper', '', 'Paper only. **Nothing here is a proven winner.** Every line below comes from the ledger, which can only grow.', '',
           'Last round %s UTC: %d prices read, %d matches priced, %d matches with a player we do not know. Learnt from results up to %s.' % (UKT(beat['at']), beat['prices'], beat['matches_priced'], sum(beat['matches_unknown'].values()), str(beat['learnt_through'])[:10])]
    if beat['failed']:
        out.append('**Failed this round (tried again next round):** ' + ', '.join(beat['failed']) + '.')
    if beat.get('betfair') == 'sign in again':
        out.append('**Betfair: signed out.** Its prices are missing until the owner signs in again on the computer (`betfair_signin.cmd`). Everything else goes on.')
    import late
    out += late.now_page(book, beat['at'], UKT) + late.uk_page(book, G['late'], group_line)
    waiting = [b for b in G['bets'] if b['match'] not in G['res'] and b.get('n') not in G['known']]
    out += ['', '## Bets waiting', '']
    if waiting:
        out += ['| Starts (UTC) | Match | Bet | Odds after fees | Where | Can be taken in the UK | Sharp price says | Other venues say | We say | Worth | Rule |', '|---|---|---|---|---|---|---|---|---|---|---|']
        out += ['| %s | %s v %s | **%s** | %.2f | %s | %s | %.0f%% | %s | %.0f%% | %s | %s |' % (UKT(b['start']), *b['names'], b['words'], b['odds'], b['venue'], 'yes' if b['uk'] else 'no', 100 * b['market'], elsewhere(b), 100 * b['ours'], pct(b['edge']), b['rule']) for b in sorted(waiting, key=lambda b: b['start'])]
    else:
        out.append('None. No price beats the marks right now.')
    out += ['', '`OPEN` is the rule that was tested on past seasons. `GAP` is a price better than the sharp one, after fees: it lost 14.7% on 165 past bets at Kalshi, so since 30 December it is only watched. `UK` is the same idea at a UK bookmaker, seen at two looks running. On past prices it was worth 4.5% against the last Pinnacle price and returned +3.5% on 2,450 bets, which could still be luck; no source of live prices yet (`UK_RULES.md`). `MODEL` is our own view: on 4,922 past matches it added nothing to the prices of Pinnacle and proved nothing at bet365 or Unibet, so since the evening of 30 December it is only watched, except first-set games on the exchanges. Where the other venues say less than the sharp price, the bet is only right if the sharp price is.', '', '## How the bets have done', '']
    if G['done']:
        out += ['| Group | Settled | Won | Units | Return | Against the closing price | Bets with a true closing price |', '|---|---|---|---|---|---|---|']
        for n, f in [('**Could be taken in the UK**', lambda b: b['uk']), ('Everything else (evidence only)', lambda b: not b['uk'])] + [('rule ' + r, lambda b, r=r: b['rule'] == r) for r in ('OPEN', 'UK', 'GAP', 'MODEL')] + [('rule UK at ' + v, lambda b, v=v: b['rule'] == 'UK' and b.get('venue') == v) for v in ('unibet', 'ladbrokes')]:
            z = [b for b in G['done'] if f(b)]
            if z:
                out.append(group_line(n, z))
        out += ['', 'Verdict, UK-takeable bets: %s.' % verdict([b for b in G['done'] if b['uk']]), '', 'Verdict, everything else: %s.' % verdict([b for b in G['done'] if not b['uk']])]
    else:
        out.append('Nothing has been settled yet.')
    import tandem
    import think
    out += late.page(book) + tandem.show(book, G['ai'], G['late'], group_line) + think.page(book) + uk_look(view)
    if G['watching'] or G['watched']:
        out += ['', '## Watched, not bet', '', 'What failed the backtest. No stake: written down and settled only to see whether it goes on failing. %d waiting, %d settled.' % (len(G['watching']), len(G['watched']))]
        if G['watched']:
            out += ['', '| Group | Settled | Won | Units, had they been bets | Return | Against the closing price | With a true closing price |', '|---|---|---|---|---|---|---|'] + [group_line('rule ' + r, z) for r in ('OPEN', 'UK', 'GAP', 'MODEL', 'LATE', 'AI') if (z := [b for b in G['watched'] if b['rule'] == r])]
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
    Z = others(G)
    if Z:
        out += ['', '## Sets and games: how the forecasts have done', '', 'Lower is better. *New* is the corrected model, *plain* the engine without it.', '', '| Market | Matches | New | Plain | New minus plain | New said | Happened |', '|---|---|---|---|---|---|---|']
        for k, z in Z.items():
            d = boot([a - b for a, b, *_ in z], [x[4] for x in z])
            out.append('| %s | %d | %.4f | %.4f | %+.5f%s | %.1f%% | %.1f%% |' % (NAMES[k], len(z), np.mean([x[0] for x in z]), np.mean([x[1] for x in z]), d[0], '' if d[1] is None else ' (%+.5f to %+.5f)' % d[1:], 100 * np.mean([x[2] for x in z]), 100 * np.mean([x[3] for x in z])))
    D = duels(G)
    if D:
        out += ['', '## Sets and games: ours against Pinnacle\'s own price', '', 'Same line, same moment; ours is made without seeing the price it is compared with. Below zero is good: only that would mean an edge.', '', '| Market | Matches | Ours | Pinnacle | Ours minus Pinnacle |', '|---|---|---|---|---|']
        for k, z in D.items():
            d = boot([a - b for a, b, _ in z], [x[2] for x in z])
            out.append('| %s | %d | %.4f | %.4f | %+.5f%s |' % (NAMES[k], len(z), np.mean([x[0] for x in z]), np.mean([x[1] for x in z]), d[0], '' if d[1] is None else ' (%+.5f to %+.5f)' % d[1:]))
    out += ['', '## Matches ahead', '', '| Starts (UTC) | Match | Where | First price | Price now | We say | Sport only | |', '|---|---|---|---|---|---|---|---|']
    for r in view[:40]:
        out.append('| %s | %s v %s | %s | %.0f%% | %.0f%% | **%.0f%%** | %s | %s |' % (UKT(r['start']), *r['names'], r['event'][:28], 100 * r['open'], 100 * r['now'], 100 * r['final'], '-' if r['sport'] is None else '%.0f%%' % (100 * r['sport']), '' if r['sport'] is not None else 'price only: not a match our data can judge'))
    out += ['', 'Chances are for the first-named player. %d matches in all.' % len(view), '', 'Ledger: %d lines, last fingerprint `%s`.' % (len(book), book[-1]['sha'][:16] if book else '-'), '']
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text('\n'.join(out), encoding='utf-8')
    ace_page(view, page.with_name('ACES.md'))
    return page


if __name__ == '__main__':
    print(PAGE.read_text(encoding='utf-8') if PAGE.exists() else 'no page yet')
