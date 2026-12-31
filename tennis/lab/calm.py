"""is the gain only prices that were recorded wrongly? development years. usage: calm.py K NAME"""
import sys
import numpy as np, pandas as pd
import bench
from history import S, L, OUT
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[1]))
from model import boot
which, name = sys.argv[1:3]
f = bench.base(); z = np.load(OUT / ('lab_c_%s_%s.npz' % (which, name))); c, w = z['c'], z['w']; ref = f.lc.to_numpy() if which == 'K' else f.final.to_numpy()
k = np.isfinite(c) & np.isfinite(ref); f, c, w, ref = f[k].reset_index(drop=True), c[k], w[k], ref[k]; y = f.y.to_numpy(); wk = f.week.to_numpy()
q = S(ref + w * c); ll = lambda p: -np.where(y == 1, np.log(p), np.log(1 - p)); g = ll(S(ref)) - ll(q); mv = np.abs(f.lc - f.lo).to_numpy(); far = np.abs(f.sport.to_numpy() - ref); cut = (1 / f.o1_close + 1 / f.o2_close - 1).to_numpy()
o = np.where(w * c > 0, f.o1_close, f.o2_close); won = np.where(w * c > 0, y, 1 - y); p = np.where(w * c > 0, q, 1 - q); edge = p * o - 1; ret = o * won - 1; bet = (edge > 0) & (o > 1.2) & (o < 5)
for n, m in (('all', y >= 0), ('price moved under .4', mv < .4), ('moved under .15', mv < .15), ('our no-price view within .5 of the price', far < .5), ('within .25', far < .25), ('correction in the middle 80%', np.abs(c) < np.quantile(np.abs(c), .8)), ('middle 50%', np.abs(c) < np.quantile(np.abs(c), .5)), ('biggest 10%', np.abs(c) > np.quantile(np.abs(c), .9)), ('cut under 4%', cut < .04), ('cut 4-6%', (cut >= .04) & (cut < .06)), ('cut over 6%', cut >= .06)):
    r = c[m]; pp = S(ref[m]); d = pd.DataFrame({'a': r * (y[m] - pp), 'b': r * r * pp * (1 - pp), 'g': wk[m]}).groupby('g')[['a', 'b']].sum(); b = d.a.sum() / d.b.sum(); se = np.sqrt(((d.a - b * d.b) ** 2).sum()) / d.b.sum()
    t = m & bet
    print('%-42s n %6d weight %+.2f z %+.1f gain %+.1f [%+.1f %+.1f] | bets %5d return %+.1f%% [%+.1f %+.1f]' % (n, m.sum(), b, b / se, *(1e4 * v for v in boot(g[m], wk[m])), t.sum(), *(100 * v for v in boot(ret[t], wk[t]))))
