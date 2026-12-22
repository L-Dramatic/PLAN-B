"""Synthetic only, including all unordered count vectors per side."""
import sys,unittest
from itertools import combinations_with_replacement,product
from fractions import Fraction as Q
sys.path.insert(0,'src/005')
import primary as a
import alternate as b
from stats import classify


class Cases(unittest.TestCase):
    def both(self,stream,V,W,cap):
        nr = a.ordering(stream,W,50000001)
        self.assertEqual(nr,b.permute(stream,W,50000001))
        result = []
        for data in [stream,nr]:
            d = a.evaluate(data,V,W,'A',cap)
            self.assertEqual(d,b.recompute(data,V,W,'A',cap))
            self.assertEqual(d['row']['G_cost'],sum(V[k][1]+W[k][1] for k in d['paths']['G']['paid']))
            result.append(d)
        return result

    def test_filter_and_repeat(self):
        V = {1:['X',1],3:['A',1],11:['B',1],20:['A',1]}
        W = {3:['B',1],11:['A',1],20:['A',1]}
        stream = [1,3,3,11,20,3,11]
        wr,nr = self.both(stream,V,W,4)
        self.assertEqual(wr['paths']['G']['stop'],[4,11,2])
        self.assertEqual(nr['paths']['G']['paid'],[3,11])
        self.assertEqual(nr['row']['R_U'],'1/2')
        self.assertEqual(nr['row']['I_stop'],'exhausted')
        self.assertEqual(nr['row']['G_stop'],'budget')
        self.assertEqual(nr['row']['I_cg'],2)
        # Deduplicating only WR-paid groups would discard the new overflow slot.
        wrong = list(dict.fromkeys(wr['paths']['G']['paid']))
        self.assertNotEqual([W[i][0] for i in wrong],['B','A'])
        self.assertEqual(a.ordering(stream,W,3),[3,11,20])
        self.both([3,3],V,W,1)
        wr,nr = self.both([3,3,3,11,20,3,3],V,W,6)
        paid_only = list(dict.fromkeys(wr['paths']['G']['paid']))
        self.assertEqual(a.evaluate(paid_only,V,W,'A',6)['row']['R_F'],0)
        self.assertEqual(nr['row']['R_F'],1)
        self.assertEqual(nr['tops'],a.evaluate([3,11,20],V,W,'B',6)['tops'])

    def test_cost_and_empty(self):
        V = {2:['A',3],4:['X',1]}
        W = {2:['A',2],4:['Z',1]}
        wr,nr = self.both([2,2,2,2],V,W,7)
        self.assertEqual(nr['row']['G_exact_exhausted'],1)
        self.assertEqual(nr['row']['I_stop'],'exhausted')
        self.assertEqual(wr['row']['G_n'],1)
        self.assertEqual(wr['row']['I_n'],2)
        empty,_ = self.both([2,4],V,W,1)
        for m in 'IPRL':
            self.assertEqual(empty['row'][m+'_U'],'0')
        x = a.evaluate([4,2],V,W,'Z',2)
        self.assertEqual(x['row']['G_cost'],2)
        self.assertEqual(x['row']['R_U'],'1')
        self.assertEqual(x['row']['G_parent'],1)
        self.assertEqual(x['row']['G_child'],1)

    def test_votes(self):
        for p,r in [('AAA','AAA'),('BBB','CCC'),('AB','BA'),('AABBB','AACCC'),('ABC','CBA')]:
            tables,tops,z = a.vote(p,p,r,'A')
            self.assertEqual((tables,tops,z),b.recount(p,p,r,'A'))
            self.assertEqual(a.vote(p,p,r,'B')[:2],(tables,tops))
            self.assertEqual(a.vote(p.lower(),p.lower(),r.lower(),'a')[2],z)
        z = a.vote('AB','AB','BA','A')[2]
        self.assertEqual((z['R_F'],z['L_F'],z['R_U'],z['L_U']),(0,1,'1/2','1/2'))
        z = a.vote('AABBB','AABBB','AACCC','A')[2]
        self.assertEqual((z['P_U'],z['R_U'],z['L_U'],z['L_wtie']),('0','0','1',2))
        for v in [[1,1],[1,0],[1,-1],[0,0],[-1,-1]]:
            self.assertEqual(classify(v),-classify([-x for x in v]))
        self.assertEqual(classify([0,1]),0)

    def test_vectors(self):
        seen = 0
        for n in range(1,7):
            vectors = list(combinations_with_replacement('ABCD',n))
            for p,r in product(vectors,repeat=2):
                s,t,z = a.vote(p,p,r,'A')
                self.assertEqual((s,t,z),b.recount(p,p,r,'A'))
                self.assertTrue(Q(z['lo'])<=Q(z['R_U'])<=Q(z['hi']))
                for k in 'ABCD':
                    self.assertEqual(s['L'].get(k,0),p.count(k)+r.count(k))
                seen += 1
        self.assertEqual(seen,11933)


if __name__=='__main__':
    unittest.main(verbosity=2)
