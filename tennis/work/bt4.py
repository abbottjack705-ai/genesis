"""Open period only: how to pick bets. The mix of our view and the venue's is learnt on earlier months only, drawn towards half and half; every family is scored month by month from April."""
import sys
sys.argv = ['bt2.py', 'open', 'polymarket']
from bt2 import *


def mix(one, lam=20., prior=(.5, .5)):
    X = np.c_[L(one.strict.clip(.01, .99)), L(one.mid.clip(.01, .99))]; y = one.y.to_numpy(float); c0 = np.array(prior); c = c0.copy()
    for _ in range(25): q = S(X @ c); c = c + np.linalg.solve((X * (q * (1 - q))[:, None]).T @ X + lam * np.eye(2), X.T @ (y - q) - lam * (c - c0))
    return c


if __name__ == '__main__':
    d['m'] = d.when.dt.strftime('%m'); d['mix1'] = np.nan; d['mix0'] = np.nan
    X = lambda z: np.c_[L(z.strict.clip(.01, .99)), L(z.mid.clip(.01, .99))]
    for m in sorted(d.m.unique()):
        if m < '04': continue
        old = d[(d.m < m)].drop_duplicates('key'); old = old[old.mid.between(.02, .98)]; every = mix(old)
        for fam, z in d[d.m == m].groupby('fam'):
            o = old[old.fam == fam]; d.loc[z.index, 'mix1'] = S(X(z) @ mix(o, 20., every)); d.loc[z.index, 'mix0'] = S(X(z) @ every)
    v = d[d.m >= '04']
    print('April to August, ours minus venue in log loss, whole-week ranges')
    for fam, z in list(v.groupby('fam')) + [('ALL', v)]:
        one = z.drop_duplicates('key'); one = one[one.mid.between(.02, .98)]; y = one.y.to_numpy(float); b0 = ll(one.mid.to_numpy(), y); print('%-8s n %5d ' % (fam, len(one)), ' | '.join('%s %+.4f [%+.4f %+.4f]' % ((c,) + tuple(boot(ll(one[c].to_numpy(), y) - b0, one.week, 400))) for c in ('strict', 'mix0', 'mix1')))
    print('money')
    for fam, z in list(v.groupby('fam')):
        for c in ('strict', 'mix0', 'mix1'):
            print('%-8s %-6s' % (fam, c), ' | '.join('%d%%+ %4d %+5.1f%% [%+.0f %+.0f]' % ((100 * n, len(b)) + tuple(100 * x for x in boot(b.ret, b.week, 400))) for n in (.0, .02, .04, .06) if len(b := bets(z, c, n)) >= 25))
    print('all families together, one bet a match and market')
    for c in ('strict', 'mix0', 'mix1'):
        o = []
        for n in (.0, .02, .04, .06):
            b = pd.concat([bets(z, c, n) for _, z in v.groupby('fam')]); o.append('%d%%+ %4d %+5.1f%% [%+.1f %+.1f]' % ((100 * n, len(b)) + tuple(100 * x for x in boot(b.ret, b.week, 400))))
        print('%-7s' % c, ' | '.join(o))
