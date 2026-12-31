"""The paper desk. One round: read every price, recognise the matches, forecast, decide, write down, watch the close, settle, publish the page.

    python desk.py once            one round
    python loop.py 24              rounds for 24 hours: every 10 minutes, every 4 when a match is near its start
    python loop.py 1 --desk=pc --push    the same, as the desk named "pc", with the record pushed to GitHub
    python desk.py claim --desk=pc take the ledger over from any other desk
    python desk.py update          bring this folder, code included, level with GitHub
    python desk.py teach           refresh the data and teach the models again (also done by itself when the brain is a day old)

Paper only. Nothing here can log in anywhere, place a bet or move money."""
import hashlib
import json
import os
import pickle
import subprocess
import sys
import time
from datetime import timedelta
from pathlib import Path

import pandas as pd

import betfair
import brain
import data
import decide
import feeds
import late
import lean
import ledger
import loop
import mend
import players
import price
import proof
import results
import tandem
import think

HERE = Path(__file__).resolve().parent
STATE, BEAT = feeds.LIVE / 'state.json', feeds.LIVE / 'desk.json'
RESEARCH = HERE / 'paper' / 'research'
DESK, PUSH = os.environ.get('GENESIS_TENNIS_DESK', 'cloud'), os.environ.get('GENESIS_TENNIS_PUSH') == '1'
HOURS, CAUGHT, BRAIN_AGE = 96, 3., 24                           # look this far ahead; a price first seen within this many hours of a poll without it is an opening price
CODE = ['betfair.py', 'late.py', 'tandem.py', 'think.py', 'aces.py', 'mend.py', 'models/markets.json.gz', 'brain.py', 'data.py', 'decide.py', 'desk.py', 'feeds.py', 'lean.py', 'ledger.py', 'level.py', 'model.py', 'players.py', 'points.py', 'price.py', 'ratings.py', 'results.py']
hours = lambda a, b: (a - b).total_seconds() / 3600


RUNNING = hashlib.sha256(b''.join((HERE / n).read_bytes() for n in CODE)).hexdigest()[:12]     # taken once, when the program starts


def code():
    return RUNNING


def keep(path, x):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.part')
    tmp.write_text(json.dumps(x, indent=0, default=str), encoding='utf-8')
    os.replace(tmp, path)


def recognise(quotes, people, cache):
    """quotes -> {pair key: match with every venue's quotes turned to the same side}, and the names nobody could place"""
    out, lost = {}, {}
    for q in quotes:
        k = '%s|%s|%s' % (q.tour, q.a, q.b)
        if k not in cache:
            cache[k] = people.pair(q.a, q.b, q.tour)
        if not cache[k]:
            lost.setdefault(q.venue, set()).add((q.a, q.b, q.comp))
            continue
        tour, x, y = cache[k]
        a, b, turned = (x, y, False) if x < y else (y, x, True)
        pair = '%s:%d:%d' % (tour, a, b)
        m = out.setdefault(pair, {'pair': pair, 'tour': tour, 'a': a, 'b': b, 'names': None, 'starts': {}, 'comps': {}, 'quotes': [], 'best_of': {}})
        if m['names'] is None or q.venue == 'pinnacle':
            m['names'] = [q.b, q.a] if turned else [q.a, q.b]
        m['starts'][q.venue], m['comps'][q.venue] = q.start, q.comp
        if q.info.get('best_of'):
            m['best_of'][q.venue] = q.info['best_of']
        r = q.row()
        r['bet'] = tuple(price.mirror(q.bet) if turned else q.bet)
        m['quotes'].append(r)
    for m in out.values():
        m['start'] = feeds.when(next(m['starts'][v] for v in ('pinnacle', 'smarkets', 'kalshi', 'polymarket', 'unibet', 'ladbrokes', 'matchbook') if v in m['starts'])).isoformat(timespec='seconds')
    return out, lost


def placed(q, people, cache, lost):
    """(the pair's key, do the sides have to be turned) of one price, or None"""
    k = '%s|%s|%s' % (q.tour, q.a, q.b)
    if k not in cache:
        cache[k] = people.pair(q.a, q.b, q.tour)
    if not cache[k]:
        lost.setdefault(q.venue, set()).add((q.a, q.b, q.comp))
        return None
    tour, x, y = cache[k]
    return '%s:%d:%d' % (tour, min(x, y), max(x, y)), x > y


def fair_now(m):
    """(chance side 1 wins, source) from the sharpest two-sided price on offer"""
    for v in ('pinnacle', 'smarkets', 'polymarket', 'kalshi'):
        q = [x for x in m['quotes'] if x['venue'] == v and x['bet'][0] == 'win']
        best = {s: max([x['raw'] for x in q if x['bet'][1] == s], default=0) for s in (1, 2)}
        if best[1] and best[2] and .97 < 1 / best[1] + 1 / best[2] < 1.09:
            return (price.fair(best[1], best[2]) if 1 / best[1] + 1 / best[2] > 1 else (1 / best[1]) / (1 / best[1] + 1 / best[2])), v
    return None, None


