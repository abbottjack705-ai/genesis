"""Scores the backtest. usage: bt2.py open|shut [venue]    'shut' is for the one final look and needs work/bt_final.json, the choices fixed beforehand"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data
from model import L, boot
O, CUT = data.STORE / 'odds', pd.Timestamp('2026-09-01'); part = sys.argv[1]; ll = lambda p, y: -np.log(np.where(y == 1, p, 1 - p).clip(1e-4)); S = lambda x: 1 / (1 + np.exp(-x))
if part == 'shut' and not (Path(__file__).parent / 'bt_final.json').exists(): raise SystemExit('the shut period stays shut until the choices are written in work/bt_final.json')
d = pd.read_parquet(O / 'bt_offers.parquet'); d = d[(d.when < CUT) if part == 'open' else (d.when >= CUT)]; d = d.merge(pd.read_parquet(O / 'bt_results.parquet'), on='key'); d = d[d.y.notna() & d.strict.notna()].copy(); d['week'] = d.when.dt.strftime('%G%V')
if len(sys.argv) > 2: d = d[d.venue == sys.argv[2]]


def bets(z, col, need, top=.15):
    p = np.where(z.side == 0, z[col], 1 - z[col]); o = 1 / z.cost; e = p * o - 1; k = (e >= need) & (e <= top) & (o >= 1.2) & (o <= 5); b = z[k].assign(e=e[k], ret=np.where(z.side[k] == 0, z.y[k], 1 - z.y[k]) * o[k] - 1, p=p[k], won=np.where(z.side[k] == 0, z.y[k], 1 - z.y[k]), o=o[k]); return b.sort_values('e', ascending=False).drop_duplicates('id')


def blend(z):
    """how much weight the results give to our view beside the venue's: log-odds, both free"""
    X = np.c_[L(z.strict.clip(.01, .99)), L(z.mid.clip(.01, .99))]; y = z.y.to_numpy(float); c = np.array([.5, .5])
    for _ in range(25): q = S(X @ c); V = (X * (q * (1 - q))[:, None]).T @ X; c = c + np.linalg.solve(V, X.T @ (y - q))
    return c, np.sqrt(np.diag(np.linalg.inv(V)))


if __name__ == '__main__':
    for (v, k), z in d.groupby(['venue', 'fam']):
        one = z.drop_duplicates('key'); one = one[one.mid.between(.02, .98)]; y = one.y.to_numpy(float); w = one.week.to_numpy(); f = lambda c: ll(one[c].to_numpy(), y); r = lambda a: '%+.5f [%+.5f %+.5f]' % boot(a, w, 500)
        if len(one) < 60: print('\n%s %s: only %d lines' % (v, k, len(one))); continue
        c, se = blend(one); print('\n%s %s: %d lines, %d matches | log loss venue %.5f plain engine %.5f ours strict %.5f late %.5f' % (v, k, len(one), one.id.nunique(), f('mid').mean(), f('plain').mean(), f('strict').mean(), f('late').mean())); print('   ours minus venue: strict %s | late %s | corrected minus plain %s | weights ours %.2f (%.2f) venue %.2f (%.2f)' % (r(f('strict') - f('mid')), r(f('late') - f('mid')), r(f('strict') - f('plain')), c[0], se[0], c[1], se[1]))
        for col in ('strict', 'late'):
            o = []
            for n in (.02, .04, .06, .08, .10):
                b = bets(z, col, n)
                if len(b) >= 30: o.append('%d%%+: %d bets %+.1f%% [%+.1f %+.1f]' % (100 * n, len(b), *(100 * x for x in boot(b.ret, b.week, 500))))
            print('   money, %-6s ' % col, ' | '.join(o) or 'too few')
