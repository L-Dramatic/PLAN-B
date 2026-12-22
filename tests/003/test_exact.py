"""Only synthetic labels. Run from the repository root."""
import sys
import random
import unittest
from fractions import Fraction as Q
sys.path.insert(0,'src/003')
from methods import evaluate
from second import assess
from exact import Exact
from alternate import Independent, brute


class Synthetic(unittest.TestCase):
    def setUp(self):
        self.main = Exact()
        self.other = Independent()

    def compare(self,x,y,g):
        pairs = list(zip(x,y,strict=True))
        a,p = evaluate(pairs,g,self.main)
        b,r = assess(pairs,g,self.other)
        self.assertEqual(a,b)
        for k in ['scores','labels','tops']:
            self.assertEqual(p[k],r[k])
        return a

    def exhaustive(self,x,y):
        expected = brute(x,y)
        for g in [*expected,'Z']:
            z = self.compare(x,y,g)
            self.assertEqual((z['RND_U'],z['RND_F'],Q(x.count(g)*y.count(g),len(x))),
                             expected.get(g,(0,0,0)))
        for j in (0,1):
            self.assertEqual(sum(v[j] for v in expected.values()),1)

    def test_hand(self):
        for x,y,w in [('AAAB','BCCB','1/2 0 0 1/4 1/2'),('AAAAB','BCCCB','1 0 0 3/5 3/5'),
                      ('AB','BA','1/2 1/2 1/2 1/2 1'),('ABCD','ABCD','1/4 1/4 1/4 1/4 5/8')]:
            self.exhaustive(x,y)
            z = self.compare(x,y,'A')
            self.assertEqual([z[k] for k in ['L_U','C_U','E_U','RND_U','RND_F']],list(map(Q,w.split())))

    def test_edges(self):
        self.assertEqual(self.compare('','','Z')['empty'],1)
        self.assertEqual(self.compare('AAAA','AAAA','A')['no_wrong'],1)
        self.assertEqual(self.compare('AAAAB','BCCCB','Z')['category'],'wrong_diff')
        self.assertEqual(self.compare('AAAAB','BCCCB','A')['category'],'H')
        self.assertEqual(self.compare('AAAAB','BCCCB','B')['category'],'G')
        self.assertEqual(self.compare('BA','AB','A')['RND_F'],0)
        z = self.compare('AAAB','AAAC','A')
        self.assertEqual((z['category'],z['L_share']!=z['C_share']),('unchanged',True))

    def test_stream(self):
        rng = random.Random(1)
        for n in range(1,8):
            for _ in range(7):
                self.exhaustive(rng.choices("ABCD",k=n),rng.choices("ABCD",k=n))


if __name__=='__main__':
    unittest.main(verbosity=2)
