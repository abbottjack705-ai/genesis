"""What was known about both players before each match. Everything comes from earlier calendar days: matches of one day never inform each other.

For every player, with its own uncertainty: a results rating (Elo, overall and by surface), a games-margin rating, serve and return skill
adjusted for the opponent (share of serve points won), the strength the closing prices have implied, workload, rest, form against
expectation, late price moves, recent retirement, and head-to-head left over after ratings. For every event: how fast it plays.

run(d) returns one row per match, seen from player 1, who is chosen by a fixed coin and never by the result."""
import sys
import time

import numpy as np
import pandas as pd
from numba import njit
from numba.typed import Dict
from numba.core import types

SURF = {'hard': 0, 'indoor': 1, 'clay': 2, 'grass': 3}
LEV = {'itf': 0, 'chall': 1, 'team': 2, 'tour': 3, 'masters': 4, 'slam': 5}
# Settings chosen on matches before 2021 only (work/tune_ratings.py).
P = dict(elo_k=250., elo_pow=.30, elo_s=.8, g_noise=.018, g_q=1.2e-5, g_qs=3e-6, g_p0=.0040, g_ps0=.0005, sv_tau=.0035, sv_q=7e-7, sv_qs=2e-7, sv_p0=.0012, sv_ps0=.00015, ev_k=5000., cur_k=4000., mk_k=.12, mk_s=.05)
NAMES = ['elo', 'eloS', 'gr', 'gS', 'gv', 'sv', 'svv', 'rt', 'rtv', 'nst', 'mk', 'mkS', 'mkn', 'n', 'nS', 'gap', 'm3', 'm7', 'm14', 'm60', 'm365', 'gm3', 'gm7', 'mi3', 'form', 'formq', 'steam', 'ret', 'inev', 'swS', 'rank', 'age', 'ht', 'left']
SHARED = ['h2h', 'h2hn', 'evs', 'curs', 'base']


