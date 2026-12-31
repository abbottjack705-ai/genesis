"""Where the tournaments are: place and height above sea of every city, from Open-Meteo's free geocoding service (CC BY 4.0, non-commercial, under 10,000 calls a day). Only city names are sent. Writes built/places.json."""
import json
import re
import time
import urllib.parse
import urllib.request

import pandas as pd

import history as h
import ratings

F = h.OUT / 'places.json'
d = pd.read_parquet(h.OUT / 'matches_2026.parquet', columns=['day', 'event', 'w_close'])
c = ratings.city(d[(d.day >= '2020-06-01')].event).value_counts()
got = json.loads(F.read_text()) if F.exists() else {}
clean = lambda x: re.sub(r'^(m|w|itf|atp|wta|ch|challenger|qualif\w*)\s+|\s+(challenger|qual\w*|open|masters|cup|[ivx]+)$', '', re.sub(r'^(m|w|itf)\s+', '', x)).strip()
seen = {}
todo = [x for x in c.index if x and not got.get(x) and clean(x) and (clean(x) != x or x not in got)]
print(len(c), 'places,', len(todo), 'to ask', flush=True)
for x in todo:
    if clean(x) in seen:
        got[x] = seen[clean(x)]
        continue
    try:
        r = urllib.request.Request('https://geocoding-api.open-meteo.com/v1/search?count=1&language=en&name=' + urllib.parse.quote(clean(x)), headers={'User-Agent': 'private-research/1'})
        y = (json.load(urllib.request.urlopen(r, timeout=20)).get('results') or [None])[0]
        got[x] = {k: y.get(k) for k in ('latitude', 'longitude', 'elevation', 'country_code', 'timezone')} if y else {}
        seen[clean(x)] = got[x]
    except Exception as e:
        print('stopped:', type(e).__name__, str(e)[:80]); break
    time.sleep(.15)
F.write_text(json.dumps(got))
print(len(got), 'known,', sum(bool(v) for v in got.values()), 'found,', c[[x for x in c.index if got.get(x)]].sum() / c.sum())