def notes():
    """Research notes by pair key. A note may stop a match, or lean on it by a bounded amount; it is sealed in the ledger before it counts."""
    out = {}
    for f in sorted(RESEARCH.glob('*.json')) if RESEARCH.exists() else []:
        try:
            r = json.loads(f.read_text(encoding='utf-8'))
            out[r['pair']] = {'file': f.name, 'sha': hashlib.sha256(f.read_bytes()).hexdigest(), 'stop': bool(r.get('stop')), 'lean': max(-.3, min(.3, float(r.get('lean', 0)))), 'why': str(r.get('why', ''))[:400]}
        except Exception:
            print('unreadable research note', f.name)
    return out


def books(m, p, serve, total=None):
    """The market's own joint table and ours. total = (line, chance of over) at the sharp book."""
    sd = brain.spread(m['tour'], m['comp']['level'])
    s = price.strength(p, *total, sd, m['bo']) if total else serve
    return s, price.Book(p, s, sd, m['bo'])


def near_total(exact):
    t = [(abs(v - .5), b[2], v) for b, v in exact.items() if b[0] == 'total' and b[1] == 'over' and b[2] % 1 == .5]
    return min(t)[1:] if t else None


def keep_start(m, s, known):
    """The sharp book takes a match down when play begins, and Kalshi may still give a start hours away. Once the sharp book has named a start,
    only the sharp book can change it; otherwise prices from a match in play would pass for prices before it."""
    if s is not None:
        now = m['starts'].get('pinnacle')
        if now:
            s['pin_start'] = feeds.when(now).isoformat(timespec='seconds')
        elif known and not s.get('pin_start'):                  # a desk that was already running: the start in the ledger, or the last moment the sharp book still quoted it if that was later
            seen = s.get('last') or {}
            s['pin_start'] = max(known, seen['at'], key=feeds.when) if seen.get('source') == 'pinnacle' else known
        m['start'] = s.get('pin_start') or m['start']


def in_time(write, now):
    """A round can take minutes on a busy computer. Nothing about a match is written once it may have started, and no bet on a price seen
    more than three minutes ago: the next round will look again."""
    ok = lambda k, r: k not in ('forecast', 'late', 'bet', 'watch', 'check', 'ai', 'asked') or (hours(feeds.when(r['start']), now) * 3600 > 10 and (k in ('forecast', 'check', 'ai') or hours(now, feeds.when(r['seen'])) * 60 <= 3))
    return [(k, r) for k, r in write if ok(k, r)]


def mended(m, a, final, s_us, market, ours, s_mk, x, sg, first, total):
    """Both tables with the learnt corrections laid over them (best of three, players we know)"""
    anchor = total[0] if total and mend.tested(('total', 'over', total[0])) else None
    return (mend.Mended(market, m['now'], s_mk, x, sg, m['tour'], first, anchor), mend.Mended(ours, final, s_us, x, sg, m['tour'], first, anchor))


def said_of(t):
    """the corrected and the plain chance of one line in each market, written down so that results can judge between them"""
    out = []
    for bet in (('set', 1, 1), ('total', 'over', 21.5), ('hcap', t.fav, -3.5), ('set1total', 'over', 9.5)):
        n, o = t.chance(bet), t.book.chance(bet)
        out.append([list(bet), round(n[0], 4), round(o[0] / (1 - o[1]), 4)])
    return out


def duel(exact, own):
    """The sharp book's own fair chance on its most even line of each market, beside ours. own: the corrected table built from the winner price and our own
    serve strength only, so that it has seen none of the prices it is compared with."""
    out, best = [], {}
    for b, p in exact.items():
        if (b[:3] == ('set', 1, 1) or (b[0] in ('total', 'set1total') and b[1] == 'over') or (b[0] == 'hcap' and b[1] == 1)) and mend.tested(b) and not price.quarter(b):
            if b[0] not in best or abs(p - .5) < abs(best[b[0]][1] - .5):
                best[b[0]] = (b, p)
    for b, p in best.values():
        t = own.chance(b)
        out.append([list(b), round(p, 4), round(t[0] / (1 - t[1]), 4)])
    return out


