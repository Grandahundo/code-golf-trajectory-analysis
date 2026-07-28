def p(g):
 for k in range(100):
  i,j=k//10,k%10
  if g[i][j]<1:
   q=[(i,j)];g[i][j]=5
   for x,y in q:
    for n,m in(x+1,y),(x-1,y),(x,y+1),(x,y-1):
     if 9>=n>=0<=m<=9and g[n][m]<1:g[n][m]=5;q+=[(n,m)]
   for x,y in q:g[x][y]=4-len(q)
 return g
