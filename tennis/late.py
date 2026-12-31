"""Rule LATE (LATE_RULES.md): the lab's model at the price of the moment, shortly before the start. The model is a file learned once (late/model.json); the facts are made here from the season files lean.py keeps.

    lean.py late <job>      the correction for each coming match, in a process of its own
    decide(...)             the forecast of a match and its bets, by fixed arithmetic"""
import hashlib
import json
import math
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
FROM, TO, AHEAD = 30, 3, 180.                                  # minutes before the start: the one decision; how early the facts are made
NEED, TOP, ODDS, SIZE = .02, .15, (1.2, 5.), 20.
L1_AT, L2_AT, L3_EACH = 4000, 2000, 500                        # when each mark is read (LATE_RULES.md)
BET, WATCH = {'pinnacle', 'smarkets', 'matchbook', 'betfair'}, {'kalshi', 'polymarket'}
UK = BET - {'pinnacle'}                                          # the record that counts for the owner (UK_RECORD_RULES.md)
W1_AT, W2_EACH = 2000, 500
B1_AT = 200                                                      # BETFAIR_RULES.md
FIRST = '2016-01-01'
L = lambda p: np.log(p / (1 - p))
S = lambda x: 1 / (1 + np.exp(-x))


@lru_cache(1)
def model():
    o = json.loads((HERE / 'late' / 'model.json').read_text())
    sha = o.pop('sha256')
    if hashlib.sha256(json.dumps(o, sort_keys=True).encode()).hexdigest() != sha:
        raise ValueError('late/model.json is not the file that was learned')
    import lightgbm as lgb
    return dict(o, sha=sha, trees=lgb.Booster(model_str=o['trees']))


def constants(o):
    import pandas as pd
    return {k: pd.Series({int(g): z for g, z in v.items()}) if isinstance(v, dict) else v[0] if len(v) == 1 else np.array(v) for k, v in o['const'].items()}


def lab():
    if str(HERE / 'lab') not in sys.path:
        sys.path.append(str(HERE / 'lab'))
    import live
    return live


def ask(X):
    """the correction, from side 1's view; the exact opposite when the players are swapped"""
    o = model()
    sg, sd, b = (np.array(o[k]) for k in ('sign', 'sd', 'b'))
    X = X[o['cols']].to_numpy(np.float32)
    Z = np.nan_to_num(X[:, sg < 0]) / sd
    return .5 * Z @ b + .5 * (o['trees'].predict(X, raw_score=True) - o['trees'].predict(X * sg, raw_score=True)) / 2


def history(where, players):
    """every match since 2016 of these players, one season file at a time"""
    import pandas as pd
    out = []
    for f in sorted(Path(where).glob('facts_*.parquet')):
        out.append(pd.concat([pd.read_parquet(f, filters=[(c, 'in', list(players))]) for c in ('w', 'l')]).drop_duplicates('id'))
    d = pd.concat([x for x in out if len(x)], ignore_index=True) if any(map(len, out)) else pd.read_parquet(f).iloc[:0]
    return d.drop_duplicates('id')


def facts(where, new, sport):
    """new: rows with key, start, tour, level, surface, best_of, event, a, b, opened (side 1's fair chance at the first price); sport: brain.features() of the same matches, same order"""
    import pandas as pd
    live = lab()
    import history as h
    n = pd.DataFrame(new)
    when = pd.to_datetime(n.start, utc=True).dt.tz_localize(None)
    g = pd.DataFrame({'id': 2 * 10 ** 9 + np.arange(len(n)), 'when': when, 'day': when.dt.normalize(), 'tour': n.tour, 'level': n.level, 'event': n.event, 'surface': n.surface, 'best_of': n.best_of, 'status': 'wo', 'w': n.a.astype('int64'), 'l': n.b.astype('int64'),
                      'w_name': '', 'l_name': '', 'sets': [[] for _ in range(len(n))], 'w_open': 1 / n.opened, 'l_open': 1 / (1 - n.opened)})
    d = history(where, set(g.w) | set(g.l))
    d = pd.concat([d[d.day < g.day.max()], g], ignore_index=True).reindex(columns=live.KEEP)
    for c in d.columns:
        if d[c].dtype == object and c not in ('sets', 'tour', 'level', 'event', 'surface', 'status', 'w_name', 'l_name', 'winner_hand', 'loser_hand'):
            d[c] = pd.to_numeric(d[c], errors='coerce')
    t = h.Long(first=FIRST, d=live.dress(d, pd.read_parquet(Path(where) / 'people.parquet')), const=constants(model()))
    k = t.d.id.to_numpy() >= 2 * 10 ** 9
    x = live.facts(t, k)
    flip = np.where(t.one[k], 1, -1)                             # the table may speak for the other player
    for c in x.columns:
        if c.startswith('d_'):
            x[c] = x[c] * flip
    x = x.set_index('id').loc[g.id].reset_index(drop=True)
    f = sport.set_index('key').loc[n.key].reset_index()
    x = pd.concat([x.add_suffix('_P'), live.sport(f).add_suffix('_R').reset_index(drop=True)], axis=1)
    x['s_tour'], x['s_lev'] = (n.tour == 'wta').to_numpy(float), n.level.map({'itf': 0, 'chall': 1}).fillna(2).to_numpy(float)
    x['s_surf'], x['s_bo'] = n.surface.map({'hard': 0, 'indoor': 1, 'clay': 2, 'grass': 3}).to_numpy(float), n.best_of.to_numpy(float)
    past = d[d.id < 2 * 10 ** 9]
    seen = pd.concat([past.groupby(s).day.max() for s in 'wl']).groupby(level=0).max()
    x['last1'], x['last2'] = (seen.reindex(g[s]).to_numpy() for s in 'wl')
    return x


