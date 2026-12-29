"""Every singles match we know about, one row each, joined from four free sources.

Valuebetennis (CC BY 4.0)      every match since 2021 with its real date and Pinnacle's opening and last price
TennisMyLife (non-commercial)  serve statistics, tour and Challenger, refreshed daily
Jeff Sackmann (CC BY-NC-SA)    all levels before 2021, player heights and hands, serve statistics
Personal and non-commercial use only. Raw files live outside the repository and are never redistributed.

2025 and 2026 are the exam. They sit in *_sealed folders and load() refuses them until LOCKED.json names the frozen
code (TEST_RULES.md). Live forecasting sets GENESIS_TENNIS_LIVE=1: it may learn from them but never prints or scores them.

    python data.py refresh      download the season files that change
    python data.py build 2024   write the match table up to and including 2024"""
import json
import os
import re
import sys
import time
import unicodedata
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
STORE = Path(os.environ.get('GENESIS_TENNIS_DATA', HERE.parent.parent / 'tennis-data'))
RAW, OUT = STORE / 'raw', STORE / 'built'
SACK = Path(os.environ.get('GENESIS_TENNIS_SACKMANN', HERE.parent.parent / 'aneeshers' / 'tennis-sackmann-archive'))
FIRST_VBT, OPEN_LAST, HISTORY = 2021, 2024, 2003
AGENT = {'User-Agent': 'private-research/1'}
SURFACE = {'dur': 'hard', 'dur intérieur': 'indoor', 'terre battue': 'clay', 'gazon': 'grass', 'moquette intérieur': 'indoor', 'Hard': 'hard', 'Clay': 'clay', 'Grass': 'grass', 'Carpet': 'indoor'}
LEVEL = {'Grand Chelem': 'slam', 'Masters': 'masters', 'Main tour': 'tour', 'Coupe Davis / BJK Cup': 'team', 'Challenger': 'chall', 'ITF': 'itf'}
STATS = ['ace', 'df', 'svpt', '1stIn', '1stWon', '2ndWon', 'SvGms', 'bpSaved', 'bpFaced']


def allowed(last):
    if last > OPEN_LAST and not (HERE / 'LOCKED.json').exists() and os.environ.get('GENESIS_TENNIS_LIVE') != '1':
        raise PermissionError('2025 and 2026 are the exam: write TEST_RULES.md and LOCKED.json first')


def folder(source, year):
    return RAW / (source if year <= OPEN_LAST else source + '_sealed')


def name_key(s):
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower().replace("'", '')
    return ' '.join(sorted(re.sub(r'[^a-z ]', ' ', s).split()))


SET = re.compile(r'(\d+)-(\d+)(?:\((\d+)\))?')


def parse(score):
    """(sets as pairs from the first-named side, 'done' | 'ret' | 'wo')"""
    s = str(score)
    low = s.lower()
    if 'w/o' in low or 'walkover' in low:
        return (), 'wo'
    sets = tuple((int(a), int(b)) for a, b, _ in SET.findall(s))
    if any(k in low for k in ('ret', 'def', 'abd', 'aban', 'unfin', 'unk', 'in prog')) or not sets:
        return sets, 'ret' if sets else 'wo'
    return sets, 'done'


def legal(sets, best_of):
    """A finished match in the modern format: normal sets, or a deciding set won by a tie-break to ten."""
    need, a, b = best_of // 2 + 1, 0, 0
    for i, (x, y) in enumerate(sets):
        hi, lo = max(x, y), min(x, y)
        fine = (hi == 6 and hi - lo >= 2) or (hi == 7 and lo in (5, 6))
        if not fine or max(a, b) >= need:
            return False
        a, b = a + (x > y), b + (y > x)
    return max(a, b) == need


