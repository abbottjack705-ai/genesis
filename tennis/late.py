"""Rule LATE (LATE_RULES.md): the lab's model at the price of the moment, shortly before the start. The model is a file learned once (late/model.json); the facts are made here from the season files lean.py keeps.

    lean.py late <job>      the correction for each coming match, in a process of its own
    decide(...)             the forecast of a match and its bets, by fixed arithmetic"""
import hashlib
import json
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
FROM, TO, AHEAD = 30, 3, 180.                                  # minutes before the start: the one decision; how early the facts are made
NEED, TOP, ODDS, SIZE = .02, .15, (1.2, 5.), 20.
BET, WATCH = {'pinnacle', 'smarkets', 'matchbook'}, {'kalshi', 'polymarket'}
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


def decide(quotes, now, c, minutes, group):
    """(the forecast, the bets). quotes: this match's prices from side 1's view; now: Pinnacle's fair chance of side 1. The best bet in each group of sellers"""
    p, best = float(S(L(now) + c)), {}
    for q in quotes:
        if q['bet'][0] != 'win' or q['venue'] not in BET | WATCH or q['size'] < SIZE or not ODDS[0] <= q['odds'] <= ODDS[1]:
            continue
        ours, theirs = (p, now) if q['bet'][1] == 1 else (1 - p, 1 - now)
        e = ours * q['odds'] - 1
        if NEED <= e <= TOP:
            j = {'venue': q['venue'], 'group': group[q['venue']], 'bet': q['bet'], 'odds': round(q['odds'], 4), 'shown': round(q['raw'], 4), 'size': q['size'], 'ref': q['ref'], 'receipt': q['receipt'], 'seen': q['seen'], 'family': 'late', 'rule': 'LATE', 'basis': 'win',
                 'market': round(theirs, 4), 'ours': round(ours, 4), 'push': 0., 'edge_market': round(theirs * q['odds'] - 1, 4), 'edge': round(e, 4), 'kind': 'bet' if q['venue'] in BET else 'watch', 'why': 'ALL_TESTS_MET' if q['venue'] in BET else 'MARKET_FAILED_THE_BACKTEST'}
            if j['group'] not in best or e > best[j['group']]['edge']:
                best[j['group']] = j
    return p, list(best.values())