@njit(cache=True)
def _walk(day, tour, surf, lev, bo, ev, evy, a, b, win, done, ga, gb, played, na, wa, nb, wb, cl, op, minutes, ret, rk, ag, hts, lf, N, NE, NY, par, h_sum, h_n):
    M = len(day)
    out = np.full((M, 2, 34), np.nan, np.float32)
    sh = np.full((M, 5), np.nan, np.float32)
    ek, epw, es, gn, gq, gqs, gp0, gps0, tau, sq, sqs, sp0, sps0, evk, curk, mkk, mks = par
    start = np.array([-200., 0., 100., 200., 200., 200.])
    elo, eloS, n, nS = np.full(N, np.nan), np.zeros((N, 4)), np.zeros(N), np.zeros((N, 4))
    G, PG, Gs, PGs = np.zeros(N), np.full(N, gp0), np.zeros((N, 4)), np.full((N, 4), gps0)
    S, PS, Ss, PSs = np.zeros(N), np.full(N, sp0), np.zeros((N, 4)), np.full((N, 4), sps0)
    R, PR, Rs, PRs = np.zeros(N), np.full(N, sp0), np.zeros((N, 4)), np.full((N, 4), sps0)
    nst, mk, mkS, mkn, mknS = np.zeros(N), np.full(N, np.nan), np.zeros((N, 4)), np.zeros(N), np.zeros((N, 4))
    last, lastst, lastS, retd = np.full(N, -99999), np.full(N, -99999), np.full(N, -1), np.full(N, -99999)
    form, formq, steam = np.zeros(N), np.zeros(N), np.zeros(N)
    B = 48
    bd, bg, bm, be, bp = np.full((N, B), -99999), np.zeros((N, B)), np.zeros((N, B)), np.full((N, B), -1), np.zeros(N, np.int64)
    rank, age0, aged, hgt, left = np.full(N, np.nan), np.full(N, np.nan), np.zeros(N), np.full(N, np.nan), np.full(N, np.nan)
    base = np.zeros((2, 4)); bn = np.zeros((2, 4))
    base[0] = np.array([.632, .642, .610, .655]); base[1] = np.array([.560, .565, .545, .580])
    evS, evN, cuS, cuN = np.zeros(NE), np.zeros(NE), np.zeros(NY), np.zeros(NY)
    i = 0
    while i < M:
        j = i
        while j < M and day[j] == day[i]:
            j += 1
        D = day[i]
        for r in range(i, j):
            s, t = surf[r], tour[r]
            for side in range(2):
                p = a[r] if side == 0 else b[r]
                x = out[r, side]
                if np.isnan(elo[p]):
                    elo[p] = start[lev[r]]
                    G[p] = start[lev[r]] / 200. * .045
                    mk[p] = start[lev[r]] / 173.7
                # a fact on this match's own row counts only if it is known for both men: one-sided facts can hint at who won
                if not np.isnan(rk[r, 0] + rk[r, 1]): rank[p] = rk[r, side]
                if not np.isnan(ag[r, 0] + ag[r, 1]): age0[p], aged[p] = ag[r, side], D
                if not np.isnan(hts[r, 0] + hts[r, 1]): hgt[p] = hts[r, side]
                if not np.isnan(lf[r, 0] + lf[r, 1]): left[p] = lf[r, side]
                gapd = min(D - last[p], 400)
                x[0], x[1], x[2], x[3] = elo[p], eloS[p, s], G[p], Gs[p, s]
                x[4] = PG[p] + gq * gapd + PGs[p, s]
                gs = min(D - lastst[p], 1200)
                x[5], x[6], x[7], x[8], x[9] = S[p] + Ss[p, s], PS[p] + PSs[p, s] + sq * gs, R[p] + Rs[p, s], PR[p] + PRs[p, s] + sq * gs, nst[p]
                x[10], x[11], x[12] = mk[p], mkS[p, s], mkn[p]
                x[13], x[14], x[15] = n[p], nS[p, s], gapd
                c3 = c7 = c14 = c60 = c365 = g3 = g7 = m3 = inev = 0.
                for q in range(B):
                    ago = D - bd[p, q]
                    if ago <= 365:
                        c365 += 1
                        if ago <= 60: c60 += 1
                        if ago <= 14: c14 += 1
                        if ago <= 7:
                            c7 += 1; g7 += bg[p, q]
                        if ago <= 3:
                            c3 += 1; g3 += bg[p, q]; m3 += bm[p, q]
                        if be[p, q] == evy[r]: inev += 1
                x[16], x[17], x[18], x[19], x[20], x[21], x[22], x[23] = c3, c7, c14, c60, c365, g3, g7, m3
                x[24], x[25], x[26], x[27] = form[p], formq[p], steam[p], 1. if D - retd[p] <= 30 else 0.
                x[28], x[29] = inev, 1. if (lastS[p] >= 0 and lastS[p] != s) else 0.
                x[30], x[31], x[32], x[33] = rank[p], age0[p] + (D - aged[p]) / 365.25, hgt[p], left[p]
            p, q = a[r], b[r]
            key = min(p, q) * N + max(p, q)
            if key in h_n:
                sh[r, 0], sh[r, 1] = h_sum[key] * (1. if p < q else -1.), h_n[key]
            else:
                sh[r, 0], sh[r, 1] = 0., 0.
            sh[r, 2], sh[r, 3], sh[r, 4] = evS[ev[r]] / (evN[ev[r]] + evk), cuS[evy[r]] / (cuN[evy[r]] + curk), base[t, s]
        for r in range(i, j):
            s, t, p, q = surf[r], tour[r], a[r], b[r]
            if ret[r] == 1: retd[q if win[r] == 1 else p] = D
            if not played[r]: continue
            tot = ga[r] + gb[r]
            if done[r] and tot > 0:
                e = 1. / (1. + 10. ** ((elo[q] - elo[p]) / 400.))
                eS = 1. / (1. + 10. ** ((elo[q] + eloS[q, s] - elo[p] - eloS[p, s]) / 400.))
                share = max(ga[r], gb[r]) / tot * 1.6
                y = float(win[r])
                key = min(p, q) * N + max(p, q)
                add = (y - eS) * (1. if p < q else -1.)
                if key in h_n:
                    h_sum[key] += add; h_n[key] += 1.
                else:
                    h_sum[key] = add; h_n[key] = 1.
                for z, sg in ((p, 1.), (q, -1.)):
                    k = ek / (n[z] + 5.) ** epw
                    if D - last[z] > 90: k *= 1.35
                    elo[z] += sg * k * (y - e) * share
                    eloS[z, s] += sg * es * ek / (nS[z, s] + 8.) ** .5 * (y - eS) * share
                    formq[z] += .15 * (sg * (y - eS) - formq[z])
                # games margin: share of games against expectation
                for z in (p, q):
                    dd = min(D - last[z], 400)
                    PG[z] = min(PG[z] + gq * dd, gp0); PGs[z, s] = min(PGs[z, s] + gqs * dd, gps0)
                mu = .5 + G[p] + Gs[p, s] - G[q] - Gs[q, s]
                mu = min(max(mu, .08), .92)
                V = gn * 20. / tot + PG[p] + PGs[p, s] + PG[q] + PGs[q, s]
                err = ga[r] / tot - mu
                for z, sg in ((p, 1.), (q, -1.)):
                    k = PG[z] / V; G[z] += sg * k * err; PG[z] *= (1. - k)
                    k = PGs[z, s] / V; Gs[z, s] += sg * k * err; PGs[z, s] *= (1. - k)
            # serve points
            if na[r] > 0 and nb[r] > 0:
                eff = evS[ev[r]] / (evN[ev[r]] + evk) + cuS[evy[r]] / (cuN[evy[r]] + curk)
                resid = 0.
                for z in (p, q):
                    dd = min(D - lastst[z], 1200)
                    PS[z] = min(PS[z] + sq * dd, sp0); PSs[z, s] = min(PSs[z, s] + sqs * dd, sps0)
                    PR[z] = min(PR[z] + sq * dd, sp0); PRs[z, s] = min(PRs[z, s] + sqs * dd, sps0)
                    lastst[z] = D; nst[z] += 1
                for side in range(2):
                    x, y, m, w = (p, q, na[r], wa[r]) if side == 0 else (q, p, nb[r], wb[r])
                    mu = min(max(base[t, s] + eff + S[x] + Ss[x, s] - R[y] - Rs[y, s], .3), .9)
                    err = w / m - mu
                    V = mu * (1. - mu) / m + tau + PS[x] + PSs[x, s] + PR[y] + PRs[y, s]
                    k = PS[x] / V; S[x] += k * err; PS[x] *= (1. - k)
                    k = PSs[x, s] / V; Ss[x, s] += k * err; PSs[x, s] *= (1. - k)
                    k = PR[y] / V; R[y] -= k * err; PR[y] *= (1. - k)
                    k = PRs[y, s] / V; Rs[y, s] -= k * err; PRs[y, s] *= (1. - k)
                    resid += err * m
                    if lev[r] >= 3:
                        bn[t, s] += 1.; base[t, s] += max(1. / (bn[t, s] + 50.), 1. / 4000.) * err
                evS[ev[r]] += resid; evN[ev[r]] += na[r] + nb[r]
                cuS[evy[r]] += resid; cuN[evy[r]] += na[r] + nb[r]
            # the market's opinion
            c = cl[r] if not np.isnan(cl[r]) else op[r]
            if not np.isnan(c):
                L = np.log(c / (1. - c))
                gap = L - (mk[p] - mk[q]); gS = L - (mk[p] + mkS[p, s] - mk[q] - mkS[q, s])
                for z, sg in ((p, 1.), (q, -1.)):
                    mk[z] += sg * max(mkk, 1. / (mkn[z] + 2.)) * .5 * gap * (1.3 if mkn[z] < 10 else 1.)
                    mkS[z, s] += sg * max(mks, .5 / (mknS[z, s] + 4.)) * gS
                    mkn[z] += 1.; mknS[z, s] += 1.
                    if done[r]: form[z] += .1 * (sg * (win[r] - c) - form[z])
                    if not np.isnan(cl[r]) and not np.isnan(op[r]):
                        steam[z] += .12 * (sg * (L - np.log(op[r] / (1. - op[r]))) - steam[z])
            for side in range(2):
                z = p if side == 0 else q
                if not np.isnan(rk[r, side]): rank[z] = rk[r, side]
                if not np.isnan(ag[r, side]): age0[z], aged[z] = ag[r, side], D
                if not np.isnan(hts[r, side]): hgt[z] = hts[r, side]
                if not np.isnan(lf[r, side]): left[z] = lf[r, side]
            for z in (p, q):
                n[z] += 1.; nS[z, s] += 1.; last[z] = D; lastS[z] = s
                k = bp[z] % B
                bd[z, k], bg[z, k], bm[z, k], be[z, k] = D, tot, (minutes[r] if not np.isnan(minutes[r]) else 4.4 * tot), evy[r]
                bp[z] += 1
        i = j
    return out, sh


