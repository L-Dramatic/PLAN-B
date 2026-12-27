"""Verify public arithmetic and rerun synthetic checks. No trajectory or tokenizer access."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from base import *
import subprocess

def close(x,y):
    assert abs(float(x)-float(y))<=1e-8

def verify():
    for name,digest in get(R/'manifest.json')['files'].items():
        assert Path(name).resolve()==ROOT/name and sha(Path(name).read_bytes())==digest
    p=get(R/'protocol.json')
    assert p['frozen']==snapshot() and p['inputs_sha256']==sha((R/'inputs.json').read_bytes())
    assert p['inputs']==get(R/'inputs.json')['files'] and len(p['inputs'])==234
    assert sum(x['size'] for x in p['inputs'])==691385400 and sum(x['observed'] for x in p['inputs'])==239592
    subprocess.run([sys.executable,'-B','tests/026/synthetic.py'],check=True)
    d,=csvread(R/'decision.csv')
    if int(d['stage'])==1:
        assert get(R/'checks.json')['blocked']
        print('Execution blocked. No effect verified.')
        return
    rows={r['arm']:r for r in csvread(R/'summary.csv')}
    H={}
    for k,r in rows.items():
        assert int(r['den'])==N
        if all(r[x]!='NA' for x in CELLS):
            close(sum(float(r[x]) for x in CELLS),N)
        if k in ('T4096','U4096'):
            assert all(r[x]=='NA' for x in CELLS)
            assert 0<=float(r['event'])<=N
        else:
            close(float(r['FZ'])+float(r['ZF']),r['event'])
            if k in ('T','U','S','R42'):
                close(sum(float(r[x]) for x in ['FF','ZZ','FZ','ZF'])+
                    next(float(z['value']) for z in csvread(R/'diagnostics.csv')
                         if z['group']=='partial' and z['arm']==k),N)
        H[k]=100*float(r['event'])/N
        close(r['H'],H[k])
    diag={(r['group'],r['arm'],r['metric']):r['value'] for r in csvread(R/'diagnostics.csv')}
    for arm in ('T','U','R42','S','TU','UT','fix'):
        vals=[diag.get(('keep_start',arm,key),'NA') for key in ('pos_only','neg_only','both','neither','either')]
        if 'NA' not in vals:
            close(sum(map(float,vals[:4])),100)
            close(float(vals[0])+float(vals[1]),vals[4])
    for k in ('T','U','S','T4096','U4096'):
        close(H[k],d['H_'+k])
    diff=H['T']-H['U']
    close(diff,d['delta'])
    close(H['T']-H['S'],d['T_minus_S'])
    for side,j,k in [('pos','TU','UT'),('neg','UT','TU')]:
        close(diag['contribution',side,'shapley'],(H[j]-H['U']+H['T']-H[k])/2)
    close(sum(float(diag['delta_contribution','all',x]) for x in ('positive','zero','negative')),diff)
    close(sum(float(diag['delta_n','all',x]) for x in ('positive','zero','negative')),N)
    removed=(float(rows['T']['event'])-float(rows['fix']['event']))/float(rows['T']['event']) if H['T'] else None
    if removed is not None:
        close(removed,d['removed_fraction'])
    close(diag['repair','fix','removed'],float(rows['T']['event'])-float(rows['fix']['event']))
    close(diag['repair','T','drop_non_FF'],N-float(rows['T']['FF']))
    close(diag['repair','fix','eligible'],rows['fix']['FF'])
    assert int(d['stage'])==stage(float(d['H_T']),float(d['delta']),float(d['lower']),float(d['H_S']),
                                 float(d['H_T4096']),removed)
    print('Aggregate arithmetic and decision checked. No private resampling.',d['stage'])

if __name__=='__main__':
    verify()
