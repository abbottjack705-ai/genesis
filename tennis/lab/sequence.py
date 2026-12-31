"""Family I of LAB_RULES.md: a neural network that reads the last 24 matches of both players one by one and corrects the price. Swapping the players gives the exact opposite.
Taught on what the price left over: who won, and (a richer lesson) the share of games against what the price said.   usage: sequence.py K|O [seed ...]"""
import sys
import time

import numpy as np
import pandas as pd
import torch
import torch.nn as nn

import bench
import history as h
from history import L, S, OUT

torch.set_num_threads(4)
B = 24


def lists(t):
    """for every row: the rows of that player's last B matches on earlier days, newest first (-1: none)"""
    o = np.lexsort((np.arange(2 * t.n), t.day, t.p))
    p, d = t.p[o], t.day[o]
    pos = np.arange(len(o))
    first = np.r_[True, (p[1:] != p[:-1]) | (d[1:] != d[:-1])]
    start = np.maximum.accumulate(np.where(first, pos, 0))                              # first row of this player and day
    begin = np.maximum.accumulate(np.where(np.r_[True, p[1:] != p[:-1]], pos, 0))
    out = np.full((2 * t.n, B), -1, np.int32)
    for k in range(B):
        j = start - 1 - k
        out[o, k] = np.where(j >= begin, o[np.maximum(j, 0)], -1)
    return out


def table(t):
    """what each past match looks like to the player who played it"""
    g = t.g + t.ga
    share = np.where(g > 0, t.g / np.maximum(g, 1) - .5, 0)
    c, o = np.nan_to_num(L(np.clip(t.close, .02, .98))), np.nan_to_num(L(np.clip(t.open, .02, .98)))
    has = np.isfinite(t.close).astype(float)
    sv, rt = t.two('w_svpt', 'l_svpt'), t.two('l_svpt', 'w_svpt')
    won, owon = t.two('w_1stWon', 'l_1stWon') + t.two('w_2ndWon', 'l_2ndWon'), t.two('l_1stWon', 'w_1stWon') + t.two('l_2ndWon', 'w_2ndWon')
    ok = (sv > 20) & (rt > 20)
    x = [t.win - .5, share * 4, share * 4 * (g > 0) - has * np.tanh(c * .35), (t.win - S(c)) * has, c / 2, (c - o) * has * 2, has, g / 30, (t.st + t.sa >= 3) - .5, (~t.done).astype(float), t.lev / 3 - .7, np.where(ok, (won / np.maximum(sv, 1) - .6) * 6, 0), np.where(ok, (.4 - owon / np.maximum(rt, 1)) * -6 + 0, 0), ok.astype(float), (t.tb - t.tba)]
    x += [(t.surf == s).astype(float) for s in range(4)]
    return np.stack([np.asarray(v, np.float32) for v in x], 1)


class Net(nn.Module):
    def __init__(m, k, c, d=40):
        super().__init__()
        m.up = nn.Sequential(nn.Linear(k, d), nn.GELU(), nn.Dropout(.1))
        m.gru = nn.GRU(d, d, batch_first=True)
        m.att = nn.Linear(d, 2)
        m.head = nn.Sequential(nn.Linear(d * 6 + c, 64), nn.GELU(), nn.Dropout(.3), nn.Linear(64, 2))

    def one(m, x, mask):
        z = m.up(x) * mask[..., None]
        y, _ = m.gru(z.flip(1))
        y = y.flip(1)
        a = torch.softmax(m.att(y).masked_fill(~mask[..., None].bool(), -9.), 1)
        return torch.cat([y[:, 0], torch.einsum('bnk,bnd->bkd', a, y).flatten(1)], 1)

    def forward(m, a, ma, b, mb, c):
        u, v = m.one(a, ma), m.one(b, mb)
        return m.head(torch.cat([u, v, c], 1)) - m.head(torch.cat([v, u, c], 1))


