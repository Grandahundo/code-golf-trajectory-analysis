def p(g):
 n=len(g);R=[r for r in range(n)if 2*sum(g[r])>n*max(g[r])];d=R[1]-R[0];s=R[0]%d;z=(n+1)//d;c=[3]*z*z
 for r in range(n):
  for C in range(n):
   if g[r][C]==0and(r%d==s or C%d==s):
    x=r//d*z+C//d
    if r%d-s:c[x]=c[x+1]=4
    if C%d-s:c[x]=c[x+z]=4
 return[[g[r][C]or 4if r%d==s or C%d==s else c[r//d*z+C//d]for C in range(n)]for r in range(n)]