"""Valuebetennis sometimes publishes a season file that ends earlier than the day before's (30 December 2026: six days short). What we already had is not thrown away then."""
import re
from contextlib import contextmanager

LINE = re.compile(rb'^\d+;"?(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)"?;')


def last(raw):
    """the latest date in the last lines of a season file; b'' if there is none"""
    return max((m[1] for m in map(LINE.match, raw[-200_000:].split(b'\n')) if m), default=b'')


@contextmanager
def newer(*paths):
    """Around a download: if a file now ends earlier than it did, the later lines of the old one are put back at its end. A file that is as new or newer is taken as it is."""
    old = {p: p.read_bytes() for p in paths if p.exists()}
    yield
    for p, was in old.items():
        now = p.read_bytes()
        end = last(now)
        if now != was and end and end < last(was):
            p.with_suffix('.part').write_bytes(now.rstrip(b'\r\n') + b'\n' + b'\n'.join(x for x in was.split(b'\n') if (m := LINE.match(x)) and m[1] > end) + b'\n')
            p.with_suffix('.part').replace(p)
            print('%s ends earlier than the copy we had: the later lines were kept' % p.name, flush=True)
