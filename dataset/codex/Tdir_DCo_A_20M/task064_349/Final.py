def p(g):
 n=len(g);o=[[0]*n for _ in g]
 for i in range(n*n):
  y=i//n;x=i%n
  if g[y][x]*(y<1 or g[y-1][x]<9)*(x<1 or g[y][x-1]<9):
   k=x
   while k<n>g[y][k]>8:k+=1
   w=k-x;b=y
   while b<n>g[b][x]>8:b+=1
   r=[b-1,y+w-1][b==n>b-y<w]
   for R in range(r+1,n):o[R][x:x+w]=[1]*w
   for d in range(2*w):
    for e in range(2*w):
     p=r-d+w//2;q=x+e-w//2
     if n>p>-1<q<n:o[p][q]=[3,9][w//2<=d<w*3//2>e>=w//2]
 return o
