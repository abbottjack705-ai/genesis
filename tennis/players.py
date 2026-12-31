"""Who is this, and where are they playing? Names and competitions as four venues write them, turned into our own numbers.
A player who cannot be found with certainty is left out: no forecast is better than a forecast for the wrong person."""
import re

import numpy as np
import pandas as pd

import data
import ratings

ROUND = [(r'\b(q|qual\w*)[- ]?r?(ound)?\s*1\b|\bq1\b', 1), (r'\bq2\b|qual\w* r(ound )?2', 2), (r'\bq3\b|qual\w* (r(ound )?3|final)', 3), (r'\bqual\w*\b', 1), (r'round robin|\brr\b|group stage', 8), (r'round of 128|\br128\b', 4), (r'\bqf\b|quarter', 9), (r'\bsf\b|semi', 10),
         (r'\bfinals?\b|\bf\b', 12), (r'\br4\b|round of 16|\br16\b|4th round', 7), (r'\br3\b|3rd round', 6), (r'\br2\b|2nd round|round of 64', 5), (r'\br1\b|1st round|round of 32', 4)]
MASTERS = ('indian wells', 'miami', 'monte carlo', 'madrid', 'rome', 'canad', 'toronto', 'montreal', 'cincinnati', 'shanghai', 'paris masters', 'doha', 'dubai', 'beijing', 'wuhan', 'riyadh')
SLAMS = ('australian open', 'roland garros', 'french open', 'wimbledon', 'us open')
NOT_RATED = re.compile(r'exhib|six kings|utr|hopman|laver|kooyong|world tennis league|next ?gen|mixed|junior|legends|utr ptt', re.I)


class Players:
    def __init__(m, d=None, names=None, last=None):
        """d: the match table; or names: one line for each (tour, id, name) with its last day and number of matches, and the newest day of all"""
        if d is None:
            return m._index(names, last)
        long = pd.concat([d[['tour', 'day', 'w', 'w_name']].set_axis(['tour', 'day', 'id', 'name'], axis=1), d[['tour', 'day', 'l', 'l_name']].set_axis(['tour', 'day', 'id', 'name'], axis=1)])
        m._index(long.groupby(['tour', 'id', 'name']).day.agg(['max', 'size']).reset_index(), d.day.max())

    def _index(m, g, last):
        g['key'] = g.name.map(data.name_key)
        g = g[g.id > 0].sort_values('max')
        m.g, m.exact, m.last = g, g.groupby(['tour', 'key']).indices, last      # positions, not copies: sixty thousand small tables weigh a lot
        m.word = {}
        for i, (t, k) in enumerate(zip(g.tour, g.key)):
            for w in set(k.split()):
                m.word.setdefault((t, w), []).append(i)

    def find(m, name, tour):
        """our number, or None if unknown or not certain"""
        k = data.name_key(name)
        z = m.exact.get((tour, k))
        if z is not None:
            z = m.g.iloc[z]
            ids = z.id.unique()
            if len(ids) == 1:
                return int(ids[0])
            z = z.groupby('id')['max'].max().sort_values()             # two people with one name: only if one alone is still playing
            return int(z.index[-1]) if (z.iloc[-1] - z.iloc[-2]).days > 700 else None
        words = k.split()
        if len(words) < 2:
            return None
        rows = set()
        for w in words:
            rows |= set(m.word.get((tour, w), []))
        good = set()
        for i in rows:
            r = m.g.iloc[i]
            if (m.last - r['max']).days > 1100:
                continue
            a, b = set(words), set(r.key.split())
            small, big = (a, b) if len(a) <= len(b) else (b, a)
            left = [w for w in small if w not in big]
            whole = len(small) - len(left)
            if whole >= 1 and len(small) >= 2 and max((len(w) for w in small & big), default=0) >= 4 and \
                    (not left or (len(left) == 1 and any(w.startswith(left[0]) or left[0].startswith(w) or (min(len(w), len(left[0])) >= 5 and w[:4] == left[0][:4]) for w in big - small) and (len(left[0]) == 1 or len(left[0]) >= 3))):
                good.add(int(r.id))
        return good.pop() if len(good) == 1 else None

    def pair(m, a, b, tour=''):
        """(tour, number of a, number of b) if both are found in one tour and only one"""
        hit = [(t, m.find(a, t), m.find(b, t)) for t in ((tour,) if tour else ('atp', 'wta'))]
        hit = [h for h in hit if h[1] and h[2] and h[1] != h[2]]
        return hit[0] if len(hit) == 1 else None


