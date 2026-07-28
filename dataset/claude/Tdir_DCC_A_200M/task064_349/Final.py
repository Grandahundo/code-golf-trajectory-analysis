import numpy as n
def p(g):
 a=n.array(g);o=a*0;h=len(a)
 for(i,j),v in n.ndenumerate(a):
  if v:
   d=i;e=j
   while d<h and a[d,j]:d+=1
   while e<h and a[i,e]:e+=1
   r=max(d-i,e-j)//2;R=[d,i+e-j][d==h]-1
   o[-~R:,j:j+2*r]=1;o[max(0,R-3*r+1):R-~r,max(0,j-r):j+3*r]=3;o[i:d,j:e]=9;a[i:d,j:e]=0
 return o.tolist()
