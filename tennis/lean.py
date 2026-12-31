"""The same learning as brain.teach() and the same features as brain.features(), in a fraction of the memory, for a small computer that has
other work to do. Nothing in the locked exam files is changed: this feeds them one season at a time, keeps only the numbers the ratings
read, and does every heavy step in a process of its own, which gives all its memory back when it ends. work/same.py proves both roads
give the same forecasts.

    python lean.py teach        everything, step by step, each in its own low-priority process, only while enough memory is free"""
import hashlib
import inspect
import json
import os
import pickle
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

import keep

HERE = Path(__file__).resolve().parent
LATE_FROM = 2016                                                 # first season rule LATE reads
START, NEED = '2009-01-01', 1100                                 # first day learnt from; free megabytes wanted before a heavy step
HANDS = max(1, min(4, (os.cpu_count() or 2) // 2))              # half the processor: the other desks need the rest. The trees come out the same
FILES = ['day', 'tour', 'surf', 'lev', 'bo', 'ev', 'evy', 'a', 'b', 'win', 'done', 'ga', 'gb', 'played', 'na', 'wa', 'nb', 'wb', 'cl', 'op', 'minutes', 'ret', 'rk', 'ag', 'hts', 'lf']


def live():
    import data
    return data.STORE / 'live'


def free_mb():
    """memory other programs are not using"""
    if os.name == 'nt':
        import ctypes

        class M(ctypes.Structure):
            _fields_ = [('len', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in ('total', 'free', 'a', 'b', 'c', 'd', 'e')]
        m = M()
        m.len = ctypes.sizeof(M)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return m.free // 2 ** 20
    return int(next(x for x in open('/proc/meminfo') if x.startswith('MemAvailable')).split()[1]) // 1024


def step(*args, patience=0, need=NEED):
    """One heavy step in its own process, at low priority. patience: minutes to wait for memory before giving up."""
    end = time.time() + 60 * patience
    while free_mb() < need:
        if time.time() >= end:
            raise MemoryError('only %d MB free, %d wanted for %s: left for later' % (free_mb(), need, args[0]))
        time.sleep(20)
    low = dict(creationflags=0x4000 | 0x08000000) if os.name == 'nt' else dict(preexec_fn=lambda: os.nice(10))     # below normal, no window
    r = subprocess.run([sys.executable, '-X', 'utf8', str(HERE / 'lean.py'), *map(str, args)], cwd=HERE, capture_output=True, text=True, encoding='utf-8', timeout=3600, env=dict(os.environ, GENESIS_TENNIS_LIVE='1', OMP_WAIT_POLICY='PASSIVE'), **low)
    if r.returncode:
        raise RuntimeError('%s failed: %s' % (args[0], (r.stdout + r.stderr)[-1500:]))
    if r.stdout.strip():
        print(r.stdout.strip(), flush=True)


# ---------------------------------------------------------------- one season at a time
def slim(d):
    """only what the ratings read; ev and evy name the event and its week exactly as ratings.run() does"""
    import pandas as pd
    import ratings
    key = d.tour + '|' + ratings.city(d.event) + '|' + d.surface
    days = pd.Series(d.day.unique())
    week = dict(zip(days, (days - pd.to_timedelta(3, 'D')).dt.strftime('%G%V')))
    g = np.array([(sum(x[0] for x in s), sum(x[1] for x in s)) for s in d.sets], np.int16).reshape(-1, 2)
    num = lambda c, t=np.float32: pd.to_numeric(d[c], errors='coerce').to_numpy(float).astype(t) if c in d else np.full(len(d), np.nan, t)
    o = pd.DataFrame({'id': d.id.astype('int64'), 'when': d.when.astype('datetime64[us]'), 'day': d.day.to_numpy().astype('datetime64[D]').astype('int32'), 'tour': (d.tour == 'wta').astype('int8'), 'level': d.level.map(ratings.LEV).astype('int8'), 'surf': d.surface.map(ratings.SURF).astype('int8'),
                      'code': d.code.astype('int16'), 'bo': d.best_of.astype('int8'), 'status': d.status.map({'done': 0, 'ret': 1, 'wo': 2}).astype('int8'), 'w': d.w.astype('int64'), 'l': d.l.astype('int64'), 'gw': g[:, 0], 'gl': g[:, 1],
                      'ev': key.astype('category'), 'evy': (key + '|' + d.level + '|' + d.day.map(week).where(d.level.ne('slam'), d.day.dt.year.astype(str))).astype('category'), 'minutes': num('minutes')})
    for s, side in (('w', 'winner_'), ('l', 'loser_')):
        o[s + '_n'], o[s + '_won'] = num(s + '_svpt', float), num(s + '_1stWon', float) + num(s + '_2ndWon', float)
        o[s + '_rank'], o[s + '_age'], o[s + '_ht'] = num(side + 'rank'), num(side + 'age', float), num(side + 'ht')
        o[s + '_ht'] = o[s + '_ht'].where(o[s + '_ht'].between(140, 230))                # the files hold heights of 0 and one birth date
        o[s + '_hand'] = d[side + 'hand'].map({'L': 1., 'R': 0.}).to_numpy(float).astype(np.float32)
        o[s + '_open'], o[s + '_close'] = num(s + '_open', float), num(s + '_close', float)
    return o


def clean(d):
    """the last lines of data.build(): statistics that contradict themselves are dropped"""
    import data
    for s in ('w', 'l'):
        n = d[s + '_svpt']
        bad = ~((n >= 12) & (n <= 400) & (d[s + '_1stIn'] <= n) & (d[s + '_1stWon'] <= d[s + '_1stIn']) & (d[s + '_2ndWon'] <= n - d[s + '_1stIn']))
        d.loc[bad, [s + '_' + q for q in data.STATS]] = np.nan
    return d


def store(d, name):
    """the slim season, who played, the events, and the sets of matches that had a price"""
    import pandas as pd
    where = live() / 'season'
    long = pd.concat([d[['tour', 'day', s, s + '_name']].set_axis(['tour', 'day', 'id', 'name'], axis=1) for s in ('w', 'l')])
    long.groupby(['tour', 'id', 'name']).day.agg(['max', 'size']).reset_index().to_parquet(where / ('names_%s.parquet' % name))
    d.drop_duplicates(['tour', 'level', 'event', 'surface'], keep='last')[['tour', 'level', 'surface', 'event', 'day']].to_parquet(where / ('events_%s.parquet' % name))
    if 'w_open' in d:
        k = d.w_open.notna() | d.w_close.notna()
        d.loc[k, ['id', 'sets']].assign(sets=[[list(x) for x in s] for s in d.sets[k]]).to_parquet(where / ('sets_%s.parquet' % name))
    slim(d).to_parquet(where / ('slim_%s.parquet' % name))
    if 'w_open' in d:
        ace_rows(d).to_parquet(where / ('aces_%s.parquet' % name))
    if int(name[-4:]) >= LATE_FROM:
        late_rows(d).to_parquet(where / ('facts_%s.parquet' % name), row_group_size=20000)


def late_rows(d):
    """what rule LATE reads (late.py): every match with its score, prices and statistics"""
    import pandas as pd
    import late
    o = d[d.status.isin(['done', 'ret', 'wo'])].reindex(columns=late.lab().KEEP)
    o['sets'] = [[list(map(int, x)) for x in s] for s in o.sets]
    for c in o.columns:
        if c[:2] in ('w_', 'l_') and c[2:] != 'name' or c.endswith(('_ht', '_age', '_rank')):
            o[c] = pd.to_numeric(o[c], errors='coerce').astype('float32' if c.endswith(('_ht', '_rank')) else 'float64')
    for c in ('winner_hand', 'loser_hand'):
        o[c] = o[c].where(o[c].isin(['L', 'R']), None).astype(object)
    return o


def ace_rows(d):
    """what the running ace rates read (aces.py)"""
    k = d.status.eq('done') & d.level.ne('team')
    o = d.loc[k, ['id', 'when', 'day', 'tour', 'surface', 'level', 'event', 'best_of', 'w', 'l', 'w_ace', 'w_svpt', 'l_ace', 'l_svpt']].copy()
    return o.assign(games=[sum(int(a) + int(b) for a, b in s) for s in d.sets[k]])


def past(year, first_id):
    """A season before 2021 from the Sackmann archive, as data.build() reads it. Its player numbers are the archive's own; they are
    turned into ours when the table is put together."""
    import pandas as pd
    import data
    old = data.sackmann(year, year)
    p = [data.parse(x) for x in old.score]
    old['sets'], old['status'] = [x[0] for x in p], [x[1] for x in p]
    old['when'] = pd.to_datetime(old.tourney_date.astype(str).str[:8])
    old['w'], old['l'] = (pd.to_numeric(old[c], errors='coerce').fillna(0).astype('int64') for c in ('winner_id', 'loser_id'))
    old['level'] = np.select([old.tourney_level.eq('G'), old.tourney_level.isin(['M', 'PM', 'P']), old.tourney_level.eq('D'), old.file.str.contains('futures'), old.tourney_level.eq('C')],
                             ['slam', 'masters', 'team', 'itf', 'chall'], np.where(old.file.str.contains('itf'), 'itf', 'tour'))
    old['code'] = old['round'].map({'Q1': 1, 'Q2': 2, 'Q3': 3, 'R128': 4, 'R64': 5, 'R32': 6, 'R16': 7, 'RR': 8, 'QF': 9, 'SF': 10, 'BR': 11, 'F': 12}).fillna(4)
    stretch = np.where(old.level.eq('slam') & (old.code >= 4), 2, 1)
    old['when'] = old.when + pd.to_timedelta(old['round'].map(data.ROUND_DAY).fillna(1) * stretch, unit='D')
    old['surface'] = old.surface.map(data.SURFACE).fillna('hard')
    old = old.assign(id=-np.arange(first_id, first_id + len(old)), day=old.when, event=old.tourney_name, w_name=old.winner_name, l_name=old.loser_name)
    keep = clean(old[old.day >= START].copy())
    if len(keep):
        store(keep, 'old%d' % year)
    return first_id + len(old)


KEY = ['source', 'tour', 'q', 'p']


def one_year(y, last):
    """(Valuebetennis matches of year y, statistics rows that could belong to them), read and keyed as data.build() and data.join() do"""
    import pandas as pd
    import data
    first = data.FIRST_VBT
    try:
        data.FIRST_VBT = y
        v = data.vbt(y)
        data.FIRST_VBT = max(first, y - 1)
        s = pd.concat([data.sackmann(max(first, y - 1), min(last, y + 1)), data.tml(min(last, y + 1))], ignore_index=True)
    finally:
        data.FIRST_VBT = first
    p = [data.parse(x) for x in v.score]
    v['sets'], v['status'] = [x[0] for x in p], [x[1] for x in p]
    v['tag'] = [data.tag(x) if x else k for x, k in p]
    s['when'] = pd.to_datetime(s.tourney_date.astype(str).str[:8])
    s = s[s.when.between(v.day.min() - pd.Timedelta(days=20), v.day.max() + pd.Timedelta(days=20))].reset_index(drop=True)
    p = [data.parse(x) for x in s.score]
    s['tag'] = [data.tag(x) if x else k for x, k in p]
    for c in ['minutes'] + [w + k for w in ('winner_', 'loser_') for k in ('ht', 'age', 'rank')] + [w + k for w in ('w_', 'l_') for k in data.STATS]:
        s[c] = pd.to_numeric(s[c], errors='coerce')
    keys = {n: data.name_key(n) for n in set(v.w_name) | set(v.l_name) | set(s.winner_name) | set(s.loser_name)}
    v['wk'], v['lk'], s['wk'], s['lk'] = v.w_name.map(keys), v.l_name.map(keys), s.winner_name.map(keys), s.loser_name.map(keys)
    s['row'] = np.arange(len(s))
    if 'indoor' not in s:
        s['indoor'] = None
    return v, s


def pairs(v, s, on_v, on_s):
    m = v[['id', 'day', 'tour', 'w', 'l', 'wk', 'lk', 'tag']].merge(s[['row', 'tour', 'source', 'winner_id', 'loser_id', 'when', 'tag', 'wk', 'lk'] + [c for c in ('wp', 'lp') if c in s]], left_on=['tour', 'tag', *on_v], right_on=['tour', 'tag', *on_s], suffixes=('', '_s'))
    g = (m.day - m.when).dt.days
    return m[g.between(-9, 16)].assign(gap=g.abs())


def count(*parts):
    import pandas as pd
    z = pd.concat([m[['source', 'tour', q, p]].set_axis(KEY, axis=1) for m, q, p in parts])
    return z.groupby(KEY).size().rename('n').reset_index()


def best(votes):
    import pandas as pd
    c = pd.concat(votes).groupby(KEY).n.sum().reset_index().sort_values('n', ascending=False, kind='stable')
    return c.drop_duplicates(['source', 'tour', 'q']).drop_duplicates(['source', 'tour', 'p']).set_index(['source', 'tour', 'q']).p


def half(v, s, known):
    """matches found because one player's number is already known, with the same score, the same days and one shared surname"""
    import pandas as pd
    look = lambda col: known.reindex(pd.MultiIndex.from_arrays([s.source, s.tour, s[col]])).to_numpy()
    s['wp'], s['lp'] = look('winner_id'), look('loser_id')
    a, b = pairs(v, s, ['w'], ['wp']), pairs(v, s, ['l'], ['lp'])
    same = lambda x, y: [bool({t for t in i.split() if len(t) > 3} & {t for t in j.split() if len(t) > 3}) for i, j in zip(x, y)]
    return a[same(a.lk, a.lk_s)], b[same(b.wk, b.wk_s)]


def recent(y, last, stage):
    """One season since 2021. Stages 1 and 2 count which archive number is which player, for all seasons together; stage 3 joins and stores."""
    import pandas as pd
    import data
    where = live() / 'season'
    votes = lambda n: [pickle.loads(f.read_bytes()) for f in sorted(where.glob('votes%d_*.pkl' % n))]
    v, s = one_year(y, last)
    exact = pairs(v, s, ['wk', 'lk'], ['wk', 'lk'])
    if stage == 1:
        return (where / ('votes1_%d.pkl' % y)).write_bytes(pickle.dumps(count((exact, 'winner_id', 'w'), (exact, 'loser_id', 'l'))))
    if stage == 2:
        a, b = half(v, s, best(votes(1)))
        return (where / ('votes2_%d.pkl' % y)).write_bytes(pickle.dumps(count((a, 'loser_id', 'l'), (b, 'winner_id', 'w'))))
    a, b = half(v, s, best(votes(1) + votes(2)))
    m = pd.concat([exact, pairs(v, s, ['w', 'l'], ['wp', 'lp']), a, b]).sort_values('gap', kind='stable').drop_duplicates(['id', 'source']).drop_duplicates('row')
    cols = ['winner_hand', 'winner_ht', 'winner_age', 'winner_rank', 'winner_entry', 'loser_hand', 'loser_ht', 'loser_age', 'loser_rank', 'loser_entry'] + [x + k for x in ('w_', 'l_') for k in data.STATS] + ['indoor']
    got = {src: s.loc[z.row, cols].set_axis(z.id.to_numpy(), axis=0) for src, z in m.groupby('source')}
    if 'tml' in got and 'sack' in got:
        stats = got['tml'].combine_first(got['sack'])
    else:
        stats = got.get('tml', got.get('sack', s.iloc[:0][cols]))
    v = v.set_index('id')
    v = v.join(stats.reindex(v.index))
    v['surface'] = np.where((v.indoor == 'I') & (v.surface == 'hard'), 'indoor', v.surface)
    v['surface'] = pd.Series(v.surface, index=v.index).fillna('hard')
    store(clean(v.reset_index().sort_values(['day', 'when', 'id'], kind='stable').reset_index(drop=True)), str(y))


def mark(files):
    h = hashlib.sha256()
    for f in sorted(set(files)):
        if f.exists():
            h.update(f.name.encode() + hashlib.sha256(f.read_bytes()).digest())
    return h.hexdigest()


def sources(y, last):
    import data
    out = [data.folder('vbt', y) / ('%d.csv' % y)]
    for z in range(max(data.FIRST_VBT, y - 1), min(last, y + 1) + 1):
        out += [data.folder('tml', z) / ('%d%s.csv' % (z, s)) for s in ('', '_challenger', '_quali', '_wta')]
        out += [data.SACK / t / (n % z + '.csv') for t, n in (('atp', 'atp_matches_%d'), ('atp', 'atp_matches_qual_chall_%d'), ('atp', 'atp_matches_futures_%d'), ('wta', 'wta_matches_%d'), ('wta', 'wta_matches_qual_itf_%d'))]
        if z >= 2026:
            out += [data.RAW / 'tml_sealed' / (n + '.csv') for n in ('ongoing_tourneys', 'challenger_ongoing_tourneys', 'wta_ongoing_tourneys')]
    return out


# ---------------------------------------------------------------- the whole table, one column at a time
def assemble():
    """Every season in one order, stored as plain columns the ratings can read straight from disk."""
    import pandas as pd
    import data
    import ratings
    import late
    where, out = live() / 'season', live() / 'walk.part'
    out.mkdir(parents=True, exist_ok=True)
    olds, news = sorted(where.glob('slim_old*.parquet')), sorted(where.glob('slim_2*.parquet'))
    votes = [pickle.loads(f.read_bytes()) for f in sorted(where.glob('votes?_*.pkl'))]
    known = best(votes)
    k = known[known.index.get_level_values(0) == 'sack'].droplevel(0)

    def ours(tour, q):
        z = k.reindex(pd.MultiIndex.from_arrays([tour, q])).to_numpy().astype(float)
        return np.where(np.isnan(z), -np.asarray(q, float), z).astype('int64')
    seen = pd.concat([pd.read_parquet(f, columns=['id']) for f in news], ignore_index=True)
    first = ~seen.id.duplicated().to_numpy()                      # a match printed in two season files counts once
    n_old = [len(pd.read_parquet(f, columns=['id'])) for f in olds]
    mask = np.r_[np.ones(sum(n_old), bool), first]
    col = lambda c: pd.concat([pd.read_parquet(f, columns=[c])[c] for f in olds + news], ignore_index=True)[mask].to_numpy()
    day, when, mid = col('day'), col('when'), col('id')
    perm = np.lexsort((mid, when, day))
    day, mid = day[perm], mid[perm]
    save = lambda n, x: np.save(out / (n + '.npy'), x)
    tour = col('tour')
    new_id = {}
    for c in ('w', 'l'):
        x = col(c).copy()
        head = np.zeros(len(x), bool)
        head[:sum(n_old)] = True
        x[head] = ours(np.where(tour[head] == 1, 'wta', 'atp'), x[head])
        new_id[c] = x[perm]
    f = ratings.coin(pd.DataFrame({'w': new_id['w'], 'l': new_id['l'], 'day': day.astype('datetime64[D]')}))
    ids = np.unique(np.r_[new_id['w'], new_id['l']])
    code = {c: np.searchsorted(ids, x).astype('int32') for c, x in new_id.items()}
    save('a', np.where(f, code['w'], code['l'])), save('b', np.where(f, code['l'], code['w'])), save('ids', ids)
    save('win', f.astype('int8')), save('day', day), save('id', mid), save('tour', tour[perm])
    last_when = pd.Series(when[perm][col('status')[perm] == 0]).max()
    del new_id, code, when
    for new, old in (('surf', 'surf'), ('lev', 'level'), ('bo', 'bo'), ('code', 'code'), ('minutes', 'minutes')):
        save(new, col(old)[perm])
    st = col('status')[perm]
    save('done', st == 0), save('played', st < 2), save('ret', (st == 1).astype('int8'))
    two = lambda c: (col('w' + c)[perm], col('l' + c)[perm])
    turn = lambda x, y: (np.where(f, x, y), np.where(f, y, x))
    ga, gb = turn(col('gw')[perm].astype(float), col('gl')[perm].astype(float))
    save('ga', ga), save('gb', gb)
    (n1, n2), (w1, w2) = two('_n'), two('_won')
    both = np.isfinite(n1) & np.isfinite(n2)
    for (p, q), (x, y) in ((('na', 'nb'), (n1, n2)), (('wa', 'wb'), (w1, w2))):
        x, y = turn(x, y)
        save(p, np.nan_to_num(np.where(both, x, 0.))), save(q, np.nan_to_num(np.where(both, y, 0.)))
    for new, c in (('cl', '_close'), ('op', '_open')):
        save(new, ratings.fair2(*turn(*two(c))))
    for new, c in (('rk', '_rank'), ('ag', '_age'), ('hts', '_ht'), ('lf', '_hand')):
        save(new, np.stack(turn(*two(c)), 1))
    size = {}
    for c in ('ev', 'evy'):                                       # names of events and event-weeks become numbers
        parts = [pd.read_parquet(p, columns=[c])[c].astype('category') for p in olds + news]
        u = pd.Index(np.unique(np.concatenate([p.cat.categories.to_numpy(object).astype(str) for p in parts])))
        x = np.concatenate([u.get_indexer(p.cat.categories.astype(str))[p.cat.codes].astype('int32') for p in parts])[mask][perm]
        save(c, x)
        pd.DataFrame({'name': u}).to_parquet(out / (c + '_names.parquet'))
        size[c] = len(u)
    # who is who, and which events exist
    g = []
    for p in sorted(where.glob('names_*.parquet')):
        z = pd.read_parquet(p)
        if 'old' in p.name:
            z['id'] = ours(z.tour, z.id)
        g.append(z)
    g = pd.concat(g).groupby(['tour', 'id', 'name']).agg({'max': 'max', 'size': 'sum'}).reset_index()
    last_day = pd.Timestamp(day.max().astype('datetime64[D]'))
    e = pd.concat([pd.read_parquet(p) for p in sorted(where.glob('events_2*.parquet'))])
    e = e[e.day >= last_day - pd.Timedelta(days=1500)].sort_values('day', kind='stable').drop_duplicates(['tour', 'level', 'event', 'surface'], keep='last')
    g.to_parquet(out / 'names.parquet'), e.to_parquet(out / 'events.parquet')
    who, live_ = [], late.lab()                                   # rule LATE: the seasons with our own player numbers, and what is known of each player
    for p in sorted(where.glob('facts_*.parquet')):
        z = pd.read_parquet(p)
        if 'old' in p.name:
            z['w'], z['l'] = ours(z.tour, z.w), ours(z.tour, z.l)
        z.to_parquet(out / p.name, row_group_size=20000)
        who.append(pd.concat([pd.DataFrame({'p': z[s], 'hand': z[a + 'hand'].map({'L': 1., 'R': 0.}).astype(float), 'ht': z[a + 'ht'], 'born': (z.day - pd.Timestamp(0)).dt.days - 365.25 * z[a + 'age']}) for a, s in live_.SIDES]))
    if who:
        live_.known(pd.concat(who)).to_parquet(out / 'people.parquet')
    (out / 'about.json').write_text(json.dumps({'matches': len(day), 'players': len(ids), 'ev': size['ev'], 'evy': size['evy'], 'last_day': str(last_day.date()), 'through': str(last_when)}))
    print('%d matches, %d with prices at the open, %d with serve statistics' % (len(day), np.isfinite(np.load(out / 'op.npy')).sum(), both.sum()))


# ---------------------------------------------------------------- the ratings
def walker():
    """The locked ratings._walk, word for word, except that it writes down only the rows from `skip` on."""
    import ratings
    s = inspect.getsource(ratings._walk.py_func)
    for old, new, times in (('@njit(cache=True)\n', '', 1), ('h_sum, h_n):', 'h_sum, h_n, skip):', 1), ('np.full((M, 2, 34)', 'np.full((M - skip + 1, 2, 34)', 1), ('np.full((M, 5)', 'np.full((M - skip + 1, 5)', 1),
                            ('x = out[r, side]', 'x = out[max(r - skip, -1), side]', 1), ('sh[r, ', 'sh[max(r - skip, -1), ', 7)):
        assert s.count(old) == times, (old, s.count(old))
        s = s.replace(old, new)
    space = {'np': np}
    exec(s, space)
    from numba import njit
    return njit(space['_walk'])


def walk(col, about, skip):
    import ratings
    from numba.core import types
    from numba.typed import Dict
    par = tuple(ratings.P.values())
    out, sh = walker()(*[col[c] for c in FILES], about['players'], about['ev'], about['evy'], par, Dict.empty(types.int64, types.float64), Dict.empty(types.int64, types.float64), skip)
    return out[:-1], sh[:-1]


def columns(where, names=FILES):
    return {c: np.load(where / (c + '.npy'), mmap_mode='r') for c in names}


def rate(folder='walk.part'):
    """ratings for every match since 2014, the oldest season any model still learns from"""
    where = live() / folder
    c, about = columns(where), json.loads((where / 'about.json').read_text())
    skip = int(np.searchsorted(c['day'], np.datetime64('2014-01-01').astype('datetime64[D]').astype(int)))
    out, sh = walk(c, about, skip)
    np.save(where / 'out.npy', out), np.save(where / 'sh.npy', sh)


def frame(c, ix, skip):
    """the rows ix as the table ratings.run() returns, as far as the models read it"""
    import pandas as pd
    import ratings
    o = np.asarray(c['out'][ix - skip])
    f = pd.DataFrame(np.concatenate([o[:, 0], o[:, 1], np.asarray(c['sh'][ix - skip])], axis=1), columns=[k + '1' for k in ratings.NAMES] + [k + '2' for k in ratings.NAMES] + ratings.SHARED)
    name = lambda m, x: np.array(list(m), object)[np.asarray(x)]
    return f.assign(tour=np.where(c['tour'][ix] == 1, 'wta', 'atp'), surface=name(ratings.SURF, c['surf'][ix]), level=name(ratings.LEV, c['lev'][ix]), code=c['code'][ix], best_of=c['bo'][ix], win=c['win'][ix])


def trees(params, rounds, A, y, sg, base=None, binary=True):
    """model.Trees.fit() without its spare copies. A: a function that writes the rows into the array it is given, and their number"""
    import lightgbm as lgb
    import model
    (fill, n, kind), m = A, model.Trees(params, rounds)
    params = dict(params, num_threads=HANDS)
    m.sg = np.asarray(sg, float)
    Z = np.empty((2 * n, len(sg)), kind)
    fill(Z[:n])
    np.multiply(Z[:n], m.sg.astype(kind), out=Z[n:])
    s = lgb.Dataset(Z, np.r_[y, 1 - y] if binary else np.r_[y, -y], init_score=None if base is None else np.r_[base, -base], params=dict(params, objective='binary' if binary else 'regression'))
    s.construct()
    del Z
    m.b = lgb.train(dict(params, objective='binary' if binary else 'regression'), s, rounds)
    return m


def ask(m, A):
    """model.Trees.__call__ in small helpings"""
    return np.concatenate([m(A[i:i + 40000]) for i in range(0, len(A), 40000)]) if len(A) else np.zeros(0)


def learn_winner(folder='walk.part'):
    import model
    where = live() / folder
    c = columns(where, ['day', 'lev', 'done', 'win', 'op', 'cl', 'tour', 'surf', 'code', 'bo', 'out', 'sh'])
    skip = len(c['day']) - len(c['out'])
    d0 = np.datetime64('2012-01-01').astype('datetime64[D]').astype(int)
    ix = np.flatnonzero((np.asarray(c['day']) >= d0) & np.asarray(c['done']) & (np.asarray(c['lev']) != 2))
    thin = (np.asarray(c['lev'])[ix] != 0) | (np.arange(len(ix)) % 3 == 0)
    yr = np.asarray(c['day'])[ix].astype('datetime64[D]').astype('datetime64[Y]').astype(int) + 1970
    last = int(yr.max())
    k = (yr >= 2014) & (thin | (yr >= 2021))                      # no model reads any other row
    ix, thin, yr = ix[k], thin[k], yr[k]
    w = model.Winner()
    X = None
    for a in range(0, len(ix), 40000):
        z = model.design(frame(c, ix[a:a + 40000], skip))
        if X is None:
            w.cols = list(z.columns)
            X = np.empty((len(ix), len(w.cols)), np.float32)
        X[a:a + 40000] = z.to_numpy()
    del c['out'], c['sh'], z
    w.sp = [i for i, n in enumerate(w.cols) if not model.is_price(n)]
    sg, y = model.signs(w.cols), np.asarray(c['win'])[ix].astype(float)

    def sport(tr):
        def fill(Z):
            for j, i in enumerate(w.sp):
                Z[:, j] = X[tr, i]
        return trees(model.TREES, 350, (fill, len(tr), np.float32), y[tr], sg[w.sp])
    ours = np.full(len(ix), np.nan)
    for Y in range(2021, last + 1):
        te = np.flatnonzero(yr == Y)
        ours[te] = ask(sport(np.flatnonzero((yr < Y) & (yr >= Y - 7) & thin)), X[te][:, w.sp])
    w.sport = sport(np.flatnonzero((yr > last - 7) & thin))
    mo, mc = model.L(np.asarray(c['op'])[ix]), model.L(np.asarray(c['cl'])[ix])

    def priced(tr):
        def fill(Z):
            for i in range(X.shape[1]):
                Z[:, i] = X[tr, i]
            Z[:, -3], Z[:, -2], Z[:, -1] = ours[tr] - mo[tr], mo[tr], np.abs(mo[tr])
        return fill, len(tr), np.float64
    sg2 = np.r_[sg, -1, -1, 1]
    tr = np.flatnonzero(np.isfinite(mo) & np.isfinite(ours))
    w.resid = trees(model.SMALL, 250, priced(tr), y[tr], sg2, mo[tr])
    tr = np.flatnonzero(np.isfinite(mo + mc) & np.isfinite(ours))
    w.move = trees(model.MOVE, 400, priced(tr), np.clip(mc - mo, -.8, .8)[tr], sg2, binary=False)
    w.through = str(np.asarray(c['day'])[ix[-1]].astype('datetime64[D]'))
    (where / 'winner.pkl').write_bytes(pickle.dumps(w))
    print('taught through %s on %d matches' % (w.through, len(ix)))


def learn_level(folder='walk.part'):
    import pandas as pd
    import brain
    where = live() / folder
    c = columns(where, ['id', 'day', 'lev', 'done', 'win', 'op', 'cl', 'tour', 'surf', 'code', 'bo', 'out', 'sh'])
    skip = len(c['day']) - len(c['out'])
    d0 = np.datetime64('2021-01-01').astype('datetime64[D]').astype(int)
    p = np.where(np.isfinite(c['cl']), c['cl'], c['op'])
    ix = np.flatnonzero((np.asarray(c['day']) >= d0) & np.asarray(c['done']) & (np.asarray(c['lev']) != 2) & (np.asarray(c['bo']) == 3) & np.isfinite(p))
    p, ids = p[ix], np.asarray(c['id'])[ix]
    LL = np.full((len(ix), len(brain.points.SUMS)), np.nan)
    at = pd.Series(np.arange(len(ix)), index=ids)
    done = np.zeros(len(ix), bool)
    for f in sorted((live() / 'season').glob('sets_*.parquet')):   # the exact scores, a season at a time
        s = pd.read_parquet(f)
        s = s[s.id.isin(at.index)].drop_duplicates('id')
        for a in range(0, len(s), 10000):
            z = s.iloc[a:a + 10000]
            r = at.loc[z.id].to_numpy()
            r, sets = r[~done[r]], [x for x, k in zip(z.sets, ~done[r]) if k]
            if len(r):
                g = frame(c, ix[r], skip)[['tour', 'level', 'best_of', 'win']].assign(status='done', sets=sets)
                LL[r], done[r] = brain.table(g, p[r]), True
    assert done.all(), 'scores missing for %d matches' % (~done).sum()
    v = brain.Strength()
    v.PAR = dict(v.PAR, num_threads=HANDS)
    v.fit(frame(c, ix, skip), p, LL)
    (where / 'level.pkl').write_bytes(pickle.dumps(v))


def learn_aces(folder='walk.part'):
    """the running ace rates of every player, up to the newest result. Seasons since 2021 only: a rate halves its memory every 400 days"""
    import pandas as pd
    import aces
    d = pd.concat([pd.read_parquet(f) for f in sorted((live() / 'season').glob('aces_2*.parquet'))], ignore_index=True)
    d = d.drop_duplicates('id').sort_values(['day', 'when', 'id'], kind='stable')
    st = aces.State()
    for r in aces.rows(d):
        st.catch_up(r[0])
        st.add(r)
    for z in st.P.values():
        while z['last'] and z['last'][0][0] < r[0] - 365:
            z['last'].popleft()
    (live() / folder / 'aces.pkl').write_bytes(pickle.dumps(st))


# ---------------------------------------------------------------- questions about coming matches
def question(folder, job):
    """brain.features(): what was known about both players by the day of each coming match"""
    import pandas as pd
    import ratings
    where, job = live() / folder, Path(job)
    n = pd.DataFrame(json.loads(job.read_text(encoding='utf-8')))
    c, about = columns(where), json.loads((where / 'about.json').read_text())
    when = pd.to_datetime(n.start, utc=True).dt.tz_localize(None)
    n['day'] = when.dt.normalize()
    key = n.tour + '|' + ratings.city(n.event) + '|' + n.surface
    evy = key + '|' + n.level + '|' + (n.day - pd.to_timedelta(3, 'D')).dt.strftime('%G%V').where(n.level.ne('slam'), n.day.dt.year.astype(str))

    def number(x, names, size):
        """a known name keeps its number, a new one gets the next"""
        i = names.get_indexer(x)
        fresh = pd.Index(pd.unique(pd.Series(np.asarray(x))[i < 0]))
        return np.where(i < 0, size + fresh.get_indexer(x), i), size + len(fresh)
    ab, about['players'] = number(np.r_[n.a.to_numpy('int64'), n.b.to_numpy('int64')], pd.Index(np.load(where / 'ids.npy')), about['players'])
    e1, about['ev'] = number(key, pd.Index(pd.read_parquet(where / 'ev_names.parquet').name), about['ev'])
    e2, about['evy'] = number(evy, pd.Index(pd.read_parquet(where / 'evy_names.parquet').name), about['evy'])
    day, k, nan = n.day.to_numpy().astype('datetime64[D]').astype('int32'), len(n), np.nan
    new = dict(day=day, tour=(n.tour == 'wta'), surf=n.surface.map(ratings.SURF), lev=n.level.map(ratings.LEV), bo=n.best_of, ev=e1, evy=e2, a=ab[:k], b=ab[k:], win=np.ones(k), done=np.zeros(k), ga=np.zeros(k), gb=np.zeros(k), played=np.zeros(k), na=np.zeros(k), wa=np.zeros(k), nb=np.zeros(k), wb=np.zeros(k),
               cl=np.full(k, nan), op=np.full(k, nan), minutes=np.full(k, nan), ret=np.zeros(k), rk=np.full((k, 2), nan), ag=np.full((k, 2), nan), hts=np.full((k, 2), nan), lf=np.full((k, 2), nan))
    cut = int(np.searchsorted(c['day'], day.min()))               # everything before the first question stays as it is
    order = np.argsort(np.r_[c['day'][cut:], day], kind='stable')
    full = {}
    for x in FILES:                                               # one column at a time, letting go of each file as it is copied
        z = c.pop(x)
        full[x] = np.concatenate([z[:cut], np.concatenate([z[cut:], np.asarray(new[x]).astype(z.dtype)])[order]])
        del z
    out, sh = walk(full, about, cut)
    back = np.argsort(order)[-k:]
    ace = {}
    if (where / 'aces.pkl').exists():
        import aces
        st = pickle.loads((where / 'aces.pkl').read_bytes())      # our own file, written by learn_aces
        rows = list(zip(((n.day - pd.Timestamp('2000-01-01')) / pd.Timedelta('1D')).astype(int), n.a.astype(int), n.b.astype(int), n.tour, n.surface, n.level.map(aces.rung), n.event))
        got = np.full((k, 2, len(aces.COLS)), nan)
        for i in np.argsort([r[0] for r in rows], kind='stable'):
            got[i] = st.know(rows[i])
        ace = {'ace%d_%s' % (s + 1, c): got[:, s, j] for s in (0, 1) for j, c in enumerate(aces.COLS)}
    pd.DataFrame(np.concatenate([out[back, 0], out[back, 1], sh[back]], axis=1), columns=[x + '1' for x in ratings.NAMES] + [x + '2' for x in ratings.NAMES] + ratings.SHARED).assign(
        **{x: n[x].to_numpy() for x in ('key', 'tour', 'level', 'code', 'surface', 'best_of')}, **ace).to_parquet(job.with_suffix('.parquet'))


def features(new, folder='walk'):
    import pandas as pd
    job = live() / 'question.json'
    job.write_text(json.dumps(new, default=lambda x: x.item() if hasattr(x, 'item') else str(x)), encoding='utf-8')
    step('question', folder, job, need=600, patience=3)
    return pd.read_parquet(job.with_suffix('.parquet'))


def late_facts(new, sport, folder='walk'):
    """rule LATE's correction for each coming match: {key: [correction, last day known of side 1, of side 2]}"""
    job = live() / 'late.json'
    sport.to_parquet(live() / 'late_sport.parquet')
    job.write_text(json.dumps({'new': new, 'sport': str(live() / 'late_sport.parquet')}, default=lambda x: x.item() if hasattr(x, 'item') else str(x)), encoding='utf-8')
    step('late', live() / folder, job, need=600)
    return json.loads(job.with_suffix('.out.json').read_text())


# ---------------------------------------------------------------- all of it
def teach(refresh=True, patience=0):
    """Fetch, rebuild what changed, learn, and only then replace yesterday's models. Any failure leaves yesterday's in place."""
    import data
    os.environ['GENESIS_TENNIS_LIVE'] = '1'
    t = time.time()
    if free_mb() < NEED and not patience:
        raise MemoryError('only %d MB free, %d wanted: learning is left for later' % (free_mb(), NEED))
    note = data.STORE / 'refresh.json'                            # a learning that was put off does not fetch everything again ten minutes later
    if refresh and not (note.exists() and time.time() - note.stat().st_mtime < 12 * 3600):
        this = time.gmtime().tm_year
        with keep.newer(*(data.folder('vbt', y) / ('%d.csv' % y) for y in (this, this - 1))):
            data.refresh()
    failed = json.loads(note.read_text())['failed'] if note.exists() else {}
    where = live() / 'season'
    where.mkdir(parents=True, exist_ok=True)
    book = json.loads((where / 'marks.json').read_text()) if (where / 'marks.json').exists() else {}
    last = max(y for y in range(data.FIRST_VBT, time.gmtime().tm_year + 1) if (data.folder('vbt', y) / ('%d.csv' % y)).exists())
    if book.get('old') != 'done' or not all((where / ('facts_old%d.parquet' % y)).exists() for y in range(LATE_FROM, data.FIRST_VBT)):
        step('past', patience=patience)
        book['old'] = 'done'
    now = {str(y): mark(sources(y, last)) for y in range(data.FIRST_VBT, last + 1)}
    todo = [y for y in now if book.get(y) != now[y] or not (where / ('aces_%s.parquet' % y)).exists() or not (where / ('facts_%s.parquet' % y)).exists()]
    for stage in (1, 2, 3):
        for y in todo:
            step('recent', y, last, stage, patience=patience)
    (where / 'marks.json').write_text(json.dumps(dict(book, **now)))
    for s in ('assemble', 'rate', 'learn_winner', 'learn_level', 'learn_aces'):
        step(s, patience=patience)
    finish(failed)
    print('learnt again in %.0f s; seasons read again: %s; files that failed to refresh: %s' % (time.time() - t, ', '.join(todo) or 'none', failed or 'none'), flush=True)


def finish(failed):
    new, old = live() / 'walk.part', live() / 'walk'
    about = json.loads((new / 'about.json').read_text())
    b = {'winner': pickle.loads((new / 'winner.pkl').read_bytes()), 'level': pickle.loads((new / 'level.pkl').read_bytes()), 'made': time.strftime('%Y-%m-%dT%H:%M:%S+00:00', time.gmtime()), 'through': about['through'], 'matches': about['matches'], 'refresh_failed': failed}
    for f in ('out.npy', 'sh.npy', 'winner.pkl', 'level.pkl'):
        (new / f).unlink()
    if old.exists():
        for f in old.iterdir():
            f.unlink()
        old.rmdir()
    os.replace(new, old)
    tmp = live() / 'brain.part'
    tmp.write_bytes(pickle.dumps(b))
    os.replace(tmp, live() / 'brain.pkl')


if __name__ == '__main__':
    what, rest = sys.argv[1], sys.argv[2:]
    if what == 'teach':
        teach('norefresh' not in rest, patience=60)
    elif what == 'past':
        import data
        i = 1
        for y in range(data.HISTORY, data.FIRST_VBT):
            i = past(y, i)
    elif what == 'recent':
        recent(int(rest[0]), int(rest[1]), int(rest[2]))
    elif what == 'question':
        question(*rest)
    elif what == 'late':
        import late
        late.answer(*rest)
    else:
        {'assemble': assemble, 'rate': rate, 'learn_winner': learn_winner, 'learn_level': learn_level, 'learn_aces': learn_aces}[what](*rest)
    if os.environ.get('GENESIS_TENNIS_PEAK') and os.name != 'nt' and what != 'teach':
        import resource
        print('   %s %s: peak %d MB' % (what, ' '.join(rest), resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024))
