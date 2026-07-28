def p(g):
 V=set();B=[];C={}
 for r in range(10):
  for c in range(10):
   v=g[r][c]
   if 5==v and(r,c)not in V:
    q=[(r,c)];V|={(r,c)};b=[]
    for x,y in q:
     b+=[(x,y)]
     for X,Y in(x-1,y),(x+1,y),(x,y-1),(x,y+1):
      if-1<X<10and-1<Y<10and 5==g[X][Y]and(X,Y)not in V:V|={(X,Y)};q+=[(X,Y)]
    B+=[b]
   elif 0!=v!=5:C[v]=C.get(v,[])+[(r,c)]
 H=[];S=[]
 for b in B:
  rs,cs=zip(*b);r0,r1=min(rs),max(rs);c0,c1=min(cs),max(cs)
  h=[(r,c)for r in range(r0,r1+1)for c in range(c0,c1+1)if 0==g[r][c]]
  H+=[h];mr,mc=map(min,zip(*h));S+=[{(r-mr,c-mc)for r,c in h}]
 o=[r[:]for r in g];M={}
 for k,p in C.items():
  mr,mc=map(min,zip(*p));s={(r-mr,c-mc)for r,c in p}
  for i,t in enumerate(S):
   if s==t:M[k]=i;break
 for k,i in M.items():
  for r,c in C[k]:o[r][c]=0
  for r,c in H[i]:o[r][c]=k
 return o
