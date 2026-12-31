"""Learns the model of rule LATE once, on every priced match from 2021 to December 2026, and writes it to late/model.json with its fingerprint. usage: late_train.py"""
import hashlib, json, pickle, time
import lightgbm as lgb
import numpy as np
import bench
from history import OUT, S

f = bench.base(2026)
X, sg, cols = bench.matrix(f, 'PR', '_all')
X = X.astype(np.float32)
y, tr = f.y.to_numpy(), np.arange(len(f))
off, _ = bench.level(f, tr, tr[:1], 'lc')
odd = np.flatnonzero(sg < 0)
Z = np.nan_to_num(X[:, odd])
sd = Z.std(0) + 1e-9
b = bench.newton(Z / sd, y, off, bench.RIDGE)
m = lgb.train(bench.T, lgb.Dataset(np.r_[X, X * sg], np.r_[y, 1 - y], init_score=np.r_[off, -off]), bench.ROUNDS)
c = .5 * (Z / sd) @ b + .5 * (m.predict(X, raw_score=True) - m.predict(X * sg, raw_score=True)) / 2
same = bench.learn(X, y, off, sg)(X[:5000])
assert np.allclose(same, c[:5000], atol=1e-9)                                            # the very function of the bench
const = {k: ({str(int(g)): float(z) for g, z in v.items()} if hasattr(v, 'items') else np.atleast_1d(v).tolist()) for k, v in pickle.loads((OUT / 'late_const.pkl').read_bytes()).items()}
o = dict(name='LIVE', learned=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), matches=len(f), first=str(f.day.min().date()), last=str(f.day.max().date()), size=round(float(c.std()), 4), cols=cols, sign=sg.tolist(), sd=sd.tolist(), b=b.tolist(), const=const, trees=m.model_to_string())
o['sha256'] = hashlib.sha256(json.dumps(o, sort_keys=True).encode()).hexdigest()
F = bench.data_here / 'late' / 'model.json'
F.write_text(json.dumps(o))
print(len(f), 'matches', f.day.min().date(), f.day.max().date(), 'size %.3f largest %.2f' % (c.std(), np.abs(c).max()), '%.0f KB' % (F.stat().st_size / 1024), o['sha256'][:12])
