def p(m):
 s=len(m)
 for i in range(s*s):
  r=i//s;c=i%s
  if m[r][c]<1:
   q=[(r,c)];m[r][c]=1
   for x,y in q:m[x][y]=1;q+=[(x+a,y+b)for a,b in((1,0),(-1,0),(0,1),(0,-1))if 0<=x+a<s>y+b>=0==m[x+a][y+b]]
   for x,y in q:m[x][y]=4-len(q)
 return m