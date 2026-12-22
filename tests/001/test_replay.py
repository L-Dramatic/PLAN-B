import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path('src/001')))
from replay import classify, decide, draw, features, macro, order, reason, init_only
from independent import count


class Recording(random.Random):
    def choices(self, *args, **kwargs):
        drawn = super().choices(*args, **kwargs)
        self.output.extend(drawn)
        return drawn


class Stub:
    def __init__(self, seq):
        self.seq = seq

    def choices(self, population, k):
        assert len(self.seq) == k
        return self.seq


class Test(unittest.TestCase):
    def setUp(self):
        self.pool = {0:(4,('a','a')), 2:(5,('b','a')), 3:(2,('c','b'))}

    def test_weights(self):
        for exp, frac in [(1,.5),(3,.125)]:
            self.assertEqual(decide(self.pool,[0,2],exp)['votes'],{'a':1+frac,'b':frac})
            for slots in ([],[0,2],[2,3],[2,2,0,3]):
                r = decide(self.pool,slots,exp)
                self.assertEqual((r['winner'],r['tie'],r['votes']),
                                 count([self.pool[i][1] for i in slots],exp))

    def test_first(self):
        for exp in (1,3):
            r = decide(self.pool,[2],exp)
            self.assertEqual((r['winner'],r['tie']),('b',1))
        self.assertEqual(decide({0:(1,('y',)),1:(1,('x',))},[1,0],1)['winner'],'x')

    def test_empty(self):
        for b in (0,3):
            self.assertEqual(draw(Stub([0,2]),self.pool,2,b),([],0,0))
        self.assertEqual(decide(self.pool,[],3),dict(winner=None,tie=0,votes={}))

    def test_boundary(self):
        self.assertEqual(draw(Stub([0,1,2]),self.pool,3,9),([0,2],3,9))
        self.assertEqual(draw(Stub([0,1,2]),self.pool,3,6),([0],2,4))
        self.assertEqual(draw(Stub([2,2]),self.pool,2,4),([3,3],None,4))

    def test_transition(self):
        self.assertEqual([classify(x,y,'g') for x,y in
                          [('g','g'),('g','a'),('a','g'),('a','a'),('a','b')]],
                         ['CC','CW','WC','WS','WO'])

    def test_slots_labels_cost(self):
        a = dict(all_answers=[['01',2],['PARSE_FAILED',5],['3',7],['4',2],[None,5]])
        b = dict(**a,gold_answer='3',regen_answers=[[['2',1]],[['6',3]],[['3',4]],[],[[None,0]]])
        d,m,p,_ = features(a,a,b)
        self.assertEqual((list(m),list(p),p[2]),([0,2,3],[0,2],(11,('3','3'))))
        self.assertEqual((d['init_n'],d['regen_n'],d['no_regen']),(5,4,1))
        self.assertEqual(d['init_sum']+d['regen_sum'],
                         d['pc_excluded_known']+sum(x[0] for x in p.values()))
        self.assertEqual(d['mv_excluded_known'],10)
        self.assertEqual((d['CC'],d['WO']),(1,1))
        b['gold_answer'] = '2'
        e,m2,p2,_ = features(a,a,b)
        self.assertNotEqual(e['CC'],d['CC'])
        self.assertEqual(decide(p,list(p),3),decide(p2,list(p2),3))
        self.assertEqual((m,p),(m2,p2))

    def test_invalid(self):
        d,p,_ = init_only(dict(all_answers=[['y',5],[None,3],['x',None],['x',0],['PARSE_FAILED',6]]))
        self.assertEqual((d['mv_pool'],d['mv_excluded_known'],d['mv_excluded_unknown']),(1,9,1))
        self.assertEqual((d['init_sum'],d['init_n']),(14,4))
        self.assertEqual(decide(p,[0,0],1)['votes'],{'y':2.})
        self.assertEqual([reason(a) for a in [None,[],[None,5],['PARSE_FAILED',1],
                           ['x'],['x','2'],['x',0],['x',.1]]],
                         ['missing','missing','null','parse','unknown','unknown','nonpositive','nonpositive'])
        self.assertEqual(reason(['x',.1],True),'ok')

    def test_macro(self):
        good = dict(CC=2,CW=0,WS=0,WO=1,WC=0,excluded_C=0,excluded_W=0)
        scores = macro([good,dict(good,CC=0,excluded_C=1),dict(good,WO=0,excluded_W=1),
                        dict(good,CC=0,CW=1,WS=3)])
        self.assertEqual((scores['Qstar'],scores['rC'],scores['rW']),(2,.5,.375))

    def test_orders(self):
        self.assertEqual(order({2:0,1:0},'mv'),[1,2])
        self.assertEqual(order({2:0,1:0},'pc'),[2,1])

    def test_chunk_equivalence(self):
        for seed in (42,45):
            a,b = random.Random(seed),Recording(seed)
            for n,budget in [(5,0),(65545,1000000),(131080,9),(1,500)]:
                expected = a.choices(range(3),k=n)
                seq = [list(self.pool)[i] for i in expected]
                b.output = []
                result = draw(b,self.pool,n,budget)
                self.assertEqual(b.output,expected)
                self.assertEqual(result,draw(Stub(expected),self.pool,n,budget,chunk=n))
                self.assertEqual(result[0],seq[:len(result[0])])
                self.assertEqual(a.getstate(),b.getstate())


if __name__ == '__main__':
    unittest.main(verbosity=2)
