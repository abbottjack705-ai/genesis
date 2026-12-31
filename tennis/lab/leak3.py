import numpy as np, pandas as pd, sys
import history as h
sys.path.insert(0, '..'); import ratings; from model import boot
t = h.Long(first='2021-06-01', last='2024-12-31'); d = t.d; n = t.n
pr = np.isfinite(t.close[:n]) & np.isfinite(t.open[:n])
print('all by status:', d.status.value_counts().to_dict(), '| with both prices:', d.status[pr].value_counts().to_dict())
m = t.before(np.ones(2 * n), 1e5, key=t.event)[0]; e = m[:n] - m[n:]; y = t.win[:n]; ret = (d.status == 'ret').to_numpy(); done = (d.status == 'done').to_numpy()
ym = np.where(e > 0, y, 1 - y); k = e != 0; lev = d.level.isin(['itf', 'chall', 'tour', 'masters', 'slam']).to_numpy() & (d.day >= '2022-01-01').to_numpy()
print('retired share of matches: one side played more here %.4f, equal %.4f' % (ret[k & lev].mean() , ret[~k & lev].mean()))
print('in retirements the more-played side lost %.3f; in finished matches %.3f' % (1 - ym[k & ret & lev].mean(), 1 - ym[k & done & lev].mean()))
share = ret[k & lev].sum() / (ret | done)[k & lev].sum(); print('so counting retirements would move its win rate by %+.4f' % ((ym[k & (ret | done) & lev].mean()) - ym[k & done & lev].mean()))
o1, o2 = t.two('w_close', 'l_close')[:n], t.two('l_close', 'w_close')[:n]; q1, q2 = t.two('w_open', 'l_open')[:n], t.two('l_open', 'w_open')[:n]
w = pr & done & lev
print('cut: last %.3f first %.3f' % ((1 / o1 + 1 / o2)[w].mean() - 1, (1 / q1 + 1 / q2)[w].mean() - 1))
c = t.close[:n]; pm = np.where(e > 0, c, 1 - c); om = np.where(e > 0, o1, o2); wk = d.day.dt.strftime('%G%V').to_numpy()
for lo, hi in ((1.2, 1.6), (1.6, 2.2), (2.2, 3), (3, 4.5), (4.5, 8)):
    g = w & k & (om > lo) & (om <= hi); b = w & ~k & (o1 > lo) & (o1 <= hi); b2 = w & ~k & (o2 > lo) & (o2 <= hi)
    print('odds %.1f-%.1f more played here: n %5d fair %.3f happened %.3f return %+.1f%% | equal: n %5d fair %.3f happened %.3f return %+.1f%%' % (lo, hi, g.sum(), pm[g].mean(), ym[g].mean(), 100 * (om[g] * ym[g] - 1).mean(), b.sum() + b2.sum(), np.r_[c[b], 1 - c[b2]].mean(), np.r_[y[b], 1 - y[b2]].mean(), 100 * np.r_[o1[b] * y[b] - 1, o2[b2] * (1 - y[b2]) - 1].mean()))
