"""Development only: own strength for every match against one average per tour and surface (what tennis/pricer in the NFL folder does). Taught on 2019-22, scored on 2023-24. Score = log chance of the exact score, and totals."""
import sys, time
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data, level, points, model
t0 = time.time(); f = pd.read_parquet(data.OUT / 'dev_f.parquet'); f = f[(f.best_of == 3) & f.y.between(2021, 2024) & (f.level != 'itf')].reset_index(drop=True); p = np.where(f.p_close.notna(), f.p_close, np.where(f.p_open.notna(), f.p_open, model.S(f.ours * .95)))
tr, te = (f.y <= 2022).to_numpy(), ((f.y >= 2023) & f.p_open.notna()).to_numpy(); print(len(f), tr.sum(), te.sum())
for sd in (.05, .07, .09):
    LL = level.likelihood(f, p, sd, 3); print('sd', sd, 'tables %.0f s' % (time.time() - t0), flush=True); m = level.Level().fit(f[tr].reset_index(drop=True), p[tr], LL[tr]); s = m(f, p); g = (f.tour == 'wta').to_numpy() * 10 + f.surface.map(level.ratings.SURF).to_numpy(); flat = np.array([m.start[k] for k in g]); k = te & np.isfinite(LL).all(1); d = level.at(LL, s) - level.at(LL, flat)
    print('  exact score, gain a match over the surface average: %.5f [%.5f %.5f] n %d; spread of our strengths %.4f' % (*model.boot(d[k], f.day[k].dt.strftime('%G%V')), k.sum(), (s - flat)[k].std()), 'level %.5f' % level.at(LL, s)[k].mean(), {t: round(d[k & (f.tour == t)].mean(), 5) for t in ('atp', 'wta')}, 'learning years %.5f' % level.at(LL, s)[tr & np.isfinite(LL).all(1)].mean(), flush=True)
    if sd == .07: print(pd.Series(m.b.feature_importance('gain'), m.cols).sort_values(ascending=False).head(10).round(0).to_dict()); f.assign(s=s, flat=flat, p=p)[te].to_parquet(data.OUT / 'dev_level.parquet')
