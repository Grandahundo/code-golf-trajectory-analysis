from numpy import*
def p(g):
 g=array(g);o=0*g
 for r,c in argwhere(g>8):
  if(r<1or g[r-1,c]^9)and(c<1or g[r,c-1]^9):h=[*g[r:,c],0].index(0);w=[*g[r,c:],0].index(0);R=w//2;o[r+h:,c:c+w]=1;o[(r>R)*(r-R):r+h+R,(c>R)*(c-R):c+w+R]=3;o[r:r+h,c:c+w]=9
 return o.tolist()