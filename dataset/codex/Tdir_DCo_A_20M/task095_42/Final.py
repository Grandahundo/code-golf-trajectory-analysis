def p(g):
 n=sum(v>2for r in g for v in r)//8+1
 for r,c in[(r,c)for r in range(10)for c in range(10)if g[r][c]>2and((r<1)|3^g[r-1][c])*((c<1)|3^g[r][c-1])]:
  if r+n<10and(s:=(c+n<10and g[r+n][c+n]==3)-(c>=n and g[r+n][c-n]==3)):
   for cr,cc in(r-n,c+2*s*n),(r+2*n,c-s*n):
    for i in range(n):
     for j in range(n):
      if-1<cr+i<10and-1<cc+j<10:g[cr+i][cc+j]=8
 return g
