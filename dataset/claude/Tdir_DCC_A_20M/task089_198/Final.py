def p(g):
 n=len(g);r=range(n);P=next(i+1 for i in r if g[i].count(0)<=n//2);s=-~n//P;c=0
 for i in r:
  for j in r:
   if g[i][j]<1and((-~i%P<1)^(-~j%P<1)):d=i//P*s+j//P;c|=1<<d|1<<d+[1,s][-~i%P<1]
 return[[[3+(c>>(i//P*s+j//P)&1),g[i][j]or 4][-~i%P<1or-~j%P<1]for j in r]for i in r]
