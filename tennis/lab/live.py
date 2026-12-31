"""The facts of rule LATE (LATE_RULES.md): families A, B, C, D and F as the owner's computer can know them before a match, computed by the same code for learning and for live use.
What differs from the lab's: hand, height and birth are the player's own, not this match's file row; the rank is the last one seen before the day; how a player entered, the hour and the
two facts that need every opponent's own history are left out."""
import numpy as np
import pandas as pd

import families
import history as h

nan = np.nan
OUT_OF = {'C': ['hour'], 'D': ['vserve', 'vreturn'], 'F': ['Q', 'WC', 'LL', 'climb']}
SIDES = ('winner_', 'w'), ('loser_', 'l')
STATS = ('ace', 'df', 'svpt', '1stIn', '1stWon', '2ndWon', 'bpSaved', 'bpFaced')
KEEP = ['id', 'day', 'when', 'tour', 'level', 'event', 'surface', 'best_of', 'status', 'w', 'l', 'w_name', 'l_name', 'sets', 'w_open', 'l_open', 'w_close', 'l_close', 'winner_hand', 'loser_hand', 'winner_ht', 'loser_ht',
        'winner_age', 'loser_age', 'winner_rank', 'loser_rank', *(s + k for s in ('w_', 'l_') for k in STATS)]


def people(d):
    """one row a player: hand (1 left, 0 right), height, day of birth"""
    x = pd.concat([pd.DataFrame({'p': d[s], 'hand': d[a + 'hand'].map({'L': 1., 'R': 0.}).astype(float), 'ht': pd.to_numeric(d[a + 'ht'], errors='coerce'), 'born': (d.day - pd.Timestamp(0)).dt.days - 365.25 * pd.to_numeric(d[a + 'age'], errors='coerce')}) for a, s in SIDES])
    return known(x)


def known(x):
    x['ht'] = x.ht.where(x.ht.between(140, 230))
    return x.groupby('p').median().dropna(how='all')


def dress(d, who):
    """every match gets what is known of its two players, whatever file it came from"""
    d = d.copy()
    day = (d.day - pd.Timestamp(0)).dt.days
    for a, s in SIDES:
        z = who.reindex(d[s])
        d[a + 'hand'], d[a + 'ht'], d[a + 'age'] = np.where(z.hand == 1, 'L', np.where(z.hand == 0, 'R', None)), z.ht.to_numpy(float), (day.to_numpy() - z.born.to_numpy(float)) / 365.25
        d[a + 'entry'] = None                                                          # not known before the match: its facts are left out
    return d


def last_rank(t, within=90):
    """each player's last rank seen on an earlier day, not older than `within` days"""
    rk = t.two('winner_rank', 'loser_rank')
    z = pd.DataFrame({'p': t.p, 'day': t.day, 'rk': np.where(rk > 0, rk, nan)}).assign(row=np.arange(2 * t.n))
    seen = z.dropna().groupby(['p', 'day']).rk.last().reset_index().sort_values('day')
    m = pd.merge_asof(z.sort_values('day', kind='stable'), seen.rename(columns={'rk': 'was'}), on='day', by='p', allow_exact_matches=False, tolerance=within).sort_values('row')
    return m.was.to_numpy(float), rk


NOT_S = ('d_rank', 'd_age', 'lo_age', 'hi_age', 'd_ht', 'd_left', 's_lo_age', 's_hi_age', 's_code', 'code')     # taken from the match's own file row, or a guess before it: P has its own


def sport(f):
    """family S as it can be known live. f: the ratings' numbers for a match, from brain.features() on the PC"""
    import model
    x = model.design(f)
    x = x[[c for c in x.columns if not model.is_price(c)]].rename(columns=lambda c: c if c.startswith('d_') else 'd_h2h' if c == 'h2h' else 's_' + c)
    return x.drop(columns=[c for c in NOT_S if c in x]).add_suffix('_S')


def facts(t, rows):
    """one table, columns d_<fact>_<family> and s_<fact>_<family>, for the matches `rows` (a mask over t.d)"""
    o = {}
    for fam in 'ABCDF':
        x = getattr(families, fam)(t)
        for n in OUT_OF.get(fam, ()):
            x.pop(n)
        if fam == 'F':
            was, rk = last_rank(t)
            lr = np.where(rk > 0, np.log(np.clip(rk, 1, 2500)), nan)
            ok = np.isfinite(was + np.r_[was[t.n:], was[:t.n]]) & (t.before(np.where(np.isfinite(lr), 1., nan), 200)[1] > 1)
            both = np.isfinite(was + np.r_[was[t.n:], was[:t.n]])
            x['rank'] = t.pair(np.where(both, np.log(np.clip(was, 1, 2500)), nan))
            x['climb'] = t.pair(np.where(ok, t.mean(lr, 200, .01) - np.log(np.clip(was, 1, 2500)), 0.))
        for n, v in x.items():
            if isinstance(v[0], str):
                o[{'same': 's_', 'signed': 'd_'}[v[0]] + n + '_' + fam] = np.asarray(v[1], float)[rows]
            else:
                a, b = (np.asarray(z, float)[rows] for z in v)
                o['d_%s_%s' % (n, fam)], o['s_%s_%s' % (n, fam)] = a - b, a + b
    return pd.DataFrame({'id': t.d.id.to_numpy()[rows], **{k: v.astype(np.float32) for k, v in o.items()}})


if __name__ == '__main__':                                     # the learning table: every priced match from 2021 on
    import pickle, time
    s = time.time()
    d = pd.read_parquet(h.OUT / 'matches_2026.parquet', columns=KEEP)
    who = people(d)
    t = h.Long(d=dress(d, who))
    k = np.isfinite(t.close[:t.n]) & np.isfinite(t.open[:t.n]) & t.done[:t.n] & (t.d.day >= '2021-01-01').to_numpy()
    x = facts(t, k)
    x.to_parquet(h.OUT / 'lab_P_all.parquet')
    x[t.d.day.to_numpy()[k] < np.datetime64('2025-01-01')].to_parquet(h.OUT / 'lab_P.parquet')
    f = pd.read_parquet(h.OUT / 'exam_f.parquet').drop_duplicates('id').reset_index(drop=True)
    r = sport(f).assign(id=f.id)[f.id.isin(x.id)]
    r.to_parquet(h.OUT / 'lab_R_all.parquet')
    r[f.day[r.index] < '2025-01-01'].to_parquet(h.OUT / 'lab_R.parquet')
    print('S as it can be known', r.shape)
    (h.OUT / 'late_const.pkl').write_bytes(pickle.dumps(t.const))
    print(x.shape, 'constants', list(t.const), '%.0f s' % (time.time() - s))
