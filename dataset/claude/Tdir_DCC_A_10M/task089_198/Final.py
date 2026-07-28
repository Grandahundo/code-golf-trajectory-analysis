def p(g):
 R=range(len(g));m=min(i for i in R if 2*g[i].count(0)<len(g))+1;d=m-1;y=set()
 for r in R:
  for k in R:
   if g[r][k]<1 and(r%m==d>k%m or k%m==d>r%m):y|={(r//m,k//m),(r//m+1,k//m)if r%m==d else(r//m,k//m+1)}
 return[[[3+((r//m,k//m)in y),g[r][k]or 4][r%m//d|k%m//d]for k in R]for r in R]
