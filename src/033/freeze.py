"""Pre-data seal. The byte-exact task is normative for all definitions and exceptions."""
from common import *
from views import wrap

def run():
    whitelist=inputs()
    assert whitelist==read(P/'whitelist.json') and not (P/'first.json').exists()
    write(OUT/'inputs.json',whitelist)
    tests={}
    for k in ('synthetic','numeric'):
        s=(P/(k+'.log')).read_text(encoding='utf-8-sig').strip()
        assert s.startswith('PASS')
        tests[k]=s
    cfg=dict(round='033',version='1.0',issued='2026-12-28',release_date='2026-12-28',
        base='680f8222e1c1b2900f5c8c91357965f2ddcaff33',frozen=snapshot(),at=now(),
        authority='TASK.md §§1–8 including exceptions, loss table, diagnostics, publication and stops',
        hypothesis='P exceeds every fixed control on unseen train situations S strict double',
        sample='032 pool rebuilt after 256 prompt isolation, NFC LF strip min integer id then row, plan-b-032-v1 LF SHA256. Exclude first 2048, screen next 2048 in rank order, first 1024 complete unique valid pairs, all eight <=1536. No test.',
        wrapper=wrap('{context}','{prompt}'),native_template='032 real LF, no generation, no truncation, original A IDs',
        seeds=dict(python=33033,torch=33033,old=33033,new=33034,guard=33035),
        isolation=['projection and anonymous feeds','old K only: groups 384/128','choice lock',
            '1024 old K refit lock','new and IF features','single-candidate predictions lock',
            'recover new directions, old R, IF chosen-rejected only'],
        features='FP32 scalar + final 1024-vector from same forward + reply tokens. CPU FP64 RMS fitted on training rows only, no intercept.',
        targets=dict(A='s/r',P='u*t',L='u*t length only',Y='u',Z='0',B='4 softplus(-ug)',T='4 softplus(-ug), no baseline'),
        loss='mean half squared or listed logistic + lambda/2 times squared norm. signed t=(fx-fy)/2. residual except T. Cholesky or damped Newton 60 updates Armijo 1e-4 at most 30 halvings. gradient infinity <=1e-7.',
        grid=[1/64,1/4,4,64],fits=[24,6],selection='max K double then total half-tie credit then larger lambda',
        checks='reverse 16/32/16 bit exact, old K/A exact. score dot 1e-4*(1+abs(s)), alternate margins 1e-8*(1+abs(g)), exact signs, alternate SE/CI within 1e-8 pp',
        main='1024 equal questions. D=min P-control S double pp over ABTYZL, minima of paired +/-2.64 SE endpoints',
        damage='P-A K S H single mean and 160 equal IF questions +/-1.96 SE, paired',
        stop=['block immediately on unresolved anomaly, no substitution','D<=0','D<2 or lower<=0 or S gain<5',
              'H gain<=0 or single gain<0 or K gain< -2 or IF gain< -2','external review only. Flag IF lower < -2'],
        resources=dict(wall=14400,reserve=1200,charge=0,cores=4,threads=1,cards=1,GiB=dict(vram=6,process=12,disk=5),
             main_calls=13449,tokens=20657664,extra=[32768,98304,32768],forecast='1.25 * sum bucket maxima + 3240'),
        public='original code, tests, protocol, aggregate only. No examples, weights or links between records',
        tests=tests,bench=read(P/'preflight.json'))
    write(OUT/'protocol.json',cfg)
    write(P/'lock.json',dict(at=now(),sha256=digest(OUT/'protocol.json')))
    lock()
    print(read(P/'lock.json'))

if __name__=='__main__':
    meter('freeze',run)
