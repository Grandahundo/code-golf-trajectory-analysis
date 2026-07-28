def p(G):
 g=sum(G,[]);E=[0]*100;r=range
 Q=[i for i in r(100)if not(i//10%9 and i%10%9)and g[i]-5]
 for i in Q:E[i]=1
 for i in Q:
  for n in(i-10,i+10,i-1,i+1):
   if-1<n<100 and E[n]==0and g[n]-5:E[n]=1;Q+=n,
 V=[0]*100;H=[]
 for i in r(100):
  if g[i]|E[i]|V[i]==0:
   c=[i];V[i]=1
   for j in c:
    for n in(j-10,j+10,j-1,j+1):
     if-1<n<100 and g[n]|E[n]|V[n]==0:V[n]=1;c+=n,
   H+=[c]
 V=[0]*100;S=[]
 for i in r(100):
  if g[i]*(g[i]-5)and V[i]==0:
   C=g[i];c=[i];V[i]=1
   for j in c:
    for n in(j-10,j+10,j-1,j+1):
     if-1<n<100 and g[n]==C and V[n]==0:V[n]=1;c+=n,
   if len(c)==g.count(C)and len(c)>1:S+=[(C,c)]
 O=g[:]
 for C,s in S:
  for h in H:
   d=h[0]-s[0]
   if{p+d for p in s}=={*h}:
    for p in s:O[p]=0
    for p in h:O[p]=C
    break
 return[O[i*10:i*10+10]for i in r(10)]
