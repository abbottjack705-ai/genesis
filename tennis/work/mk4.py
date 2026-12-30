"""Facts for the ace and total-point models, one table for all years since 2021; the engine's chance of every number of games."""
import sys, time
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).parent))
import aces, brain, data, mk2, points
t0 = time.time(); m = pd.read_parquet(data.OUT / 'matches_2026.parquet'); m = m[(m.day >= '2012-01-01') & m.status.eq('done') & m.level.ne('team')].sort_values(['day', 'when', 'id'], kind='stable').reset_index(drop=True); m['games'] = [sum(int(a) + int(b) for a, b in z) for z in m.sets]
o = aces.run(m); print(len(m), 'matches read, %.0f s' % (time.time() - t0), flush=True)
Z = np.load(data.OUT / 'mk_all.npz'); f = pd.read_parquet(data.OUT / 'mk_f.parquet'); row = pd.Series(np.arange(len(m)), m.id); i = row.reindex(f.id).to_numpy(); assert np.isfinite(i).all(); i = i.astype(int); w = f.win.to_numpy() == 1; fav = Z['fav']; j = np.where(fav == w, 0, 1)      # 0: the favourite is the winner's row
r = np.arange(len(f)); F, U = o[i, j], o[i, 1 - j]; q = m.iloc[i]; S = q[['w_ace', 'l_ace', 'w_svpt', 'l_svpt']].to_numpy(float); fa, ua = S[r, j], S[r, 1 - j]; fn, un = S[r, 2 + j], S[r, 3 - j]
ok = (fn >= 15) & (un >= 15) & np.isfinite(fa + ua) & (q.games.to_numpy() >= 12); ppg = (fn + un) / q.games.to_numpy(); ok &= (ppg > 4.5) & (ppg < 9)
mk2.NAMES = [('total', x + .5) for x in range(11, 39)]; pf = np.where(fav, Z['p'], 1 - Z['p']); PM = np.full((len(f), 28), np.nan)
for (t, g), sd in brain.SPREAD.items(): k = ((f.tour == t) & (f.level.map(brain.rung) == g)).to_numpy(); PM[k] = mk2.engine(pf[k], Z['s'][k], sd)
pmf = np.c_[1 - PM[:, :1], PM[:, :-1] - PM[:, 1:], PM[:, -1:]]                   # games 11 or fewer (never), 12, 13, ... 38, 39
np.savez(data.OUT / 'mk_ace.npz', F=F, U=U, fa=fa, ua=ua, fn=fn, un=un, ok=ok, pmf=pmf.astype(np.float32), games=q.games.to_numpy()); print('usable', ok.sum(), 'by year', pd.Series(f.day.dt.year[ok]).value_counts().sort_index().to_dict(), '%.0f s' % (time.time() - t0)); print(pd.DataFrame(F[ok], columns=aces.COLS).describe().round(3).to_string())
