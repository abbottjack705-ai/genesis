"""How did it end? Scores from ESPN (tour matches, minutes after the end) and Valuebetennis (every level, daily), and each exchange's own verdict on its own bets."""
import json
import re
import time
from datetime import timedelta

import pandas as pd

import data
import feeds
import keep


def espn(days, tour):
    """[(names a, names b, sets from a's side, status, winner)] for singles that are over"""
    out = []
    for day in days:
        try:
            j, sha, _ = feeds.ask('https://site.api.espn.com/apis/site/v2/sports/tennis/%s/scoreboard?dates=%s' % (tour, day.strftime('%Y%m%d')), 'espn_' + tour)
        except Exception:
            continue
        for e in j.get('events', []):
            for g in e.get('groupings', []):
                if 'singles' not in g['grouping'].get('slug', ''):
                    continue
                for c in g['competitions']:
                    t = c['status']['type']
                    p = c.get('competitors', [])
                    if not t.get('completed') or len(p) != 2 or 'athlete' not in p[0]:
                        continue
                    a, b = p
                    sets = [(int(x['value']), int(y['value'])) for x, y in zip(a.get('linescores', []), b.get('linescores', []))]
                    name = t.get('name', '')
                    status = 'wo' if 'WALKOVER' in name or not sets else 'ret' if 'RETIRED' in name or 'ABANDON' in name or 'DEFAULT' in name else 'done'
                    win = 1 if a.get('winner') else 2 if b.get('winner') else None
                    if win:
                        out.append(dict(a=a['athlete']['displayName'], b=b['athlete']['displayName'], sets=sets, status=status, winner=win, when=c['date'], source='espn', receipt=sha))
        time.sleep(.4)
    return out


def table(newest_only=True, max_age_hours=3):
    """Valuebetennis rows of the last weeks, by our own player numbers. The season file is fetched again at most every few hours."""
    y = pd.Timestamp.now('UTC').year
    out = []
    for yy in ((y,) if pd.Timestamp.now('UTC').dayofyear > 7 else (y - 1, y)):
        f = data.folder('vbt', yy) / ('%d.csv' % yy)
        if not f.exists() or time.time() - f.stat().st_mtime > max_age_hours * 3600:
            try:
                with keep.newer(f):
                    data.fetch('https://www.valuebetennis.com/datasets/valuebetennis-matchs-%d.csv' % yy, f)
            except Exception:
                pass
        if f.exists():
            out.append(pd.read_csv(f, sep=';', encoding='utf-8-sig', low_memory=False, usecols=['date', 'genre', 'joueur1_id', 'joueur2_id', 'vainqueur_id', 'score']))
    if not out:
        return pd.DataFrame()
    d = pd.concat(out)
    d['when'] = pd.to_datetime(d.date, utc=True)
    return d[d.when > pd.Timestamp.now('UTC') - pd.Timedelta(days=21)]


def find(match, rows, tab, people):
    """match: ledger facts (tour, a, b = our numbers, start). -> dict(sets from a's side, status, winner, source) or None"""
    start = feeds.when(match['start'])
    for r in rows:
        if abs((feeds.when(r['when']) - start).total_seconds()) > 40 * 3600:
            continue
        x, y = people.find(r['a'], match['tour']), people.find(r['b'], match['tour'])
        if {x, y} == {match['a'], match['b']}:
            same = x == match['a']
            return dict(sets=[list(s) if same else [s[1], s[0]] for s in r['sets']], status=r['status'], winner=r['winner'] if same else 3 - r['winner'], source=r['source'], receipt=r['receipt'])
    if len(tab):
        z = tab[(tab.genre == match['tour']) & (((tab.joueur1_id == match['a']) & (tab.joueur2_id == match['b'])) | ((tab.joueur1_id == match['b']) & (tab.joueur2_id == match['a']))) & ((tab.when - pd.Timestamp(start)).abs() < pd.Timedelta(hours=40))]
        if len(z):
            r = z.iloc[-1]
            sets, status = data.parse(r.score)                       # written from the winner's side
            win = 1 if r.vainqueur_id == match['a'] else 2
            return dict(sets=[list(s) if win == 1 else [s[1], s[0]] for s in sets], status=status, winner=win, source='valuebetennis', receipt=None)
    return None


SETTLES = {'smarkets', 'kalshi', 'polymarket'}                  # these say in public how they settled a bet; Pinnacle and the bookmakers do not, so theirs are settled from the score


def verdict(bet):
    """The exchange's own settlement of this very bet: 1 won, -1 lost, 0 returned, or what one share paid (between 0 and 1) if it was settled in between; None if not settled yet."""
    ref, side = bet['ref'].rsplit('|', 1)
    try:
        if bet['venue'] == 'smarkets':
            c = feeds.ask(feeds.SMK + 'contracts/%s/' % ref, 'smarkets_result')[0]
            s = str((c.get('contracts') or [c])[0].get('state_or_outcome', '')).lower()
            v = {'winner': 1, 'loser': -1, 'voided': 0, 'void': 0, 'reduced': 0}.get(s)
            return None if v is None else v if side == 'buy' else -v
        if bet['venue'] == 'kalshi':
            k = feeds.ask('https://api.elections.kalshi.com/trade-api/v2/markets/' + ref, 'kalshi_result')[0]['market']
            r = k.get('result')
            if r in ('yes', 'no'):
                return 1 if r == side else -1
            v = k.get('settlement_value_dollars')                    # a walkover pays half
            return None if v in (None, '') or k.get('status') not in ('settled', 'finalized', 'determined') else float(v) if side == 'yes' else 1 - float(v)
        if bet['venue'] == 'polymarket':
            k = feeds.ask('https://gamma-api.polymarket.com/markets/' + ref, 'polymarket_result')[0]
            if not k.get('closed') or k.get('umaResolutionStatus') not in ('resolved', None) and k.get('resolutionStatus') != 'resolved':
                return None
            p = float(json.loads(k['outcomePrices'])[int(side)])
            return 1 if p > .99 else -1 if p < .01 else p              # called off: pays the last fair price
    except Exception:
        return None
    return None
