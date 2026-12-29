"""After the exam: why are three-set matches said too often? Fits the day's spread by tour and level on 2021-24, then looks at 2025-26. usage: after2.py TOUR"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data, level, model, points, ratings
T = sys.argv[1]; f = pd.read_parquet(data.OUT / 'exam_real_as_dated.parquet', columns=['id']); r = pd.read_parquet(data.OUT / 'matches_2026.parquet', columns=['id', 'day', 'tour', 'level', 'best_of', 'status', 'sets', 'w_open', 'l_open', 'w_close', 'l_close', 'surface']); r = r[(r.day >= '2021-01-01') & (r.tour == T) & (r.best_of == 3) & (r.status == 'done') & r.w_open.notna() & (r.level != 'team')].reset_index(drop=True)
cl = np.where(r.w_close.notna(), ratings.fair2(r.w_close.fillna(2.), r.l_close.fillna(2.)), ratings.fair2(r.w_open, r.l_open)); one = (r.id % 2 == 0).to_numpy(); r['p'] = np.where(one, cl, 1 - cl); r['win'] = one.astype(int); r['grp'] = r.level.map({'itf': 'itf', 'chall': 'chall'}).fillna('main'); r['late'] = r.day >= '2025-01-01'
r = r.groupby(['grp', 'late'], group_keys=False).sample(frac=1, random_state=1).groupby(['grp', 'late']).head(9000).reset_index(drop=True); k, a, b = level.scores(r); three = np.array([len(z) == 3 for z in r.sets])
for sd in (.06, .08, .10, .12, .14):
    LL = level.likelihood(r, r.p, sd, 3); ok = k >= 0; mus = np.linspace(-.38, .38, 153); W = np.stack([points.bell(m, sd) for m in mus]); out = []
    for g in ('main', 'chall', 'itf'):
        for late in (False, True):
            z = ok & (r.grp == g).to_numpy() & (r.late == late).to_numpy(); i = LL[z].sum(0).argmax(); mu = np.interp(r.p[z], W @ points.winchance(i, 3, 7), mus); w = np.exp(-.5 * ((points.GRID[None] - mu[:, None]) / sd) ** 2); w /= w.sum(1, keepdims=True); T3 = points.layer(i, 3, 7)[0][:, [1, 3]].sum((1, 2, 3, 4)); out.append('%s %s: score %.4f three %.3f/%.3f' % (g, '25-26' if late else '21-24', LL[z][:, i].mean(), (w @ T3).mean(), three[z].mean()))
    print(T, 'sd %.2f' % sd, ' | '.join(out), flush=True)
