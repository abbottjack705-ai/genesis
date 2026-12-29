"""Choose the rating settings on 2016-2020 (learning from 2009), before any season with prices. Results, margins and serve skill do not touch each other, so one run tries a setting for all three."""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data, ratings


def logfit(x, y):
    """log loss of a two-term logistic fit through zero"""
    x = np.atleast_2d(x.T).T; b = np.zeros(x.shape[1])
    for _ in range(15):
        p = 1 / (1 + np.exp(-x @ b)); b += np.linalg.solve(x.T @ (x * (p * (1 - p))[:, None]) + 1e-9 * np.eye(len(b)), x.T @ (y - p))
    p = np.clip(1 / (1 + np.exp(-x @ b)), 1e-6, 1 - 1e-6); return -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))


def one(par):
    d = pd.read_parquet(data.OUT / 'tune.parquet'); f = ratings.run(d, par); f = f[(f.day >= '2016-01-01') & (f.status == 'done')]
    y = f.win.to_numpy(float); q = f[f.level.ne('itf')]; yq = q.win.to_numpy(float); out = {}
    out['elo'] = logfit(np.c_[f.elo1 - f.elo2, f.eloS1 - f.eloS2] / 200, y); out['g'] = logfit(np.c_[f.gr1 - f.gr2, f.gS1 - f.gS2] * 20, y)
    s = f[(f.n1sv > 0) & (f.nst1 >= 5) & (f.nst2 >= 5)]; ev = s.evs + s.curs
    e1, e2 = s.w1sv / s.n1sv - (s.base + ev + s.sv1 - s.rt2), s.w2sv / s.n2sv - (s.base + ev + s.sv2 - s.rt1)
    out['serve'] = float(np.sqrt((e1 ** 2).mean() / 2 + (e2 ** 2).mean() / 2)); out['serve_sum'] = float(np.sqrt(((e1 + e2) ** 2).mean())); out['serve_win'] = logfit(((s.sv1 + s.rt1 - s.sv2 - s.rt2) * 20).to_numpy()[:, None], s.win.to_numpy(float))
    return par, out


if __name__ == '__main__':
    d = data.matches(2024); d = d[(d.day >= '2009-01-01') & (d.day < '2021-01-01')]; d.to_parquet(data.OUT / 'tune.parquet')
    B = ratings.P; T = [{}]
    E = [dict(elo_k=200.), dict(elo_k=300.), dict(elo_pow=.3), dict(elo_pow=.5), dict(elo_s=.3), dict(elo_s=.8), dict(elo_k=160., elo_pow=.3), dict(elo_k=350., elo_pow=.5), {}, {}, {}, {}]
    G = [dict(g_noise=.008), dict(g_noise=.018), dict(g_q=2e-6), dict(g_q=1.2e-5), dict(g_qs=3e-7), dict(g_qs=3e-6), dict(g_p0=.0025), dict(g_p0=.007), dict(g_ps0=.0005), dict(g_ps0=.002), dict(g_noise=.0125, g_q=2.5e-5), dict(g_noise=.018, g_q=1.2e-5)]
    S = [dict(sv_tau=.001), dict(sv_tau=.0035), dict(sv_q=5e-7), dict(sv_q=3e-6), dict(sv_qs=1e-7), dict(sv_qs=1e-6), dict(sv_p0=.0007), dict(sv_p0=.002), dict(sv_ps0=.00015), dict(sv_ps0=.0006), dict(ev_k=1000.), dict(ev_k=6000., cur_k=5000.)]
    T += [{**a, **b, **c} for a, b, c in zip(E, G, S)]
    if sys.argv[1:] == ['second']:
        c = dict(elo_k=300., elo_pow=.3, elo_s=.8, g_noise=.018, g_q=1.2e-5, g_qs=3e-6, g_p0=.0025, g_ps0=.0005, sv_tau=.0035, sv_q=5e-7, sv_qs=1e-7, sv_ps0=.00015)
        T = [c, {**c, 'elo_k': 240., 'g_noise': .024, 'sv_q': 7e-7}, {**c, 'elo_s': 1.2, 'g_qs': 1.5e-6, 'sv_tau': .005}, {**c, 'elo_pow': .2, 'elo_k': 200., 'g_q': 1.8e-5, 'g_noise': .024, 'sv_ps0': .0001, 'sv_qs': 2e-7}, {**c, 'elo_pow': .25, 'g_p0': .004, 'cur_k': 4000., 'ev_k': 5000.}, {**c, 'elo_k': 400., 'elo_pow': .4, 'g_ps0': .001, 'sv_q': 3e-7}]
    with ProcessPoolExecutor(3) as ex:
        for par, o in ex.map(one, T): print({k: round(v, 5) for k, v in o.items()}, par, flush=True)
