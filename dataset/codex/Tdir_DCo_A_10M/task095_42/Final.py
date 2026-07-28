def p(g):
 G={(i,j)for i in range(10)for j in range(10)if g[i][j]};m=1+(len(G)>4)+(len(G)>16)
 for i,j in G:
  for d in m,-m:
   if(i+m,j+d)in G:
    for y,x in(i-m,j+2*d),(i+2*m,j-d):
     if 0<=y<10>0<=x<10:g[y][x]=8
 return g
