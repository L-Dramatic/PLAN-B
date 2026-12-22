import sys
from pathlib import Path
import unittest
import random
sys.path.insert(0,str(Path('src/002')))
from replay import (ROOT,align,select,inspect,choose,vote,evaluate,auc,why,NA)
from independent import recount


def solve(seq):
    pool = {i:(x,y,5,2) for i,(x,y) in enumerate(seq)}
    paid = list(pool)
    r,w,t = vote(pool,paid)
    keys,l,c = recount(paid,pool)
    assert list(t['L'])==keys
    assert l=={k:2*v for k,v in t['L'].items()}
    assert c=={k:8*v for k,v in t['C'].items()}
    return r,w,t


class Preset:
    def __init__(self,*indices):
        self.seq = indices
    def choices(self,space,k):
        assert k==len(self.seq)
        return self.seq


class Rules(unittest.TestCase):
    def test_member(self):
        names = [ROOT+k for k in ('_init.jsonl','_rm25pct_full_x3.jsonl','wmv_result.json')]
        self.assertEqual(select(names),names[1])
        for bad in (names[::2],names+[names[1]],names+[ROOT+'_rm25pct_full_x1.jsonl'],
                    names+[ROOT+'_init_semantic.jsonl'],names[::2]+[ROOT+'_rm50pct_full_x3.jsonl']):
            with self.assertRaises(ValueError):
                select(bad)

    def test_alignment(self):
        p = {q:dict(problem_num=q,gold_answer='0') for q in (2,1)}
        self.assertEqual([q for q,_,_ in align(p,{1:p[1],2:p[2]})],[2,1])
        with self.assertRaises(ValueError):
            align(p,{1:p[1],2:dict(p[2],gold_answer='9')})

    def test_first_slot_and_balance(self):
        p = dict(all_answers=[['a',2],['b',4],['c',6],['d',1]])
        g = dict(gold_answer='c',all_answers=[['a',2],['b',4],['z',6],[None,1]],
                 regen_answers=[[['PARSE_FAILED',3],['a',7],['a',8]],[],
                                [['c',9,None,None,6]],[['d',1]]])
        d,pool,_ = inspect(p,g)
        self.assertEqual(list(pool),[2])
        self.assertEqual(pool[2],('z','c',6,9))
        self.assertEqual((d['drop_parent'],d['drop_first'],d['answer_mismatch']),(1,2,2))
        self.assertEqual((d['ALL_n'],d['FIRST_n'],d['VALID_n']),(5,3,1))
        self.assertEqual((d['ALL_sum'],d['FIRST_sum'],d['VALID_sum']),(28,13,9))
        self.assertEqual((d['known_total'],d['excluded_known'],d['excluded_unknown']),(26,11,1))
        self.assertEqual((d['qstar'],d['auc'],d['rC']),(0,NA,NA))

    def test_cells(self):
        p = dict(all_answers=[[x,3] for x in 'aaabb'])
        g = dict(**p,gold_answer='a',regen_answers=[[[x,1]] for x in 'aabbd'])
        d,_,_ = inspect(p,g)
        self.assertEqual([d[k] for k in ('CC','CW','WC','WS','WO')],[2,1,0,1,1])
        self.assertEqual(auc(([1,.5],[1,.5])),.5)
        self.assertEqual(auc(([1],[])),NA)

    def test_invalid(self):
        for x in (None,[],[None,5],['PARSE_FAILED',4],['x'],['x','4'],['x',0],['x',.2]):
            self.assertNotEqual(why(x),'ok')
        self.assertEqual(why(['x',.2],False),'ok')

    def test_stream(self):
        r,s = random.Random(45),random.Random(45)
        for _ in range(3):
            for size in (3,11):
                pool = {i:('a','a',1,1) for i in range(size)}
                expected = s.choices(range(size),k=301)
                self.assertEqual(choose(r,pool,301,1000),(expected,None))
                self.assertEqual(r.getstate(),s.getstate())
                expected = s.choices(range(size),k=50)
                self.assertEqual(choose(r,pool,50,5),(expected[:2],[expected[2],2]))
                self.assertEqual(r.getstate(),s.getstate())

    def test_cutoff(self):
        pool = {1:('a','a',2,2),3:('b','b',5,4),7:('c','a',1,1)}
        self.assertEqual(choose(Preset(0,0,1),pool,3,8),([1,1],[3,9]))
        self.assertEqual(choose(Preset(1,2),pool,2,3),([],[3,9]))
        self.assertEqual(choose(Preset(0,1,2),pool,3,6),([1],[3,9]))
        r,w,_ = solve([])
        self.assertEqual((r['cost'],evaluate(r,w,'x')['case']),(0,'none'))

    def test_binary(self):
        for seq in (['BA'],['AB','BA','AA','BB'],['AA','BB','BB','AB']):
            r,w,_ = solve(seq)
            self.assertEqual(w['L'],w['C'])
        self.assertEqual(solve(['BA'])[1]['C'],'B')

    def test_flip(self):
        for seq,n in [(['AB','AC','AC','BB'],2),(['AB','AC','AC','AC','BB'],1)]:
            r,w,_ = solve(seq)
            self.assertEqual((w['L'],w['C'],r['L_top'],r['C_top']),('A','B',n,1))
            before = w.copy()
            self.assertEqual([evaluate(r,w,g)['case'] for g in 'ABC'],['H','G','wrong_diff'])
            self.assertEqual(before,w)


if __name__=='__main__':
    unittest.main(verbosity=2)