# ---------------------------------------------------------------- reading
def vbt(last):
    out = []
    for y in range(FIRST_VBT, last + 1):
        f = folder('vbt', y) / ('%d.csv' % y)
        if y > 2026 and not f.exists():                          # a new season's file appears some days into January
            continue
        out.append(pd.read_csv(f, sep=';', encoding='utf-8-sig', low_memory=False))
    d = pd.concat(out, ignore_index=True).drop_duplicates('match_id')
    when = pd.to_datetime(d.date)
    p1 = (d.vainqueur_id == d.joueur1_id).to_numpy()
    pick = lambda a, b: np.where(p1, d[a], d[b])
    o = pd.DataFrame({'id': d.match_id.astype('int64'), 'when': when, 'day': when.dt.normalize(), 'timed': when != when.dt.normalize(), 'tour': d.genre, 'level': d.categorie.map(LEVEL), 'code': d.tour,
                      'surface': d.surface.map(SURFACE), 'event': d.tournoi, 'event_id': d.tournoi_id, 'w': pick('joueur1_id', 'joueur2_id').astype('int64'), 'l': pick('joueur2_id', 'joueur1_id').astype('int64'),
                      'w_name': pick('joueur1', 'joueur2'), 'l_name': pick('joueur2', 'joueur1'), 'score': d.score, 'minutes': pd.to_numeric(d.duree_min, errors='coerce')})
    for new, old in (('open', 'ouverture'), ('close', 'cloture')):
        a, b = pick('cote1_' + old, 'cote2_' + old).astype(float), pick('cote2_' + old, 'cote1_' + old).astype(float)
        cut = 1 / a + 1 / b
        ok = (a > 1) & (b > 1) & (cut > 1.0) & (cut < 1.15)
        o['w_' + new], o['l_' + new] = np.where(ok, a, np.nan), np.where(ok, b, np.nan)
    good = (d.vainqueur_id == d.joueur1_id) | (d.vainqueur_id == d.joueur2_id)
    o['best_of'] = np.where((o.tour == 'atp') & (o.level == 'slam') & (o.code >= 4), 5, 3)
    return o[good & o.level.notna()].reset_index(drop=True)


USE = ['tourney_name', 'surface', 'tourney_level', 'tourney_date', 'winner_id', 'winner_name', 'winner_hand', 'winner_ht', 'winner_age', 'loser_id', 'loser_name', 'loser_hand', 'loser_ht', 'loser_age', 'score', 'best_of', 'round', 'minutes', 'winner_rank', 'loser_rank', 'winner_entry', 'loser_entry'] + [s + k for s in ('w_', 'l_') for k in STATS]
ROUND_DAY = {'Q1': -2, 'Q2': -1, 'Q3': 0, 'Q4': 0, 'R128': 0, 'R64': 1, 'R32': 1, 'R16': 3, 'QF': 4, 'SF': 5, 'F': 6, 'RR': 2, 'BR': 6, 'ER': 0}


def sackmann(first, last):
    out = []
    for y in range(first, last + 1):
        for tour, name in (('atp', 'atp_matches_%d'), ('atp', 'atp_matches_qual_chall_%d'), ('atp', 'atp_matches_futures_%d'), ('wta', 'wta_matches_%d'), ('wta', 'wta_matches_qual_itf_%d')):
            f = SACK / tour / (name % y + '.csv')
            if f.exists():
                d = pd.read_csv(f, low_memory=False, usecols=lambda c: c in USE)
                out.append(d.assign(tour=tour, source='sack', file=name[4:-3]))
    return pd.concat(out, ignore_index=True)


def tml(last):
    out = []
    for y in range(FIRST_VBT, last + 1):
        for tour, s in (('atp', ''), ('atp', '_challenger'), ('atp', '_quali'), ('wta', '_wta')):
            f = folder('tml', y) / ('%d%s.csv' % (y, s))
            if f.exists():
                out.append(pd.read_csv(f, low_memory=False, encoding='utf-8-sig', usecols=lambda c: c in USE or c == 'indoor').assign(tour=tour, source='tml', file=s))
    if last >= 2026:
        for tour, n in (('atp', 'ongoing_tourneys'), ('atp', 'challenger_ongoing_tourneys'), ('wta', 'wta_ongoing_tourneys')):
            f = RAW / 'tml_sealed' / (n + '.csv')
            if f.exists() and f.stat().st_size > 600:
                out.append(pd.read_csv(f, low_memory=False, encoding='utf-8-sig', usecols=lambda c: c in USE or c == 'indoor').assign(tour=tour, source='tml', file='ongoing'))
    return pd.concat(out, ignore_index=True)