def fair2(a, b):
    """Player 1's chance with the bookmaker's cut removed (power method), for arrays."""
    a, b = 1 / np.asarray(a, float), 1 / np.asarray(b, float)
    lo, hi = np.full(a.shape, .5), np.full(a.shape, 3.)
    for _ in range(45):
        k = (lo + hi) / 2
        big = a ** k + b ** k > 1
        lo, hi = np.where(big, k, lo), np.where(big, hi, k)
    p, q = a ** k, b ** k
    return p / (p + q)


def coin(d):
    """True where the winner is player 1. Depends only on the two player numbers and the day."""
    lo, hi = np.minimum(d.w, d.l).to_numpy(), np.maximum(d.w, d.l).to_numpy()
    h = (np.abs(lo) * 1000003 + np.abs(hi) * 7919 + (d.day.to_numpy().astype('datetime64[D]').astype('int64')) * 31337) % 1000033
    return (h % 2 == 0) == (d.w.to_numpy() == lo)


def city(e):
    return e.fillna('?').str.split(' - ').str[-1].str.lower().str.replace(r'[^a-z ]', '', regex=True).str.strip()


def run(d, par=None):
    d = d.reset_index(drop=True)
    f = coin(d) if 'one' not in d else d.one.to_numpy()
    pick = lambda x, y: np.where(f, d[x], d[y])
    ids = pd.Index(pd.unique(pd.concat([d.w, d.l])))
    a, b = ids.get_indexer(pick('w', 'l').astype('int64')), ids.get_indexer(pick('l', 'w').astype('int64'))
    day = d.day.to_numpy().astype('datetime64[D]').astype('int64')
    games = np.array([(sum(x[0] for x in s), sum(x[1] for x in s)) for s in d.sets], float).reshape(-1, 2)
    ga, gb = np.where(f, games[:, 0], games[:, 1]), np.where(f, games[:, 1], games[:, 0])
    cityk = d.tour + '|' + city(d.event) + '|' + d.surface
    ev = pd.factorize(cityk)[0]
    evy = pd.factorize(cityk + '|' + d.level + '|' + (d.day - pd.to_timedelta(3, 'D')).dt.strftime('%G%V').where(d.level.ne('slam'), d.day.dt.year.astype(str)))[0]
    won = lambda s: (d[s + '_1stWon'] + d[s + '_2ndWon']).to_numpy(float)
    both = (d.w_svpt.notna() & d.l_svpt.notna()).to_numpy()
    z = lambda x: np.nan_to_num(np.where(both, x, 0.))
    na, nb = z(pick('w_svpt', 'l_svpt').astype(float)), z(pick('l_svpt', 'w_svpt').astype(float))
    wa, wb = z(np.where(f, won('w'), won('l'))), z(np.where(f, won('l'), won('w')))
    px = lambda k: fair2(pick('w_' + k, 'l_' + k).astype(float), pick('l_' + k, 'w_' + k).astype(float)) if 'w_' + k in d else np.full(len(d), np.nan)
    cl, op = px('close'), px('open')
    two = lambda w, l: np.c_[pick(w, l).astype(float), pick(l, w).astype(float)]
    hand = lambda c: d[c].map({'L': 1., 'R': 0.}).to_numpy(float)
    lf = np.c_[np.where(f, hand('winner_hand'), hand('loser_hand')), np.where(f, hand('loser_hand'), hand('winner_hand'))]
    par = tuple({**P, **(par or {})}.values())
    hs, hn = Dict.empty(types.int64, types.float64), Dict.empty(types.int64, types.float64)
    st = d.status.to_numpy()
    X, sh = _walk(day, (d.tour == 'wta').to_numpy('int64'), d.surface.map(SURF).to_numpy('int64'), d.level.map(LEV).to_numpy('int64'), d.best_of.to_numpy('int64'), ev, evy, a, b, f.astype('int64'), st == 'done', ga, gb,
                  (st == 'done') | (st == 'ret'), na, wa, nb, wb, cl, op, pd.to_numeric(d.minutes, errors='coerce').to_numpy(float), (st == 'ret').astype('int64'), two('winner_rank', 'loser_rank'), two('winner_age', 'loser_age'), two('winner_ht', 'loser_ht'), lf,
                  len(ids), ev.max() + 1, evy.max() + 1, par, hs, hn)
    o = pd.DataFrame(np.concatenate([X[:, 0], X[:, 1], sh], axis=1), columns=[k + '1' for k in NAMES] + [k + '2' for k in NAMES] + SHARED)
    o['win'], o['p_open'], o['p_close'] = f.astype('int8'), op, cl
    for k in ('open', 'close'):
        if 'w_' + k in d:
            o['o1_' + k], o['o2_' + k] = pick('w_' + k, 'l_' + k).astype(float), pick('l_' + k, 'w_' + k).astype(float)
    o['g1'], o['g2'], o['n1sv'], o['w1sv'], o['n2sv'], o['w2sv'] = ga, gb, na, wa, nb, wb
    return pd.concat([d[['id', 'when', 'day', 'timed', 'tour', 'level', 'code', 'surface', 'best_of', 'status', 'event', 'sets', 'w', 'l']], o], axis=1)


