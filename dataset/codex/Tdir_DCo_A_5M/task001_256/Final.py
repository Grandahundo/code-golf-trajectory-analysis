def p(g):
 R=0
 while g[R][0]<1:R+=1
 L=sum(g[R])//2
 for r,w in enumerate(g):
  n=R+L-r
  if n>0:w[:n]=[2+(r<R)-(r>R)]*n
 return g