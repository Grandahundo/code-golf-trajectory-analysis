def p(g):
 o=[r[:]for r in g]
 for i in range(10):
  for j in range(10):
   if g[i][j]and(j<1 or not g[i][j-1])and(i<1 or not g[i-1][j]):
    s=1
    while j+s<10 and g[i][j+s]:s+=1
    for d in 1,-1:
     r=i+s;c=j+d*s
     if r//10==c//10==0<g[r][c]:
      for dr in range(s):
       for dc in range(s):
        for nr,nc in(i-s+dr,j+2*d*s+dc),(i+2*s+dr,j-d*s+dc):
         if nr//10==nc//10==0:o[nr][nc]=8
 return o
