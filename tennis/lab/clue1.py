"""development years only: what is the load clue made of? said/happened at the last price, in points, seen from the side with the fact"""
import numpy as np, pandas as pd
import history as h, single
from single import f, y, o, p, z
t = h.Long(first='2020-06-01', last='2024-12-31'); n = t.n; ix = pd.Series(np.arange(n), index=t.d.id).reindex(f.id).to_numpy().astype(int)
one = np.ones(2 * n); al = one > 0
pr = lambda x: (x[:n][ix], x[n:][ix])
here = pr(t.before(one, 1e5, key=t.event)[0]); off = pr(t.since(al)); offs = pr(t.since(al, key=t.surf)); w14 = pr(t.before(one, 14)[0]); wk = f.week.to_numpy()
def show(name, k):   # k: +1 where player 1 has the fact and 2 has not, -1 the other way
    m = k != 0; said = np.where(k > 0, p, 1 - p)[m]; got = np.where(k > 0, y, 1 - y)[m]
    d = pd.Series(got - said).groupby(wk[m]).agg(['sum', 'size']); se = np.sqrt(((d['sum'] - d['size'] * (got - said).mean()) ** 2).sum()) / m.sum()
    yr = f.yr.to_numpy()[m] // 1
    print('%-52s n %5d  %+.1f points (+-%.1f)   by year %s' % (name, m.sum(), 100 * (got - said).mean(), 196 * se, ' '.join('%+.1f' % (100 * (got - said)[yr == Y].mean()) for Y in (2022, 2023, 2024))))
eq = here[0] == here[1]
sgn = lambda a, b: a.astype(int) - b.astype(int)
fr = lambda i: here[i] == 0
show('played here, other fresh', sgn(~fr(0) & fr(1), fr(0) & ~fr(1)))
for a, b, nm in ((0, 7, 'last match under a week ago'), (7, 14, '1 to 2 weeks'), (14, 28, '2 to 4 weeks'), (28, 60, '1 to 2 months'), (60, 120, '2 to 4 months'), (120, 999, 'over 4 months')):
    for q in (0,):
        k = sgn(~fr(0) & fr(1) & (off[1] > a) & (off[1] <= b), ~fr(1) & fr(0) & (off[0] > a) & (off[0] <= b)); show('  played here, against fresh player: ' + nm, k)
both = fr(0) & fr(1)
for a, b, nm in ((7, 14, '1-2 weeks'), (14, 28, '2-4 weeks'), (28, 60, '1-2 months'), (60, 120, '2-4 months'), (120, 999, 'over 4 months')):
    show('both fresh here: played last 7 days against off ' + nm, both * sgn((off[0] <= 7) & (off[1] > a) & (off[1] <= b), (off[1] <= 7) & (off[0] > a) & (off[0] <= b)))
show('both fresh, both under 14 days off; new on this surface (>60d)', both * sgn((offs[0] <= 14) & (offs[1] > 60), (offs[1] <= 14) & (offs[0] > 60)) * (off[0] <= 14) * (off[1] <= 14))
show('neither fresh: more matches here by 2+', (~fr(0) & ~fr(1)) * (np.sign(here[0] - here[1]) * (np.abs(here[0] - here[1]) >= 2)).astype(int))
tb = f.tour.to_numpy() == 'atp'; k = sgn(~fr(0) & fr(1), fr(0) & ~fr(1))
for nm, m in (('men', tb), ('women', ~tb), ('ITF', f.grp % 3 == 0), ('Challenger', f.grp % 3 == 1), ('main tour', f.grp % 3 == 2), ('clay', f.surface == 'clay'), ('hard', f.surface == 'hard'), ('grass', f.surface == 'grass')):
    show('played here, other fresh: ' + nm, k * np.asarray(m, int))
