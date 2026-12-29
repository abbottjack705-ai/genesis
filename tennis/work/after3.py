"""After the exam: is the mended spread honest? Taught on 2021-24, looked at on 2025-26 (a second and third look at those years, so a clue and not a pass)."""
import sys, time
from multiprocessing import Pool
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import brain, data, level, points, price, ratings
MK = [('set', 1, 1), ('set', 2, 1), ('score', 2, 0), ('score', 2, 1), ('sets', 'over', 2.5), ('sethcap', 1, 1.5), *[('total', 'over', x) for x in (18.5, 19.5, 20.5, 21.5, 22.5, 23.5, 24.5)], *[('hcap', 1, h) for h in (-5.5, -4.5, -2.5, 2.5, 4.5, 5.5)], ('player', 1, 'over', 9.5), ('player', 1, 'over', 11.5), ('player', 1, 'over', 12.5), ('set1total', 'over', 8.5), ('set1total', 'over', 9.5), ('set1total', 'over', 10.5), ('set1hcap', 1, -2.5), ('set1hcap', 1, 1.5), ('nil', 'yes'), ('odd', 'odd')]


def one(z):
    p, s, sd, sets = z; B = price.Book(p, s, sd); return [(B.chance(m)[0], price.settle(m, sets, 'done') == 1) for m in MK]


if __name__ == '__main__':
    t = time.time(); f = pd.read_parquet(data.OUT / 'exam_f.parquet') if (data.OUT / 'exam_f.parquet').exists() else None
    if f is None:
        d = data.matches(2026); f = ratings.run(d[d.day >= '2009-01-01'].reset_index(drop=True)); f = f[(f.day >= '2021-01-01') & (f.status == 'done') & (f.best_of == 3) & f.level.ne('team') & f.p_open.notna()].reset_index(drop=True); f.to_parquet(data.OUT / 'exam_f.parquet'); print('features %.0f s' % (time.time() - t), flush=True)
    late = f.day >= '2025-01-01'; f = pd.concat([f[~late].sample(50000, random_state=1), f[late].sample(16000, random_state=1)]).sort_values('day').reset_index(drop=True); p = np.where(f.p_close.notna(), f.p_close, f.p_open); LL = brain.table(f, p); tr = (f.day < '2025-01-01').to_numpy(); m = brain.Strength().fit(f[tr].reset_index(drop=True), p[tr], LL[tr]); s = m(f, p); te = np.flatnonzero(~tr & np.isfinite(LL).all(1)); print('starts', m.start); print('strengths %.0f s, exact score %.5f' % (time.time() - t, level.at(LL, s)[te].mean()), flush=True)
    for i in range(len(points.SUMS)): points.layer(i, 3, 7); points.winchance(i, 3, 7); price._first(i)
    jobs = [(p[i], s[i], brain.spread(f.tour[i], f.level[i]), [(x, y) if f.win[i] else (y, x) for x, y in f.sets[i]]) for i in te]
    with Pool(4) as P: R = np.array(P.map(one, jobs, 100), float)
    g = f.level[te].map(brain.rung).to_numpy(); tr2 = f.tour[te].to_numpy(); print('strength by tour and level', pd.Series(s[te]).groupby([tr2, g]).describe()[['count', 'mean', 'std', 'min', 'max']].round(3).to_string()); print(len(te), 'matches, %.0f s' % (time.time() - t))
    for j, mk in enumerate(MK):
        a, y = R[:, j, 0], R[:, j, 1]; x = np.log(a / (1 - a)); lo, hi = a < np.quantile(a, .25), a > np.quantile(a, .75)
        print('%-26s said %.3f was %.3f gap %+.3f | main %+.3f chall %+.3f itf %+.3f | low quarter %+.3f high quarter %+.3f' % (mk, a.mean(), y.mean(), (y - a).mean(), *((y - a)[g == q].mean() for q in ('main', 'chall', 'itf')), (y - a)[lo].mean(), (y - a)[hi].mean()) + (' || men main %+.3f chall %+.3f | women main %+.3f chall %+.3f' % tuple((y - a)[(g == q) & (tr2 == u)].mean() for u in ('atp', 'wta') for q in ('main', 'chall'))))
