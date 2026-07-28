def p(g):
 o=[r[:]for r in g]
 i=[k for k in range(10)if 3 in g[k]][0];j=g[i].index(3);m=1
 while j+m<10>g[i][j+m]==3:m+=1
 V=lambda i,j:10>i>=0<=j<10and g[i][j]or 0
 for k in range(100):
  x=k//10;y=k%10
  if g[x][y]:continue
  for a,b,c,d in((m,-2*m,2*m,-m),(-2*m,m,-m,2*m),(m,2*m,2*m,m),(-2*m,-m,-m,-2*m)):
   if V(x+a,y+b)&V(x+c,y+d):o[x][y]=8;break
 return o
