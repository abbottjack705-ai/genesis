"""Freeze the code before the exam. usage: python work/lock.py"""
import json, sys
from pathlib import Path
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import exam
p = exam.HERE / 'LOCKED.json'
if p.exists(): raise SystemExit('already locked')
p.write_text(json.dumps({'locked': pd.Timestamp.now('UTC').isoformat(timespec='seconds'), 'files': exam.hashes()}, indent=1)); print(p.read_text())
