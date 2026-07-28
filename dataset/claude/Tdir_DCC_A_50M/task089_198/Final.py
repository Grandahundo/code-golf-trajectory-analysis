def p(g):
 h=len(g)
 d=next(d for d in(6,5,4)if-~h%d<1and any(r[d-1]for r in g if r.count(0)*2>h))
 m=set()
 for r in range(h):
  for c in range(h):
   if g[r][c]==0and(-~r%d<1or-~c%d<1):
    if-~c%d<1and-~r%d:m|={(r//d,c//d),(r//d,c//d+1)}
    if-~r%d<1and-~c%d:m|={(r//d,c//d),(r//d+1,c//d)}
 return[[[3,4][(r//d,c//d)in m]if-~r%d and-~c%d else g[r][c]or 4for c in range(h)]for r in range(h)]
