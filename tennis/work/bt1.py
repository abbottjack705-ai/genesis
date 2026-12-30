"""The backtest of BACKTEST_RULES.md. usage:
    bt1.py guard            how far each venue is from our fair chance, minute by minute round the start. No result is read
    bt1.py build            every price we could have had, with what we would have said; results go in a file of their own
    bt1.py open [options]   matches before 1 September 2026: for learning
    bt1.py shut             from 1 September: once"""
import json, sys, time
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).parent))
import data
from model import L, boot
O, CUT = data.STORE / 'odds', pd.Timestamp('2026-09-01'); t0 = time.time()
FAM = {'tennis_match_totals': 'total', 'tennis_first_set_totals': 's1g', 'tennis_first_set_winner': 'set1', 'tennis_set_totals': 'sets', 'tennis_set_handicap': 'sethcap', 'tennis_game_handicap': 'hcap'}


class Said:
    """our chance, from side A's view, for any line; side A is the winner's row turned so that no result shows: the favourite"""
    def __init__(m, v):
        z = np.load(data.OUT / 'bt_said.npz'); m.row = {int(i): k for k, i in enumerate(z['id'])}; m.col = {n: k for k, n in enumerate(z['names'])}; m.P, m.E, m.p, m.fav = z['new_' + v], z['eng_' + v], z['p_' + v], z['fav_' + v]
    def __call__(m, i, fam, x, one, plain=False):
        """one: is the first side of the bet player 1 of our table? (None for over). Player 1's chance is p"""
        r = m.row.get(i)
        if r is None: return np.nan
        P = (m.E if plain else m.P)[r]; g = lambda n: P[m.col[n]] if n in m.col else np.nan
        if fam in ('total', 's1g', 'sets'): return g('%s %g' % (fam, x))
        f = bool(m.fav[r]) == one                                # is that side the favourite?
        if fam == 'win': return m.p[r] if one else 1 - m.p[r]
        if fam == 'set1': return g('set1 0') if f else 1 - g('set1 0')
        if fam == 'hcap': return g('hcap %g' % x) if f else 1 - g('hcap %g' % -x)
        if fam == 'sethcap':                                      # -1.5: wins two sets to nil; +1.5: does not lose two sets to nil
            a = g('win2 0'); b = 1 - g('sets 2.5') - a; w, l = (a, b) if f else (b, a)
            return w if x == -1.5 else 1 - l if x == 1.5 else np.nan


def tables():
    m = pd.read_parquet(data.OUT / 'mk_f.parquet', columns=['id', 'when', 'day', 'tour', 'level', 'w', 'l', 'win', 'sets', 'timed']); m = m[m.day >= '2025-12-30']
    n = pd.read_parquet(data.OUT / 'matches_2026.parquet', columns=['id', 'w_name', 'l_name']).drop_duplicates('id').set_index('id'); m = m.set_index('id'); m = m.join(n)
    m['one'] = [data.name_key(a if w == 1 else b) for a, b, w in zip(m.w_name, m.l_name, m.win)]                 # player 1 of the forecast table
    return m


def lines_poly(m):
    d = pd.read_parquet(O / 'poly_placed.parquet'); d = d[d.id.isin(m.index) & d.type.isin(FAM)]; out = []
    for r in d.itertuples():
        fam, x, one = FAM[r.type], r.line, None
        if fam in ('set1', 'hcap', 'sethcap'):
            k = [data.name_key(z) for z in json.loads(r.names)]; key = m.one.get(r.id); last = lambda s: s.split()[0] if s else ''
            full = {r.a: r.a, r.b: r.b}
            hit = [q for q in full if k[0] and (k[0] == q or set(k[0].split()) <= set(q.split()))]
            if len(hit) != 1: continue
            one = hit[0] == key
            if fam != 'set1':                                     # the line belongs to the player named with it in the question
                try: sign = float(r.q.split('(')[1].split(')')[0]); who = data.name_key(r.q.split(': ', 1)[1].split(' (')[0])
                except (IndexError, ValueError): continue
                same = who == k[0] or set(who.split()) <= set(k[0].split()) or set(k[0].split()) <= set(who.split()); x = sign if same else -sign
            else: x = 0.
        if x is None or not np.isfinite(x): continue
        out.append((r.cid, r.id, fam, float(x), one, min(r.when, r.poly_when), r.when, r.poly_when, bool(r.fee)))
    return pd.DataFrame(out, columns=['key', 'id', 'fam', 'x', 'one', 'start', 'when', 'pwhen', 'fee'])