def round_once(b, people, events, say=print):
    t0, now = time.time(), feeds.now()
    st = json.loads(STATE.read_text()) if STATE.exists() else {'matches': {}, 'names': {}, 'polls': {}}
    quotes, failed = feeds.capture(betfair.sources())
    slow = [q for q in quotes if q.venue == 'betfair']            # late prices, for rule LATE alone: they never meet the others (BETFAIR_RULES.md)
    m_all, lost = recognise([q for q in quotes if q.venue != 'betfair'], people, st['names'])
    betfair.beside(m_all, slow, lambda q: placed(q, people, st['names'], lost), price.mirror)
    book, sealed = ledger.read(), notes()
    remember(st['matches'], book, now)
    by_key, sharp = {}, {r['match']: r['start'] for r in book if r['kind'] == 'forecast' and r['source'] == 'pinnacle'}
    for m in m_all.values():                                      # the same two players met again days later are another match
        old = [k for k, s in st['matches'].items() if k.startswith(m['pair'] + ':') and abs(hours(feeds.when(s['start']), feeds.when(m['start']))) < 60]
        m['key'] = old[-1] if old else '%s:%s' % (m['pair'], m['start'][:10])
        by_key[m['key']] = m
        keep_start(m, st['matches'].get(m['key']), sharp.get(m['key']))
    # ---- first sight, and how sure we are that it was the opening price
    fresh_rows = []
    for k, m in by_key.items():
        p, src = fair_now(m)
        m['now'], m['source'] = p, src
        c = players.competition(list(m['comps'].values()), m['tour'], events)
        m.update(comp=c, bo=5 if (m['tour'] == 'atp' and c['level'] == 'slam' and c['code'] >= 4) else 3)
        if 5 in m['best_of'].values() and c['level'] != 'slam':
            m['bo'] = 5
        m['rated'] = bool(c['rated'] and c['level'] != 'team')
        s = st['matches'].get(k)
        if s is None and p is not None:
            last = st['polls'].get(src)
            caught = src == 'pinnacle' and last is not None and hours(now, feeds.when(last)) <= CAUGHT
            ahead = hours(feeds.when(m['start']), now)
            s = st['matches'][k] = {**({'pin_start': m['start']} if 'pinnacle' in m['starts'] else {}), 'pair': m['pair'], 'tour': m['tour'], 'a': m['a'], 'b': m['b'], 'names': m['names'], 'start': m['start'], 'first': now.isoformat(timespec='seconds'), 'open': p, 'open_source': src, 'fresh': 1. if caught else .5 if ahead > 18 else .25}
        if s is not None:
            if s.get('open_source') != 'pinnacle' and src == 'pinnacle':    # the sharp book has just joined: its first price is the one that counts
                last = st['polls'].get('pinnacle')
                s.update(open=p, open_source=src, fresh=1. if last and hours(now, feeds.when(last)) <= CAUGHT else s['fresh'])
            s['start'], s['names'] = m['start'], m['names']
            if m['rated'] and (s.get('feat_brain') != b['made'] or s.get('feat_event') != c['event']):        # new learning, or a firm has since put a better name to the event
                fresh_rows.append(dict(key=k, start=m['start'], tour=m['tour'], level=c['level'], code=c['code'], surface=c['surface'], best_of=m['bo'], event=c['event'], a=m['a'], b=m['b']))
    # ---- features once for each match and brain
    folder = feeds.LIVE / 'features'
    folder.mkdir(parents=True, exist_ok=True)
    store = folder / ('%s.parquet' % b['made'].replace(':', ''))
    have = pd.read_parquet(store) if store.exists() else None
    later = set()
    if fresh_rows:
        try:
            f = lean.features(fresh_rows)
            have = f if have is None else pd.concat([have[~have.key.isin(f.key)], f], ignore_index=True)
            have.to_parquet(store)
            for r in fresh_rows:
                st['matches'][r['key']].update(feat_brain=b['made'], feat_event=r['event'])
        except Exception as e:                                    # short of memory: these matches wait for the next round, nothing is guessed
            later = {r['key'] for r in fresh_rows}
            failed = dict(failed, ratings=str(e)[-200:])
    ans = {}
    ready = [k for k, m in by_key.items() if m['now'] is not None and m['rated'] and have is not None and k in set(have.key)]
    if ready:
        f = have.set_index('key', drop=False).loc[ready].reset_index(drop=True)
        z = brain.answer(b, f, [st['matches'][k]['open'] for k in ready], [by_key[k]['now'] for k in ready], [st['matches'][k]['fresh'] for k in ready])
        ans = {r.key: r for r in z.itertuples()}
    extra = {}
    if ready and mend.models():
        try:                                                      # the corrections never stop a round: without them the plain table is used, and the page says so
            X, sg = mend.facts(f)
            extra = {k: (X[i], f.iloc[i]) for i, k in enumerate(ready) if by_key[k]['bo'] == 3}
        except Exception as e:
            failed = dict(failed, corrections=str(e)[-200:])
    # ---- rule LATE: its facts are made once for each match, some time before the one look that counts
    decided, stop = {r['match'] for r in book if r['kind'] == 'late'}, late.halted(book)
    left = {k: 60 * hours(feeds.when(m['start']), now) for k, m in by_key.items()}
    due = [k for k in ready if k not in decided and 0 < left[k] <= late.AHEAD and late.stale(st['matches'][k], b['made'])]
    if late.make_now([(left[k], by_key[k]['comp']['level']) for k in due], think.is_on()) and (feeds.LIVE / 'walk' / 'people.parquet').exists():
        try:
            got = lean.late_facts([dict(key=k, start=m['start'], tour=m['tour'], level=m['comp']['level'], surface=m['comp']['surface'], best_of=m['bo'], event=m['comp']['event'], a=m['a'], b=m['b'], opened=st['matches'][k]['open']) for k in due for m in [by_key[k]]],
                                  have[have.key.isin(due)].drop_duplicates('key', keep='last'))
            for k, (c, one, two) in got.items():
                st['matches'][k]['late'] = {'c': c, 'known': [one, two], 'brain': b['made'], 'open': st['matches'][k]['open'], 'event': by_key[k]['comp']['event']}
        except Exception as e:                                    # short of memory, or a fault: LATE says nothing about these matches; the other rules go on
            failed = dict(failed, late=str(e)[-200:])
    # ---- the AI layer: verdicts that have come in, and at most one new question. It stands beside LATE and changes nothing (AI_RULES.md)
    try:
        checks = think.opened(book) + think.turn([dict(key=k, names=m['names'], event=m['comp']['event'], level=m['comp']['level'], code=m['comp']['code'], surface=m['comp']['surface'], start=m['start'], minutes=left[k], now=m['now'], source=m['source'], rated=m['rated'], c=(st['matches'][k].get('late') or {}).get('c'), quotes=m['quotes'] + m.get('delayed', [])) for k, m in by_key.items() if m['now'] is not None and k in st['matches']],
                            late, decided, {r['match'] for r in book if r['kind'] == 'check'}, now, lambda k: tandem.known(have[have.key == k].iloc[-1]) if have is not None and (have.key == k).any() else None)
    except Exception as e:
        checks, failed = [], dict(failed, think=str(e)[-200:])
    picks = {}                                                    # rule AI: what its one reader picked in the last minutes, to be bet at this round's prices (AI_BET_RULES.md)
    try:
        checks += tandem.opened(book, think.ROOT) + (tandem.new(book, think.ROOT, now) if think.is_on() else [])
        picks, ai_had, ai_stop = tandem.waiting(book + [dict(r, kind=k) for k, r in checks], think.ROOT, now), tandem.taken(book), bool(tandem.stopped(book))
    except Exception as e:
        failed = dict(failed, tandem=str(e)[-200:])
    # ---- decide
    said = {}
    taken, watched, bets_open = {}, {}, {}
    settled = {r['match'] for r in book if r['kind'] == 'result'}
    closed = {r['match'] for r in book if r['kind'] == 'close'}
    for r in book:
        if r['kind'] == 'forecast':
            said.setdefault(r['match'], []).append(r)
        if r['kind'] in ('bet', 'watch'):
            (taken if r['kind'] == 'bet' else watched).setdefault(r['match'], set()).add((r['group'], r['family']))
        if r['kind'] in ('bet', 'watch', 'asked'):
            bets_open.setdefault(r['match'], []).append(r)
    write, view, why = checks + betfair.taken(book, by_key, now), [], {}
    used = {r['sha256'] for r in book if r['kind'] == 'research'}
    for k, m in sorted(by_key.items(), key=lambda x: x[1]['start']):
        start = feeds.when(m['start'])
        ahead = hours(start, now)
        if m['now'] is None or not 0 < ahead < HOURS or k in closed or k in later:
            continue
        s, a, note = st['matches'][k], ans.get(k), sealed.get(m['pair'])
        exact = decide.sharp(m['quotes'])
        total = near_total(exact)
        final = a.final if a else m['now']
        plain = final
        if note:
            final = decide.S(decide.L(final) + .5 * note['lean'])
            if note['sha'] not in used:
                write.append(('research', {'match': k, 'names': m['names'], 'sha256': note['sha'], 'file': note['file'], 'stop': note['stop'], 'lean': note['lean'], 'why': note['why']}))
                used.add(note['sha'])
        serve = a.serve if a else .635 if m['tour'] == 'atp' else .565
        s_mk, market = books(m, m['now'], serve, total)
        sd = brain.spread(m['tour'], m['comp']['level'])
        ours = price.Book(final, .75 * s_mk + .25 * serve, sd, m['bo'])
        fix, ace, own, bad = None, None, None, proof.failed_kinds()
        if k in extra:
            try:
                x, fr = extra[k]
                fix = mended(m, a, final, .75 * s_mk + .25 * serve, market, ours, s_mk, x, sg, s['open'], total)
                own = mend.Mended(price.Book(m['now'], serve, sd, m['bo']), m['now'], serve, x, sg, m['tour'], s['open'])
                if 'ace1_base' in fr and fr[['ace1_base', 'ace2_base']].notna().all():
                    ace = mend.aces(market, m['now'], s_mk, x, sg, fr, *({c[5:]: fr[c] for c in fr.index if c.startswith('ace%d_' % i)} for i in (1, 2)))
                market, ours, bad = *fix, bad - {'set1total'}      # the corrected set-one totals passed the mark the plain ones failed
            except Exception as e:
                failed = dict(failed, corrections=str(e)[-200:])
        facts = dict(exact=exact, market=market, ours=ours, now=m['now'], final=final, fresh=s['fresh'], rated=bool(a), level=m['comp']['level'], source=m['source'], best_of=m['bo'], minutes=ahead * 60, stop=bool(note and note['stop']), reason=bool(note and note['lean']), failed=bad, mended=mend.models()['id'] if fix else None)
        if not a and m['bo'] == 3 and total is None:
            facts['source'] = 'none' if m['source'] != 'pinnacle' else 'pinnacle'
        others = [price.fair(x, y) for x, y in ((max([q['raw'] for q in m['quotes'] if q['venue'] == v and q['bet'] == ('win', s2)], default=0) for s2 in (1, 2)) for v in feeds.SOURCES if v != m['source']) if x and y and .97 < 1 / x + 1 / y < 1.09]
        judged = [decide.judge(q, facts) for q in m['quotes']]
        s['uk'] = decide.twice(judged, s.get('uk') or {}, now)
        judged = decide.choose(judged, taken.get(k, ()), watched.get(k, ()))
        for j in judged:
            why[j['why']] = why.get(j['why'], 0) + 1
        # every match is forecast in writing: at first sight, and again when the view has moved
        last = said.get(k, [None])[-1]
        row = {'match': k, 'names': m['names'], 'start': m['start'], 'tour': m['tour'], 'level': m['comp']['level'], 'event': m['comp']['event'], 'surface': m['comp']['surface'], 'round': m['comp']['code'], 'best_of': m['bo'], 'source': m['source'], 'open': round(s['open'], 4), 'fresh': s['fresh'],
               'now': round(m['now'], 4), 'sport': round(a.sport, 4) if a else None, 'settle': round(a.settle, 4) if a else None, 'final': round(final, 4), 'before_research': round(plain, 4), 'serve_market': round(s_mk, 4) if total else None, 'serve_ours': round(serve, 4) if a else None,
               'assumed': m['comp']['guess'], 'brain': b['made'], 'code': code()}
        if fix:
            row.update(says=said_of(market), model=mend.models()['id'])
            if m['source'] == 'pinnacle':
                row['duel'] = duel(exact, own)
        if ace:
            row['aces'] = [round(ace[1][0], 2), round(ace[1][1], 2), round(ace[0]['1'][5], 4), round(ace[0]['2'][5], 4), round(ace[0]['both'][10], 4)]      # expected for each; five or more for each; ten or more in the match
        go = [j for j in judged if j['decision'] in ('BET', 'WATCH')]
        if k not in decided and m['source'] == 'pinnacle' and s.get('late') and late.TO <= ahead * 60 <= late.FROM:
            p, js = late.decide(m['quotes'], m['now'], s['late']['c'], decide.GROUP, stop)
            write.append(('late', {'match': k, 'names': m['names'], 'start': m['start'], 'level': m['comp']['level'], 'now': round(m['now'], 4), 'correction': s['late']['c'], 'says': round(p, 4), 'least': [late.least(p), late.least(1 - p)], 'known': s['late']['known'], 'through': b['through'], 'model': late.model()['sha'][:12], 'seen': now.isoformat(timespec='seconds')}))
            go += js
            go += [dict(j, decision='ASKED', then=j['decision'].lower()) for j in late.decide(m.get('delayed', []), m['now'], s['late']['c'], decide.GROUP, stop)[1]]
        if k in picks:
            go += tandem.decide(picks[k], judged, ai_had.get(k, ()), ai_stop)
        if last is None or abs(decide.L(final) - decide.L(last['final'])) > .08 or go:
            write.append(('forecast', row))
        for j in go:
            kind, j = j['decision'].lower(), {x: y for x, y in j.items() if x not in ('decision', 'uk_firm') and (x != 'why' or j['decision'] == 'WATCH')}
            write.append((kind, {'match': k, 'names': m['names'], 'start': m['start'], 'words': price.words(j['bet'], *m['names']), 'uk': j['venue'] in feeds.UK, 'stake': int(kind == 'bet'), **j, 'other_venues_say': round(sum(others) / len(others), 4) if others else None, 'code': code()}))
            bets_open.setdefault(k, []).append({'bet': list(j['bet'])})
        view.append(dict(row, judged=judged, ace=ace, delayed=m.get('delayed', [])))
        # the running picture of the close
        if m['source'] == 'pinnacle' or s.get('last', {}).get('source') != 'pinnacle':
            fair = {}
            for z in bets_open.get(k, []):
                bt = tuple(z['bet'])
                c = market.chance(bt)
                x = exact.get(bt, (m['now'] if bt == ('win', 1) else 1 - m['now']) if bt[0] == 'win' else c[0] / (1 - c[1]))
                fair[json.dumps(bt)] = [round(x, 4), round(c[1], 4), 'exact' if bt in exact or bt[0] == 'win' else 'table']
            s['last'] = {'at': now.isoformat(timespec='seconds'), 'now': round(m['now'], 4), 'source': m['source'], 'serve': round(s_mk, 4) if total else None, 'fair': fair}
    ends = closes(st['matches'], said, closed, now)
    write += [('close', r) for r in ends]
    write += settle_all(book + [dict(r, kind=k) for k, r in write], settled, people, now)
    write = in_time(write, feeds.now())
    ledger.add(write)
    for v in feeds.SOURCES:
        if v not in failed:
            st['polls'][v] = now.isoformat(timespec='seconds')
    st['matches'] = {k: s for k, s in st['matches'].items() if hours(now, feeds.when(s['start'])) < 24 * 20}
    keep(STATE, st)
    keep(feeds.LIVE / 'unmatched.json', {v: sorted(map(list, x)) for v, x in lost.items()})
    keep(feeds.LIVE / 'view.json', view)
    beat = {'at': now.isoformat(timespec='seconds'), 'betfair': betfair.state(), 'prices': len(quotes), 'matches_known': len(by_key), 'matches_priced': len(view), 'matches_unknown': {v: len(x) for v, x in lost.items()}, 'failed': failed, 'written': {k: sum(x[0] == k for x in write) for k in {x[0] for x in write}}, 'passes': why,
            'brain': b['made'], 'learnt_through': b['through'], 'seconds': round(time.time() - t0)}
    keep(BEAT, beat)
    if write or not proof.PAGE.exists() or time.time() - proof.PAGE.stat().st_mtime > 3300:      # the page changes when the record does, and once an hour to show the desk is alive
        proof.publish(view, beat)
    say(json.dumps(beat))
    return view, beat


