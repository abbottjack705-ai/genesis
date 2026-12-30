"""Open period only: is the edge real or an effect of old prices, one line, one level, one month?"""
import sys
sys.argv = ['bt2.py', 'open', 'polymarket']
from bt2 import *
d['ageband'] = pd.cut(d.old, [0, 30, 120, 361], labels=['<30m', '30-120m', '2-6h']); d['month'] = d.when.dt.strftime('%m'); d['rich'] = np.where(d.money >= 20, '$20+', '<$20')
for fam in ('s1g', 'set1', 'total', 'sets', 'sethcap'):
    z = d[d.fam == fam]; print('\n==', fam)
    for by in ('ageband', 'level', 'tour', 'month', 'rich', 'side') + (('x',) if fam in ('s1g', 'sethcap') else ()):
        o = []
        for v, g in z.groupby(by, observed=True):
            one = g.drop_duplicates('key'); one = one[one.mid.between(.02, .98)]; b = bets(g, 'strict', .02)
            if len(one) < 80: continue
            dif = ll(one.strict.to_numpy(), one.y.to_numpy(float)) - ll(one.mid.to_numpy(), one.y.to_numpy(float)); o.append('%s: n%d %+.4f (se %.4f), %d bets %+.0f%%' % (v, len(one), dif.mean(), dif.std() / len(dif) ** .5, len(b), 100 * b.ret.mean() if len(b) else 0))
        print('  %-8s' % by, ' | '.join(o))
