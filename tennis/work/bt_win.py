"""The match winner on Polymarket. usage: bt_win.py guard | open | shut      BACKTEST_RULES.md holds the marks; 'shut' is for one look"""
import json, sys, time
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).parent))
import data
from model import L, S, boot
O, CUT, part = data.STORE / 'odds', pd.Timestamp('2026-09-01'), sys.argv[1]; ll = lambda p, y: -np.log(np.where(y == 1, p, 1 - p).clip(1e-4)); r = lambda v, w: '%+.4f [%+.4f %+.4f]' % boot(np.asarray(v, float), w, 500)


def table():
    d = pd.read_parquet(O / 'poly_placed.parquet'); d = d[d.type == 'moneyline'].drop_duplicates('id'); T = {}; n = 0
    for z in open(O / 'poly_win.jsonl'):
        j = json.loads(z); n += len(j['ids'])
        for c, t, o, side, p, q in j['t']: T.setdefault(c, []).append((t, o if side == 'BUY' else 1 - o, p if side == 'BUY' else 1 - p, q))
    f = pd.read_parquet(data.OUT / 'exam_real_as_dated.parquet', columns=['id', 'win', 'best_of', 'status', 'level', 'tour', 'p_open', 'p_close', 'final', 'sport']).set_index('id'); k = pd.read_parquet(data.OUT / 'matches_2026.parquet', columns=['id', 'w_name', 'l_name']).drop_duplicates('id').set_index('id')
    d = d[d.id.isin(f.index) & d.cid.isin(T)]; g = f.reindex(d.id); g['key1'] = [data.name_key(a if w == 1 else b) for a, b, w in zip(k.w_name.reindex(d.id), k.l_name.reindex(d.id), g.win)]; out = []
    for x, y in zip(d.itertuples(), g.itertuples()):
        n0 = [data.name_key(z) for z in json.loads(x.names)][0]; hit = [q for q in (x.a, x.b) if n0 and (n0 == q or set(n0.split()) <= set(q.split()))]
        if len(hit) != 1 or y.status == 'wo': continue
        one, s = hit[0] == y.key1, min(x.when, x.poly_when).timestamp(); tr = sorted(T[x.cid]); before = [q for q in tr if -21600 <= q[0] - s <= -300]; u = lambda p: p if one else 1 - p
        row = {'id': x.id, 'cid': x.cid, 'when': x.when, 'level': y.level, 'tour': y.tour, 'fee': bool(x.fee), 'y': float((y.win == 1) == one), 'open': u(y.p_open), 'close': u(y.p_close), 'ours': u(S(y.final)), 'sport': u(S(y.sport)), 'all': [((q[0] - s) / 60, q[2] if q[1] == 0 else 1 - q[2]) for q in tr] if part == 'guard' else None}
        if before:
            q = before[-1]; row['mid'] = q[2] if q[1] == 0 else 1 - q[2]; row['old'] = (s - 300 - q[0]) / 60
            for side in (0, 1):
                b = [q for q in before if q[1] == side]
                if b: row['pay%d' % side], row['old%d' % side], row['money%d' % side] = b[-1][2], (s - 300 - b[-1][0]) / 60, b[-1][2] * b[-1][3]
        out.append(row)
    d = pd.DataFrame(out); d['week'] = d.when.dt.strftime('%G%V'); print('fetched %d markets; %d matches usable' % (n, len(d))); return d


def bets(z, p, oldest=1e9, need=.02):
    e, o = {}, {}
    for s in (0, 1): c = z['pay%d' % s]; c = c + np.where(z.fee, .05 * c * (1 - c), 0); o[s] = 1 / c; e[s] = ((p if s == 0 else 1 - p) * o[s] - 1).where(o[s].between(1.2, 5) & (z['old%d' % s] <= oldest)); e[s] = e[s].where(e[s].between(need, .15))
    side = np.where(e[0].fillna(-1) >= e[1].fillna(-1), 0, 1); k = e[0].notna() | e[1].notna(); od = np.where(side == 0, o[0], o[1]); won = np.where(side == 0, z.y, 1 - z.y)
    return z[k].assign(e=np.where(side == 0, e[0], e[1])[k], o=od[k], won=won[k], ret=(won * od - 1)[k], money=np.where(side == 0, z.money0, z.money1)[k])



