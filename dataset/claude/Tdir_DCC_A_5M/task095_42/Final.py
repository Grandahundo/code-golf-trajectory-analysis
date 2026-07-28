def p(g):
 c=sum(v>1for r in g for v in r);m=(c>4)+(c>16)+1
 for r in range(10):
  for c in range(10):
   if g[r][c]==3and(r<1or g[r-1][c]-3)and(c<1or g[r][c-1]-3):
    s=(r+m<10)*((c+m<10and g[r+m][c+m]==3)-(c>=m and g[r+m][c-m]==3))
    if s:
     for d in range(m):
      for e in range(m):
       for R,C in(r-m+d,c+2*s*m+e),(r+2*m+d,c-s*m+e):
        if 0<=R<10and 0<=C<10:g[R][C]=8
 return g
