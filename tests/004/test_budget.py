"""Fictional inputs only."""
import sys,unittest,json,tempfile
from pathlib import Path
from fractions import Fraction as Q
from unittest.mock import patch
sys.path.insert(0,'src/004')
import primary as a
import alternate as b
from metrics import cross,enumeration
import storage


def fixture():
    init = dict(problem_num=9,gold_answer='A',all_answers=[['A',2],['B',3],['C',2],[None,1]])
    other = dict(init,regen_answers=[[['B',2,0,0,4,3,1]],[['PARSE_FAILED',1],['A',2]],
                                     [['C',3]],[['C',1]]])
    return init,other


def lines(*rows):
    return '\n'.join(map(json.dumps,rows)).encode()


class Cases(unittest.TestCase):
    def test_pool(self):
        x,y = fixture()
        args = lines(x,dict(x,problem_num=3)),lines(dict(y,problem_num=3),y)
        d = a.admit(*args)
        self.assertEqual(d,b.parse(*args))
        self.assertEqual(list(d),[3,9])
        self.assertEqual((list(d[9][1]),list(d[9][2])),([0,1,2],[0,2]))
        self.assertEqual(d[9][3]['drop_r_parse'],1)
        with tempfile.TemporaryDirectory() as tmp,patch.object(storage,'P',Path(tmp)):
            y['all_answers'] = x['all_answers'][::-1]
            for parse in (a.admit,b.parse):
                with self.assertRaises(ValueError):
                    parse(lines(x),lines(y))

    def test_cutoffs(self):
        V = {0:['A',2],1:['B',3],2:['C',2]}
        W = {0:['B',2],2:['C',3]}
        flow = [0,1,2,0,2]
        for cut in (a.consume,b.prefix):
            _,lanes = cut(V,W,flow,7)
            self.assertEqual([(lanes[k]['paid'],lanes[k]['cost'],lanes[k]['stop'][0]) for k in 'MIG'],
                             [([0,1,2],7,4),([0,2,0],6,5),([0],4,3)])
            _,lanes = cut(V,W,[1,1,1,0,0,0,0],7)
            self.assertEqual(lanes['M']['stop'][0],3)
            self.assertEqual(lanes['I']['paid'],[0]*3)
            self.assertEqual(cut(V,W,[0],1)[1]['G']['paid'],[])
            self.assertEqual(cut(V,W,[0,0,0],4)[1]['G']['paid'],[0])
            self.assertEqual(cut(V,W,[0,2,0,0],4)[1]['G']['stop'][0],2)
            with self.assertRaises(RuntimeError):
                cut(V,W,[0],7)

    def test_hand_votes(self):
        cases = [('AAA','BBB',['AB']*4),('AAB','BCC',['ABC','ABC','B','B']),
                 ('AAABF','BCDEG',['A','A','A','B']),('AAAAB','BCCCB',['A','B','A','B']),
                 ('','',['']*4),('AAA','AAA',['A']*4)]
        for x,y,expected in cases:
            V = {i:[v,1] for i,v in enumerate(x)}
            W = {i:[v,1] for i,v in enumerate(y)}
            lanes = {k:dict(paid=list(V)) for k in 'MIG'}
            score,top,_ = a.ballots(V,W,lanes)
            self.assertEqual((score,top),b.classify(V,W,lanes)[:2])
            for m,ref in zip('LCTE',expected):
                self.assertEqual(top[m],list(ref))
                for g in 'ABZ':
                    self.assertEqual((Q(int(g in top[m]),len(top[m]) or 1),top[m][:1]==[g]),
                                     (Q(1,len(ref)) if g in ref else 0,ref[:1]==g))
            if x=='AAB':
                self.assertEqual(len([v for v in score['L'] if v!='A' and score['L'][v]==2]),2)
            if x=='AAAAB':
                self.assertEqual(top['L'][0],'A')
                self.assertEqual(top['C'][0],'B')

    def test_invariance(self):
        V = {0:['A',89000],1:['B',86000],2:['C',82000]}
        W = {0:['C',30000],1:['A',9000],2:['A',1000]}
        first = a.score(V,W,'A',40000001)
        self.assertEqual(first,b.replay(V,W,'A',0,0,1))
        self.assertEqual(first['paths']['M'],first['paths']['I'])
        absent = a.score(V,W,'Z',40000001)
        for k in ['stream','paths','scores','tops']:
            self.assertEqual(first[k],absent[k])
        self.assertFalse(any(absent['row'][m+'_in'] for m in 'MIPLCTE'))
        rename = lambda pool:{j:['q'+s,c] for j,(s,c) in pool.items()}
        renamed = a.score(rename(V),rename(W),'qA',40000001)
        self.assertEqual(first['stream'],renamed['stream'])
        self.assertEqual(first['row'],renamed['row'])
        self.assertEqual({m:{'q'+x:y for x,y in s.items()} for m,s in first['scores'].items()},
                         renamed['scores'])
        empty = a.score({0:['A',250001]},{0:['B',1]},'A',40000001)
        self.assertTrue(all(empty['row'][m+'_top']==0 for m in 'MIPLCTE'))

    def test_off_diagonal(self):
        for args in [([0,0,1,Q(1,2)],[0,1,0,Q(1,3)],[0,0,1,1],[0,1,0,1]),
                     ([1]*4,)*4,([0]*4,)*4,([0]*4,[0]*4,[1]*4,[1]*4)]:
            self.assertEqual(cross(*args),enumeration(*args))


if __name__=='__main__':
    unittest.main(verbosity=2)
