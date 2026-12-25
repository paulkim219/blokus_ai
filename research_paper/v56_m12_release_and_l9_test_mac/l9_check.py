# separate check of the live level 9 test; exploratory splits are marked
import json, numpy as np
from collections import Counter
SE=['blue','green','purple','yellow']; d='tmp/m12/games/'
def load(n): return {(g['seed'],g['seat']):g for g in map(json.loads,open(d+n+'-121020000.moves.jsonl'))}
A,B=load('v56-L7-live'),load('v56L9-L7-live'); assert A.keys()==B.keys() and len(A)==320
adv=lambda g:(4*g['scores'][g['seat']]-sum(g['scores'].values()))/3
k0=sorted(A); print('example record', {k:(v if not isinstance(v,(list,dict)) else type(v).__name__) for k,v in B[k0[0]].items()}); print('example proxied', json.dumps(B[k0[0]]['proxied'][0])[:300])
D=np.array([adv(B[k])-adv(A[k]) for k in k0]); s=np.array([k[0] for k in k0]); sd=np.array([D[s==x].mean() for x in sorted(set(s))])
print('points diff %.2f se %.2f, median seed %.2f, seeds better %d worse %d'%(sd.mean(),sd.std(ddof=1)/80**.5,np.median(sd),(sd>0).sum(),(sd<0).sum()))
print('own score diff %.2f'%np.mean([B[k]['scores'][k[1]]-A[k]['scores'][k[1]] for k in k0]), ' others mean %.2f'%np.mean([(sum(B[k]['scores'].values())-B[k]['scores'][k[1]]-sum(A[k]['scores'].values())+A[k]['scores'][k[1]])/3 for k in k0]))
h=np.arange(80)<40; print('first half %.2f second half %.2f'%(sd[h].mean(),sd[~h].mean()))
rank=lambda x: next((j+1 for j,o in enumerate(x['ours']) if o[0]==x['played']),9)
turns=Counter(); cnt=Counter(); firstrank={}; prefix=0; same=0; byturn={t:Counter() for t in range(4,9)}; nd=[]
for k in k0:
    a,b=A[k]['moves'],B[k]['moves']; n=next((i for i,(x,y) in enumerate(zip(a,b)) if x!=y),None)
    P=B[k]['proxied']; cnt[len(P)]+=1; r=[rank(x) for x in P]; nd.append([sum(q!=1 for q in r),sum(q==9 for q in r)])
    for j,x in enumerate(P): byturn[4+j][min(r[j],9)]+=1
    f=next((j for j,q in enumerate(r) if q!=1),None)
    if n is None: same+=1; firstrank[k]=0; continue
    firstrank[k]=r[f] if f is not None else -1
    i=SE.index(k[1]); 
    if n%4==i and f is not None and n//4+1==4+f: prefix+=1
print('level 9 decisions per game',dict(cnt)); print('identical games',same,'| first difference is exactly level 9\'s first changed move:',prefix,'of',320-same)
print('rank of level 9 move in Pro list by turn',{t:{r:round(100*c[r]/sum(c.values())) for r in sorted(c)} for t,c in byturn.items()})
fr=np.array([firstrank[k] for k in k0]); 
def bs(sel):
    u=sorted(set(s[sel])); v=np.array([D[sel&(s==x)].sum() for x in u]); c=np.array([(sel&(s==x)).sum() for x in u]); g=np.random.default_rng(1); W=g.multinomial(len(u),np.ones(len(u))/len(u),4000); z=(W@v)/(W@c); return '%.2f [%.2f, %.2f] n=%d'%(D[sel].mean(),*np.percentile(z,[2.5,97.5]),sel.sum())
print('EXPLORATORY gain by rank of the first changed move: second',bs(fr==2),'| third-fifth',bs((fr>=3)&(fr<=5)),'| outside five',bs(fr==9))
nd=np.array(nd); X=np.c_[np.ones(320),nd[:,0]-nd[:,1],nd[:,1]]; print('changed per game %.2f, outside five per game %.2f'%tuple(nd.mean(0)),'| EXPLORATORY regression (const, per in-five change, per outside change)',np.linalg.lstsq(X,D,rcond=None)[0].round(2))