PLAIN = {'challenger', 'women', 'singles', 'round', 'robin', 'match', 'open', 'united', 'professional', 'final', 'semi', 'quarter', 'winner', 'tennis', 'qualifying', 'qualifiers', 'qualification', 'tour'}
COUNTRY = {'australia', 'mexico', 'uruguay', 'andorra', 'guatemala', 'malta', 'singapore', 'taipei', 'zealand', 'france', 'spain', 'italy', 'germany', 'china', 'japan', 'korea', 'india', 'brazil', 'argentina', 'chile', 'canada', 'monaco'}      # a firm may add it to the city: it only counts when nothing better does


def places(texts, e):
    """the past events these words speak of: the city before the country, the place more firms name before one that fewer do. The United Cup never by a country's name alone"""
    own = [{w for w in re.findall(r'[a-z]{4,}', x.lower()) if w not in PLAIN} for x in texts if x]
    for skip in (COUNTRY, set()):
        votes = np.array([sum(bool((z - skip) & c) for z in own) if c != {'australia'} else 0 for c in (set(c.split()) for c in e.city)])
        if len(votes) and votes.max():
            return e[votes == votes.max()]
    return e.iloc[:0]


def competition(texts, tour, events):
    """texts: every venue's words for one match. events: past events (tour, level, surface, event, city key, day), newest last.
    Returns level, round code, surface, event label, rated? and what had to be assumed."""
    t = ' | '.join(x for x in texts if x)
    low = t.lower()
    code = next((c for pat, c in ROUND if re.search(pat, low)), None)
    grade = re.search(r'\b([mw])(15|25|35|50|60|75|80|100)\b', low)
    guess = []
    if NOT_RATED.search(t):
        return dict(level='tour', code=code or 8, surface=None, event=re.sub(r'\s+', ' ', texts[0])[:40], rated=False, guess=['exhibition or UTR: never in the learning data'])
    if 'united cup' in low:
        level, find = 'tour', 'australia'
    elif any(s in low for s in SLAMS):
        level, find = 'slam', next(s for s in SLAMS if s in low)
    elif 'davis' in low or 'billie jean' in low:
        level, find = 'team', 'davis'
    elif 'challenger' in low or '125' in low or re.search(r'\bch\b', low):
        level, find = 'chall', None
    elif grade or 'itf' in low:
        level, find = ('itf' if (grade and int(grade[2]) < 25) or tour == 'atp' else 'chall'), None
        if not grade and tour == 'wta':
            guess.append('women\'s ITF grade not stated: taken as W25 or higher')
    else:
        level, find = ('masters' if any(s in low for s in MASTERS) else 'tour'), None
    e = events[events.tour == tour]
    if find:
        hit = e[e.city.str.contains(find, regex=False)]
        same = hit[hit.level == level]
        hit = same if len(same) else hit
    else:                                                         # first among events of this level, then among all
        hit = places(texts, e[e.level == level])
        hit = hit if len(hit) else places(texts, e)
    if len(hit):
        r = hit.iloc[-1]
        surface, event = r.surface, r.event
        if 'united cup' in low:
            surface = 'hard'
        many = hit[hit.day > hit.day.max() - pd.Timedelta(days=800)].surface.nunique()
        if many > 1:
            guess.append('surface has varied at this place: newest used (%s)' % surface)
    else:
        surface, event = None, re.sub(r'\s+', ' ', texts[0])[:40]
    if code is None:
        code = 4
        guess.append('round not stated: taken as the first round')
    return dict(level=level, code=code, surface=surface, event=event, rated=surface is not None, guess=guess + ([] if surface else ['place not in our records: surface unknown']))


def events_table(d):
    e = d[d.day >= d.day.max() - pd.Timedelta(days=1500)].drop_duplicates(['tour', 'level', 'event', 'surface'], keep='last')[['tour', 'level', 'surface', 'event', 'day']]
    return e.assign(city=ratings.city(e.event)).sort_values('day').reset_index(drop=True)
