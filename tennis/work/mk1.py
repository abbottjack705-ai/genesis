"""The scoring engine's exact tables for every best-of-three match since 2021, year by year. usage: mk1.py YEAR"""
import os, sys, time
for v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'): os.environ[v] = '1'
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import brain, data
t = time.time(); Y = int(sys.argv[1]); f = pd.read_parquet(data.OUT / 'exam_f.parquet'); f = f[f.day.dt.year == Y].reset_index(drop=True)
p = np.where(f.p_close.notna(), f.p_close, f.p_open).astype(float); LL = np.concatenate([brain.table(f.iloc[i:i + 6000].reset_index(drop=True), p[i:i + 6000]) for i in range(0, len(f), 6000)])
np.savez(data.OUT / ('mk_%d.npz' % Y), id=f.id.to_numpy(), LL=LL.astype(np.float32), p=p); print(Y, len(f), 'scores read %.3f' % np.isfinite(LL).all(1).mean(), '%.0f s' % (time.time() - t), flush=True)
