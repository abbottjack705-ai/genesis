"""The GAP rule on past Kalshi prices. gap4.py count: how many bets there are, no result read. gap4.py score: the marks in GAP_RULES.md."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(0, str(Path(__file__).parent))
import data
from gap3 import OFF, load, q
from model import L, boot
j = OFF.index(-10) + 1; R = load(); i = [r[0] for r in R]; z = q.loc[i].copy(); z['bid'], z['ask'] = np.array([r[j] for r in R]).T; z['grp'] = z.level.map({'itf': 'itf', 'chall': 'chall'}).fillna('main'); z = z[(z.bid > 0) & (z.ask > 0) & (z.ask < 1)]
st = pd.read_parquet(data.OUT / 'matches_2026.parquet', columns=['id', 'status']).set_index('id').status.reindex(z.index); z = z[st != 'wo']; z['week'] = z.when.dt.strftime('%G%V'); fee = lambda p: p + .07 * p * (1 - p)
for s, pay, pin in (('yes', z.ask, z.pin), ('no', 1 - z.bid, 1 - z.pin)): z['o_' + s] = 1 / fee(pay); z['e_' + s] = pin * z['o_' + s] - 1
z['side'] = np.where(z.e_yes >= z.e_no, 'yes', 'no'); z['edge'] = np.maximum(z.e_yes, z.e_no); z['odds'] = np.where(z.side == 'yes', z.o_yes, z.o_no); z['bet'] = z.edge.between(.02, .15) & z.odds.between(1.2, 5)
print('matches %d by level %s; bets %d by level %s; middle edge of all matches %+.3f' % (len(z), z.grp.value_counts().to_dict(), z.bet.sum(), z[z.bet].grp.value_counts().to_dict(), z.edge.median()))
if sys.argv[1] == 'score':
    z['won'] = np.where(z.side == 'yes', z.yes == z.winner, z.yes != z.winner).astype(float); z['ret'] = z.won * z.odds - 1; z['y'] = (z.yes == z.winner).astype(float); b = z[z.bet]; mid = (z.bid + z.ask) / 2; ll = lambda p, y: -np.log(np.where(y == 1, p, 1 - p).clip(1e-6)); r = lambda v, w: '%+.4f [%+.4f %+.4f]' % boot(v, w)
    print('G1 money: %d bets, return %s, won %.1f%%, Pinnacle said %.1f%%, needed %.1f%%' % (len(b), r(b.ret, b.week), 100 * b.won.mean(), 100 * ((b.edge + 1) / b.odds).mean(), 100 * (1 / b.odds).mean()))
    print('G2 who is right, all %d: Pinnacle %.5f Kalshi %.5f, difference %s' % (len(z), ll(z.pin, z.y).mean(), ll(mid, z.y).mean(), r(ll(z.pin, z.y) - ll(mid, z.y), z.week)))
    calm = b[(L(b.pin) - L(b.pin0)).abs() < .1]; print('G3 price hardly moved: %d bets, return %s' % (len(calm), r(calm.ret, calm.week) if len(calm) > 5 else '-'))
    for n, v in [(g, b[b.grp == g]) for g in ('main', 'chall', 'itf')] + [('edge 2-4%', b[b.edge < .04]), ('edge 4%+', b[b.edge >= .04]), ('2025', b[b.when.dt.year == 2025]), ('2026', b[b.when.dt.year == 2026])]:
        if len(v) > 5: print('   %-10s %4d bets %s' % (n, len(v), r(v.ret, v.week)))
    X = np.c_[L(z.pin), L(mid)]; c = np.zeros(2)
    for _ in range(20): e = 1 / (1 + np.exp(-X @ c)); V = (X * (e * (1 - e)).to_numpy()[:, None] if hasattr(e, 'to_numpy') else X * (e * (1 - e))[:, None]).T @ X; c += np.linalg.solve(V, X.T @ (z.y.to_numpy() - np.asarray(e)))
    se = np.sqrt(np.diag(np.linalg.inv(V))); print('   weight the results give each: Pinnacle %.2f (%.2f), Kalshi %.2f (%.2f)' % (c[0], se[0], c[1], se[1]))
