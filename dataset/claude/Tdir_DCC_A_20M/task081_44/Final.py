def p(g):
 o=[r[:]for r in g];v=[0]*100;C={};B=[]
 for i in range(100):
  r=i//10;c=i%10;x=g[r][c]
  if v[i]:continue
  if x==5:
   q=[(r,c)];v[i]=1;r1=r2=r;c1=c2=c
   for a,b in q:
    r1=min(r1,a);r2=max(r2,a);c1=min(c1,b);c2=max(c2,b)
    for da,db in(1,0),(-1,0),(0,1),(0,-1):
     na,nb=a+da,b+db
     if-1<na<10>nb>-1 and g[na][nb]==5 and not v[na*10+nb]:
      v[na*10+nb]=1;q+=[(na,nb)]
   z=[(r,c)for r in range(r1+1,r2)for c in range(c1+1,c2)if g[r][c]==0]
   if z:B+=[z]
  elif x:
   q=[(r,c)];v[i]=1;ps=[(r,c)]
   for a,b in q:
    for da,db in(1,0),(-1,0),(0,1),(0,-1):
     na,nb=a+da,b+db
     if-1<na<10>nb>-1 and g[na][nb]==x and not v[na*10+nb]:
      v[na*10+nb]=1;q+=[(na,nb)];ps+=[(na,nb)]
   C[x]=C.get(x,[])+[ps]
 for cl in C:
  cs=C[cl]
  if len(cs)==1:
   p=cs[0];mr,mc=min(p);sh={(r-mr,c-mc)for r,c in p}
   for z in B:
    mzr,mzc=min(z)
    if sh=={(r-mzr,c-mzc)for r,c in z}:
     for r,c in p:o[r][c]=0
     for r,c in z:o[r][c]=cl
 return o