def main(which, seeds, exam=False):
    f = bench.base(2026 if exam else 2024)
    t = h.Long(first='2019-01-01', last='2026-12-31' if exam else '2024-12-31')
    years = (2025, 2025.5, 2026, 2026.5) if exam else bench.YEARS[which]
    X, Q = table(t), lists(t)
    ix = pd.Series(np.arange(t.n), index=t.d.id).reindex(f.id).to_numpy().astype(int)
    def side(i):
        r = Q[i]
        ok = r >= 0
        ago = np.where(ok, t.day[i][:, None] - t.day[np.maximum(r, 0)], 0)
        same = lambda v: (v[np.maximum(r, 0)] == v[i][:, None]) * ok
        e = np.stack([np.log1p(ago) / 3, np.exp(-ago / 5), np.exp(-ago / 40), same(t.surf), same(t.event), same(t.city), same(t.q)], 2).astype(np.float32)
        return torch.from_numpy(np.concatenate([X[np.maximum(r, 0)] * ok[..., None], e * ok[..., None]], 2)), torch.from_numpy(ok.astype(np.float32))
    y, yr, col = f.y.to_numpy(), f.yr.to_numpy(), 'lc' if which == 'K' else 'lo'
    g = (t.g + t.ga)[ix]
    sh = t.g[ix] / np.maximum(g, 1)
    al = np.arange(len(f))
    A, MA = side(ix)
    Bx, MB = side(ix + t.n)
    grp = f.grp.to_numpy()
    ctx = torch.from_numpy(np.c_[np.eye(6)[grp], np.eye(4)[t.surf[ix]], np.abs(f[col].to_numpy())[:, None] / 2].astype(np.float32))
    def teach(tr, te, seed):
        torch.manual_seed(seed); np.random.seed(seed)
        o1, o2 = bench.level(f, tr, te, col)
        pc = np.polyfit(S(o1), sh[tr], 3)
        off = np.zeros(len(f), np.float32); off[tr] = o1
        res = np.zeros(len(f), np.float32); res[tr] = (sh[tr] - np.polyval(pc, S(o1))) * 8
        mv = np.clip(f.lc.to_numpy() - f.lo.to_numpy(), -.8, .8).astype(np.float32) * 3
        off, res, mv, Y = (torch.from_numpy(np.asarray(v, np.float32)) for v in (off, res, mv, y))
        m = Net(A.shape[2], ctx.shape[1])
        E, bs = 3, 512
        opt = torch.optim.AdamW(m.parameters(), 2e-3, weight_decay=.05)
        sch = torch.optim.lr_scheduler.OneCycleLR(opt, 4e-3, total_steps=E * (len(tr) // bs + 1))
        for _ in range(E):
            m.train()
            for i in np.array_split(np.random.permutation(tr), len(tr) // bs + 1):
                z = m(A[i], MA[i], Bx[i], MB[i], ctx[i])
                q = nn.functional.binary_cross_entropy_with_logits(off[i] + z[:, 0], Y[i]) + .15 * ((z[:, 1] - res[i]) ** 2).mean() + .02 * (z[:, 0] ** 2).mean()
                if which == 'O':
                    q = q + .15 * ((z[:, 0] * 3 - mv[i]) ** 2).mean()
                opt.zero_grad(); q.backward(); nn.utils.clip_grad_norm_(m.parameters(), 1.); opt.step(); sch.step()
        m.eval()
        with torch.no_grad():
            z = torch.cat([m(A[i], MA[i], Bx[i], MB[i], ctx[i]) for i in np.array_split(te, len(te) // 4096 + 1)]).numpy()
        # both lessons on one scale: the winner's leftover, and the games leftover turned into log-odds
        return z[:, 0] + .5 * z[:, 1] / 8 * 7, o2
    c, w, b0 = (np.full(len(f), np.nan) for _ in range(3))
    for Y in years:
        s = time.time()
        tr, te = np.flatnonzero(yr < Y), np.flatnonzero(yr == Y)
        r = [teach(tr, te, k) for k in seeds]
        c[te], b0[te] = np.mean([q[0] for q in r], 0), r[0][1]
        done = np.isfinite(w)
        w[te] = .5
        if done.any() and not exam:
            p = S(b0[done]); q = c[done]
            w[te] = np.clip((q * (y[done] - p)).sum() / ((q * q * p * (1 - p)).sum() + 40 * np.mean(q * q)), 0, 1)
        print(Y, '%.0f s' % (time.time() - s), flush=True)
    np.savez_compressed(OUT / ('lab_%s_%s_I.npz' % ('x' if exam else 'c', which)), id=f.id.to_numpy(), c=c, w=w, b0=b0)
    if exam:
        return                                                                          # nothing is scored here
    import json
    r = dict(family='I', price=which, mode='', **bench.judge(f, c, w, b0, which))
    print(json.dumps(r))
    open(OUT / 'lab_log.jsonl', 'a').write(json.dumps(r) + '\n')


if __name__ == '__main__':
    main(sys.argv[1], [int(s) for s in sys.argv[2:] if s != 'exam'] or [0, 1], 'exam' in sys.argv)
