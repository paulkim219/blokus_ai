import json,glob,numpy as np
SE=['blue','green','purple','yellow']
def load(n):
    o={};t={}
    for d in ('tmp/m12','tmp/m12-pc'):
        for f in glob.glob(f'{d}/games/{n}-L8-rel-*.moves.jsonl'):
            for l in open(f):
                g=json.loads(l);o[g['seed'],SE.index(g['seat'])]=(g,d)
        for f in glob.glob(f'{d}/games/{n}-L8-rel-*.timing.jsonl'):
            for l in open(f):
                g=json.loads(l);t[g['seed'],SE.index(g['seat'])]=(sum(g['blokeeMs']),d)
    return o,t
(A,ta),(B,tb)=load('v55e'),load('v56')
adv=lambda g,i:(4*g['scores'][SE[i]]-sum(g['scores'].values()))/3
print(len(A),len(B),'games')
sd={s:np.mean([adv(B[s,i][0],i)-adv(A[s,i][0],i) for i in range(4)]) for s in range(121010000,121010035)}
v=np.array(list(sd.values()));print('separate check: diff %.2f se %.2f median %.2f better %d worse %d'%(v.mean(),v.std(ddof=1)/35**.5,np.median(v),(v>0).sum(),(v<0).sum()))
for d in ('tmp/m12','tmp/m12-pc'):
    k=[x for x in ta if ta[x][1]==d]; print(d,'seeds',len(k)//4,'ms/game v55e %.0f v56 %.0f'%(np.mean([ta[x][0] for x in k]),np.mean([tb[x][0] for x in k])),'diff %.2f'%np.mean([sd[s] for s in {x[0] for x in k}]))
for n,X in (('v55e',A),('v56',B)): print(n,'distinct openings per colour',[len({(X[s,i][0]['moves'][i],X[s,i][0]['moves'][i+4]) for s in sd}) for i in range(4)])
