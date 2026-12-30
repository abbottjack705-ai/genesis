"""What the present engine says for every line of every market, for every best-of-three match, from the favourite's side, and what happened.
The serve strength for a season is learnt from earlier seasons only (2021, the first, from 2022: it is only ever used for learning)."""
import sys, time
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import brain, data, points, price
from model import L
t0 = time.time(); MUS = np.linspace(-.38, .38, 153); SSD = .02
LINES = {'set1': [0], 'sets': [2.5], 'total': [x + .5 for x in range(17, 28)], 'hcap': [x + .5 for x in range(-7, 7)], 's1g': [8.5, 9.5, 10.5, 12.5], 'win2': [0]}
NAMES = [(k, x) for k, v in LINES.items() for x in v]


def tables(sd):
    """[strength, mu, market]: chance of every market from side A's view; and the chance A wins"""
    W = np.stack([points.bell(m, sd) for m in MUS]); out, win = [], []; k = np.arange(8)
    for i in range(len(points.SUMS)):
        T = points.layer(i, 3, 7)[0].astype(float); T = T / T.sum((1, 2, 3, 4), keepdims=True); G = T.sum((1, 2)); g = np.arange(G.shape[1]); tot, dif, one = g[:, None] + g[None], g[:, None] - g[None], price._first(i); one = one / one.sum((1, 2), keepdims=True); by = T.sum((3, 4)); c = []
        for n, x in NAMES:
            c.append(by[:, :, 1].sum(1) if n == 'set1' else by[:, [1, 3]].sum((1, 2)) if n == 'sets' else G[:, tot > x].sum(1) if n == 'total' else G[:, dif + x > 0].sum(1) if n == 'hcap' else one[:, (k[:, None] + k[None]) > x].sum(1) if n == 's1g' else by[:, 0].sum(1))
        out.append(W @ np.stack(c, 1)); win.append(W @ points.winchance(i, 3, 7))
    return np.stack(out), np.stack(win)


def engine(p, s, sd):
    M, V = tables(sd); step = points.SUMS[1] - points.SUMS[0]
    def near(s): x = (np.clip(s, points.SUMS[0], points.SUMS[-1]) - points.SUMS[0]) / step; i = np.minimum(x.astype(int), len(points.SUMS) - 2); return i, x - i
    i, w = near(s); mus = np.stack([np.interp(p, V[j], MUS) for j in range(len(V))]); r = np.arange(len(p)); mu = (1 - w) * mus[i, r] + w * mus[i + 1, r]
    x = np.clip((mu - MUS[0]) / (MUS[1] - MUS[0]), 0, len(MUS) - 1.001); a = x.astype(int); b = (x - a)[:, None]; out = 0
    for d in (-SSD * 1.2247, 0, SSD * 1.2247):
        i, w = near(s + d)
        for j, u in ((i, 1 - w), (i + 1, w)): out = out + (u / 3)[:, None] * ((1 - b) * M[j, a] + b * M[j, a + 1])
    return out


if __name__ == '__main__':
    f = pd.read_parquet(data.OUT / 'exam_f.parquet'); yr = f.day.dt.year.to_numpy(); Z = {y: np.load(data.OUT / ('mk_%d.npz' % y)) for y in range(2021, 2027)}
    f = pd.concat([f[yr == y] for y in Z], ignore_index=True); yr = f.day.dt.year.to_numpy(); p = np.concatenate([Z[y]['p'] for y in Z]); LL = np.concatenate([Z[y]['LL'] for y in Z]); assert (np.concatenate([Z[y]['id'] for y in Z]) == f.id.to_numpy()).all()
    s = np.full(len(f), np.nan)
    for y in Z:
        tr = np.flatnonzero(yr < y if y > 2021 else yr == 2022); te = np.flatnonzero(yr == y); m = brain.Strength(); m.PAR = dict(m.PAR, num_threads=4); s[te] = m.fit(f.iloc[tr].reset_index(drop=True), p[tr], LL[tr])(f.iloc[te].reset_index(drop=True), p[te]); print(y, 'strength learnt on', len(tr), '%.0f s' % (time.time() - t0), flush=True)
    fav = p >= .5; pf = np.where(fav, p, 1 - p); Q = np.full((len(f), len(NAMES)), np.nan)
    for (t, r), sd in brain.SPREAD.items(): k = ((f.tour == t) & (f.level.map(brain.rung) == r)).to_numpy(); Q[k] = engine(pf[k], s[k], sd)
    A = np.full((len(f), len(NAMES)), np.nan)
    for i, (z, w, v, ok) in enumerate(zip(f.sets, f.win, fav, np.isfinite(LL).all(1))):
        if not ok: continue
        z = [(int(a), int(b)) if (w == 1) == v else (int(b), int(a)) for a, b in z]; a, b = sum(x for x, _ in z), sum(x for _, x in z); o = z[0]
        for j, (n, x) in enumerate(NAMES): A[i, j] = o[0] > o[1] if n == 'set1' else len(z) > x if n == 'sets' else a + b > x if n == 'total' else a - b + x > 0 if n == 'hcap' else o[0] + o[1] > x if n == 's1g' else len(z) == 2 and o[0] > o[1]
    np.savez(data.OUT / 'mk_all.npz', id=f.id.to_numpy(), p=p, s=s, fav=fav, Q=Q, A=A, names=np.array(['%s %g' % n for n in NAMES])); f.to_parquet(data.OUT / 'mk_f.parquet')
    i = np.random.default_rng(0).choice(len(f), 40, replace=False); e = 0
    for j in i:
        B = price.Book(pf[j], s[j], brain.spread(f.tour[j], f.level[j])); e = max(e, *(abs(Q[j, c] - (B.chance(('set', 1, 1))[0] if n == 'set1' else B.chance(('sets', 'over', 2.5))[0] if n == 'sets' else B.chance(('total', 'over', x))[0] if n == 'total' else B.chance(('hcap', 1, x))[0] if n == 'hcap' else B.chance(('set1total', 'over', x))[0] if n == 's1g' else B.chance(('score', 2, 0))[0])) for c, (n, x) in enumerate(NAMES)))
    print('largest gap to the live engine on 40 matches: %.5f' % e, '%.0f s' % (time.time() - t0))
