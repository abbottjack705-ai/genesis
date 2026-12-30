#!/bin/bash
# The whole draw of GAP_RULES.md, one after the other, then more in the same way until there are 150 bets. Reads no result until then.
cd "$(dirname "$0")/.."
while pgrep -f "gap2.py main 1600" > /dev/null; do sleep 20; done
python3 work/gap1.py KXITFWMATCH KXWTACHALLENGERMATCH
python3 work/gap2.py main 1600; python3 work/gap2.py chall 400; python3 work/gap2.py itf 400
a=1600; b=400
for i in $(seq 1 12); do
  n=$(python3 work/gap4.py count | grep -o 'bets [0-9]*' | grep -o '[0-9]*'); echo "bets so far: $n"
  [ "$n" -ge 150 ] && break
  a=$((a + 400)); b=$((b + 100)); python3 work/gap2.py main $a; python3 work/gap2.py chall $b; python3 work/gap2.py itf $b
done
python3 work/gap4.py score
