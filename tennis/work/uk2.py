"""The matches for the second UK test (UK_CONFIRM_RULES.md): every best-of-three match of 2026 above ITF level with a first price that was not among the 7,000 of the first draw, in an order fixed by a seed, one main-tour match to two Challengers.
Writes past/uk_rest.npz: names, day, tour, level and our winner forecast, from side 1's view. No result and no price. usage: uk2.py"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(HERE)); import data
from model import S
E = pd.read_parquet(data.OUT / 'exam_real_as_dated.parquet', columns=['id', 'when', 'day', 'tour', 'level', 'best_of', 'status', 'win', 'p_open', 'final'])
E = E[(E.day.dt.year == 2026) & (E.best_of == 3) & (E.status != 'wo') & E.p_open.notna() & E.final.notna() & E.level.isin(['tour', 'masters', 'slam', 'chall'])].drop_duplicates('id').sort_values('id')
used = set(np.load(HERE / 'past' / 'uk_said.npz')['id'].tolist()); E = E[~E.id.isin(used)]; rng = np.random.default_rng(20261231); main = E.level.ne('chall').to_numpy(); M, C = rng.permutation(np.flatnonzero(main)), rng.permutation(np.flatnonzero(~main))
n = len(M); order = np.concatenate([np.c_[M, C[:2 * n].reshape(-1, 2)].ravel(), C[2 * n:]])[:13000]; E = E.iloc[order].reset_index(drop=True)      # one main-tour match to two Challengers, so that stopping anywhere keeps the mix
nm = pd.read_parquet(data.OUT / 'matches_2026.parquet', columns=['id', 'w_name', 'l_name']).drop_duplicates('id').set_index('id').reindex(E.id); one = E.win.to_numpy() == 1; who = np.where(one[:, None], nm[['w_name', 'l_name']], nm[['l_name', 'w_name']]).astype(str)
F = HERE / 'past' / 'uk_rest.npz'; np.savez_compressed(F, id=E.id.to_numpy(np.int32), when=E.when.astype(str).to_numpy(dtype='U19'), tour=E.tour.to_numpy(dtype='U3'), level=E.level.to_numpy(dtype='U8'), side1=who[:, 0].astype('U60'), side2=who[:, 1].astype('U60'), winner=S(E.final.to_numpy(float)).astype(np.float32))
print(len(E), E.level.value_counts().to_dict(), E.tour.value_counts().to_dict(), 'side 1 won %.3f, said %.3f' % (one.mean(), S(E.final.to_numpy(float)).mean()), 'status', E.status.value_counts().to_dict(), '%.1f MB' % (F.stat().st_size / 1e6), 'first five weeks', E.day.dt.isocalendar().week.value_counts().sort_index().head(5).to_dict())
