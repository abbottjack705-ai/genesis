"""Does the PC's road (lean.py's season files, late.facts on today's players only) give the lab's facts and corrections for real matches?   python work/same_late.py STORE/live/walk.part DAY..."""
import sys, time
from pathlib import Path
import numpy as np, pandas as pd
H = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(H), str(H / 'lab')]
import bench, late, ratings
from history import OUT
where, days = sys.argv[1], sys.argv[2:]
m = pd.read_parquet(OUT / 'matches_2026.parquet', columns=['id', 'day', 'when', 'tour', 'level', 'surface', 'best_of', 'event', 'w', 'l', 'w_open', 'l_open', 'status']); m = m[m.day.isin(pd.to_datetime(days))].copy(); m['one'] = ratings.coin(m); m = m.set_index('id')
f = bench.base(2026); f = f[f.day.isin(pd.to_datetime(days))].reset_index(drop=True); X, sg, cols = bench.matrix(f, 'PR', '_all'); X = pd.DataFrame(X, columns=cols)
ex = pd.read_parquet(OUT / 'exam_f.parquet').drop_duplicates('id').set_index('id'); worst, total = {}, 0; both = []
for day in days:
    k = np.flatnonzero(f.day == day); r = m.loc[f.id[k]]; t = time.time()
    side = np.where(r.one, 1, -1)                                                          # asked with the winner as side 1, so that turning round is tried as well
    new = [dict(key=str(i), start=str(x.when) + '+00:00', tour=x.tour, level=x.level, surface=x.surface, best_of=int(x.best_of), event=x.event, a=int(x.w), b=int(x.l), opened=float(ratings.fair2(np.array([x.w_open]), np.array([x.l_open]))[0])) for i, x in r.iterrows()]
    e = ex.loc[f.id[k]].reset_index(); turned = e.rename(columns=lambda c: c[:-1] + {'1': '2', '2': '1'}[c[-1]] if c[-1] in '12' and c[:-1] + {'1': '2', '2': '1'}[c[-1]] in e else c); turned['h2h'] = -turned.h2h
    s = pd.concat([e[side == 1], turned[side == -1]]).sort_index()[e.columns].assign(key=[str(i) for i in f.id[k]])
    x = late.facts(where, new, s); t = time.time() - t
    want = X.iloc[k].to_numpy(float) * np.where(sg < 0, side[:, None], 1); got = x[cols].to_numpy(float); gap = np.abs(np.nan_to_num(got, nan=-9) - np.nan_to_num(want, nan=-9)) / (1 + np.abs(np.nan_to_num(want)))
    c1, c2 = late.ask(x), late.ask(pd.DataFrame(want, columns=cols)); both.append(np.c_[c1, c2])
    for i, n in enumerate(cols):
        if (gap[:, i] > 1e-3).any(): worst[n] = max(worst.get(n, (0, 0)), (int((gap[:, i] > 1e-3).sum()), float(gap[:, i].max())))
    print(day, len(k), 'matches, %.1f s | facts the same %.3f%% | correction: widest gap %.5f' % (t, 100 * (gap <= 1e-3).mean(), np.abs(c1 - c2).max()))
b = np.concatenate(both); print('corrections: correlation %.6f, spread %.3f' % (np.corrcoef(b.T)[0, 1], b[:, 1].std())); print('facts that differ:', {k: v for k, v in sorted(worst.items(), key=lambda z: -z[1][0])[:14]})
