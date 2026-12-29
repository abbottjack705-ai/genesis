"""Development only: is every derived market honest on 2023-24? Priced from the closing chance (so any fault is the scoring engine's, not the winner model's) with our own strength for each match. sd is chosen on 2021-22 by dev7's learning years."""
import sys, time
from multiprocessing import Pool
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data, points
SD = float(sys.argv[1]) if len(sys.argv) > 1 else .07


def one(z):
    p, s, sets = z
    J = points.Joint(p, s, SD); g = [(x, y) for x, y in sets]; a, b = sum(x for x, _ in g), sum(y for _, y in g); sa, sb = sum(x > y for x, y in g), sum(y > x for x, y in g)
    o = [('match', J.win(), sa > sb), ('set one', J.first_set(), g[0][0] > g[0][1]), ('2-0', J.score(2, 0), sb == 0), ('0-2', J.score(0, 2), sa == 0), ('three sets', J.sets_over(2.5), len(g) == 3), ('set two', J.set_n(2), g[1][0] > g[1][1]),
         ('tie-break', J.tb, any(x + y == 13 for x, y in g)), ('6-0 set', J.bag, any(min(x, y) == 0 for x, y in g)), ('odd games', J.odd(), (a + b) % 2 == 1)]
    o += [('total over %.1f' % l, J.total(l)[0], a + b > l) for l in (18.5, 20.5, 21.5, 22.5, 24.5)] + [('handicap %+.1f' % h, J.cover(h)[0], a - b + h > 0) for h in (-5.5, -3.5, -1.5, 1.5, 3.5, 5.5)] + [('player over %.1f' % l, J.player(1, l)[0], a > l) for l in (10.5, 12.5)]
    if len(g) == 3: o.append(('set three', J.set_n(3), g[2][0] > g[2][1]))
    return o


if __name__ == '__main__':
    t = time.time(); f = pd.read_parquet(data.OUT / ('dev_level.parquet' if SD == .07 else 'dev_level_%.2f.parquet' % SD)); f = f[[st == 'done' and data.legal([tuple(x) for x in z], 3) for z, st in zip(f.sets, f.status)]].sample(6000, random_state=1)
    turn = [[(x, y) if w else (y, x) for x, y in z] for z, w in zip(f.sets, f.win)]
    for i in range(len(points.SUMS)): points.layer(i, 3, 7); points.winchance(i, 3, 7)
    with Pool(4) as P: R = [x for q in P.map(one, list(zip(f.p, f.s, turn)), 50) for x in q]
    r = pd.DataFrame(R, columns=['market', 'p', 'y']); r['y'] = r.y.astype(float); print(len(f), 'matches, %.0f s' % (time.time() - t))
    for m, z in r.groupby('market', sort=False):
        x, y, a, b = np.log(z.p / (1 - z.p)).to_numpy(), z.y.to_numpy(), 0., 1.
        for _ in range(20): q = 1 / (1 + np.exp(-(a + b * x))); W = q * (1 - q); H = np.array([[W.sum(), (W * x).sum()], [(W * x).sum(), (W * x * x).sum()]]) + 1e-9 * np.eye(2); a, b = np.array([a, b]) + np.linalg.solve(H, [(y - q).sum(), ((y - q) * x).sum()])
        se = np.sqrt(np.linalg.inv(H)[1, 1]); hi = z.p >= z.p.quantile(.8); lo = z.p <= z.p.quantile(.2)
        print('%-18s said %.3f was %.3f (%+.1f sd) | slope %.2f +- %.2f | highest fifth said %.3f was %.3f | lowest fifth said %.3f was %.3f' % (m, z.p.mean(), y.mean(), (y.mean() - z.p.mean()) / np.sqrt((z.p * (1 - z.p)).mean() / len(z)), b, se, z.p[hi].mean(), y[hi.to_numpy()].mean(), z.p[lo].mean(), y[lo.to_numpy()].mean()))
