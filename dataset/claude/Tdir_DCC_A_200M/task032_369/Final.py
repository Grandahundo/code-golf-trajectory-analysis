def p(g):
 s=len(g)
 for i in range(s):
  for j in range(s):
   if not g[i][j]:
    q=[(i,j)];g[i][j]=-1;c=0;C=[]
    while q:
     r,k=q.pop();c+=1;C+=[(r,k)]
     for nr,nc in(r-1,k),(r+1,k),(r,k-1),(r,k+1):
      if s>nr>=0<=nc<s and not g[nr][nc]:g[nr][nc]=-1;q+=[(nr,nc)]
    for r,k in C:g[r][k]=4-c
 return g