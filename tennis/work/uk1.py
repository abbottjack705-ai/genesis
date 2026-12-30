"""Aces for the same draw: the chance of every number of aces, for each player and the match. The scored model of mk5.py with more lines; learnt from seasons before 2026.
Its picture of a match's length rests on Pinnacle's last winner price, as when it was scored. Adds to past/uk_said.npz: ace1, ace2 (1 to 25 or more) and aces (3 to 40 or more), side 1's view. No result in the file."""
import sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parents[1]; src = (Path(__file__).parent / 'mk5.py').read_text(encoding='utf-8'); sys.argv = ['mk5.py', 'final']; __file__ = str(Path(__file__).parent / 'mk5.py')
cut = src.index("print('aces lean on:'"); src = src[:cut]; a = 'K1, K2 = [2, 3, 5, 7, 10, 15], [5, 10, 15, 20]'; assert src.count(a) == 1; src = src.replace(a, 'K1, K2 = list(range(1, 26)), list(range(3, 41))')
a, b = src.index("for Y in TEST:\n    tr, tt = np.flatnonzero(ok & (yr < Y) & (yr >= 2022))"), src.index('# ---- aces: rate'); src = src[:a] + src[b:]      # total points of a match are not needed here
exec(compile(src, 'mk5.py', 'exec'))
rest = (Path(HERE) / 'work' / 'mk5.py').read_text(encoding='utf-8'); a = rest.index('def straight('); exec(compile(rest[a:rest.index('te = T; y =')], 'mk5.py', 'exec'))
T = np.concatenate(T); P3, Q3 = np.concatenate(P3), np.concatenate(Q3); n1 = len(K1); w = wta[T]; ya = np.r_[(a_f[T][:, None] >= np.array(K1)), (a_u[T][:, None] >= np.array(K1))].astype(float); ym = ((a_f + a_u)[T][:, None] >= np.array(K2)).astype(float)
T0 = T; T = np.r_[T0, T0]; P4 = straight(np.r_[P3[:, :n1], P3[:, n1:]], ya, np.r_[w, w], K1); T = T0; Q4 = straight(Q3, ym, w, K2); fa_, un_ = P4[:len(T)], P4[len(T):]
for t, z in (('men', (yr[T] == 2026) & ~w), ('women', (yr[T] == 2026) & w)): print(t, '2026, said/happened: one player', ' '.join('%d+ %.3f/%.3f' % (k, np.r_[fa_[z][:, k - 1], un_[z][:, k - 1]].mean(), ya[np.r_[z, z]][:, k - 1].mean()) for k in (2, 3, 5, 7, 10, 15)), '| match', ' '.join('%d+ %.3f/%.3f' % (k, Q4[z][:, k - 3].mean(), ym[z][:, k - 3].mean()) for k in (5, 10, 15, 20)))
F = HERE / 'past' / 'uk_said.npz'; o = dict(np.load(F)); row = {int(f.id.iloc[i]): j for j, i in enumerate(T)}; j = np.array([row.get(int(i), -1) for i in o['id']]); h = j >= 0; sf = fav[T][j]
one = np.where(sf[:, None], fa_[j], un_[j]); two = np.where(sf[:, None], un_[j], fa_[j]); both_ = Q4[j].copy(); one[~h] = two[~h] = both_[~h] = np.nan
np.savez_compressed(F, **dict(o, ace1=one.astype(np.float16), ace2=two.astype(np.float16), aces=both_.astype(np.float16))); print('drawn matches with an ace forecast: %d of %d' % (h.sum(), len(h)), '| file %.1f MB' % (F.stat().st_size / 1e6), '| %.0f s' % (time.time() - t0))
