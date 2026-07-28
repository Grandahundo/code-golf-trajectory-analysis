def p(g):
 n=10;o=[[g[i][j]for j in range(n)]for i in range(n)]
 G=[(i,j)for i in range(n)for j in range(n)if g[i][j]==3]
 C=[(i,j)for i,j in G if(i-1,j)not in G and(i,j-1)not in G]
 M={}
 for i,j in C:
  m=1
  while (i+m,j)in G:m+=1
  M[i,j]=m
 u=set()
 for a in range(len(C)):
  if a in u:continue
  i1,j1=C[a];k=M[i1,j1]
  for b in range(a+1,len(C)):
   if b in u:continue
   i2,j2=C[b]
   if i2-i1==k:
    d=j2-j1
    if d==k:
     u|={a,b}
     for di in range(k):
      for dj in range(k):
       for x,y in[(i1-k+di,j1+2*k+dj),(i1+2*k+di,j1-k+dj)]:
        if 0<=x<n and 0<=y<n:o[x][y]=8
     break
    if d==-k:
     u|={a,b}
     for di in range(k):
      for dj in range(k):
       for x,y in[(i1-k+di,j1-2*k+dj),(i1+2*k+di,j1+k+dj)]:
        if 0<=x<n and 0<=y<n:o[x][y]=8
     break
 return o
