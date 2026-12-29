"""Set up a new computer: fetch the past seasons, then teach the models. About ten minutes, once.
The files are other people's work, free for personal use: they stay outside the repository and are never passed on."""
import subprocess
import sys
import time

import data

if __name__ == '__main__':
    todo = []
    for y in range(data.FIRST_VBT, 2027):
        todo.append(('https://www.valuebetennis.com/datasets/valuebetennis-matchs-%d.csv' % y, data.folder('vbt', y) / ('%d.csv' % y)))
        todo += [('https://stats.tennismylife.org/data/%s' % a, data.folder('tml', y) / b) for a, b in (('%d.csv' % y, '%d.csv' % y), ('%d_challenger.csv' % y, '%d_challenger.csv' % y), ('%d_wta.csv' % y, '%d_wta.csv' % y), ('atp_quali/%d_atp_quali.csv' % y, '%d_quali.csv' % y))]
    for url, path in todo:
        if path.exists():
            continue
        try:
            print(path.name, data.fetch(url, path), 'bytes')
        except Exception as e:
            print('could not fetch', url, repr(e)[:100])
        time.sleep(.7)
    if not data.SACK.exists():
        data.SACK.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(['git', 'clone', '-q', '--depth', '1', '--filter=blob:none', '--sparse', 'https://github.com/aneeshers/tennis-sackmann-archive.git', str(data.SACK)], check=True)
        subprocess.run(['git', '-C', str(data.SACK), 'sparse-checkout', 'set', 'atp', 'wta'], check=True)
    import desk
    sys.argv = ['desk.py', 'teach']
    desk.main()