def side(r, mine):
    """whose line is it? Kalshi sometimes writes an initial before the code (JBRO for BRO). None if neither code fits"""
    if any(k.isdigit() for k in r.ticker.split('-')[1][7:]): return None          # both players share a code: the number may be the player's or the line's
    s, e, c = r.part.rstrip('0123456789'), r.ticker.split('-')[1][7:], r.first_code; two = e[len(c):] if e.startswith(c) else e[:-len(c)]
    return mine if s == c else not mine if s == two else mine if s.endswith(c) else not mine if s.endswith(two) else None


def whole(sets):
    """a finished best of three"""
    w = [0, 0]
    for i, s in enumerate(sets):
        a, b = int(s[0]), int(s[1]); hi, lo = max(a, b), min(a, b); w[a < b] += 1
        if not ((hi == 6 and lo <= 4) or (hi == 7 and lo in (5, 6)) or (i == 2 and ((hi >= 10 and hi - lo >= 2) or (hi, lo) == (1, 0)))): return False
    return max(w) == 2 and len(sets) in (2, 3)


def lines_kalshi(m):
    d = pd.read_parquet(O / 'kalshi_lines.parquet'); d = d[d.id.isin(m.index)]; out = []
    for r in d.itertuples():
        key = m.one.get(r.id); mine = r.first == key              # 'first' is the player whose code is first_code
        if r.fam == 'total': out.append((r.ticker, r.id, 'total', float(r.strike), None, r.when))
        elif r.fam == 'hcap' and r.strike: out.append((r.ticker, r.id, 'hcap', -float(r.strike), side(r, mine), r.when))
        elif r.fam == 'set': out.append((r.ticker, r.id, 'set1', 0., mine if r.part == r.first_code else not mine, r.when))
        elif r.fam == 'sets' and r.strike: out.append((r.ticker, r.id, 'sets', float(r.strike), None, r.when))
        elif r.fam == 'sethcap' and r.strike: out.append((r.ticker, r.id, 'sethcap', -float(r.strike), side(r, mine), r.when))
    return pd.DataFrame([o for o in out if o[2] in ('total', 'sets') or o[4] is not None], columns=['key', 'id', 'fam', 'x', 'one', 'start'])


def trades():
    T = {}
    for z in open(O / 'poly_trades.jsonl'):
        for c, t, o, side, p, q in json.loads(z)['t']: T.setdefault(c, []).append((t, o if side == 'BUY' else 1 - o, p if side == 'BUY' else 1 - p, q))      # selling one side is buying the other
    return T


def outcome(fam, x, one, sets, win):
    """1, 0, or None if the line was not decided. sets are written from the winner's side"""
    if not whole(sets): return None
    a, b = sum(int(s[0]) for s in sets), sum(int(s[1]) for s in sets); d = {'total': a + b - x, 'sets': len(sets) - x, 's1g': int(sets[0][0]) + int(sets[0][1]) - x}
    if fam in d: return float(d[fam] > 0) if d[fam] else None
    u = 1 if (win == 1) == one else -1; v = {'set1': int(sets[0][0]) - int(sets[0][1]), 'hcap': a - b, 'sethcap': sum(1 if s[0] > s[1] else -1 for s in sets), 'win': 1}[fam] * u + (x if fam != 'set1' else 0)
    return float(v > 0) if v else None


