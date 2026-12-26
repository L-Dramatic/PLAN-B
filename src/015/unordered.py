"""Independent unordered multivariate hypergeometric reference."""
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from math import comb


@lru_cache(maxsize=100000)
def enumerate_counts(shape,g,others):
    # First choose gold multiplicity. Count disjoint, unordered selections
    # of the remaining category multiplicities, not sequences of ballots.
    @lru_cache(None)
    def ways(i,left):
        if not left:
            return 1
        if len(others)-i<len(left) or others[i]<left[0] and len(left)==1:
            return 0
        result = ways(i+1,left)
        for v in set(left):
            if others[i]>=v:
                rem = list(left)
                rem.remove(v)
                result += comb(others[i],v)*ways(i+1,tuple(rem))
        return result
    denom = success = 0
    for amount in {0,*shape}:
        tail = list(shape)
        if amount:
            tail.remove(amount)
        weight = comb(g,amount)*ways(0,tuple(tail))
        denom += weight
        if amount==max(shape):
            success += weight
    ways.cache_clear()
    return success,denom*shape.count(max(shape))


def reference(xs,gold,pattern):
    shape = tuple(sorted(Counter(pattern).values(),reverse=True))
    sizes = Counter(xs)
    rest = tuple(sorted((n for k,n in sizes.items() if k!=gold),reverse=True))
    pair = enumerate_counts(shape,sizes[gold],rest)
    assert pair[1]>0
    return F(*pair),pair
