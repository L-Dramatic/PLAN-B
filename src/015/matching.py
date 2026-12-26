"""Ordered pattern conditional reference via injective subset matching."""
from functools import lru_cache
from fractions import Fraction
from math import perm


@lru_cache(maxsize=100000)
def match(h,gold,rest):
    counts = [h.count(str(i)) for i in range(len(set(h)))]
    winner = counts.index(max(counts))
    n = 1<<len(counts)
    allways,win = [0]*n,[0]*n
    allways[0] = win[0] = 1
    for index,size in enumerate((gold,)+rest):
        new,hit = allways.copy(),win.copy()
        for j,need in enumerate(counts):
            weight = perm(size,need)
            if not weight:
                continue
            bit = 1<<j
            for mask in range(n):
                if mask&bit or not allways[mask]:
                    continue
                new[mask|bit] += weight*allways[mask]
                if j!=winner or index==0:
                    hit[mask|bit] += weight*win[mask]
        allways,win = new,hit
    return win[-1],allways[-1]


def probability(tags,target,h):
    freq = {}
    for a in tags:
        freq[a] = freq.get(a,0)+1
    g = freq.pop(target,0)
    pair = match(h,g,tuple(sorted(freq.values())))
    assert pair[1]>0
    return Fraction(*pair),pair
