"""The ITF question of the addition to GAP_RULES.md, on Kalshi's first 5,000 ITF matches of the draw. gap7.py count reads no result; gap7.py score: marks I1 and I2, once, after gap4.py score."""
import io, sys, contextlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); what = sys.argv[1]; sys.argv = ['gap4.py', 'count']
with contextlib.redirect_stdout(io.StringIO()):
    from gap4 import *
import gap1
first = pd.read_parquet(gap1.OUT / 'pairs_itf.parquet'); first = first[first.grp == 'itf'].head(5000).id; v = z[(z.grp == 'itf') & z.index.isin(first)].copy(); v['calm'] = (L(v.pin) - L(v.pin0)).abs() < .1
print('ITF matches of the first 5,000 with a price: %d; bets %d, of them Pinnacle hardly moved %d' % (len(v), v.bet.sum(), (v.bet & v.calm).sum()))
if what == 'score':
    v['won'] = np.where(v.side == 'yes', v.yes == v.winner, v.yes != v.winner).astype(float); v['ret'] = v.won * v.odds - 1; b = v[v.bet]; r = lambda x: '%d bets, return %+.4f [%+.4f %+.4f], won %.1f%% needed %.1f%%' % (len(x), *boot(x.ret, x.week), 100 * x.won.mean(), 100 * (1 / x.odds).mean())
    print('I1 Pinnacle hardly moved:', r(b[b.calm])); print('I2 all ITF bets:', r(b)); print('   Pinnacle moved:', r(b[~b.calm]))
