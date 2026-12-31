"""Information only (LATE_RULES.md): the live model's walk-forward numbers on 2025-26, the seasons the lab's exam already read. Not a mark."""
import numpy as np, pandas as pd
import bench, importlib.util
from history import S, OUT
sp = importlib.util.spec_from_file_location('labexam', bench.data_here / 'lab' / 'exam.py'); ex = importlib.util.module_from_spec(sp); sp.loader.exec_module(ex)
f = bench.base(2026); z = np.load(OUT / 'lab_x_K_PR.npz'); c, w, b0 = (pd.Series(z[k], index=z['id']).reindex(f.id).to_numpy() for k in ('c', 'w', 'b0')); k = np.isfinite(c)
g = f[k].reset_index(drop=True); r = bench.judge(g, c[k], w[k], b0[k], 'K'); print({a: round(float(r[a]), 3) for a in ('n', 'weight', 'lo', 'hi', 'z', 'gain', 'gain_lo', 'gain_hi')}); print('money at the last price', ex.money(g, S(g.lc.to_numpy() + c[k]), 'close'))
