"""The live corrections (mend.py) against the tested way of computing them, on random past matches, both ways round."""
import sys, time
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import aces, brain, data, mend, model, price
from mend import L, S
Z, W = np.load(data.OUT / 'mk_all.npz'), np.load(data.OUT / 'mk_ace.npz'); f = pd.read_parquet(data.OUT / 'mk_f.parquet'); M = mend.models(); n = 60; i = np.sort(np.random.default_rng(8).choice(np.flatnonzero(np.isfinite(W['F']).all(1) & np.isfinite(W['U']).all(1) & f.p_open.notna().to_numpy()), n, replace=False)); g = f.iloc[i].reset_index(drop=True); names = Z['names'].tolist(); fav = Z['fav'][i]
x, sg = mend.facts(g); X = np.where(fav[:, None], 1, sg) * x; pf = np.where(fav, Z['p'][i], 1 - Z['p'][i]); po = np.where(fav, g.p_open, 1 - g.p_open); X = np.c_[X, L(pf), Z['s'][i], L(pf) - L(po)]; worst = {}; t = 0
swap = lambda d: d.rename(columns={**{c: c[:-1] + '2' for c in d if c.endswith('1') and c[:-1] + '2' in d}, **{c: c[:-1] + '1' for c in d if c.endswith('2') and c[:-1] + '1' in d}})
h = swap(g); h['h2h'] = -g.h2h; xs, _ = mend.facts(h[g.columns]); assert np.allclose(np.nan_to_num(xs), np.nan_to_num(x * sg), atol=1e-4), 'swapped facts'
for r in range(n):
    p, s, sd = Z['p'][i[r]], Z['s'][i[r]], brain.spread(g.tour[r], g.level[r]); B = price.Book(p, s, sd); t1 = time.time(); m = mend.Mended(B, p, s, x[r], sg, g.tour[r], g.p_open[r]); t += time.time() - t1; o = mend.Mended(price.Book(1 - p, s, sd), 1 - p, s, xs[r], sg, g.tour[r], 1 - g.p_open[r])
    for k, z in M['families'].items():
        c = [j for j, q in enumerate(names) if q.split()[0] == k]; Q = Z['Q'][i[r], c].clip(1e-4, 1 - 1e-4); v = L(Q) + mend.say(z['trees'], np.c_[np.tile(X[r], (len(c), 1)), z['lines'], L(Q)].astype(np.float32))
        if 'straight' in z: w = np.array(z['straight'][g.tour[r]]); v = v + w[:, 0] + w[:, 1] * v
        P = S(v); P = np.maximum.accumulate(P) if k == 'hcap' else np.minimum.accumulate(P) if len(c) > 1 else P
        worst[k] = max(worst.get(k, 0), max(abs(a - b) for a, b in zip(P, [m.G[k][q] for q in z['lines']])))
    for b in [('set', 1, 1), ('total', 'over', 22.5), ('total', 'under', 22.), ('hcap', 1, -3.5), ('hcap', 2, 2.), ('hcap', 1, 4.5), ('set1total', 'over', 9.5), ('set1total', 'under', 10.), ('win', 1), ('sets', 'over', 2.5), ('score', 2, 0)]:
        a, c, e = m.chance(b), o.chance(price.mirror(b)), m.chance(ledger_other(b)) if 'ledger_other' in globals() else None; worst['swap'] = max(worst.get('swap', 0), max(abs(u - v) for u, v in zip(a, c))); assert abs(sum(a) - 1) < 1e-9 and min(a) > -1e-12, (b, a)
    k1, k2 = (W['F'], W['U']) if fav[r] else (W['U'], W['F']); K = [dict(zip(aces.COLS, k[i[r]])) for k in (k1, k2)]
    a, ex = mend.aces(B, p, s, x[r], sg, g.iloc[r], *K); b, ey = mend.aces(price.Book(1 - p, s, sd), 1 - p, s, xs[r], sg, h.iloc[r], *K[::-1]); worst['ace swap'] = max(worst.get('ace swap', 0), *(abs(a['1'][q] - b['2'][q]) for q in a['1']), *(abs(a['both'][q] - b['both'][q]) for q in a['both']))
    A = M['aces']; C = {c: j for j, c in enumerate(aces.COLS)}; F, U = W['F'][i[r]], W['U'][i[r]]; pm = W['pmf'][i[r]].astype(float); worst['games table'] = max(worst.get('games table', 0), np.abs(pm - mend.games_table(B)).max())
print('largest gaps:', {k: round(float(v), 5) for k, v in worst.items()}, '| %.1f ms a match' % (1000 * t / n))
b, ex = a, ex; r = n - 1; print('%s v %s (%s %s) aces expected %.1f and %.1f' % (g.w_name[r] if 'w_name' in g else 'player 1', g.l_name[r] if 'l_name' in g else 'player 2', g.tour[r], g.surface[r], *ex), {k: {q: round(z, 2) for q, z in v.items()} for k, v in a.items()})
# whole-table check of the ace answers against what happened in 2026 (these models have seen 2026, so this only shows the code is right, not that the model is good)
j = np.random.default_rng(3).choice(np.flatnonzero((f.day.dt.year == 2026).to_numpy() & W['ok'] & np.isfinite(W['F']).all(1) & np.isfinite(W['U']).all(1)), 700, replace=False); e = f.iloc[j].reset_index(drop=True); xx, _ = mend.facts(e); R = []
for r in range(len(j)):
    q = j[r]; k1, k2 = (W['F'], W['U']) if Z['fav'][q] else (W['U'], W['F']); a1, a2 = (W['fa'][q], W['ua'][q]) if Z['fav'][q] else (W['ua'][q], W['fa'][q]); a, ex = mend.aces(price.Book(Z['p'][q], Z['s'][q], brain.spread(e.tour[r], e.level[r])), Z['p'][q], Z['s'][q], xx[r], sg, e.iloc[r], dict(zip(aces.COLS, k1[q])), dict(zip(aces.COLS, k2[q]))); R += [(a['1'][k], a1 >= k, k) for k in (3, 5, 10)] + [(a['2'][k], a2 >= k, k) for k in (3, 5, 10)] + [(ex[0], a1, 0), (ex[1], a2, 0)]
R = pd.DataFrame(R, columns=['said', 'happened', 'k']).astype(float); print(R.groupby('k').mean().round(3).T.to_string())
