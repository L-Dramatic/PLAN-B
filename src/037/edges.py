"""Only the locked-prediction stage connects directions and preference edges."""
from common import *
from predict import params,match
from prepare import restore
from fractions import Fraction as F
import re
import numpy as np

def edge_projection():
    edges={}
    decode=json.JSONDecoder().raw_decode
    with source('edges.jsonl').open('rb') as stream:
        for raw in stream:
            if not re.search(rb'"head"\s*:\s*"A"',raw):
                continue
            # Only deserialize the three fields authorized for A.
            text=raw.decode()
            def field(k):
                m=re.search('"'+k+r'"\s*:\s*',text)
                return decode(text,m.end())[0]
            key=field('group')
            assert key not in edges
            edges[key]=(list(map(tuple,field('pairs'))),field('credit2'))
    assert len(edges)==160
    return edges

def group_edges(m,pairs):
    assert sorted(m['order'])==list(range(len(m['order'])))
    lookup={index:m['start']+i for i,index in enumerate(m['order'])}
    assert all(m['inverse'][j]==i for i,j in enumerate(m['order']))
    assert len(pairs)==len(set(pairs))>0
    direct=[]
    second=[]
    for a,b in pairs:
        assert a!=b and a in lookup and b in lookup
        direct.append((m['start']+m['inverse'][a],m['start']+m['inverse'][b]))
        second.append((lookup[a],lookup[b]))
    assert direct==second
    return direct,second

def gaps(x,edges,param):
    i,j=np.array(edges).T
    z=x[i]-x[j]
    if param is None:
        return z[:,0]
    r,k,w=param
    return z[:,0]/r+np.einsum('ij,j->i',z[:,1:]/k,w)

def pair_gaps(values,x,pairs,direct,params):
    i,j=np.array(pairs).T
    g=values[i]-values[j]
    alt=gaps(x,direct,params)
    return g,alt,dict(n=len(g),near=int((np.abs(g)<=1.e-6).sum()),error=match(g,alt))

def average(vectors):
    assert len(vectors)==4 and len(set(map(len,vectors)))==1
    return [sum(col)/4 for col in zip(*vectors)]

def put(f,row):
    f.write(json.dumps(row,default=str,separators=(',',':'))+'\n')

