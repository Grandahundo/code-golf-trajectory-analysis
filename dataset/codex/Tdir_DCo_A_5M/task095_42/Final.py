def p(g):
 for r,c in[(r,c)for r in range(10)for c in range(10)if g[r][c]==3]:
  if g[r-1][c]^3and g[r][c-1]^3:
   s=1
   while c+s<10and g[r][c+s]==3:s+=1
   Z=r+s<10and c+s<10and g[r+s][c+s]==3and 1or r+s<10and c>=s and g[r+s][c-s]==3and-1or 0
   if Z:exec('for i in range(s):\n for j in range(s):\n  for y,x in(r-s+i,c+2*s*Z+j),(r+2*s+i,c-s*Z+j):\n   if y//10==x//10==0:g[y][x]=8')
 return g
