"""the families as a team: the all-facts correction and the network's, each with the weight earned on earlier matches only"""
import numpy as np
import bench
from history import S, OUT


def stack(f, parts, which, years, start=(.6, .15)):
    """parts: out-of-season corrections. Before anything has been scored the weights are `start`"""
    y, yr, ref = f.y.to_numpy(), f.yr.to_numpy(), f['lc' if which == 'K' else 'final'].to_numpy()
    C, out, W = np.stack(parts, 1), np.full(len(f), np.nan), {}
    for Y in years:
        te = (yr == Y) & np.isfinite(C).all(1)
        tr = (yr < Y) & np.isfinite(C).all(1) & np.isfinite(ref)
        b = np.array(start, float)
        if tr.sum() > 15000:
            b = np.clip(bench.newton(C[tr] - 0., y[tr], ref[tr], 40.), 0, 1)
        out[te], W[Y] = C[te] @ b, b.round(2).tolist()
    return out, W


if __name__ == '__main__':
    import json, sys
    which = sys.argv[1]
    f = bench.base(); z = [np.load(OUT / ('lab_c_%s_%s.npz' % (which, n))) for n in ('ALL', 'I')]
    c, W = stack(f, [a['c'] for a in z], which, bench.YEARS[which])
    r = bench.judge(f, c, np.ones(len(f)), f.lc.to_numpy() if which == 'K' else f.lo.to_numpy(), which); print(W); print(json.dumps(dict(r, family='TEAM', price=which, mode='')))
    np.savez_compressed(OUT / ('lab_c_%s_TEAM.npz' % which), id=f.id.to_numpy(), c=c, w=np.ones(len(f)))
