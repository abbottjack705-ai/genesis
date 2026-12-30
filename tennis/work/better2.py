"""Development only, 2023-24. Averages of the variants (equal shares, nothing tuned), then the real question: does a better own view improve the forecast that starts from the price?"""
import sys, time
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data, model
from model import L, S, SMALL, MOVE, Trees, signs, boot, loss
f = pd.read_parquet(data.OUT / 'dev_f.parquet', columns=['id', 'day', 'tour', 'level', 'win', 'p_open', 'p_close', 'ours', 'o1_open', 'o2_open', 'o1_close', 'o2_close'])
for n in ('base', 'teach', 'slow', 'allitf', 'apart', 'recent', 'seeds'):
    p = data.OUT / ('better_%s.parquet' % n)
    if p.exists(): f[n] = pd.read_parquet(p)[n].to_numpy()
V = {'base': f.base, 'teach': f.teach, 'base+teach': (f.base + f.teach) / 2, 'all five+teach': f[[c for c in ('base', 'slow', 'allitf', 'apart', 'recent') if c in f]].mean(1) / 2 + f.teach / 2}
yr = f.day.dt.year.to_numpy(); f['week'] = f.day.dt.strftime('%G%V'); f['grp'] = f.level.map({'itf': 'itf', 'chall': 'chall'}).fillna('main')
q = np.isin(yr, (2023, 2024)) & f.p_close.notna() & f.p_open.notna()
T = [('all', q)] + [(g, q & (f.grp == g)) for g in ('main', 'chall', 'itf')]
print('OWN VIEW, NO PRICE (log loss)   first / last price:', ' '.join('%s %.5f / %.5f' % (g, loss(f.p_open[k], f.win[k]).mean(), loss(f.p_close[k], f.win[k]).mean()) for g, k in T))
for n, v in V.items():
    print('%-15s' % n, ' | '.join('%s %.5f %s' % (g, loss(S(v[k]), f.win[k]).mean(), '' if n == 'base' else '%+.5f [%+.5f %+.5f]' % boot(loss(S(v[k]), f.win[k]) - loss(S(f.base[k]), f.win[k]), f.week[k], 400)) for g, k in T), flush=True)
if len(sys.argv) > 1:
    cols = pd.read_csv(data.OUT / 'dev_cols.csv').iloc[:, 0].astype(str).tolist(); Z = np.load(data.OUT / 'dev_design.npz'); X, y, sg = Z['X'], Z['y'], np.r_[signs(cols), -1, -1, 1]
    mo, mc = L(f.p_open.to_numpy(float)), L(f.p_close.to_numpy(float))
    n = sys.argv[1]; v = V[n].to_numpy(float); fin = np.full(len(f), np.nan); t0 = time.time()
    for Y in (2023, 2024):                       # the variants have forecasts for 2022 on, so the price models learn from 2022
        A = np.c_[X, v - mo, mo, np.abs(mo)]; tr = np.flatnonzero((yr < Y) & np.isfinite(mo) & np.isfinite(v)); te = np.flatnonzero((yr == Y) & np.isfinite(mo)); P = dict(num_threads=2)
        r = Trees(dict(SMALL, **P), 250).fit(A[tr], y[tr], sg, mo[tr]); tr = tr[np.isfinite(mc[tr])]; m = Trees(dict(MOVE, **P), 400).fit(A[tr], np.clip(mc - mo, -.8, .8)[tr], sg, binary=False)
        fin[te] = mo[te] + .5 * m(A[te]) + .5 * r(A[te])
    f['fin'] = fin; f[['id', 'fin']].to_parquet(data.OUT / ('better_fin_%s.parquet' % n.replace(' ', '_')))
    for g, k in T:
        z = f[k]; b = model.bets(z, S(z.fin)); b = b[b.edge >= .02]
        print('WITH THE FIRST PRICE, own view = %-14s %-5s against first price %+.5f [%+.5f %+.5f] | against last %+.5f | %4d bets %+.1f%% [%+.1f %+.1f], against the last price %+.2f%%' % (n, g, *boot(loss(S(z.fin), z.win) - loss(z.p_open, z.win), z.week, 400), (loss(S(z.fin), z.win) - loss(z.p_close, z.win)).mean(), len(b), *(100 * x for x in boot(b.ret, b.week, 400)), 100 * b.clv.mean()), flush=True)
    print('%.0f s' % (time.time() - t0))
