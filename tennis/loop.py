"""Keeps the desk going without staying in memory: it only waits, and starts one round at a time in a process of its own.

    python loop.py HOURS [--desk=pc] [--push]        rounds for that many hours, every ten minutes, every four near a start

Only one loop runs at a time. It stops by itself when another computer has taken the ledger over."""
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIVE = Path(os.environ.get('GENESIS_TENNIS_DATA', HERE.parent.parent / 'tennis-data')) / 'live'
LOCK, NEXT, LOG = LIVE / 'desk.lock', LIVE / 'next.txt', LIVE / 'desk.log'
OVER, HIDDEN = 3, 0x08000000 if os.name == 'nt' else 0          # desk.py's word for "another desk has the ledger"


def booted():
    """When this computer last started. Both clocks also run while it sleeps, so waking up is never taken for a start"""
    if os.name == 'nt':
        import ctypes
        up = ctypes.windll.kernel32.GetTickCount64
        up.restype = ctypes.c_ulonglong
        return time.time() - up() / 1000
    return time.time() - time.clock_gettime(time.CLOCK_BOOTTIME)


def busy():
    """Is a loop running? A lock from before the computer started belongs to one that died with it"""
    t = LOCK.stat().st_mtime if LOCK.exists() else 0
    return time.time() - t < 1500 and t > booted() - 10


def one(flags, log):
    """One round. The lock is kept young while it runs: a round that also learns can take a quarter of an hour."""
    p = subprocess.Popen([sys.executable, '-X', 'utf8', '-B', str(HERE / 'desk.py'), 'once', '--inside', *flags], cwd=HERE, stdout=log, stderr=log, stdin=subprocess.DEVNULL, creationflags=HIDDEN)
    end = time.time() + 5400
    while True:
        try:
            return p.wait(timeout=60)
        except subprocess.TimeoutExpired:
            LOCK.write_text(str(os.getpid()))
            if time.time() > end:
                p.kill()
                return p.wait()


def main():
    flags = [a for a in sys.argv[1:] if a.startswith('--')]
    hours = next((float(a) for a in sys.argv[1:] if not a.startswith('--')), 24.)
    LIVE.mkdir(parents=True, exist_ok=True)
    log = None
    if sys.stdout is None:                                       # started by Windows without a window: talk to a file, kept small
        log = open(LOG, 'w' if LOG.exists() and LOG.stat().st_size > 5_000_000 else 'a', encoding='utf-8', buffering=1)
        sys.stdout = sys.stderr = log
    if busy():
        raise SystemExit('another desk is running')
    end = time.time() + 3600 * hours
    try:
        LOCK.write_text(str(os.getpid()))
        while True:
            if NEXT.exists():
                NEXT.unlink()
            if one(flags, log) == OVER:
                break
            if time.time() > end:
                break
            LOCK.write_text(str(os.getpid()))
            time.sleep(min(max(int(NEXT.read_text()) if NEXT.exists() else 600, 60), 900))
    finally:
        LOCK.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
