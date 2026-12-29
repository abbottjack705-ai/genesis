"""After the exam, diagnosis only (cannot change the verdict): where do OPEN's bets make and lose, and are some first prices simply data errors?"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import data, model
from model import L, S, boot, bets
for kind in ('dry', 'real'):
    q = pd.read_parquet(data.OUT / ('exam_%s_results_a_day_late.parquet' % kind)); q['mv'] = L(q.p_close) - L(q.p_open); b = bets(q, S(q.final), lo=1.2, hi=5.); b = b[b.edge >= .02]; k = q.set_index('id'); b['mv'] = b.id.map(k.mv.abs()); b['grp'] = b.id.map(k.grp); b['turn'] = b.id.map((k.mv.abs() > 1.2)); b['cut'] = b.id.map(1 / k.o1_open + 1 / k.o2_open - 1); b['timed'] = b.id.map(k.timed)
    print('=====', kind, len(b), 'profit', round(b.ret.sum(), 1))
    def line(n, z): print('  %-34s %5d bets  units %+7.1f  return %+5.1f%% [%+.1f %+.1f]  against close %+.1f%%' % (n, len(z), z.ret.sum(), *(100 * x for x in boot(z.ret, z.week)), 100 * z.clv.mean()))
    for lo, hi in ((.02, .03), (.03, .05), (.05, .08), (.08, .15), (.15, 9)): line('edge %.0f to %.0f%%' % (100 * lo, 100 * min(hi, 1)), b[b.edge.between(lo, hi, 'left')])
    line('edge under 15%, no ITF', b[(b.edge < .15) & (b.grp != 'itf')]); line('edge under 15%, main', b[(b.edge < .15) & (b.grp == 'main')])
    line('price later moved over 1.2 (flip)', b[b.turn == True]); line('price moved 0.4 to 1.2', b[(b.mv > .4) & (b.mv <= 1.2)]); line('moved our way, any', b[b.clv > 0]); line('moved against us', b[b.clv <= 0]); line('no close known', b[b.clv.isna()])
    for lo, hi in ((1.2, 1.5), (1.5, 2.0), (2.0, 2.5), (2.5, 3.5), (3.5, 5)): line('odds %.1f to %.1f' % (lo, hi), b[b.odds.between(lo, hi, 'left')])
    print('  share of all matches whose price moved over 1.2: %.4f; among bets %.4f; median first-price cut among bets %.3f, among all %.3f' % ((q.mv.abs() > 1.2).mean(), (b.mv > 1.2).mean(), b.cut.median(), (1 / q.o1_open + 1 / q.o2_open - 1).median()))
