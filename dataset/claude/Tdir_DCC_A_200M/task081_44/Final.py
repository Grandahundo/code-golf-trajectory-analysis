def p(g):
 o=eval(str(g));P={};T=[*zip(*g)];H=[[0]*10 for _ in g]
 for r in range(10):
  for c in range(10):
   v=g[r][c]
   if v*(v-5):P[v]=P.get(v,[])+[(r,c)]
   else:H[r][c]=5 in T[c][:r]and 5 in T[c][r+1:]and 5 in g[r][:c]and 5 in g[r][c+1:]
 for v,p in sorted(P.items(),key=lambda x:-len(x[1])):
  if len(p)<2:continue
  for rt in range(10):
   for ct in range(10):
    if o[rt][ct]or not H[rt][ct]:continue
    r0,c0=p[0];dr=rt-r0;dc=ct-c0
    for x,y in p:
     nx,ny=x+dr,y+dc
     if min(nx,ny)<0 or max(nx,ny)>9 or o[nx][ny]or not H[nx][ny]:break
    else:
     for x,y in p:o[x][y]=0;o[x+dr][y+dc]=v
     break
   else:continue
   break
 return o
