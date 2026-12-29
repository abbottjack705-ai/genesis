"""Development only. Attack the result on 2023-24. usage: dev6.py LATE   (LATE = extra days before any result may be used)"""
import sys, time
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data, ratings, model
from model import L, S, boot, loss, bets
late = int(sys.argv[1]); t0 = time.time()
if late:
    d = data.matches(2024); d = d[d.day >= '2009-01-01'].reset_index(drop=True); one = ratings.coin(d); k = (d.day >= '2021-01-01').to_numpy() & (d.status == 'done').to_numpy(); g = d[k].copy(); g['status'] = 'wo'; g['day'] = g.day - pd.to_timedelta(late, 'D'); g['one'] = one[k]; g['id'] += 10 ** 9
    for c in ['w_open', 'l_open', 'w_close', 'l_close'] + [s + '_' + q for s in 'wl' for q in data.STATS]: g[c] = np.nan
    r = ratings.run(pd.concat([d.assign(one=one), g], ignore_index=True).sort_values(['day', 'when', 'id'], kind='stable')); a, b = r[(r.id < 10 ** 9) & (r.day < '2021-01-01')], r[r.id > 10 ** 9].copy(); b['id'] -= 10 ** 9
    keep = r[(r.id < 10 ** 9)].set_index('id').loc[b.id]
    for c in ('day', 'status', 'p_open', 'p_close', 'o1_open', 'o2_open', 'o1_close', 'o2_close'): b[c] = keep[c].to_numpy()
    assert (keep.win.to_numpy() == b.win.to_numpy()).all(); f = pd.concat([a, b], ignore_index=True)
else: f = pd.read_parquet(data.OUT / 'features_2024.parquet')
f = f[f.day >= '2012-01-01']; y = f.day.dt.year; Q = []
for Y in (2023, 2024): m = model.Winner().fit(f[y < Y]); q = f[(y == Y) & (f.status == 'done') & f.level.ne('team') & f.p_open.notna()].copy(); Q.append(pd.concat([q, m(q, q.p_open)], axis=1))
q = pd.concat(Q); q['grp'] = q.level.map({'itf': 'itf', 'chall': 'chall'}).fillna('main'); q['week'] = q.day.dt.strftime('%G%V'); q.to_parquet(data.OUT / ('dev_final_%d.parquet' % late)); print('results used %d extra day(s) late, %.0f s' % (late, time.time() - t0))
def show(name, z):
    for grp, v in z.groupby('grp'):
        s = bets(v, S(v.final)); c = bets(v, S(v.settle)); a, b = s[s.edge >= .02], c[c.edge >= .01]; d = loss(S(v.final), v.win) - loss(v.p_open, v.win)
        print('  %-26s %-5s n %5d  against the open %+.5f [%+.5f %+.5f] | final edge 2%%+: %4d bets %+5.1f%% [%+.1f %+.1f] close %+.1f%% | settle edge 1%%+: %4d bets %+5.1f%% [%+.1f %+.1f] close %+.1f%%' % (name, grp, len(v), *boot(d, v.week), len(a), *(100 * x for x in boot(a.ret, a.week)), 100 * a.clv.mean(), len(b), *(100 * x for x in boot(b.ret, b.week)), 100 * b.clv.mean()))
show('all', q); mv = (L(q.p_close) - L(q.p_open)).abs(); show('no move over 0.4', q[~(mv > .4)]); show('start time known', q[q.timed]); show('men', q[q.tour == 'atp']); show('women', q[q.tour == 'wta'])
