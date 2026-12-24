"""Independent aggregation and literal enumeration. No calls to the public metrics."""
from fractions import Fraction as F
from math import sqrt
from itertools import product
from store import *


def enumeration(d):
    options = list(product((0,1),repeat=4))
    values = [sum(x*flag for x,flag in zip(d,mask,strict=True)) for mask in options]
    return [max(v for mask,v in zip(options,values) if ok(*mask)) for ok in
            (lambda a,b,c,e:True,lambda a,b,c,e:a==b and c==e,
             lambda a,b,c,e:a==c and b==e,lambda a,b,c,e:a==b==c==e)]


def audit(out):
    source = read(P/'alternate.json')
    evidence = []
    for ds in DS:
        for m in MODELS:
            passed = []
            for r in REG:
                def table(name):
                    return [x for x in out[name] if (x['dataset'],x['model'],x['regime'])==(ds,m,r)]
                ref = read(P/f'{ds}-{m}-{r}.json')
                data = ref['stats']
                for x in table('budget'):
                    alt = ref['costs'][x['method']]
                    arr = alt[x['field']]
                    check([x[k] for k in ('total','minimum','p50','p90','maximum')]==arr[:5] and
                          abs(x['mean']-arr[0]/60000)<=1e-10 and x['exhausted']==alt['exhausted'] and
                          x['exact_exhausted']==alt['exact'] and x['C_actions']==alt['C'],'budget')
                    if x['field']=='n':
                        check(x['count_two']==arr[5],'count two')
                        if x['method']=='C':
                            if ds=='AIME' and m=='G20':
                                check(arr[5]==9,'nine two-group rows')
                            if ds=='BRUMO' or m=='M14':
                                check(arr[1]==(11 if m=='M14' else 3),'minima',ds,m,r,arr[1])
                positives = subsets = 0
                for rule in 'UF':
                    def select(tab):
                        return [x for x in table(tab) if x['rule']==rule]
                    qs = sorted(data)
                    def field(q,b=None):
                        info = data[q][rule]
                        return info['total'] if b is None else info['blocks'][b-1]
                    def total(k,ids=qs,b=None):
                        return sum(F(field(q,b)[k][0]) for q in ids)
                    for tab in ('summary','block_pairs','question_pairs'):
                        for x in select(tab):
                            k = x.get('metric',x.get('pair'))
                            parts = [field(q,x.get('block'))[k] for q in ([x['qid']] if 'qid' in x else qs)]
                            t = 500 if 'block' in x else 2000
                            n = t*len(parts)
                            z,p,sq,up,dn = [sum(map(F,col)) for col in zip(*parts)]
                            check([x[a] for a in ('n','total','positive','negative','squares','up','down','zero')]==
                                  [n,z,p,z-p,sq,up,dn,n-up-dn] and abs(x['pp']-float(100*z/n))<=1e-10,'paired')
                            if '-' in k:
                                var = (t*sq-sum(F(v[0])**2 for v in parts))/(t-1)
                                check(abs(100*sqrt(var)/n-x['mcse_pp'])<=1e-10,'paired se')
                    for x in select('diagnostics'):
                        q = x['qid']
                        d = data[q][rule]
                        check(all(F(v[0])==x[k] for k,v in d['total'].items()) and
                              all(x[k+'_actions_C']==v for k,v in d['counts'].items()) and
                              all(x['W_'+k]==F(v) for k,v in d['W'].items()),'question')
                        for s in ('00','01','10','11'):
                            check(x['n_'+s]==d['states'][s][0] and x['D_'+s]==F(d['states'][s][1]),'question cell')
                    nets = {}
                    for x in select('states'):
                        s = x['state']
                        rows = [data[q][rule]['states'][s] for q in qs]
                        n,z,p,sq,up,dn = [sum(map(F,col)) for col in zip(*rows)]
                        check((n,z,p,z-p,up,dn,n-up-dn)==tuple(x[k] for k in
                              ('n','net','positive','negative','up','down','zero')) and
                              x['questions']==sum(v[0]>0 for v in rows),'state')
                        nets[s] = z
                    gains = enumeration([nets[k] for k in ('00','01','10','11')])
                    policy, = select('policies')
                    i,c,l,t = map(total,'ICLT')
                    h = min(i+gains[0]-z for z in (i,c,l))/600
                    check(h==policy['H'] and policy['gap']==(i+gains[0]-t)/600 and
                          policy['IC_space']==(i+gains[0]-max(i,c))/600 and
                          [policy['V_'+k]*60000-i for k in ('T','TA','TB','T0')]==gains,'16 tables')
                    a, = select('actual')
                    for k in ('T','TA','TB'):
                        w = sum(F(d[rule]['W'][k]) for d in data.values())/30
                        check(w==a['W_'+k] and a['mixed_'+k]==sum(0<d[rule]['counts'][k]<2000 for d in data.values()),'W')
                    oracle = (sum(max(F(field(q)['I'][0]),F(field(q)['C'][0])) for q in qs)-max(i,c))/600
                    check(oracle==a['question_oracle'],'oracle')
                    if rule=='U' and r=='WR':
                        target = {('AIME','M14'):[4.859935,5.205127,.160833],('AIME','G20'):[.276299,.364457,.066657],
                                  ('BRUMO','M14'):[.500285,1.680091,.846854],('BRUMO','G20'):[-.129860,-.216324,.668607]}
                        values = [(l-i)/600,(c-i)/600,oracle]
                        check(all(abs(float(x)-y)<=1e-6 for x,y in zip(values,target[ds,m])),'old displays',ds,m)
                        evidence.append(dict(ds=ds,m=m,expected=target[ds,m],actual=values))
                        if ds=='BRUMO':
                            passed.extend([h>=F(1,4),min(t-z for z in (i,c,l))>=150,t>total('TA'),t>total('TB'),
                                           len(set(x['action'] for x in source[m]['T'].values()))==2])
                    if ds=='BRUMO' and rule=='U':
                        passed.append(sum(F(d[rule]['W']['T']) for d in data.values())>0)
                    for tab in ('actual','blocks','leave_one_out','sensitivity'):
                        for x in select(tab):
                            name = x['subset']
                            ids,b = qs,None
                            if tab=='sensitivity':
                                if name=='rest27':
                                    ids = [q for q in qs if q[:6] not in {'308569','1bd0c2','cd1858'}]
                                else:
                                    ids = [q for q in qs if data[q]['star' if name=='Qstar' else 'full']]
                            if tab=='leave_one_out':
                                ids = sorted(set(qs)-{name})
                            if tab=='blocks':
                                b = name
                            n = len(ids)*(500 if b else 2000)
                            vals = {k:total(k,ids,b) for k in ('I','C','L','T','TA','TB','T0')}
                            g = min(vals['T']-vals[k] for k in 'ICL')*100/n if n else 'NA'
                            check(x['n']==n and x['G']==g and all(x[k]==v for k,v in vals.items())
                                  and (not n or (x['strict']==int(g>0) and abs(x['G_pp']-float(g))<=1e-10)),'G',tab,name)
                            if ds=='BRUMO':
                                passed.append(bool(n and g>0))
                                if tab=='sensitivity':
                                    subsets += int(passed[-1])
                                else:
                                    positives += int(passed[-1])
                if ds=='BRUMO':
                    verdict = next(x for x in out['decision'] if x['model']==m)
                    check(positives==verdict[r+'_positive'],'36 signs')
                    if r=='WR':
                        first = subsets
                    else:
                        check(first+subsets==verdict['subsets_positive'],'12 signs')
            if ds=='BRUMO':
                check(len(passed)==91 and int(all(passed))==verdict['passed'] and
                      verdict['screen']==('insufficient_space' if not passed[0] else 'transfer_shortfall'
                      if not passed[1] else 'other_failure' if not all(passed) else 'discuss_only'),'criteria')
    return evidence
