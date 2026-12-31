"""is the load result a dating fault? (1) facts held back extra days; (2) does the loser play on in the same event, and who has the extra match the day before; (3) by season, level, size of the draw position"""
import numpy as np, pandas as pd
import history as h, single
from single import f, y, o, p, z
t = h.Long(first='2021-06-01', last='2024-12-31')
ix = pd.Series(np.arange(t.n), index=t.d.id).reindex(f.id).to_numpy().astype(int)
g = t.g + t.ga
def lagged(half, lag, key=None, one=False):
    k = t.p.astype('int64') if key is None else pd.factorize(t.p.astype('int64') * 10 ** 7 + key)[0]
    v = np.where(t.played, 1. if one else g, np.nan)
    # ask as of `lag` days earlier: put question rows in with no value
    n = 2 * t.n
    K, D, V = np.r_[k, k], np.r_[t.day - lag, t.day], np.r_[np.full(n, np.nan), v]
    s = np.argsort(D, kind='stable'); a, b = h._before(K[s], D[s], V[s], float(half), int(k.max()) + 1)
    x = np.empty(2 * n); x[s] = a; x = x[:n]
    return (x[:t.n] - x[t.n:])[ix]
for lag in (0, 1, 2, 3, 5, 7):
    print('held back %d days: load in games, half-life 6 days z %+.1f (%+.3f); matches in this event z %+.1f (%+.3f)' % (lag, *z(lagged(6, lag)), *z(lagged(1e5, lag, t.event, True))), flush=True)
# dating: in a knock-out the loser is out
ev, day = t.event[:t.n], t.day[:t.n]
L = pd.DataFrame({'pl': np.r_[t.p], 'ev': t.event, 'day': t.day, 'win': t.win, 'lev': t.lev, 'played': t.played}); L = L[L.played]
last = L.groupby(['pl', 'ev']).day.transform('max'); same = L.groupby(['pl', 'ev', 'day']).win.transform('size')
print('of beaten players, share with a later match in the same event, by level:', (L[L.win == 0].assign(later=last > L.day).groupby('lev').later.mean()).round(3).to_dict())
print('of winners, share with no later match:', (L[L.win == 1].assign(no=last <= L.day).groupby('lev').no.mean()).round(3).to_dict())
e = lagged(1e5, 0, t.event, True); lev = t.lev[:t.n][ix]
for n, k in (('ITF', lev == 0), ('Challenger', lev == 1), ('main tour', lev >= 3), ('2022', f.yr.to_numpy() < 2023), ('2023', (f.yr.to_numpy() // 1) == 2023), ('2024', f.yr.to_numpy() >= 2024), ('close fights', np.abs(o) < .6), ('clear favourites', np.abs(o) > 1.2)):
    print('%-16s matches here z %+.1f (%+.3f) | load z %+.1f (%+.3f) | n %d' % (n, *z(e, k), *z(lagged(6, 0), k), k.sum()))
c = f.p_close.to_numpy()
for lo, hi in ((-9, -2), (-2, -1), (-1, 0), (0, 0), (1, 1), (1.01, 2), (2.01, 9)):
    k = (e >= lo - .01) & (e <= hi + .01) & ((e == 0) if lo == hi == 0 else (e != 0))
    if k.sum() > 300: print('matches here more than the other %+g..%+g: said %.3f happened %.3f n %d, opening price %.3f' % (lo, hi, c[k].mean(), y[k].mean(), k.sum(), f.p_open.to_numpy()[k].mean()))
