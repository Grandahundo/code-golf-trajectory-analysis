def p(g):
 G={(i,j):v for i,r in enumerate(g)for j,v in enumerate(r)};D=[(1,0),(-1,0),(0,1),(0,-1)]
 P={p for p in G if G[p]!=5}
 E={p for p in P if p[0]in(0,9)or p[1]in(0,9)};q=E.copy()
 while q:q={(i+d,j+e)for i,j in q for d,e in D if(i+d,j+e)in P-E};E|=q
 Z={p for p in P if G[p]==0}-E;K=[];V=set()
 def F(s,p,c=0):
  r={p};q={p}
  while q:q={(i+d,j+e)for i,j in q for d,e in D if(i+d,j+e)in s-r and(c==0 or G[i+d,j+e]==c)};r|=q
  return r
 for p in Z-V:
  c=F(Z,p);V|=c;r0=min(i for i,_ in c);c0=min(j for _,j in c);K+=[(c,tuple(sorted((i-r0,j-c0)for i,j in c)))]
 C={p for p in G if G[p]not in(0,5)};L=[];W=set()
 for p in C-W:
  x=G[p];c=F(C,p,x);W|=c;r0=min(i for i,_ in c);c0=min(j for _,j in c);L+=[(x,c,tuple(sorted((i-r0,j-c0)for i,j in c)))]
 T={}
 for p in C:T[G[p]]=T.get(G[p],0)+1
 O=[r[:]for r in g]
 for zc,zs in K:
  for cl,cc,cs in L:
   if zs==cs and T[cl]==len(cc):
    for i,j in zc:O[i][j]=cl
    for i,j in cc:O[i][j]=0
    break
 return O
