"""No real inputs. Enumerate labeled permutations even when their values coincide."""
import sys,unittest
from itertools import combinations_with_replacement as cwr,permutations,product
from math import factorial
from fractions import Fraction as Q
from collections import Counter
sys.path.insert(0,'src/007')
import rook,derivative,primary,alternate,public_rows


def vectors(n):
    for seq in cwr(range(4),n):
        yield seq,[seq.count(k) for k in range(4)]


class Exact(unittest.TestCase):
    def test_all_hits(self):
        pairs = reachable = 0
        for n in range(1,6):
            for (a,p),(b,r) in product(vectors(n),repeat=2):
                pairs += 1
                h = [0]*(n+1)
                nums = [[0]*4 for _ in h]
                match = {}
                for perm in permutations(range(n)):
                    d = [0]*4
                    for i,j in enumerate(perm):
                        if a[i]==b[j]:
                            d[a[i]] += 1
                    m = sum(d)
                    h[m] += 1
                    for k,v in enumerate(d):
                        nums[m][k] += v
                    match[m] = d
                self.assertEqual(sum(h),factorial(n))
                for k in range(4):
                    self.assertEqual(sum(x[k] for x in nums),factorial(n-1)*p[k]*r[k])
                    self.assertEqual(sum(h[i]*(p[k]+r[k])+6*nums[i][k] for i in range(n+1)),
                                     factorial(n-1)*rook.marginal(p,r)[k])
                for m,count in enumerate(h):
                    self.assertEqual(rook.conditional(p,r,m),(count,nums[m]))
                    self.assertEqual(derivative.compute(p,r,m),(count,nums[m]))
                    if count:
                        reachable += 1
                        d = match[m]
                        result = rook.decide(p,r,d)
                        self.assertEqual(result,derivative.rank(p,r,d))
                        _,_,scores,top = result
                        if not m:
                            self.assertEqual(scores['C'],scores['L'])
                            self.assertEqual(scores['Z'],[v*count for v in scores['L']])
                        if m==n or sum(x+y>0 for x,y in zip(p,r))<=2:
                            self.assertTrue(all(t==top['L'] for t in top.values()))
                        if len(set(a+b))==2:
                            i,j = sorted(set(a+b))
                            self.assertEqual(d[i]-d[j],p[i]+r[i]-n)
                            self.assertEqual(scores['C'][i]-scores['C'][j],4*(scores['L'][i]-scores['L'][j]))
                if len(set(a+b))<=2:
                    def order(k):
                        return sorted(range(4),key=scores[k].__getitem__)
                    self.assertTrue(all(order(k)==order('L') for k in scores))
        self.assertEqual((pairs,reachable),(4877,12218))

    def test_E(self):
        count = 0
        for n in range(1,7):
            for (_,p),(_,r) in product(vectors(n),repeat=2):
                count += 1
                l = [a+b for a,b in zip(p,r)]
                w = max(l[1:])
                args = [n,p[0],r[0],max(p[1:]),max(r[1:]),w,l[1:].count(w) if w else 0]
                lo,hi = primary.bounds(*args)
                fields = 'G_n P_cg R_cg P_wrong R_wrong L_wrong L_wtie'.split()
                self.assertEqual((lo,hi),public_rows.bound(dict(zip(fields,args))))
                s = rook.marginal(p,r)
                u = Q(int(s[0]==max(s)),s.count(max(s)))
                self.assertTrue(lo<=u<=hi)
        self.assertEqual(count,11933)
        self.assertEqual(primary.bounds(0,0,0,0,0,0,0),(0,0))

    def test_examples(self):
        for text,target in [('CBACC','A'),('CCCAB','B')]:
            keys,(p,r,d) = alternate.group('AAABB',text)
            h,v,s,t = rook.decide(p,r,d)
            self.assertEqual(h,48)
            self.assertEqual(dict(zip(keys,v)),dict(A=36,B=12,C=0))
            self.assertEqual([keys[i] for i in t['C']],[target])
            self.assertEqual([keys[i] for i in t['Z']],['A'])
            self.assertEqual((h,v,s,t),derivative.rank(p,r,d))
        for m,want in [(4,(619200,[1054080,587520,737280,97920])),(2,(953568,[926208,369792,562176,48960]))]:
            for fn in [rook.conditional,derivative.compute]:
                self.assertEqual(fn([4,3,2,1],[3,2,4,1],m),want)

    def test_large(self):
        for p,r,d in [([],[],[]),([203],[203],[203]),([203,0],[0,203],[0,0]),
                      ([67,67,67,2],[67,67,67,2],[22,22,22,0]),([1]*203,[1]*203,[0]*203)]:
            x = rook.decide(p,r,d)
            self.assertEqual(x,derivative.rank(p,r,d))
            if p:
                self.assertGreater(x[0].bit_length(),512)
            if len(p)==203:
                self.assertEqual(len(x[3]['Z']),203)
            if not p:
                self.assertEqual(x[:2],(1,[]))

    def test_order(self):
        keys,(p,r,d) = alternate.group('BA','AB')
        x = rook.decide(p,r,d)
        t = {k:[keys[j] for j in v] for k,v in x[3].items()}
        self.assertEqual(t['Z'],['B','A'])
        self.assertEqual(primary.score(t,'A')['Z_F'],0)
        self.assertEqual(primary.score(t,'B')['Z_F'],1)
        self.assertEqual(rook.decide(p,r,d),x)
        self.assertEqual(alternate.group('AB','BA')[0],['A','B'])
        left = [2,3,1,0]
        right = [1,2,2,1]
        actual = [1,1,0,0]
        result = rook.decide(left,right,actual)
        self.assertEqual(result,rook.decide(right,left,actual))
        idx = [3,2,0,1]
        changed = rook.decide(*[[z[i] for i in idx] for z in (left,right,actual)])
        for k in 'LEZC':
            self.assertEqual([result[2][k][i] for i in idx],changed[2][k])
            self.assertEqual(set(result[3][k]),{idx[j] for j in changed[3][k]})
        ids = [1,1,2]
        a,b = {1:['A',2],2:['B',1]},{1:['A',1],2:['C',3]}
        item = dict(paths=dict(I=dict(paid=ids,cost=5,stop=[4,3,250000]),
                               G=dict(paid=ids,cost=10,stop=[4,3,250001])))
        a[3],b[3] = ['C',250000],['B',1]
        _,p,r,row = alternate.payment(item,ids+[3],a,b,False)
        self.assertEqual(row['G_unique'],2)
        self.assertEqual(alternate.group(p,r)[1][2],[2,0,0])


if __name__=='__main__':
    unittest.main()
