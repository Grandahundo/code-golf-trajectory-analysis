def p(g):
 S=lambda c:(len(c),max(i//10 for i in c)-min(i//10 for i in c),max(i%10 for i in c)-min(i%10 for i in c))
 G=sum(g,[]);I={i for i,v in enumerate(G)if v<1and 5in G[i-i%10:i]and 5in G[i+1:i-i%10+10]and 5in G[i%10:i:10]and 5in G[i+10::10]};V={};Z=[]
 for i in I:
  if i in V:continue
  q=[i];V[i]=1;c=[]
  while q:
   j=q.pop();c+=[j]
   for n in(j-10,j+10,j-1,j+1):
    if n in I and n not in V:
     if(n==j-1and j%10<1)or(n==j+1and j%10>8):continue
     V[n]=1;q+=[n]
  Z+=[(S(c),c)]
 C={}
 for i,v in enumerate(G):
  if v*(v-5):C[v]=C.get(v,[])+[i]
 C={v:(S(p),p)for v,p in C.items()}
 M={zi:next(v for v,(cs,_)in C.items()if zs==cs)for zi,(zs,_)in enumerate(Z)}
 U={*M.values()}
 H=G[:]
 for v in U:
  for i in C[v][1]:H[i]=0
 for zi,v in M.items():
  for i in Z[zi][1]:H[i]=v
 return[H[i:i+10]for i in range(0,100,10)]
