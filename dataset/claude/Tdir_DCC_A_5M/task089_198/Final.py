def p(g):
 n=len(g);C=max(map(max,g));d=-~n//(sum(sum(x>0for x in r)>n/2for r in g)+1);s=-~n//d;y=[[0]*s for _ in range(s)]
 for r in range(n):
  for c in range(n):
   if g[r][c]<1and(r%d==d-1or c%d==d-1):
    if r%d<d-1:y[r//d][c//d]=y[r//d][-~c//d]=1
    if c%d<d-1:y[r//d][c//d]=y[-~r//d][c//d]=1
 return[[[C,4][g[r][c]<1]if r%d==d-1or c%d==d-1else[3,4][y[r//d][c//d]]for c in range(n)]for r in range(n)]