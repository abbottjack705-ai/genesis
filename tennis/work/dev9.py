"""Development only: how wide is the day's spread? Chosen on 2021-22 by tour, looked at on 2023-24."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data, level, model
f = pd.read_parquet(data.OUT / 'dev_f.parquet'); f = f[(f.best_of == 3) & f.y.between(2021, 2024) & (f.level != 'itf')].reset_index(drop=True); p = np.where(f.p_close.notna(), f.p_close, np.where(f.p_open.notna(), f.p_open, model.S(f.ours * .95)))
tr, te = (f.y <= 2022).to_numpy(), ((f.y >= 2023) & f.p_open.notna()).to_numpy(); priced = f.p_open.notna().to_numpy()
for sd in (.06, .07, .08, .09, .10, .11, .13):
    LL = level.likelihood(f, p, sd, 3); m = level.Level().fit(f[tr].reset_index(drop=True), p[tr], LL[tr]); s = m(f, p); v = level.at(LL, s); ok = np.isfinite(LL).all(1)
    print('sd %.2f' % sd, {(t, n): round(float(v[ok & k & (f.tour == t)].mean()), 5) for t in ('atp', 'wta') for n, k in (('learn, priced', tr & priced), ('test', te))}, flush=True)
    if sd in (.09, .10): f.assign(s=s, p=p)[te].to_parquet(data.OUT / ('dev_level_%.2f.parquet' % sd))
