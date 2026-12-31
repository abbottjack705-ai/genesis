"""many independent shuffles: is the bench's score centred on nothing?  usage: null.py K first last"""
import sys
import bench
f = bench.base()
for s in range(int(sys.argv[2]), int(sys.argv[3])):
    name = 'ABDE'[s % 4]
    r, c, w = bench.run(sys.argv[1], name, f, 'shuffled', seed=1000 + 17 * s)
    print(name, s, r['z'], r['weight'], r['gain'], flush=True)