def answer(where, job):
    """run by lean.py in its own process: reads the question, writes {key: [correction, last day each player is known from]}"""
    import pandas as pd
    q = json.loads(Path(job).read_text(encoding='utf-8'))
    x = facts(where, q['new'], pd.read_parquet(q['sport']))
    c = ask(x)
    day = lambda z: None if z is pd.NaT or z != z else str(pd.Timestamp(z).date())
    Path(job).with_suffix('.out.json').write_text(json.dumps({r['key']: [round(float(v), 5), day(a), day(b)] for r, v, a, b in zip(q['new'], c, x.last1, x.last2)}))


def least(p):
    """the lowest and the highest odds at which a bet on a chance of p is one of this rule's; None if there are none (UK_RECORD_RULES.md)"""
    lo, hi = max(ODDS[0], math.ceil(100 * (1 + NEED) / p - 1e-9) / 100), min(ODDS[1], math.floor(100 * (1 + TOP) / p + 1e-9) / 100)
    return [round(lo, 2), round(hi, 2)] if lo <= hi else None


def make_now(due, reader):
    """Is it time to make the facts? due: (minutes to the start, level) of the matches without them. In one go an hour before the first of them; when the AI reader is on, as soon as a match it may look at is in reach (AI_RULES.md).
    The facts come from the day's history and the first price; when either changes they are made again (stale)"""
    return any(m <= AHEAD / 3 or reader and level != 'itf' for m, level in due)


def stale(s, made):
    """do this match's facts have to be made (again)? s: the desk's memory of it. Yes without any, after new learning, when the sharp book has joined since and its first price has taken the place of another's, and when the event got another name"""
    z = s.get('late') or {}
    return z.get('brain') != made or z.get('open', s['open']) != s['open'] or z.get('event') != s.get('feat_event')


def halted(book):
    """whose bets are only watched from now on: everybody's (L3), the UK's (W2), or nobody's"""
    return {'uk', 'pinnacle'} if stopped(book) else {'uk'} if stopped(book, UK, W2_EACH) else set()


def decide(quotes, now, c, group, stop=()):
    """(the forecast, the bets). quotes: this match's prices from side 1's view; now: Pinnacle's fair chance of side 1. The best bet in each group of sellers. stop: groups that may not bet any more"""
    p, best = float(S(L(now) + c)), {}
    for q in quotes:
        if q['bet'][0] != 'win' or q['venue'] not in BET | WATCH or q['size'] < SIZE or not ODDS[0] <= q['odds'] <= ODDS[1]:
            continue
        ours, theirs = (p, now) if q['bet'][1] == 1 else (1 - p, 1 - now)
        e = ours * q['odds'] - 1
        if NEED <= e <= TOP:
            j = {'venue': q['venue'], 'group': group[q['venue']], 'bet': q['bet'], 'odds': round(q['odds'], 4), 'shown': round(q['raw'], 4), 'size': q['size'], 'ref': q['ref'], 'receipt': q['receipt'], 'seen': q['seen'], 'family': 'late', 'rule': 'LATE', 'basis': 'win',
                 'market': round(theirs, 4), 'ours': round(ours, 4), 'push': 0., 'edge_market': round(theirs * q['odds'] - 1, 4), 'edge': round(e, 4), 'decision': 'BET' if q['venue'] in BET and group[q['venue']] not in stop else 'WATCH', 'why': ('STOPPED_BY_L3' if 'pinnacle' in stop else 'STOPPED_BY_W2') if group[q['venue']] in stop else 'ALL_TESTS_MET' if q['venue'] in BET else 'MARKET_FAILED_THE_BACKTEST'}
            if j['group'] not in best or e > best[j['group']]['edge']:
                best[j['group']] = j
    return p, list(best.values())