def remember(matches, book, now):
    """A new or wiped computer picks up every unfinished match from the ledger, first price included, so nothing written down is ever left unsettled."""
    over = {r['match'] for r in book if r['kind'] in ('close', 'result')}
    for r in book:
        if r['kind'] == 'forecast' and r['match'] not in over and r['match'] not in matches:
            tour, a, b, _ = r['match'].split(':')
            matches[r['match']] = {'pair': ':'.join((tour, a, b)), 'tour': tour, 'a': int(a), 'b': int(b), 'names': r['names'], 'start': r['start'], 'first': r['at'], 'open': r['open'], 'open_source': r['source'], 'fresh': r['fresh']}


def closes(matches, said, closed, now):
    """The last picture taken before the start, written down once the match has begun. If none was taken the bet is still settled, without a closing price."""
    out = []
    for k, s in matches.items():
        if k in said and k not in closed and hours(now, feeds.when(s['start'])) >= 0:
            z, start = s.get('last'), feeds.when(s['start'])
            if z is None:
                out.append({'match': k, 'names': s['names'], 'start': s['start'], 'taken_at': None, 'minutes_before': None, 'now': None, 'source': None, 'serve': None, 'fair': {}})
                continue
            out.append({'match': k, 'names': s['names'], 'start': s['start'], 'taken_at': z['at'], 'minutes_before': round(60 * hours(start, feeds.when(z['at']))), 'now': z['now'], 'source': z['source'], 'serve': z['serve'], 'fair': z['fair']})
    return out


