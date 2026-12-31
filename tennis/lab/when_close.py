"""How late is the "closing" price of our results source? Compared with Pinnacle's own price history (OddsPapi, on the owner's computer), on the matches of the FIRST UK test only.
No result is read and no price printed: distances and shares only.   python -X utf8 -B lab/when_close.py"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import past_uk
import uk_score as u

AT = [0, 5, 10, 30, 60, 120, 240, 480, 720, 1440, 2880]
said = past_uk.draw('uk_said')
by = u.table('prices')
at = u.data.STORE / 'live' / 'season'
shut = pd.concat([pd.read_parquet(at / ('slim_%s.parquet' % y), columns=['id', 'w_close', 'l_close']) for y in ('2025', '2026') if (at / ('slim_%s.parquet' % y)).exists()]).set_index('id')
shut = dict(zip(shut.index, shut.to_numpy(float)))
lo = lambda p: np.log(p / (1 - p))
D, last, same, lev = [], [], [], []
for i, firms in u.each(said):
    r, pin = u.ours_of(by, said, i), firms.get('pinnacle', {})
    a, b = pin.get(('win', 1)), pin.get(('win', 2))
    if not r or not a or not b:
        continue
    c1, c2 = shut[r[0].id][::1 if r[1] else -1]
    if not (c1 > 1 and c2 > 1):
        continue
    ours = lo(float(u.fair(c1, c2)))
    q = u.fair(u.standing(a, AT), u.standing(b, AT))
    q[0] = u.fair(u.last_standing(a), u.last_standing(b))
    D.append(lo(q) - ours)
    lev.append(str(said['level'][i]))
    grid = np.arange(2880, -1, -2)                                                       # when did Pinnacle last show exactly our "closing" pair?
    x, y = u.standing(a, grid), u.standing(b, grid)
    hit = np.flatnonzero((np.abs(x - c1) < .006) & (np.abs(y - c2) < .006))
    last.append(grid[hit[-1]] if len(hit) else np.nan)
D, last, lev = np.array(D), np.array(last), np.array(lev)
print('matches compared', len(D))
ok = np.isfinite(D)
print('minutes before the start -> middle distance in log-odds, share within .02, how many')
for j, m in enumerate(AT):
    d = np.abs(D[ok[:, j], j])
    print('  %5s  %.4f  %.3f  %d' % ('last' if m == 0 else m, np.median(d), (d < .02).mean(), len(d)))
for g in ('itf', 'chall', 'main'):
    k = (lev == g) if g != 'main' else ~np.isin(lev, ['itf', 'chall'])
    if k.sum() > 30:
        print('  %s: last price %.4f, an hour before %.4f, 4 hours %.4f, 12 hours %.4f' % (g, *(np.nanmedian(np.abs(D[k][:, AT.index(m)])) for m in (0, 60, 240, 720))))
h = last[np.isfinite(last)]
print('our pair was on show at Pinnacle in %.1f%% of matches; last shown, minutes before the start: %s' % (100 * len(h) / len(last), ' '.join('%d%%: %.0f' % (q, np.quantile(h, q / 100)) for q in (10, 25, 50, 75, 90))))
print('worst direction: spread of the last price round ours %.4f, mean %.4f' % (np.nanstd(D[:, 0]), np.nanmean(D[:, 0])))
