"""Synthetic material only. No private inputs."""
import sys,unittest,itertools
from fractions import Fraction as Q
from unittest.mock import patch
sys.path.insert(0,'src/006')
import primary as a,alternate as b,admit,public_rows


class Rules(unittest.TestCase):
    def test_cost(self):
        v = {0:['a',2],1:['a',1],2:['b',2],3:['c',3]}
        w = {0:['b',1],1:['a',1],2:['c',2]}
        flow = [3,0,0,1,2]
        self.assertEqual(a.ordering(flow,w,123),[0,1,2])
        self.assertEqual(b.permute(flow,w,123),[0,1,2])
        self.assertEqual(a.ordering([2],w,4),b.permute([2],w,4))
        for cap in (1,3,4,5,6,9):
            for seq in ([],flow,[0,1,2]):
                u = a.evaluate(seq,v,w,'a',cap)
                self.assertEqual(u,b.recompute(seq,v,w,'a',cap))
        z = a.charge(flow,v,w,4)
        self.assertEqual(z['I']['paid'],[0,0])
        self.assertEqual(z['G']['stop'],[3,0,3])
        self.assertEqual(a.evaluate([0,1,2],v,w,'b',9)['row']['G_exact_exhausted'],1)
        self.assertEqual(a.evaluate([0,1,2],v,w,'b',5)['row']['I_exact_exhausted'],1)
        self.assertEqual(a.charge(flow,v,w,1)['I']['paid'],[])

    def test_inputs(self):
        y = dict(gold_answer='a',all_answers=[['a',2],['b',1]],
                 regen_answers=[[['PARSE_FAILED',1],['b',1]],[['b',2],['a',1]]])
        old = {'0'*16}
        self.assertFalse(old.intersection(admit.namespace([1,2],old).values()))
        self.assertEqual(list(admit.parse(y,y,2,2)[2]),[1])
        with patch.object(admit,'check',side_effect=lambda ok,*x:self.assertTrue(ok)):
            with self.assertRaises(AssertionError):
                admit.parse(dict(y,all_answers=[['c',2],['b',1]]),y,2,2)
        for item in ([True,1],[None,1],[1,True],['a',float('inf')],['b',0.5]):
            self.assertFalse(b.valid(item))
            self.assertNotEqual(admit.fields(item)[3],'ok')

    def compare(self,p,r,g='a'):
        s = a.tally(p,p,r)
        self.assertEqual(s,b.table(p,p,r))
        t = a.decide(s)
        self.assertEqual(t,b.select(s))
        d = a.score(s,t,g)
        self.assertEqual(d,b.grade(s,t,g))
        lo,hi = public_rows.bound(d)
        self.assertLessEqual(lo,Q(d['X_U']))
        self.assertLessEqual(Q(d['X_U']),hi)
        for rule in ('U','F'):
            x,j,l,y = [Q(d[k+'_'+rule]) for k in 'XJLR']
            self.assertEqual(l-y,(j-y)+(l-j))
            self.assertEqual(l-y,(x-y)+(j-x)+(l-j))
        return s,t,d

    def test_vectors(self):
        n = 0
        seen = set()
        for size in range(1,7):
            for p,r in itertools.product(itertools.combinations_with_replacement('abcd',size),repeat=2):
                s,t,d = self.compare(p,r)
                seen.add(d['case'])
                n += 1
        self.assertEqual(n,11933)
        self.assertTrue({4,5,6}<=seen)

    def test_order(self):
        s,t,d = self.compare('ab','ba')
        self.assertEqual(t['X'],['b','a'])
        self.assertEqual(t['J'],['a','b'])
        self.assertEqual((d['XL_set'],d['XL_flip']),(0,1))
        self.assertEqual(self.compare('ab','ba','b')[:2],(s,t))
        self.assertEqual(self.compare('cd','dc','c')[2],d)
        self.assertEqual(self.compare('ab','aa')[1]['X'],['a'])

    def test_cubic(self):
        self.assertEqual(self.compare('aba','acc')[0]['C'],dict(a=9,b=1,c=2))
        self.assertEqual(self.compare('aba','cac')[0]['C'],dict(a=3,b=1,c=2))


if __name__=='__main__':
    unittest.main()