def late(d, days, since):
    """The hostile version: every match from `since` on is forecast knowing only results at least `days` extra days old.
    Each match is walked twice: once early as a question without an answer, once on its real day as a result."""
    d = d.reset_index(drop=True)
    d = d.assign(one=coin(d))
    g = d[(d.day >= since) & (d.status == 'done')].copy()
    g['status'], g['day'], g['id'] = 'wo', g.day - pd.to_timedelta(days, 'D'), g.id + 10 ** 9
    g[[c for c in g.columns if c in ('w_open', 'l_open', 'w_close', 'l_close') or c[:2] in ('w_', 'l_') and c not in ('w_name', 'l_name')]] = np.nan
    r = run(pd.concat([d, g], ignore_index=True).sort_values(['day', 'when', 'id'], kind='stable'))
    a, b = r[(r.id < 10 ** 9) & (r.day < since)], r[r.id > 10 ** 9].copy()
    b['id'] -= 10 ** 9
    real = r[r.id < 10 ** 9].set_index('id').loc[b.id]
    assert (real.win.to_numpy() == b.win.to_numpy()).all()
    for c in ('day', 'status', 'p_open', 'p_close', 'o1_open', 'o2_open', 'o1_close', 'o2_close'):
        b[c] = real[c].to_numpy()
    return pd.concat([a, b], ignore_index=True)


if __name__ == '__main__':
    import data
    last = int(sys.argv[1])
    t = time.time()
    x = run(data.matches(last))
    x.to_parquet(data.OUT / ('features_%d.parquet' % last))
    print(x.shape, 'player 1 wins %.4f' % x.win.mean(), '%.0f s' % (time.time() - t))