# ---------------------------------------------------------------- the marks, counted from the ledger only
def had(book):
    """what was asked at Betfair and has started since: [taken or not], in order"""
    got = {r['match'] for r in book if r['kind'] in ('bet', 'watch') and r['venue'] == 'betfair'}
    over = {r['match'] for r in book if r['kind'] in ('close', 'result')}
    return [r['match'] in got for r in book if r['kind'] == 'asked' and (r['match'] in got or r['match'] in over)]


def chosen(book):
    """the UK firm of each match, as chosen at the decision: worth most after commission. Betfair counts as the choice from the moment it is asked, taken or not; after B1 has failed, only where nobody else had a price"""
    z, best = had(book)[:B1_AT], {}
    last = len(z) == B1_AT and sum(z) < B1_AT / 2
    for r in book:
        if r['kind'] in ('asked', 'bet', 'watch') and r.get('rule') == 'LATE' and r['venue'] in UK and (r['kind'] == 'asked') == (r['venue'] == 'betfair'):
            e = (not (last and r['venue'] == 'betfair'), r['edge'])
            if r['match'] not in best or e > best[r['match']][0]:
                best[r['match']] = e, r['venue']
    return {k: v for k, (_, v) in best.items()}


def record(book, at=('pinnacle',)):
    """(finished matches with a forecast: chance now, correction, did side 1 win, week; settled bets at these firms in the order they were made)"""
    from datetime import datetime
    said, res, bets, one = {}, {}, [], chosen(book) if set(at) == UK else {}      # the UK record: one bet a match
    week = lambda s: datetime.fromisoformat(s.replace('Z', '+00:00')).strftime('%G-%V')
    for r in book:
        if r['kind'] == 'late':
            said.setdefault(r['match'], r)
        elif r['kind'] == 'result':
            res[r['match']] = r
        if r['kind'] in ('result', 'settled'):
            bets += [(b['n'], b['profit'], r['match']) for b in r['bets'] if b['rule'] == 'LATE' and b['venue'] in at and one.get(r['match'], b['venue']) == b['venue'] and not b.get('watch') and b['outcome'] != 0]
    rows = [(r['now'], r['correction'], float(res[k]['winner'] == 1), week(r['start'])) for k, r in said.items() if k in res and res[k]['status'] == 'done' and res[k]['winner'] in (1, 2)]
    return rows, [(p, week(said[k]['start'])) for _, p, k in sorted(bets) if k in said], len(said)


def draws(g, n=4000):
    """whole weeks drawn with replacement: how often each row counts"""
    u, k = np.unique(np.asarray(g), return_inverse=True)
    w = np.random.default_rng(8).multinomial(len(u), np.full(len(u), 1 / len(u)), n)
    return w[:, k], len(u)


def weight(rows):
    """(weight of the correction next to the price, its low end at 99% one way, gain in log loss per 10,000 matches)"""
    p, c, y = (np.array([r[i] for r in rows], float) for i in range(3))
    X, off = np.c_[L(p), c], L(p)
    def fit(w):
        b = np.zeros(2)
        for _ in range(8):
            q = S(off + X @ b)
            b += np.linalg.solve((X * (w * q * (1 - q))[:, None]).T @ X + 1e-9 * np.eye(2), X.T @ (w * (y - q)))
        return b[1]
    W, weeks = draws([r[3] for r in rows], 400)
    b = fit(np.ones(len(y)))
    ll = lambda q: -np.log(np.where(y == 1, q, 1 - q))
    return b, b - 2.326 * float(np.std([fit(w.astype(float)) for w in W])) if weeks >= 3 else None, 1e4 * float((ll(p) - ll(S(off + c))).mean())


def money(bets):
    v = np.array([b[0] for b in bets], float)
    W, weeks = draws([b[1] for b in bets])
    if len(v) < 20 or weeks < 3:
        return (float(v.mean()) if len(v) else None, None, None)
    r = (W @ v) / W.sum(1)
    return float(v.mean()), float(np.quantile(r, .025)), float(np.quantile(r, .975))


def stopped(book, at=('pinnacle',), each=L3_EACH):
    """L3 and W2: at 500 bets and every 500 after, on the bets made up to there"""
    bets = record(book, at)[1]
    for n in range(each, len(bets) + 1, each):
        hi = money(bets[:n])[2]
        if hi is not None and hi < 0:
            return n
    return 0