if __name__ == '__main__':
    what = sys.argv[1]; m = tables()
    if what in ('guard', 'build'):
        P, K = lines_poly(m), lines_kalshi(m); T = trades(); C = {j['ticker']: j['c'] for j in map(json.loads, open(O / 'kalshi_candles.jsonl')) if j['c']}; S = {v: Said(v) for v in ('strict', 'late')}
        print('Polymarket lines placed %d, with trades %d; Kalshi lines placed %d, fetched with prices %d' % (len(P), P.key.isin(T).sum(), len(K), K.key.isin(C).sum()), '%.0f s' % (time.time() - t0), flush=True)
        for D in (P, K):
            for v in S: D[v] = [S[v](i, f, x, o) for i, f, x, o in zip(D.id, D.fam, D.x, D.one)]
            D['plain'] = [S['strict'](i, f, x, o, True) for i, f, x, o in zip(D.id, D.fam, D.x, D.one)]
    if what == 'guard':
        R = []
        for r in P[P.late.notna()].itertuples():
            for t, o, p, q in T.get(r.key, ()): R.append(((t - r.when.timestamp()) / 60, (t - r.pwhen.timestamp()) / 60, (t - r.start.timestamp()) / 60, abs(L(min(max(p if o == 0 else 1 - p, .01), .99)) - L(r.late)), r.fam))
        R = pd.DataFrame(R, columns=['our start', 'their start', 'earlier of the two', 'd', 'fam']); B = [-1e9, -1440, -360, -180, -60, -30, -15, -5, 0, 5, 10, 15, 30, 60, 120]
        for c in ('our start', 'their start', 'earlier of the two'): z = R.groupby(pd.cut(R[c], B)).d.agg(['size', 'median', lambda v: (v > .7).mean()]); print(c); print(z.set_axis(['trades', 'middle distance', 'over 0.7'], axis=1).round(3).T.to_string())
        R = []
        for r in K[K.late.notna()].itertuples():
            for j, (t, b, a) in enumerate(C.get(r.key, ())):
                if b and a and 0 < float(b) < float(a) < 1 and float(a) - float(b) < .12: R.append(((t - r.start.timestamp()) / 60, abs(L((float(a) + float(b)) / 2) - L(r.late)), float(a) - float(b), r.fam))
        R = pd.DataFrame(R, columns=['m', 'd', 'spread', 'fam']); z = R.groupby(pd.cut(R.m, [-361, -180, -60, -30, -20, -10, -5, 0, 5])).agg({'d': ['size', 'median'], 'spread': 'median'}); print('Kalshi'); print(z.round(3).T.to_string())
    if what == 'build':
        out = []
        for r in P.itertuples():
            z = [q for q in T.get(r.key, ()) if -21600 <= q[0] - r.start.timestamp() <= -300]
            if not z: continue
            z.sort(); last = z[-1]; mid = last[2] if last[1] == 0 else 1 - last[2]
            for side in (0, 1):
                b = [q for q in z if q[1] == side]
                if b: t, _, p, q = b[-1]; out.append(('polymarket', r.key, r.id, r.fam, r.x, r.one, side, p + (.05 * p * (1 - p) if r.fee else 0), mid, (r.start.timestamp() - t) / 60, p * q, r.strict, r.late, r.plain))
        for r in K.itertuples():
            z = [q for q in C.get(r.key, ()) if q[0] <= r.start.timestamp() - 600 and q[1] and q[2]]
            if not z: continue
            t, b, a = z[-1][0], float(z[-1][1]), float(z[-1][2])
            if not 0 < b < a < 1: continue
            for side, c in ((0, a), (1, 1 - b)): out.append(('kalshi', r.key, r.id, r.fam, r.x, r.one, side, c + .07 * c * (1 - c), (a + b) / 2, (r.start.timestamp() - t) / 60, np.nan, r.strict, r.late, r.plain))
        d = pd.DataFrame(out, columns=['venue', 'key', 'id', 'fam', 'x', 'one', 'side', 'cost', 'mid', 'old', 'money', 'strict', 'late', 'plain']); d['when'] = m['when'].reindex(d.id).to_numpy(); d['tour'], d['level'] = m.tour.reindex(d.id).to_numpy(), m.level.reindex(d.id).to_numpy()
        d.to_parquet(O / 'bt_offers.parquet'); y = d[d.side == 0].drop_duplicates('key'); s, w = m.sets.reindex(y.id), m.win.reindex(y.id); pd.DataFrame({'key': y.key.to_numpy(), 'y': [outcome(f, x, o, a, b) for f, x, o, a, b in zip(y.fam, y.x, y.one, s, w)]}).to_parquet(O / 'bt_results.parquet')
        d['part'] = np.where(d.when < CUT, 'open', 'shut'); print(d.groupby(['venue', 'fam', 'part']).agg(offers=('key', 'size'), lines=('key', 'nunique'), matches=('id', 'nunique'), old=('old', 'median')).round(0).to_string(), '%.0f s' % (time.time() - t0))
