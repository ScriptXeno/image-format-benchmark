import json,math,statistics as st,collections,os,sys
os.chdir(os.path.dirname(os.path.abspath(__file__)))
D=json.load(open('dims.json')); R=collections.defaultdict(list)
for l in open('results.jsonl'):
    r=json.loads(l); R[(r['img'],r['set'])].append(r)
for v in R.values(): v.sort(key=lambda r:r['q']); assert [r['q'] for r in v]==[30,40,50,60,70,75,80,85,90,95]
def ip(p,x):
    for (a,b),(c,d) in zip(p,p[1:]):
        if a<=x<=c: return b if a==c else b+(d-b)*(x-a)/(c-a)
imgs=sorted(D); S=['webp-m4','webp-m6','avif-s6','avif-s2','jxl-e7','jxl-e9']
nm=sum(R[(i,s)][k]['s2']>R[(i,s)][k+1]['s2'] for i in imgs for s in S+['jpeg-turbo'] for k in range(9)); print('images',len(imgs),'non-monotonic steps',nm)
mp=[w*h/1e6 for w,h in D.values()]; print('MP min/median/max',min(mp),st.median(mp),max(mp), {k:len([i for i in D if i.startswith(k)]) for k in('kodim','clic')})
for q in (60,75,80,85,90):
    sc=[next(r['s2'] for r in R[(i,'jpeg-turbo')] if r['q']==q) for i in imgs]; by=[next(r['bytes'] for r in R[(i,'jpeg-turbo')] if r['q']==q) for i in imgs]
    out=[]
    for s in S:
        qs=[];ra=[];big=0
        for i,t,b in zip(imgs,sc,by):
            p=sorted((r['s2'],r['q'],math.log(r['bytes'])) for r in R[(i,s)]); a=ip([(x,y) for x,y,_ in p],t)
            if a is None: continue
            qs.append(a); z=math.exp(ip([(x,y) for x,_,y in p],t))/b; ra.append(z); big+=z>1
        out.append(f'{s}: q{st.median(qs):.0f} ({st.quantiles(qs,n=10)[0]:.0f}-{st.quantiles(qs,n=10)[-1]:.0f}) size {st.median(ra):.2f} bigger {big}/{len(ra)}')
    print('JPEG',q,'median score',round(st.median(sc),1),*out,sep='\n   ')
print('median score by q'); 
for s in ['jpeg-turbo']+S: print(s,[round(st.median(next(r['s2'] for r in R[(i,s)] if r['q']==q) for i in imgs),1) for q in (30,40,50,60,70,75,80,85,90,95)])
print('max score at q95 median', {s:round(st.median(max(r['s2'] for r in R[(i,s)]) for i in imgs),1) for s in ['jpeg-turbo']+S})
tb={s:sum(r['enc_cpu'] for i in imgs for r in R[(i,s)])/sum(10*D[i][0]*D[i][1]/1e6 for i in imgs) for s in ['jpeg-turbo']+S}; print('mean enc cpu s/MP',{k:round(v,2) for k,v in tb.items()})
