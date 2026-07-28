def p(g):
 h,w=len(g),len(g[0]);o=eval(str(g))
 for i in range(h):
  for j in range(w):
   if g[i][j]>8:
    b=i
    while-~b<h>g[-~b][j]>8:b+=1
    k=j
    while-~k<w>g[i][-~k]>8:k+=1
    r=-~(k-j)//2;u=r*2;a=(b,i+u-1)[b==h-1and-~b-i<u]
    for y in range(-~a,h):
     for x in range(j,j+u):
      if not o[y][x]:o[y][x]=1
    for y in range(max(0,a-3*r+1),min(h,-~a+r)):
     for x in range(max(0,j-r),min(w,j+3*r)):
      if o[y][x]!=9:o[y][x]=3
    for y in range(i,-~b):g[y][j:-~k]=[0]*-~(k-j)
 return o
