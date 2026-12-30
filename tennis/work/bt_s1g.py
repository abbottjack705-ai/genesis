"""First-set games on Polymarket, both periods together (both already scored): where the better forecast comes from, and whether it could be bet. Nothing here is a mark."""
import sys
sys.argv = ['bt2.py', 'open', 'polymarket']
import bt2
from bt2 import *
d = pd.read_parquet(O / 'bt_offers.parquet'); d = d[(d.venue == 'polymarket') & (d.fam == 's1g')].merge(pd.read_parquet(O / 'bt_results.parquet'), on='key'); d = d[d.y.notna() & d.strict.notna()].copy(); d['week'] = d.when.dt.strftime('%G%V'); one = d.drop_duplicates('key'); one = one[one.mid.between(.02, .98)]; y = one.y.to_numpy(float)
r = lambda v, w: '%+.4f [%+.4f %+.4f]' % boot(v, w, 1000); f = lambda c: ll(one[c].to_numpy(), y)
print(len(one), 'lines', one.id.nunique(), 'matches; ours minus venue', r(f('strict') - f('mid'), one.week), '| plain engine minus venue', r(f('plain') - f('mid'), one.week))
print('said against happened (over): venue %.3f ours %.3f happened %.3f' % (one.mid.mean(), one.strict.mean(), y.mean()))
for x, g in one.groupby('x'): print('  line %4.1f n %4d venue %.3f ours %.3f happened %.3f' % (x, len(g), g.mid.mean(), g.strict.mean(), g.y.mean()))
g = pd.cut(one.strict - one.mid, [-1, -.1, -.05, -.02, .02, .05, .1, 1]); print('ours minus venue -> happened minus venue'); print(one.assign(g=g).groupby('g', observed=True).apply(lambda v: pd.Series({'n': len(v), 'venue': v.mid.mean(), 'ours': v.strict.mean(), 'happened': v.y.mean()})).round(3).to_string())
for n in (.02, .05, .08):
    b = bets(d, 'strict', n); print('value %d%%+: %d bets, %s, middle money seen at the price $%.0f, middle age %.0f min' % (100 * n, len(b), r(b.ret, b.week), b.money.median(), b.old.median()))
for s, n in ((0, 'over'), (1, 'under')): b = bets(d[d.side == s], 'strict', .02); print('  ', n, len(b), r(b.ret, b.week))
