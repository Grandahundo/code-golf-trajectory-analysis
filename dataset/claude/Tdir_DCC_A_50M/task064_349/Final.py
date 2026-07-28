def p(g):
 h=len(g);w=len(g[0]);o=[w*[0]for _ in g];r=range
 for i in r(h):
  for j in r(w):
   if g[i][j]and(j<1or not g[i][j-1]):
    k=j
    while k<w and g[i][k]:k+=1
    d=(k-j)//2
    if i+1==h or not g[i+1][j]:
     for y in r(i+1,h):
      for x in r(j,k):o[y][x]=1
    for y in r(max(0,i-d),min(h,i+d+1)):
     for x in r(max(0,j-d),min(w,k+d)):o[y][x]=3
 for i in r(h):
  for j in r(w):
   if g[i][j]:o[i][j]=9
 return o
