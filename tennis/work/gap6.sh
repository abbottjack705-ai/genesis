#!/bin/bash
# After the main GAP test is finished: the 5,000 ITF matches of the addition to GAP_RULES.md
cd "$(dirname "$0")/.."
while pgrep -f "work/gap5.sh" > /dev/null; do sleep 20; done
python3 work/gap2.py itf 5000
