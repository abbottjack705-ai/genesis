import numpy as np, pandas as pd
import history as h, bench
from history import L as lo, S, OUT
f = pd.read_parquet(OUT / 'exam_f.parquet', columns=['id','day','tour','level','surface','status','win','p_open','p_close','best_of','o1_close','o2_close','o1_open','o2_open'])
f = f[f.status.isin(['done','ret']) & f.p_open.notna() & f.p_close.notna() & f.level.ne('team') & (f.day <= '2024-12-31')].drop_duplicates('id').reset_index(drop=True)
print('retired matches kept:', (f.status == 'ret').sum(), 'of', len(f))
f['y'] = f.win.astype(float); f['lc'] = lo(f.p_close.to_numpy(float)); f['week'] = f.day.dt.strftime('%G%V'); f['yr']=f.day.dt.year
f['grp'] = (f.tour == 'wta').astype(int) * 3 + f.level.map({'itf': 0, 'chall': 1}).fillna(2).astype(int)
t = h.Long(first='2021-06-01', last='2024-12-31'); ix = pd.Series(np.arange(t.n), index=t.d.id).reindex(f.id).to_numpy().astype(int)
m = t.before(np.ones(2 * t.n), 1e5, key=t.event)[0]; m1, m2 = m[:t.n][ix], m[t.n:][ix]; e = m1 - m2
a = np.arange(len(f)); o = bench.level(f, a, a, 'lc')[1]
def z(x, k, y):
    p = S(o); v = p * (1 - p); x = x[k] - o[k] * (x[k] * o[k] * v[k]).sum() / (o[k] ** 2 * v[k]).sum()
    s = pd.Series(x * (y[k] - p[k])).groupby(f.week.to_numpy()[k]).sum().to_numpy(); return s.sum() / np.sqrt((s ** 2).sum()), (x * (y[k] - p[k])).sum() / (x * x * v[k]).sum() * x.std()
y = f.y.to_numpy(); al = np.ones(len(f), bool); ret = (f.status == 'ret').to_numpy()
print('finished only z %+.1f (%+.3f); retirements counted as lost z %+.1f (%+.3f)' % (*z(e, ~ret, y), *z(e, al, y)))
print('who retires: the one with more matches here %.3f of retirements where they differ, against %.3f of finished matches lost by them' % ((np.where(e > 0, 1 - y, y)[ret & (e != 0)]).mean(), (np.where(e > 0, 1 - y, y)[~ret & (e != 0)]).mean()))
# the more-played side's view
s = np.sign(e); k = (e != 0); p1 = f.p_close.to_numpy(); pm = np.where(e > 0, p1, 1 - p1); ym = np.where(e > 0, y, 1 - y)
oc = np.where(e > 0, f.o1_close, f.o2_close); oo = np.where(e > 0, f.o1_open, f.o2_open); oc2 = np.where(e > 0, f.o2_close, f.o1_close)
cal = lambda a, b, w: '%.3f/%.3f n %d' % (a[w].mean(), b[w].mean(), w.sum())
allp, ally = np.r_[p1, 1 - p1], np.r_[y, 1 - y]; same = np.r_[e == 0, e == 0]
for x0, x1 in ((.05, .2), (.2, .35), (.35, .5), (.5, .65), (.65, .8), (.8, .95)):
    print('price %.2f-%.2f: more played here said/happened %s | equal %s' % (x0, x1, cal(pm, ym, k & (pm > x0) & (pm <= x1)), cal(allp, ally, same & (allp > x0) & (allp <= x1))))
wk = f.week.to_numpy(); from bench import np as _; import sys; sys.path.insert(0, '..'); from model import boot
fresh = np.where(e > 0, m2, m1) == 0
for n, w in (('all', k), ('other side fresh', k & fresh), ('  2 or more', k & fresh & (np.abs(e) >= 2)), ('  itf', k & fresh & (f.level == 'itf').to_numpy()), ('  challenger', k & fresh & (f.level == 'chall').to_numpy()), ('  main tour', k & fresh & ~f.level.isin(['itf', 'chall']).to_numpy()), ('  men', k & fresh & (f.tour == 'atp').to_numpy()), ('  women', k & fresh & (f.tour == 'wta').to_numpy())):
    w = w & (oc > 1.2) & (oc < 6); r = lambda od: tuple(100 * q for q in boot(np.where(ym[w] == 1, od[w] - 1, -1.), wk[w]))
    print('%-20s n %5d backed at last price %+.1f%% [%+.1f %+.1f] | at first price %+.1f%% [%+.1f %+.1f]' % (n, w.sum(), *r(oc), *r(oo)))
