"""The paper ledger: a text file that can only grow. Each line carries the fingerprint of the line before it, so an edit or a
deletion anywhere breaks every line after it, and each push to GitHub dates it from outside.

kinds: forecast (every match we price, bet or not), bet, close (last sharp price before the start), result, research, note,
late (rule LATE's one forecast of a match, bet or not), check (the fingerprint of the AI layer's verdict on a match, beside LATE), verdict (what it was, once the match is over),
asked (LATE's bet at Betfair, whose prices come late: it becomes a bet only if a later reading still shows the price),
ai (the fingerprint of rule AI's forecast of a match), aisaid (its numbers, once the match is over)"""
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

FILE = Path(os.environ.get('GENESIS_TENNIS_LEDGER', Path(__file__).resolve().parent / 'paper' / 'ledger.jsonl'))
FIRST = '0' * 64


def _seal(prev, body):
    return hashlib.sha256((prev + json.dumps(body, sort_keys=True, separators=(',', ':'), ensure_ascii=False)).encode()).hexdigest()


def read(path=None, check=True):
    path = path or FILE
    if not path.exists():
        return []
    out, prev = [], FIRST
    for n, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        r = json.loads(line)
        sha = r.pop('sha')
        if check and (r['prev'] != prev or _seal(prev, {k: v for k, v in r.items() if k != 'prev'}) != sha):
            raise ValueError('LEDGER_BROKEN at line %d' % n)
        prev, r['sha'] = sha, sha
        out.append(r)
    return out


def add(rows, path=None):
    """rows: [(kind, dict)]. Checks the whole chain first, then appends in one write."""
    path = path or FILE
    if not rows:
        return []
    path.parent.mkdir(parents=True, exist_ok=True)
    old = read(path)
    prev, n, out = (old[-1]['sha'] if old else FIRST), len(old), []
    for kind, r in rows:
        n += 1
        body = {'n': n, 'kind': kind, 'at': datetime.now(timezone.utc).isoformat(timespec='seconds'), **json.loads(json.dumps(r, default=_plain))}
        sha = _seal(prev, body)
        out.append({**body, 'prev': prev, 'sha': sha})
        prev = sha
    with open(path, 'a', encoding='utf-8', newline='\n') as f:
        f.write(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in out))
        f.flush()
        os.fsync(f.fileno())
    return out


def _plain(x):
    return x.item() if hasattr(x, 'item') else str(x)
