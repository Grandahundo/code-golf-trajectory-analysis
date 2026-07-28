def p(g,r=range(10)):
 def f(i,j):
  if i//10|j//10 or g[i][j]:return
  g[i][j]=1;v.append((i,j));f(i+1,j);f(i-1,j);f(i,j+1);f(i,j-1)
 for i in r:
  for j in r:
   if g[i][j]<1:
    v=[];f(i,j);c=4-len(v)
    for x,y in v:g[x][y]=c
 return g
