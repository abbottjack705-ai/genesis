"""TEAM against Kalshi's real prices: marks Y1-Y3 in LAB_RULES.md. usage: other_market.py"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
import bench, team
from history import S, OUT
W = str(Path(__file__).resolve().parents[1] / 'work')
L = lambda p: np.log(p / (1 - p))


def forecasts(which):
    """id, price it starts from and TEAM's correction, exactly as in the exam"""
    f = bench.base(2026); g = []
    for n in ('ALL', 'I'):
        z, d = np.load(OUT / ('lab_x_%s_%s.npz' % (which, n))), np.load(OUT / ('lab_c_%s_%s.npz' % (which, n)))
        g.append(np.where(f.yr >= 2025, pd.Series(z['c'], index=z['id']).reindex(f.id), pd.Series(d['c'], index=d['id']).reindex(f.id)))
    c, _ = team.stack(f, g, which, (2025, 2025.5, 2026, 2026.5))
    return f.assign(c=c)[f.yr >= 2025]


def fit(X, y, wk, n=400):
    def one(X, y):
        b = np.zeros(X.shape[1])
        for _ in range(12):
            p = S(X @ b); b = b + np.linalg.solve((X * (p * (1 - p))[:, None]).T @ X, X.T @ (y - p))
        return b
    u, k = np.unique(wk, return_inverse=True); r = np.random.default_rng(3); at = [np.flatnonzero(k == i) for i in range(len(u))]
    B = np.array([one(X[i], y[i]) for i in (np.concatenate([at[j] for j in r.integers(0, len(u), len(u))]) for _ in range(n))])
    return one(X, y), B


if __name__ == '__main__':
    sys.path.insert(0, W)
    from gap3 import OFF, load, q
    j = OFF.index(-10) + 1; R = load(); z = q.loc[[r[0] for r in R]].copy(); z['bid'], z['ask'] = np.array([r[j] for r in R]).T
    z = z[(z.bid > 0) & (z.ask > 0) & (z.ask < 1) & (z.ask - z.bid <= .05)]; out = {}
    for which in 'KO':
        f = forecasts(which).set_index('id'); k = z.join(f[['y', 'lc', 'lo', 'final', 'c', 'week', 'yr']], how='inner'); k = k[np.isfinite(k.c)]
        yes = k.yes == k.winner; one = f.y.reindex(k.index).eq(1) == yes; s = np.where(one, 1, -1)           # turned to Kalshi's "yes" player
        won = yes.to_numpy(float); ref = s * (k.lc if which == 'K' else k.final); c = s * k.c; mid = (k.bid + k.ask) / 2
        if which == 'K':
            print('agreement of the join: Kalshi and Pinnacle correlate %.3f on %d matches' % (np.corrcoef(L(mid), ref)[0, 1], len(k)))
            b, B = fit(np.c_[L(mid), ref, c], won, k.week.to_numpy()); lo, hi = np.quantile(B, [.025, .975], 0)
            out['Y1'] = dict(n=len(k), kalshi=[b[0], lo[0], hi[0]], pinnacle=[b[1], lo[1], hi[1]], team=[b[2], lo[2], hi[2]], z=b[2] / B[:, 2].std())
            b, B = fit(np.c_[L(mid), c], won, k.week.to_numpy()); out['Y1']['team_next_to_kalshi_alone'] = [b[1], *np.quantile(B[:, 1], [.025, .975])]
        fee = lambda p: p + .07 * p * (1 - p)
        for name, p in (('TEAM', S(ref + c)), ('price alone', S(ref))):
            oy, on = 1 / fee(k.ask), 1 / fee(1 - k.bid); ey, en = p * oy - 1, (1 - p) * on - 1; side = ey >= en
            e, o, w = np.where(side, ey, en), np.where(side, oy, on), np.where(side, won, 1 - won); m = (e >= .02) & (e <= .15) & (o >= 1.2) & (o <= 5); r = (w * o - 1)[m]; wk = k.week.to_numpy()[m]; q3 = lambda v, g: [round(100 * x, 2) for x in bench.boot(v, g, 4000)]
            lev = k.grp.to_numpy()[m]; yr = k.when.dt.year.to_numpy()[m]; pin = np.where(side, S(s * k.lc), 1 - S(s * k.lc))[m]
            out[('Y2 ' if which == 'K' else 'Y3 ') + name] = dict(bets=int(m.sum()), ret=q3(r, wk), expected=round(100 * e[m].mean(), 2), won=round(100 * w[m].mean(), 1), needed=round(100 * (1 / o[m]).mean(), 1), pinnacle_said=round(100 * pin.mean(), 1), by={str(a): [int(i.sum()), *q3(r[i], wk[i])] for a, i in [(a, lev == a) for a in ('itf', 'chall', 'main')] + [(a, yr == a) for a in (2025, 2026)] if i.sum() > 20})
    for n, v in out.items(): print(n, json.dumps(v, default=lambda x: round(float(x), 3)) if not n == 'Y1' else {a: np.round(b, 3).tolist() for a, b in v.items()})
    (bench.data_here / 'results' / 'lab_other_market.json').write_text(json.dumps(out, indent=1, default=float))