def wide(v, g, n=4000):
    """(mean, low, high) at 99%, whole weeks"""
    t = pd.DataFrame({'v': np.asarray(v, float), 'g': np.asarray(g)}).groupby('g').v.agg(['sum', 'size']).to_numpy(float); s = t[np.random.default_rng(4).integers(0, len(t), (n, len(t)))].sum(1); return (float(np.mean(v)), *np.quantile(s[:, 0] / s[:, 1], [.005, .995]))


if __name__ == '__main__':
    d = table()
    if part == 'guard':
        x = pd.DataFrame([(m, abs(L(min(max(p, .01), .99)) - L(c)), abs(L(min(max(p, .01), .99)) - L(o))) for a, c, o in zip(d['all'], d.close, d.open) if np.isfinite(c) for m, p in a], columns=['m', 'last', 'first']); z = x.groupby(pd.cut(x.m, [-361, -180, -60, -30, -15, -5, 0, 5, 10, 15])); print(z.agg(trades=('m', 'size'), to_pinnacle_last=('last', 'median'), to_pinnacle_first=('first', 'median')).round(3).T.to_string()); raise SystemExit
    if part == 'open':
        w = pd.read_parquet(O / 'poly_list.parquet', columns=['id', 'ended']).set_index('id').ended; c = d[d.when < CUT]; v = np.array([float(json.loads(w[k])[0]) if isinstance(w.get(k), str) else np.nan for k in c.cid]); k = np.isin(v, [0, 1]); print('settled the same as Polymarket: %d of %d' % ((v[k] == c.y[k]).sum(), k.sum()), '| not settled 0 or 1:', (~k).sum())
    z = d[((d.when < CUT) if part == 'open' else (d.when >= CUT)) & d.mid.between(.02, .98) & d.open.notna()].copy(); half = z.when < z.when.quantile(.5)
    print(part, len(z), 'matches', z.level.value_counts().to_dict(), 'middle age of price %.0f min' % z.old.median())
    print('log loss: Polymarket %.5f, Pinnacle first %.5f, ours from first %.5f, Pinnacle last %.5f, ours without prices %.5f' % (ll(z.mid, z.y).mean(), ll(z.open, z.y).mean(), ll(z.ours, z.y).mean(), ll(z.close.fillna(z.open), z.y).mean(), ll(z.sport, z.y).mean()))
    print('K ours from first minus Polymarket', r(ll(z.ours, z.y) - ll(z.mid, z.y), z.week)); b = bets(z, z.ours); print('M mark, 2%%+: %d bets, return %+.4f, 99%% range [%+.4f %+.4f]' % (len(b), *wide(b.ret, b.week)))
    for n in (.02, .04, .06, .08): v = bets(z, z.ours, need=n); print('M ours, %d%%+: %d bets, return %s, won %.1f%%, needed %.1f%%, middle stake seen $%.0f' % (100 * n, len(v), r(v.ret, v.week), 100 * v.won.mean(), 100 * (1 / v.o).mean(), v.money.median()))
    print('C halves: %+.3f (%d), %+.3f (%d)' % (b[b.when < b.when.median()].ret.mean(), (b.when < b.when.median()).sum(), b[b.when >= b.when.median()].ret.mean(), (b.when >= b.when.median()).sum()))
    for g, v in b.groupby('level'): print('   %-8s %4d bets %s' % (g, len(v), r(v.ret, v.week)))
    c = z[z.close.notna()]; g = bets(c, c.close, 30.); fresh = c[c.old <= 30]; print('GAP G1: %d bets, return %s, won %.1f%%, needed %.1f%%' % (len(g), r(g.ret, g.week), 100 * g.won.mean(), 100 * (1 / g.o).mean())); print('    G2 all %d with a fresh trade: Pinnacle last %.5f Polymarket %.5f, difference %s' % (len(fresh), ll(fresh.close, fresh.y).mean(), ll(fresh.mid, fresh.y).mean(), r(ll(fresh.close, fresh.y) - ll(fresh.mid, fresh.y), fresh.week)))
    calm = g[(L(g.close) - L(g.open)).abs() < .1]; print('    G3 price hardly moved: %d bets, return %s' % (len(calm), r(calm.ret, calm.week)))
    for v, w in g.groupby('level'): print('       %-8s %4d bets %s' % (v, len(w), r(w.ret, w.week)))
