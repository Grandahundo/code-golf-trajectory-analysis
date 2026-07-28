m=max;n=min
from numpy import*
def p(g):
 g=array(g);N=len(g);o=g*0
 for i in range(N):
  for j in range(N):
   if g[i,j]>8:
    w=h=1
    while j+w<N>g[i,j+w]>8:w+=1
    while i+h<N>g[i+h,j]>8:h+=1
    g[i:i+h,j:j+w]=0
    y=i+[h,w][i+h==N>h<w]-1;d=w//2
    o[y+1:,j:j+w]=1;o[m(0,y-3*d+1):n(N,y+d+1),m(0,j-d):n(N,j+3*d)]=3;o[m(0,y-w+1):n(N,y+1),j:j+w]=9
 return o.tolist()
