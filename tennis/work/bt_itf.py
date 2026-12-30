"""Polymarket, both periods already scored: where the GAP result at ITF level comes from. A lead to be tested on Kalshi, not a finding."""
import sys
sys.argv = ['bt_win.py', 'open']
from bt_win import *
d = table(); d = d[d.mid.between(.02, .98) & d.close.notna() & d.open.notna()]; g = bets(d, d.close, 30.); g['part'] = np.where(g.when < CUT, 'open', 'shut'); g['calm'] = (L(g.close) - L(g.open)).abs() < .1; g['e2'] = pd.cut(g.e, [0, .04, .06, .15]); g['odd'] = pd.cut(g.o, [1, 1.6, 2.2, 5]); g['m'] = g.when.dt.strftime('%m'); g['rich'] = np.where(g.money >= 20, '$20+', '<$20'); f = lambda v: '%4d %+.3f [%+.3f %+.3f]' % ((len(v),) + tuple(boot(v.ret, v.week, 500))) if len(v) > 5 else '%4d' % len(v)
for lev in ('itf', 'chall'):
    v = g[g.level == lev]; print('\n' + lev, 'all', f(v), '| won %.1f%% needed %.1f%% Pinnacle said %.1f%%' % (100 * v.won.mean(), 100 * (1 / v.o).mean(), 100 * ((v.e + 1) / v.o).mean()))
    for c in ('part', 'calm', 'tour', 'e2', 'odd', 'rich', 'm'): print('  %-5s' % c, ' | '.join('%s: %s' % (k, f(w)) for k, w in v.groupby(c, observed=True)))
for lev in ('itf', 'chall', 'tour'):
    v = d[(d.level == lev) & (d.old <= 30)]; print(lev, 'fresh', len(v), 'Pinnacle last minus Polymarket', r(ll(v.close, v.y) - ll(v.mid, v.y), v.week), '| Pinnacle first minus Polymarket', r(ll(v.open, v.y) - ll(v.mid, v.y), v.week))
