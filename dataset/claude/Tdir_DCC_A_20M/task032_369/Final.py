def p(g):
 for i in range(100):
  r,c=i//10,i%10
  if g[r][c]<1:
   q=[(r,c)];l=[]
   for x,y in q:
    if g[x][y]<1:g[x][y]=9;l+=[(x,y)]
    for a,b in(x+1,y),(x-1,y),(x,y+1),(x,y-1):
     if-1<a<10and-1<b<10and g[a][b]<1:q+=[(a,b)]
   for x,y in l:g[x][y]=4-len(l)
 return g
