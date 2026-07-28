def p(G):
 f=sum(G,[]);V=[0]*100;H,K={},{};C=[];o=f[:]
 S=lambda c:(len(c),sum((p-min(c))**2for p in c))
 for i in range(100):
  if(v:=f[i])-5 and not V[i]:
   q=[i];V[i]=1
   for p in q:
    for r in(p-1,p+1,p-10,p+10):
     if 0<=r<100 and f[r]==v and not V[r]:V[r]=1;q+=r,
   if v:C+=[(v,S(q),q)];K[v]=K.get(v,0)+1
   elif all(0<=p+d<100 and f[p+d]in(0,5)for p in q for d in(1,-1,10,-10)):H[S(q)]=q
 for c,k,q in C:
  if K[c]==1 and k in H:
   h=H[k]
   for p in h:o[p]=c
   for p in q:o[p]=0
 return[o[i*10:][:10]for i in range(10)]
