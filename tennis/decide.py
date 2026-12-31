"""BET or PASS, by fixed arithmetic written down before any live price was judged. No language model decides anything here.
Paper bets, singles, one unit.

OPEN   the tested rule: a winner bet at a price just put up, when our final chance makes it worth 2% or more
GAP    a venue's price is better than the sharp price says it should be, after fees; our own view must not be against it
UK     the same at a UK bookmaker, on the very line the sharp book quotes, seen at two looks running (UK_RULES.md)
MODEL  our view moves the fair chance enough to make the price worth taking: lost or proved nothing on every past price it was tried on, so it is watched, except first-set games on the exchanges"""
import math
from datetime import datetime

import mend
import price

NEED = {'OPEN': .02, ('GAP', 'win'): .02, ('GAP', 'exact'): .03, ('GAP', 'table'): .06, ('UK', 'win'): .02, ('UK', 'exact'): .03, ('MODEL', 'win'): .03, ('MODEL', 'exact'): .04, ('MODEL', 'table'): .08}
ODDS, SIZE, TOO_GOOD, FAR = (1.2, 5.0), 20., .15, .10          # odds range; least money on offer; an edge this big is more often a mistake than a gift; largest gap from the market without a researched reason
OWNER_ODDS = (1.5, 2.5)
BOOKS = {'unibet', 'ladbrokes'}                                # bookmakers set their own prices; the others are markets of traders
GROUP = {'smarkets': 'uk', 'betfair': 'uk', 'unibet': 'uk', 'ladbrokes': 'uk', 'matchbook': 'uk', 'pinnacle': 'pinnacle', 'kalshi': 'us', 'polymarket': 'us'}
FAMILY = lambda bet: 'winner' if bet[0] in ('win', 'set', 'sets', 'sethcap', 'score') else 'games'
NO_VIEW = {'itf'}                                              # the exam: our own bets at ITF level did 2.7% worse than the last price, whole range below zero
NOT_BET = {'nil', 'odd'}                                       # 6-0 sets are said too steeply and odd/even is a coin: priced, shown, never bet
# Watched, not bet: written down and settled like a bet but with no stake, so that they can still prove themselves (LIVE_RULES.md, 30 December 2026)
WATCH = {'polymarket': {'win', 'set', 'total', 'hcap', 'sets', 'sethcap', 'score'}, 'kalshi': {'win', 'set', 'total', 'hcap'}}     # our own chances failed the backtest on that venue's own past prices (BACKTEST_RULES.md)
WATCH_RULE = {'GAP'}                                           # lost clearly on Kalshi's past prices, unproved on Polymarket's (GAP_RULES.md)
# The backtest on 4,922 matches with past UK prices (UK_BACKTEST_RULES.md, 30 December 2026)
SHARP_ALONE = lambda bet: bet[0] in ('total', 'hcap', 'set1total') or bet[:2] == ('set', 1)     # our chance added nothing to Pinnacle's own on these: where it quotes the line, its price is the only view
OWN_VIEW = {'set1total'}                                       # the only kind our own view may still bet, and only at an exchange
L = lambda p: math.log(min(max(p, .002), .998) / (1 - min(max(p, .002), .998)))
S = lambda x: 1 / (1 + math.exp(-x))


def sharp(quotes):
    """{bet: fair chance} for every two-sided bet at Pinnacle"""
    q = {x['bet']: x['raw'] for x in quotes if x['venue'] == 'pinnacle'}
    from feeds import _other
    return {b: price.fair(o, q[_other(b)]) for b, o in q.items() if _other(b) in q}


