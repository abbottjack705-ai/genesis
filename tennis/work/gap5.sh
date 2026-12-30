#!/bin/bash
# The whole draw of GAP_RULES.md, one after the other, then more in the same way until there are 150 bets. Reads no result until then.
# (Restarted 30 December 05:55 UTC at 2,400 + 600 + 600 with three workers in place of one; same order, same steps, same stop.)
cd "$(dirname "$0")/.."
a=2400; b=600
for i in $(seq 1 12); do
  python3 work/gap2.py main $a; python3 work/gap2.py chall $b; python3 work/gap2.py itf $b
  n=$(python3 work/gap4.py count | grep -o 'bets [0-9]*' | grep -o '[0-9]*'); echo "bets so far: $n"
  [ "$n" -ge 150 ] && break
  a=$((a + 400)); b=$((b + 100))
done
python3 work/gap4.py score
