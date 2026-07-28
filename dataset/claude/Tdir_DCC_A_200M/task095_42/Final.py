def p(g):
 n=len(g);o=[r[:]for r in g];m=1
 for r in g:
  k=0
  for x in r:k=k+1 if x>2 else 0;m=max(m,k)
 for i in range(n):
  for j in range(n):
   for f in(0,1):
    try:
     if all((g[i+x][j+y]>2)==(not((x<m)^(y<m)^f))for x in range(2*m)for y in range(2*m)):
      for x in range(m):
       for y in range(m):
        u=i-m+x;v=j+m*(f and -1 or 2)+y
        if-1<u<n and-1<v<n:o[u][v]=8
        u=i+2*m+x;v=j+m*(f and 2 or -1)+y
        if-1<u<n and-1<v<n:o[u][v]=8
    except:pass
 return o