def settle_all(book, settled, people, now):
    """Results for matches that should be over. A bet is settled by the exchange that took it as soon as it speaks (a line of kind `settled` if the score is not known yet); if it says nothing within two days, by the score."""
    closes = {r['match']: r for r in book if r['kind'] == 'close'}
    due = {k: r for k, r in closes.items() if k not in settled and hours(now, feeds.when(r['start'])) > 1.25}
    if not due:
        return []
    first = {r['match']: r for r in book if r['kind'] == 'forecast'}
    early = {b.get('n') for r in book if r['kind'] == 'settled' for b in r['bets']} - {None}      # settled by its exchange before the score was known
    days = sorted({(feeds.when(r['start']) + timedelta(days=x)).date() for r in due.values() for x in (0, 1)} & {(now - timedelta(days=x)).date() for x in range(12)})
    rows = [r for t in {k.split(':')[0] for k in due if first[k]['level'] in ('tour', 'masters', 'slam')} for r in results.espn(days, t)]
    tab = results.table() if any(hours(now, feeds.when(r['start'])) > 5 for r in due.values()) else pd.DataFrame()
    out = []
    for k, c in due.items():
        tour, a, b, _ = k.split(':')
        res = results.find({'tour': tour, 'a': int(a), 'b': int(b), 'start': c['start']}, rows, tab, people)
        late = hours(now, feeds.when(c['start']))
        def line(r, v):
            f = c['fair'].get(json.dumps(tuple(r['bet'])))
            return {**({'watch': True} if r['kind'] == 'watch' else {}), 'n': r.get('n'), 'words': r['words'], 'group': r['group'], 'venue': r['venue'], 'rule': r['rule'], 'uk': r['uk'], 'odds': r['odds'], 'outcome': v, 'profit': round(r['odds'] - 1 if v == 1 else -1. if v == -1 else v * r['odds'] - 1 if v else 0., 4), 'settled_by': r['venue'] if own is not None else 'score',
                         'against_close': round((1 - f[1]) * (f[0] * r['odds'] - 1), 4) if f else None}
        mine = [r for r in book if r['kind'] in ('bet', 'watch') and r['match'] == k and r.get('n') not in early]
        own = {id(r): results.verdict(r) if r['venue'] in results.SETTLES else None for r in mine}
        silent = [r for r in mine if own[id(r)] is None and r['venue'] in results.SETTLES]
        if res is None and late <= 24 * 12 or res and silent and late < 48:
            said = [line(r, own[id(r)]) for r in mine if own[id(r)] is not None]
            if said:                                              # the exchange has spoken; the score may take days or never come
                out.append(('settled', {'match': k, 'names': c['names'], 'source': 'the exchange that took it', 'bets': said}))
        elif res is None:
            out.append(('result', {'match': k, 'names': c['names'], 'status': 'never found', 'winner': None, 'sets': [], 'source': None, 'bets': [line(r, own[id(r)]) for r in mine if own[id(r)] is not None]}))
        else:
            out.append(('result', {'match': k, 'names': c['names'], 'status': res['status'], 'winner': res['winner'], 'sets': res['sets'], 'source': res['source'],
                                   'bets': [line(r, own[id(r)] if own[id(r)] is not None else price.settle(tuple(r['bet']), [tuple(z) for z in res['sets']], res['status'], first[k]['best_of'], res['winner'])) for r in mine]}))
    return out