# ---------------------------------------------------------------- joining
def join(v, s):
    """For each Valuebetennis match, the row of s with the same two players and score within the event window.
    First by exact names; those matches then teach which player number in s belongs to which player in v, and the rest are found by number."""
    v = v[['id', 'day', 'tour', 'w', 'l', 'w_name', 'l_name', 'tag']]
    s = s.assign(row=np.arange(len(s)))[['row', 'tour', 'source', 'winner_id', 'loser_id', 'winner_name', 'loser_name', 'when', 'tag']]
    keys = {n: name_key(n) for n in set(v.w_name) | set(v.l_name) | set(s.winner_name) | set(s.loser_name)}
    v = v.assign(wk=v.w_name.map(keys), lk=v.l_name.map(keys))
    s = s.assign(wk=s.winner_name.map(keys), lk=s.loser_name.map(keys))

    def pairs(on_v, on_s):
        m = v.merge(s, left_on=['tour', 'tag', *on_v], right_on=['tour', 'tag', *on_s], suffixes=('', '_s'))
        g = (m.day - m.when).dt.days
        return m[g.between(-9, 16)].assign(gap=g.abs())
    m = pairs(['wk', 'lk'], ['wk', 'lk'])
    votes = pd.concat([m[['source', 'tour', 'w', 'winner_id']].set_axis(['source', 'tour', 'p', 'q'], axis=1), m[['source', 'tour', 'l', 'loser_id']].set_axis(['source', 'tour', 'p', 'q'], axis=1)])
    # second round of teaching: one player already known, same score, same days, one shared surname
    for _ in range(2):
        c = votes.groupby(['source', 'tour', 'q', 'p']).size().rename('n').reset_index().sort_values('n', ascending=False)
        c = c.drop_duplicates(['source', 'tour', 'q']).drop_duplicates(['source', 'tour', 'p'])
        known = c.set_index(['source', 'tour', 'q']).p
        look = lambda col: known.reindex(pd.MultiIndex.from_arrays([s.source, s.tour, s[col]])).to_numpy()
        s = s.assign(wp=look('winner_id'), lp=look('loser_id'))
        a = pairs(['w'], ['wp'])
        b = pairs(['l'], ['lp'])
        same = lambda x, y: [bool({t for t in i.split() if len(t) > 3} & {t for t in j.split() if len(t) > 3}) for i, j in zip(x, y)]
        a, b = a[same(a.lk, a.lk_s)], b[same(b.wk, b.wk_s)]
        votes = pd.concat([votes, a[['source', 'tour', 'l', 'loser_id']].set_axis(votes.columns, axis=1), b[['source', 'tour', 'w', 'winner_id']].set_axis(votes.columns, axis=1)])
    m = pd.concat([m, pairs(['w', 'l'], ['wp', 'lp']), a, b]).sort_values('gap').drop_duplicates(['id', 'source']).drop_duplicates('row')
    return m[['id', 'row', 'source']], known


def tag(sets):
    return ' '.join('%d-%d' % x for x in sets)


def build(last):
    allowed(last)
    t0 = time.time()
    v = vbt(last)
    parsed = [parse(x) for x in v.score]
    v['sets'], v['status'] = [p[0] for p in parsed], [p[1] for p in parsed]
    v['tag'] = [tag(x) if x else k for x, k in parsed]
    old = sackmann(HISTORY, FIRST_VBT - 1)
    new = pd.concat([sackmann(FIRST_VBT, last), tml(last)], ignore_index=True)
    for d in (old, new):
        p = [parse(x) for x in d.score]
        d['sets'], d['status'] = [x[0] for x in p], [x[1] for x in p]
        d['tag'] = [tag(x) if x else k for x, k in p]
        d['when'] = pd.to_datetime(d.tourney_date.astype(str).str[:8])
    for c in ['minutes'] + [w + k for w in ('winner_', 'loser_') for k in ('ht', 'age', 'rank')] + [w + k for w in ('w_', 'l_') for k in STATS]:
        new[c] = pd.to_numeric(new[c], errors='coerce')         # one 2025-26 file writes some counts as text
    links, known = join(v, new)
    # statistics: TennisMyLife first, Sackmann where it has none
    who = ['winner_hand', 'winner_ht', 'winner_age', 'winner_rank', 'winner_entry', 'loser_hand', 'loser_ht', 'loser_age', 'loser_rank', 'loser_entry']
    cols = who + [s + k for s in ('w_', 'l_') for k in STATS] + ['indoor']
    if 'indoor' not in new:
        new['indoor'] = None
    v = v.set_index('id')
    got = {src: new.loc[z.row, cols].set_axis(z.id.to_numpy(), axis=0) for src, z in links.groupby('source')}
    best = got['tml'].combine_first(got['sack']) if 'tml' in got else got['sack']
    v = v.join(best.reindex(v.index))
    v['surface'] = np.where((v.indoor == 'I') & (v.surface == 'hard'), 'indoor', v.surface)
    v = v.reset_index()
    # history before 2021, carried over to the same player numbers
    k = known[known.index.get_level_values(0) == 'sack'].droplevel(0)
    num = lambda col: k.reindex(pd.MultiIndex.from_arrays([old.tour, old[col]])).to_numpy()
    for side, col in (('w', 'winner_id'), ('l', 'loser_id')):
        z = num(col)
        old[side] = np.where(np.isnan(z.astype(float)), -pd.to_numeric(old[col], errors='coerce').fillna(0), z.astype(float)).astype('int64')
    old['level'] = np.select([old.tourney_level.eq('G'), old.tourney_level.isin(['M', 'PM', 'P']), old.tourney_level.eq('D'), old.file.str.contains('futures'), old.tourney_level.eq('C')],
                             ['slam', 'masters', 'team', 'itf', 'chall'], np.where(old.file.str.contains('itf'), 'itf', 'tour'))
    old['code'] = old['round'].map({'Q1': 1, 'Q2': 2, 'Q3': 3, 'R128': 4, 'R64': 5, 'R32': 6, 'R16': 7, 'RR': 8, 'QF': 9, 'SF': 10, 'BR': 11, 'F': 12}).fillna(4)
    stretch = np.where(old.level.eq('slam') & (old.code >= 4), 2, 1)
    old['when'] = old.when + pd.to_timedelta(old['round'].map(ROUND_DAY).fillna(1) * stretch, unit='D')
    old['surface'] = old.surface.map(SURFACE)
    h = pd.DataFrame({'id': -np.arange(1, len(old) + 1), 'when': old.when, 'day': old.when, 'timed': False, 'event': old.tourney_name, 'w_name': old.winner_name, 'l_name': old.loser_name,
                      **{c: old[c] for c in ['tour', 'level', 'code', 'surface', 'w', 'l', 'score', 'minutes', 'sets', 'status', 'best_of'] + who + [s + q for s in ('w_', 'l_') for q in STATS]}})
    d = pd.concat([h, v.drop(columns=['tag'])], ignore_index=True)
    d['surface'] = d.surface.fillna('hard')
    for c in ['best_of', 'code']:
        d[c] = d[c].astype('int16')
    for s in ('w', 'l'):                                        # statistics that contradict themselves are dropped
        n = d[s + '_svpt']
        bad = ~((n >= 12) & (n <= 400) & (d[s + '_1stIn'] <= n) & (d[s + '_1stWon'] <= d[s + '_1stIn']) & (d[s + '_2ndWon'] <= n - d[s + '_1stIn']))
        d.loc[bad, [s + '_' + q for q in STATS]] = np.nan
    d = d.sort_values(['day', 'when', 'id'], kind='stable').reset_index(drop=True)
    d['sets'] = d.sets.map(lambda z: [list(x) for x in z])
    OUT.mkdir(parents=True, exist_ok=True)
    d.to_parquet(OUT / ('matches_%d.parquet' % last))
    known.rename('p').reset_index().set_axis(['source', 'tour', 'q', 'p'], axis=1).astype({'q': str}).to_parquet(OUT / ('ids_%d.parquet' % last))
    print('%d matches, %d with prices at the open, %d with serve statistics, %.0f s' % (len(d), d.w_open.notna().sum(), d.w_svpt.notna().sum(), time.time() - t0))
    return d


