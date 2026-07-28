m=max;from numpy import*
def p(g):
 g=array(g);s=len(g);o=zeros_like(g)
 for i,j in ndindex(s,s):
  if g[i,j]>8and(i<1or g[i-1,j]<9)and(j<1or g[i,j-1]<9):
   w=argmin(g[i,j:])or s-j;h=argmin(g[i:,j])or s-i;t=w//2;r=i+~-(h if i+h<s else w);o[r+1:,j:j+w]=1;o[m(0,r-3*t+1):r+t+1,m(0,j-t):j+3*t]=3;o[m(0,r-2*t+1):r+1,j:j+w]=9
 return o.tolist()
