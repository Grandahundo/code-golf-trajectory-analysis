def p(g):
 s=len(g)
 o=[[0]*s for _ in g]
 for r in range(s):
  for c in range(s):
   if g[r][c]==9 and(r==0 or g[r-1][c]!=9)and(c==0 or g[r][c-1]!=9):
    w=0
    while c+w<s and g[r][c+w]==9:w+=1
    h=0
    while r+h<s and g[r+h][c]==9:h+=1
    b=r+h-1
    if h<w and r>0:b=r+w-1
    k=w//2
    for i in range(b+1,s):
     for j in range(c,c+w):
      o[i][j]=1
    for i in range(max(0,b-3*k+1),min(s,b+k+1)):
     for j in range(max(0,c-k),min(s,c+w+k)):
      o[i][j]=3
    for i in range(max(0,b-w+1),min(s,b+1)):
     for j in range(c,c+w):
      o[i][j]=9
 return o
