"""Doubles at Kalshi: who are the four players? By name among those who played singles at the same place within the same days, then among all active players of that tour. Two candidates: nobody. No result is read.
Writes built/dbl_who.parquet: one row a match, sides A (first ticker by name) and B, our numbers of the four."""
import json, re, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); import data
O = data.STORE / 'odds'
key = lambda s: data.name_key(str(s).replace('-', ' '))
m = pd.read_parquet(data.OUT / 'matches_2026.parquet', columns=['day', 'tour', 'level', 'event', 'w', 'l', 'w_name', 'l_name']); m = m[m.day >= '2024-07-01']
long = pd.concat([m[['day', 'tour', 'level', 'event', s, s + '_name']].set_axis(['day', 'tour', 'level', 'event', 'p', 'name'], axis=1) for s in 'wl'])
town = lambda s: ' '.join(sorted(re.sub(r'\b[mw]\d+\b|\bitf\b|\bchallenger\b|\d+|\batp\b|\bwta\b', ' ', key(s) if not re.search(r'\d', s) else data.name_key(re.sub(r'\b[MW]\d+\b|\d+', ' ', s))).split()))
long['town'] = long.event.fillna('').map({e: town(e) for e in long.event.fillna('').unique()}); names = {n: tuple(key(n).split()) for n in long.name.unique()}
full = long.sort_values('day').drop_duplicates(['tour', 'p'], keep='last').copy(); full['parts'] = full.name.map(names); n_all = long.groupby(['tour', 'p']).size()
by = {t: {} for t in ('atp', 'wta')}
for r in full.itertuples():
    for w in set(r.parts): by[r.tour].setdefault(w, []).append((r.p, set(r.parts)))
here = {}
dn = lambda d: int((pd.Timestamp(d) - pd.Timestamp(0)).days)
late = long[long.day >= '2026-06-25']; late = late.assign(n=(late.day - pd.Timestamp(0)).dt.days)
for a, b, c, p in zip(late.tour, late.town, late.n, late.p): here.setdefault((a, b, int(c)), set()).add(p)
WHY = {}


def who(name, tour, place, day):
    w = set(key(name).split()) - {'jr'}; w = {x for x in w if len(x) > 1} or w
    c = [p for p, parts in by[tour].get(max(w, key=len), []) if w <= parts] if w else []
    if not c: WHY['no such name'] = WHY.get('no such name', 0) + 1; return 0
    k = [p for p in c if any(p in here.get((tour, place, dn(day) + j), ()) for j in range(-8, 9))]
    if len(k) == 1: WHY['at the same event'] = WHY.get('at the same event', 0) + 1; return k[0]
    if len(c) == 1 and len(k) == 0: WHY['the only one of the name'] = WHY.get('the only one of the name', 0) + 1; return c[0]
    WHY['several'] = WHY.get('several', 0) + 1; return 0


R, out = {}, []
for s, t in (('KXITFDOUBLES', 'atp'), ('KXITFWDOUBLES', 'wta'), ('KXATPCHALLENGERDOUBLES', 'atp')):
    for x in map(json.loads, open(O / ('kalshi_%s.jsonl' % s))): R.setdefault((x['event_ticker'], t, s), []).append(x)
for (e, t, s), z in sorted(R.items()):
    if len(z) != 2: continue
    z = sorted(z, key=lambda x: x['ticker']); rule = z[0]['rules_primary']; g = re.search(r'in the \d{4} (.*?) (?:Round|Quarter|Semi|Final|Qualif|Group)', rule) or re.search(r': (.*?) (?:Round|Quarter|Semi|Final|Qualif)', z[0]['title'] or ''); ev = g.group(1) if g else ''
    end = pd.Timestamp(z[0]['close_time']).tz_localize(None); names4 = [q.strip() for x in z for q in x['yes_sub_title'].split('/')]
    if len(names4) != 4: continue
    p = [who(q, t, town(ev.replace('ATP Challenger', '')), end.normalize()) for q in names4]
    out.append(dict(event=e, series=s, tour=t, place=ev, closed=end, a1=p[0], a2=p[1], b1=p[2], b2=p[3], names=json.dumps(names4), volume=sum(float(x['volume_fp'] or 0) for x in z), stage=(re.search(r'(Round of \d+|Quarterfinal|Semifinal|Final|Qualif\w*)', rule) or [None, ''])[1]))
d = pd.DataFrame(out); d['known'] = (d[['a1', 'a2', 'b1', 'b2']] != 0).sum(axis=1); d.to_parquet(data.OUT / 'dbl_who.parquet')
print(len(d), 'matches |', WHY, '| players known:', d.known.value_counts().sort_index().to_dict(), '|', (d.known == 4).groupby(d.series).mean().round(2).to_dict()); print('places found', (d.place != '').mean().round(3), d.sample(6, random_state=2)[['place', 'names', 'known', 'stage']].to_string())
