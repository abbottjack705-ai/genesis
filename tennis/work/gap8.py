"""Our own winner view (resting on Pinnacle's first price) against Kalshi's price, marks K, M and C of BACKTEST_RULES.md, on the draw of the main GAP test. gap8.py open|shut"""
import io, sys, contextlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); part = sys.argv[1]; sys.argv = ['gap4.py', 'count']
with contextlib.redirect_stdout(io.StringIO()):
    from gap4 import *
from model import S
q0 = {k: v for k, v in {'main': 3600, 'chall': 900, 'itf': 900}.items()}; import gap1
P = pd.read_parquet(gap1.OUT / 'pairs_itf.parquet'); draw = pd.concat([P[P.grp == g].head(n) for g, n in q0.items()]).id      # the draw as it was when the main test stopped
f = pd.read_parquet(data.OUT / 'exam_real_as_dated.parquet', columns=['id', 'win', 'p_open', 'final']).set_index('id'); m = pd.read_parquet(data.OUT / 'matches_2026.parquet', columns=['id', 'w_name']).drop_duplicates('id').set_index('id')
v = z[z.index.isin(f.index) & z.index.isin(draw)].copy(); g = f.reindex(v.index); v = v[g.final.notna()]; g = g.loc[v.index]; one = ((v.yes == v.winner) == (g.win == 1)).to_numpy()      # is Kalshi's "yes" our player 1?
v['ours'] = np.where(one, S(g.final), 1 - S(g.final)); v['y'] = (v.yes == v.winner).astype(float); v = v[(v.when < '2026-09-01') if part == 'open' else (v.when >= '2026-09-01')]; mid = (v.bid + v.ask) / 2; v = v[mid.between(.02, .98)]; mid = mid[v.index]
e1, e0 = v.ours * v.o_yes - 1, (1 - v.ours) * v.o_no - 1; e1, e0 = e1.where(v.o_yes.between(1.2, 5) & e1.between(.02, .15)), e0.where(v.o_no.between(1.2, 5) & e0.between(.02, .15)); s = e1.fillna(-1) >= e0.fillna(-1); k = e1.notna() | e0.notna(); b = v[k].assign(ret=(np.where(s, v.y * v.o_yes, (1 - v.y) * v.o_no) - 1)[k], won=np.where(s, v.y, 1 - v.y)[k], o=np.where(s, v.o_yes, v.o_no)[k])
ll = lambda p, y: -np.log(np.where(y == 1, p, 1 - p).clip(1e-4)); t = lambda x, w, a: (lambda c: tuple(np.quantile((lambda u: u[:, 0] / u[:, 1])(c[np.random.default_rng(4).integers(0, len(c), (4000, len(c)))].sum(1)), a)))(pd.DataFrame({'v': np.asarray(x, float), 'g': np.asarray(w)}).groupby('g').v.agg(['sum', 'size']).to_numpy(float))
print(part, len(v), 'matches', v.grp.value_counts().to_dict(), '| log loss Kalshi %.5f ours %.5f' % (ll(mid, v.y).mean(), ll(v.ours, v.y).mean())); d = ll(v.ours, v.y) - ll(mid, v.y); print('K %+.4f [%+.4f %+.4f]' % (d.mean(), *t(d, v.week, [.025, .975])))
print('M %d bets, return %+.1f%%, 99%% range [%+.1f %+.1f], won %.1f%% needed %.1f%%' % (len(b), 100 * b.ret.mean(), *(100 * x for x in t(b.ret, b.week, [.005, .995])), 100 * b.won.mean(), 100 * (1 / b.o).mean())); c = b.when.median(); print('C halves %+.1f%% and %+.1f%%' % (100 * b.ret[b.when < c].mean(), 100 * b.ret[b.when >= c].mean()))