def judge(q, m):
    """q: a quote whose bet is written from side 1's view. m: one match's numbers -
    exact {bet: sharp chance}, market and ours (price.Book), final and now (chance side 1 wins), fresh, rated, level, best_of, minutes, stop."""
    bet, odds = q['bet'], q['odds']
    out = {'venue': q['venue'], 'group': GROUP[q['venue']], 'bet': bet, 'odds': round(odds, 4), 'shown': round(q['raw'], 4), 'size': q['size'], 'ref': q['ref'], 'receipt': q['receipt'], 'seen': q['seen'], 'family': FAMILY(bet), **({'uk_firm': True} if GROUP[q['venue']] == 'uk' else {})}
    no = lambda why, **k: dict(out, decision='PASS', why=why, **k)
    if price.quarter(bet):
        return no('QUARTER_LINE')
    win = bet[0] == 'win'
    a, b = m['market'].chance(bet), m['ours'].chance(bet)
    if a is None:
        return no('NOT_PRICED')
    push = b[1]
    if push > .999:
        return no('NOT_PRICED')
    ta, tb = a[0] / (1 - a[1]), b[0] / (1 - b[1])                # chances leaving returned stakes out, as prices do
    x = m['exact'].get(bet)
    if win:
        mk, us, how = (m['now'] if bet[1] == 1 else 1 - m['now']), (m['final'] if bet[1] == 1 else 1 - m['final']), 'win'
    elif x is not None:
        mk, us, how = x, x if SHARP_ALONE(bet) else S(L(x) + L(tb) - L(ta)), 'exact'
    else:
        mk, us, how = ta, tb, 'table'
    e_mk, e_us = (1 - push) * (mk * odds - 1), (1 - push) * (us * odds - 1)
    out.update(market=round(mk, 4), ours=round(us, 4), push=round(push, 4), edge_market=round(e_mk, 4), edge=round(e_us, 4), basis=how)
    own = m['rated'] and m['level'] not in NO_VIEW
    better = 'UK' if q['venue'] in BOOKS else 'GAP'
    rule = 'OPEN' if win and m['fresh'] >= 1 and own and e_us >= NEED['OPEN'] else \
           better if q['venue'] != 'pinnacle' and m['source'] == 'pinnacle' and e_mk >= NEED.get((better, how), 9) and (e_us >= 0 or not own) else \
           'MODEL' if own and e_us >= NEED['MODEL', how] else None
    sick = bet[0] in m.get('failed', ()) and not (rule in ('GAP', 'UK') and how == 'exact')      # a kind our table gets wrong may still be bet when the sharp book quotes the very same line
    why = ('NOT_ENOUGH_VALUE' if rule is None else
           'STOPPED_BY_RESEARCH' if m['stop'] else
           'ODDS_OUTSIDE_RANGE' if not ODDS[0] <= odds <= ODDS[1] else
           'NOT_ENOUGH_MONEY_ON_OFFER' if q['size'] < SIZE else
           'KIND_NOT_BET' if bet[0] in NOT_BET or sick else
           'BEST_OF_FIVE_NOT_TESTED' if m['best_of'] == 5 and not win else
           'LINE_NOT_TESTED' if how == 'table' and m.get('mended') and not mend.tested(bet) else
           'PRICE_TOO_GOOD' if max(e_mk, e_us) > TOO_GOOD else
           'TOO_FAR_FROM_MARKET' if abs(us - mk) > FAR and not m['reason'] else
           'NO_SHARP_PRICE' if m['source'] != 'pinnacle' and how == 'table' else
           'TOO_CLOSE_TO_START' if m['minutes'] < 3 else None)
    watch = why is None and ('RULE_FAILED_THE_BACKTEST' if rule in WATCH_RULE else 'MARKET_FAILED_THE_BACKTEST' if how != 'exact' and bet[0] in WATCH.get(q['venue'], ()) else
                             'OWN_VIEW_FAILED_THE_BACKTEST' if rule == 'MODEL' and (bet[0] not in OWN_VIEW or q['venue'] in BOOKS | {'pinnacle'}) else None)
    if how == 'table' and m.get('mended') and (bet[0] in mend.KIND or bet[:2] == ('set', 1)):
        out['model'] = m['mended']                                # which corrected model the chance came from, so its bets can be counted apart
    return dict(out, rule=rule, decision='PASS' if why else 'WATCH' if watch else 'BET', why=why or watch or 'ALL_TESTS_MET', owner_range=OWNER_ODDS[0] <= odds <= OWNER_ODDS[1])



def twice(judged, before, now, least=4):
    """A bookmaker's price counts only if the same value was there at the look before, at least 4 minutes ago: a person has to be able to type it in.
    before: {line: when its value was first seen without a break}. Changes `judged`; returns the same for the next look."""
    seen = {}
    for j in judged:
        if j.get('rule') == 'UK' and j['decision'] == 'BET':
            k = '%s|%s' % (j['venue'], '|'.join(map(str, j['bet'])))
            seen[k] = before.get(k, now.isoformat(timespec='seconds'))
            if (now - datetime.fromisoformat(seen[k])).total_seconds() < least * 60:
                j.update(decision='PASS', why='SEEN_ONCE')
    return seen


def choose(judged, taken=(), watched=()):
    """The best bet for each venue group and family in one match, those with a sharp price of their own before those resting on our table; never the same one twice. taken: {(group, family)} already in the ledger; watched: the same for the watch list, which never stands in the way of a bet."""
    order = {'OPEN': 0, 'GAP': 1, 'UK': 1, 'MODEL': 2}
    for kind, had in (('BET', set(taken)), ('WATCH', set(watched) | set(taken))):
        for j in sorted((j for j in judged if j['decision'] == kind), key=lambda j: (order[j['rule']], j['basis'] == 'table', -j['edge'])):
            k = (j['group'], j['family'])
            if k in had:
                j.update(decision='PASS', why='MATCH_LIMIT')
            else:
                had.add(k)
    return judged