def ready_brain():
    """The models, who is who, and which events exist. Learns again once a day; when the computer is short of memory yesterday's models stay."""
    old = not brain.FILE.exists() or not (feeds.LIVE / 'walk').exists() or time.time() - brain.FILE.stat().st_mtime > BRAIN_AGE * 3600
    if old:
        try:
            lean.teach()
        except Exception as e:
            if not (feeds.LIVE / 'walk').exists():
                raise
            print('learning put off:', str(e)[-600:], flush=True)
    b = pickle.loads(brain.FILE.read_bytes())                    # our own file, written by lean.py
    walk = feeds.LIVE / 'walk'
    e = pd.read_parquet(walk / 'events.parquet')
    return b, players.Players(names=pd.read_parquet(walk / 'names.parquet'), last=pd.Timestamp(json.loads((walk / 'about.json').read_text())['last_day'])), players.events_table(e)


def git(*a, **env):
    return subprocess.run(['git', '-C', str(HERE), *a], capture_output=True, text=True, encoding='utf-8', timeout=180, env={**os.environ, 'GIT_TERMINAL_PROMPT': '0', 'GCM_INTERACTIVE': 'never', **env}, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


def upstream():
    """the branch this folder was cloned from, newly fetched; None when offline"""
    b = git('rev-parse', '--abbrev-ref', 'HEAD').stdout.strip()
    return 'refs/remotes/origin/' + b if git('fetch', '-q', 'origin', b + ':refs/remotes/origin/' + b).returncode == 0 else None


def mine():
    """Only one desk may write the ledger. paper/desk_owner.json on GitHub names it; any other desk stops by itself at its next round."""
    if not PUSH:
        return True
    up = upstream()
    r = git('show', up + ':./paper/desk_owner.json') if up else None
    return r is None or r.returncode != 0 or json.loads(r.stdout).get('desk') == DESK


def at_home():
    """Without --push nothing asks GitHub, so the file here decides: a desk that does not own the ledger may only write to a copy (GENESIS_TENNIS_LEDGER)"""
    f = HERE / 'paper' / 'desk_owner.json'
    return ledger.FILE.resolve() != (HERE / 'paper' / 'ledger.jsonl').resolve() or not f.exists() or json.loads(f.read_text(encoding='utf-8')).get('desk') == DESK


def send(up, files, message):
    """One commit on top of what GitHub has now, holding only these files. Nothing is ever removed there, and this computer's code is never changed."""
    index = {'GIT_INDEX_FILE': str(feeds.LIVE / 'push.index')}
    git('read-tree', up, **index)
    git('add', '--ignore-removal', '--', *[f for f in files if (HERE / f).exists()], **index)
    tree = git('write-tree', **index).stdout.strip()
    if not tree or tree == git('rev-parse', up + '^{tree}').stdout.strip():
        return True
    who = {k: v for r in ('AUTHOR', 'COMMITTER') for k, v in (('GIT_%s_NAME' % r, 'Genesis Tennis desk'), ('GIT_%s_EMAIL' % r, 'desk@genesis-tennis.invalid'))}      # never the owner's own name or address
    extra = os.environ.get('GENESIS_TENNIS_TRAILER', '')
    c = git('commit-tree', tree, '-p', up, '-m', message + ('\n\n' + extra if extra else ''), **who).stdout.strip()
    p = git('push', '-q', 'origin', c + ':refs/heads/' + up.rsplit('origin/', 1)[1])
    if p.returncode:
        print('push failed:', p.stderr[-300:])
        return False
    if git('rev-parse', 'HEAD').stdout.strip() == git('rev-parse', c + '^').stdout.strip():        # nothing else has changed: keep this folder level with GitHub
        git('reset', '-q', '--soft', c)
        git('reset', '-q', '--', 'paper')
    return True


def push():
    """Put the ledger, the page and the research notes on GitHub, when asked to with --push. The push dates the record from outside this computer."""
    if not PUSH:
        return True
    up = upstream()
    if up is None:
        print('offline: the record will be pushed later')
        return False
    there = git('show', up + ':./paper/ledger.jsonl')
    here = ledger.FILE.read_text(encoding='utf-8') if ledger.FILE.exists() else ''
    if there.returncode == 0 and not here.startswith(there.stdout):
        print('push refused: GitHub has ledger lines this computer does not. Two desks have been writing.')
        return False
    return send(up, ['paper/ledger.jsonl', 'paper/PAGE.md', 'paper/ACES.md', 'paper/research'], 'paper(tennis): ledger and page')


def fresh_notes():
    """research notes written elsewhere arrive through GitHub; code never does"""
    if PUSH:
        git('restore', '--source=refs/remotes/origin/' + git('rev-parse', '--abbrev-ref', 'HEAD').stdout.strip(), '--worktree', '--', 'paper/research')


def claim():
    """Make this desk the only one allowed to write. The other one finishes its round, sees the new name and stops."""
    up = upstream()
    if up is None:
        raise SystemExit('cannot reach GitHub: nothing claimed')
    (HERE / 'paper' / 'desk_owner.json').write_text(json.dumps({'desk': DESK}) + '\n', encoding='utf-8', newline='\n')
    if not send(up, ['paper/desk_owner.json'], 'paper(tennis): the ledger moves to the desk named ' + DESK) or not mine():
        git('checkout', '-q', '--', 'paper/desk_owner.json')
        raise SystemExit('this computer cannot push to GitHub: nothing claimed')
    print('the ledger now belongs to the desk named', DESK)


def update():
    """Bring this folder level with GitHub, code included. Refuses unless every ledger line here is already there."""
    up = upstream()
    if up is None:
        raise SystemExit('cannot reach GitHub: nothing updated')
    there, here = git('show', up + ':./paper/ledger.jsonl').stdout, ledger.FILE.read_text(encoding='utf-8') if ledger.FILE.exists() else ''
    if not there.startswith(here):
        raise SystemExit('this computer has ledger lines GitHub does not: push them first')
    git('checkout', '-q', up, '--', 'paper')
    r = git('merge', '-q', '--ff-only', up)
    if r.returncode:
        raise SystemExit('could not update: ' + r.stderr[-300:])
    ledger.read()
    print('up to date at', git('rev-parse', '--short', 'HEAD').stdout.strip())


def pause(view):
    """seconds to the next round"""
    soon = [r for r in view if 0 < hours(feeds.when(r['start']), feeds.now()) < .6]
    return 240 if soon else 600


def main():
    global DESK, PUSH
    flags = [a for a in sys.argv if a.startswith('--')]
    sys.argv = [a for a in sys.argv if not a.startswith('--')]
    DESK, PUSH = next((a[7:] for a in flags if a.startswith('--desk=')), DESK), PUSH or '--push' in flags
    what = sys.argv[1] if len(sys.argv) > 1 else 'once'
    known = ('--push', '--inside', '--desk=')
    if what not in ('once', 'run', 'teach', 'claim', 'update', 'owner') or any(not f.startswith(known) for f in flags):
        print(__doc__)                                           # a word it does not know must never start a round
        raise SystemExit(2)
    if what == 'teach':
        return lean.teach(patience=60)
    if what in ('claim', 'update', 'owner'):
        PUSH = True
        feeds.LIVE.mkdir(parents=True, exist_ok=True)
        return print('mine' if mine() else 'not mine') if what == 'owner' else {'claim': claim, 'update': update}[what]()
    feeds.LIVE.mkdir(parents=True, exist_ok=True)
    if what == 'run':
        raise SystemExit(subprocess.call([sys.executable, '-X', 'utf8', str(HERE / 'loop.py'), *sys.argv[2:], *flags]))
    if '--inside' not in flags and loop.busy():
        raise SystemExit('another desk is running')
    if not mine() or not at_home():
        print('the ledger belongs to another desk now (paper/desk_owner.json): stopping')
        raise SystemExit(loop.OVER)
    fresh_notes()
    view, _ = round_once(*ready_brain())
    push()                                                       # does nothing when neither the ledger nor the page changed
    loop.NEXT.write_text(str(pause(view)))


if __name__ == '__main__':
    main()
