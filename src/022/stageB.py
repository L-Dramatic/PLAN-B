from choice import *
from collections import deque
from alternate import audit_student

def align(score_rows,answers):
    pending=defaultdict(deque)
    for i,a in enumerate(answers):
        pending[a[2]].append(i)
    values=[None]*len(answers)
    wins={}
    last=None
    physical=[]
    for r in score_rows:
        src=r['source_row']
        assert type(src) is int and (last is None or src>last)
        last=src
        cid=r['candidate_id']
        assert pending[cid]
        i=pending[cid].popleft()
        v=float(r['student_logp_mean'])
        assert math.isfinite(v)
        values[i]=v
        physical.append(i)
        q=answers[i][0]
        if q not in wins or v>values[wins[q]]:
            wins[q]=i
    assert not any(pending.values()) and len(physical)==len(answers)
    return values,wins,physical

def duplicates(a,pool,scores,winners,act):
    result=[]
    for domain in ['all_alignment','Vplus','V2']:
        groups=conflict=ties=total=0
        diff=[]
        for q,ids in pool.items():
            if domain!='all_alignment' and (not act[q]['V'] or (domain=='V2' and not act[q]['both'])):
                continue
            total+=1
            same=defaultdict(list)
            for i in ids:
                same[a[i][3]].append(scores[i])
            for v in same.values():
                if len(v)>1:
                    groups+=1
                    delta=max(v)-min(v)
                    diff.append(delta)
                    conflict+=int(delta!=0)
            ties+=int(sum(scores[i]==scores[winners[q]] for i in ids)>1)
        result.append(dict(scope=domain,n=total,duplicate_sets=groups,conflicts=conflict,
            max_spread=max(diff,default=NA),mean_spread=math.fsum(diff)/groups if groups else NA,top_ties=ties))
    return result

if __name__=='__main__':
    guard('B')
    a,pool,prompts,byid=load('candidates.bin')
    act=load('actions.bin')[0]
    parent='B'
    for j,student in enumerate(STUDENTS):
        stage='aligned'+str(j)
        if (P/(stage+'.lock.json')).exists():
            guard(stage)
            parent=stage
            continue
        path=raw(B[2*j])
        official=B[2*j+1]
        values,win,physical=align(lines(path),a)
        matched=check_official(official,win,a,prompts,values)
        audit_student(path,byid,a,values,win,raw(official))
        dup=duplicates(a,pool,values,win,act)
        dump(stage+'.bin',(values,win,physical))
        save(P/(stage+'.json'),dict(student=student,matched=matched,rows=len(physical),occurrence=True,duplicates=dup))
        lock(stage,[stage+'.bin',stage+'.json'],parent)
        parent=stage
