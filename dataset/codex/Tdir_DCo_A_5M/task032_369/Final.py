def p(g):
 s={i*16+j for i,r in enumerate(g)for j,v in enumerate(r)if v<1}
 while s:
  q=[s.pop()]
  for n in q:
   for d in-16,16,-1,1:
    if(n+d)in s:s-={n+d};q+=n+d,
  for n in q:g[n>>4][n&15]=4-len(q)
 return g