def matches(last):
    allowed(last)
    return pd.read_parquet(OUT / ('matches_%d.parquet' % last))


# ---------------------------------------------------------------- refreshing
def fetch(url, path):
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=120) as r:
        raw = r.read()
    if len(raw) < 300:
        raise RuntimeError('REPLY_TOO_SHORT ' + url)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.part')
    tmp.write_bytes(raw)
    os.replace(tmp, path)
    return len(raw)


def refresh(year=None):
    """The files that change: this season's results and prices, statistics, and events in progress."""
    year = year or pd.Timestamp.now('UTC').year
    done, failed = {}, {}
    todo = [('https://www.valuebetennis.com/datasets/valuebetennis-matchs-%d.csv' % y, folder('vbt', y) / ('%d.csv' % y)) for y in {year, year - 1}]
    for y in {year, year - 1}:
        todo += [('https://stats.tennismylife.org/data/%s' % a, folder('tml', y) / b) for a, b in (('%d.csv' % y, '%d.csv' % y), ('%d_challenger.csv' % y, '%d_challenger.csv' % y), ('%d_wta.csv' % y, '%d_wta.csv' % y), ('atp_quali/%d_atp_quali.csv' % y, '%d_quali.csv' % y))]
    todo += [('https://stats.tennismylife.org/data/%s.csv' % n, RAW / 'tml_sealed' / (n + '.csv')) for n in ('ongoing_tourneys', 'challenger_ongoing_tourneys', 'wta_ongoing_tourneys')]
    for url, path in todo:
        try:
            done[path.name] = fetch(url, path)
        except Exception as e:                                  # an old copy stays in place
            failed[url] = repr(e)[:120]
        time.sleep(.7)
    (STORE / 'refresh.json').write_text(json.dumps({'at': pd.Timestamp.now('UTC').isoformat(), 'done': done, 'failed': failed}, indent=1))
    return done, failed


if __name__ == '__main__':
    if sys.argv[1] == 'refresh':
        print(refresh())
    else:
        build(int(sys.argv[2]))
