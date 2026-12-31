"""Doubles: the exam of DOUBLES_RULES.md. October to December 2026, one look. Refuses to run twice."""
import sys, time
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent)); import dbl4 as D, dbl5 as E
OUT = Path(__file__).resolve().parents[1] / 'results' / 'backtest' / 'kalshi_doubles.txt'
if OUT.exists(): raise SystemExit('already read once: ' + str(OUT))
s = time.time(); w, X = D.table(exam=True); G = D.graph(w); z = D.walk(w, D.design(w, X, split=False), G, ridge=40.)[0]; out = []
def say(*a): out.append(' '.join(map(str, a))); print(out[-1], flush=True)
new = (w.closed >= D.CUT).to_numpy(); y = w.y.to_numpy(); t = w.closed.to_numpy().astype('datetime64[s]').astype('int64') / 3600; rng = np.random.default_rng(3)
say('Doubles at Kalshi, October to December 2026, read once on 31 December 2026 by DOUBLES_RULES.md. %d matches with a result' % new.sum()); ok = new & np.isfinite(z); say('the forecast alone: log loss %.4f on %d, right %.1f%%' % (D.ll(y[ok], D.sg(np.clip(z[ok], -5, 5))).mean(), ok.sum(), 100 * ((z > 0) == (y > .5))[ok].mean()))
for H in (3, 6, 10):
    b, a, v, have = E.prices(w, H); q = (a + b) / 2; tight = a - b <= .1000001; g = new & tight & np.isfinite(q + z); c, se = E.logit(np.c_[D.lg(q[g]), z[g] - D.lg(q[g])], y[g]); p = E.stack(np.where(tight, q, np.nan), y, z, t, D.CUT.timestamp() / 3600); k = np.isfinite(p) & g
    r, _ = E.money(np.where(new, p, np.nan), b, a, y, 0.); lo, hi = E.ci(r)
    say(('D1, D2' if H == 3 else 'information') + ': price %d hours before the close, %d matches with a firm price | log loss price %.4f ours %.4f mixed %.4f (price on the same %.4f) | weight of ours %+.2f (%.2f) z %.2f | %d bets %+.1f%% [%+.1f %+.1f]' % (H, g.sum(), D.ll(y[g], q[g]).mean(), D.ll(y[g], D.sg(np.clip(z[g], -5, 5))).mean(), D.ll(y[k], p[k]).mean(), D.ll(y[k], q[k]).mean(), c[1], se[1], c[1] / se[1], len(r), 100 * r.mean() if len(r) else 0, 100 * lo, 100 * hi))
    if H == 3:
        d1, d2 = c[1] / se[1] > 2.326, len(r) >= 400 and lo > 0
        for n in D.SER:
            i = g & (w.series == n).to_numpy(); c2, s2 = E.logit(np.c_[D.lg(q[i]), z[i] - D.lg(q[i])], y[i]); say('   %-24s %4d matches, weight %+.2f (%.2f) z %.1f' % (n, i.sum(), c2[1], s2[1], c2[1] / s2[1]))
        i = np.flatnonzero(g); zs = z.copy(); zs[i] = z[rng.permutation(i)]; c3, s3 = E.logit(np.c_[D.lg(q[i]), zs[i] - D.lg(q[i])], y[i]); d3 = abs(c3[1] / s3[1]) < 2; say('D3 guard, forecasts shuffled: weight %+.2f z %.1f' % (c3[1], c3[1] / s3[1]))
say('D1 knows something the price does not: %s | D2 money: %s | D3 guard: %s' % tuple('HOLDS' if x else 'fails' for x in (d1, d2, d3))); OUT.write_text('\n'.join(out) + '\n'); print('%.0f s' % (time.time() - s))
