import json, sys
for l in sys.stdin:
    if l[0] == '{':
        r = json.loads(l)
        print('%s %-3s %-8s weight %+.2f [%+.2f %+.2f] z %+.1f p %.3g | gain %+.2f [%+.2f %+.2f] | size %.3f%s' % (r['price'], r['family'], r['mode'], r['weight'], r['lo'], r['hi'], r['z'], r['p'], r['gain'], r['gain_lo'], r['gain_hi'], r['size'], ' | to last price %+.2f [%+.2f %+.2f]' % (r['toclose'], r['toclose_lo'], r['toclose_hi']) if 'toclose' in r else ''))
    else:
        print(l.strip()[:200])
