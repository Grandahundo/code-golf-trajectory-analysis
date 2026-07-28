def p(g):
 for k in range(100):
  if g[r:=k//10][c:=k%10]<1:
   q=[(r,c)];g[r][c]=1;n=1
   for x,y in q:
    for u,v in(x-1,y),(x+1,y),(x,y-1),(x,y+1):
     if 0<=u<10>0<=v<10and g[u][v]<1:q+=(u,v),;g[u][v]=1;n+=1
   for x,y in q:g[x][y]=4-n
 return g