def now_page(book, now, clock):
    """the lowest price worth taking, for matches that have a forecast and have not started"""
    from datetime import datetime
    when = lambda s: datetime.fromisoformat(s.replace('Z', '+00:00'))
    said = {}
    for r in book:
        if r['kind'] == 'late' and r.get('least') and when(r['start']) > when(now):
            said.setdefault(r['match'], r)
    out = ['', '## Worth taking now, at any UK firm', '', 'Written 30 to 3 minutes before the start and good only until then. Bet only at the lowest price or better; above the highest, leave it: something has probably happened. At an exchange the price after commission counts. **Not proven** (`UK_RECORD_RULES.md`).', '']
    if not said:
        return out + ['No match is that close to its start.']
    out += ['| Starts (UTC) | Match | The side we like more than Pinnacle does | Lowest | Highest | The other side | Lowest | Highest |', '|---|---|---|---|---|---|---|---|']
    two = lambda z: '%.2f | %.2f' % tuple(z) if z else 'no bet | -'
    for r in sorted(said.values(), key=lambda r: when(r['start'])):
        i = 0 if r['correction'] >= 0 else 1
        out.append('| %s | %s v %s | **%s** | %s | %s | %s |' % (clock(r['start']), *r['names'], r['names'][i], two(r['least'][i]), r['names'][1 - i], two(r['least'][1 - i])))
    return out


def uk_page(book, done, line):
    """the record that counts for the owner, beside the yardstick"""
    if not any(r['kind'] == 'late' for r in book):
        return []
    bets, one = record(book, UK)[1], chosen(book)
    out = ['', '## The UK record: rule LATE at firms open to the UK', '', 'The one that counts (`UK_RECORD_RULES.md`): one bet a match, at the best UK price of the moment. %d settled UK bets; the money mark W1 is read at %d.' % (len(bets), W1_AT)]
    rows = [line(n, z) for n, z in (('**UK**', [b for b in done if b['venue'] in UK and one.get(b.get('match'), b['venue']) == b['venue']]), *((f.capitalize() + ', every bet there', [b for b in done if b['venue'] == f]) for f in sorted(UK) if any(b['venue'] == 'betfair' for b in done)), ('Pinnacle, the yardstick (not open to the UK)', [b for b in done if b['venue'] not in UK])) if z]
    if rows:
        out += ['', '| Group | Settled | Won | Units | Return | Against the last price | Bets with a true last price |', '|---|---|---|---|---|---|---|'] + rows
    if len(bets) >= W1_AT:
        m, lo, hi = money(bets[:W1_AT])
        out += ['', 'W1, money in the UK on the first %d bets: %+.1f%% (%+.1f%% to %+.1f%%): **%s**.' % (W1_AT, 100 * m, 100 * lo, 100 * hi, 'holds' if lo > 0 else 'fails')]
    z = had(book)
    if z:
        out += ['', 'Betfair, whose prices reach us up to 3 minutes late: asked %d times, really there %d times%s.' % (len(z), sum(z), '' if len(z) < B1_AT else '. B1 on the first %d: **%s**' % (B1_AT, 'fails, Smarkets goes first' if sum(z[:B1_AT]) < B1_AT / 2 else 'holds'))]
    n = stopped(book, UK, W2_EACH)
    return out + (['', '**UK bets stopped by W2 after %d bets: clearly losing.**' % n] if n else [])


def page(book):
    rows, bets, said = record(book)
    if not said:
        return []
    out = ['', '## Rule LATE: the new model, on trial', '', 'Counted apart from everything above. One forecast a match, 30 to 3 minutes before the start; rules and marks in `LATE_RULES.md`. **Not proven.**', '',
           '%d forecasts written, %d of them on finished matches (first mark at %d). %d settled bets at Pinnacle (money mark at %d).' % (said, len(rows), L1_AT, len(bets), L2_AT)]
    if len(rows) >= L1_AT:
        w, lo, gain = weight(rows[:L1_AT])
        out += ['', 'L1, does it know something the price does not, on the first %d: weight %+.2f, low end %s, gain %+.1f: **%s**.' % (L1_AT, w, '-' if lo is None else '%+.2f' % lo, gain, 'holds' if lo is not None and lo > 0 and gain > 0 else 'fails')]
    if len(bets) >= L2_AT:
        m, lo, hi = money(bets[:L2_AT])
        out += ['', 'L2, money at Pinnacle on the first %d bets: %+.1f%% (%+.1f%% to %+.1f%%): **%s**.' % (L2_AT, 100 * m, 100 * lo, 100 * hi, 'holds' if lo > 0 else 'fails')]
    elif bets:
        out += ['', 'So far at Pinnacle: %+.2f units. Far too early to mean anything.' % sum(b[0] for b in bets)]
    n = stopped(book)
    return out + (['', '**Stopped by its own rule L3 after %d bets: clearly losing.**' % n] if n else [])
