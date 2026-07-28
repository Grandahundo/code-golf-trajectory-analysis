def p(g):
 N=len(g);o=[[0]*N for _ in g]
 for i in range(N*N):
  y=i//N;x=i%N
  if g[y][x]and(y<1or g[y-1][x]<1)and(x<1or g[y][x-1]<1):
   j=x
   while j<N and g[y][j]:j+=1
   d=(j-x)//2;k=y
   while k<N and g[k][x]:k+=1
   r=k-1+(k==N)*(k-y<2*d)
   for b in o[r+1:]:b[x:x+2*d]=[1]*2*d
   for dr in range(4*d):
    for dc in range(4*d):
     yy=r-dr+d;xx=x+dc-d
     if N>yy>=0<=xx<N:o[yy][xx]=(d<=dr<3*d)*(d<=dc<3*d)*6+3
 return o
