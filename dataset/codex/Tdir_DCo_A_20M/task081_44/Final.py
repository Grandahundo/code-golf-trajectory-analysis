def p(m):
 o=[r[:]for r in m]
 b=[];v=[[0]*10for _ in'.'*10]
 for i in range(100):
  r,c=i//10,i%10
  if m[r][c]-5or v[r][c]:continue
  mr,Mr,mc,Mc=r,r,c,c;q=[(r,c)];v[r][c]=1
  while q:
   cr,cc=q.pop();mr=min(mr,cr);Mr=max(Mr,cr);mc=min(mc,cc);Mc=max(Mc,cc)
   for dr,dc in(0,1),(0,-1),(1,0),(-1,0):
    nr,nc=cr+dr,cc+dc
    if-1<nr<10and-1<nc<10and m[nr][nc]==5and not v[nr][nc]:v[nr][nc]=1;q+=[(nr,nc)]
  b+=[(mr,mc,Mr,Mc)]
 B=[]
 for br,bc,er,ec in b:
  z=[(r-br,c-bc)for r in range(br+1,er)for c in range(bc+1,ec)if m[r][c]==0]
  if z:
   r0=min(r for r,_ in z);c0=min(c for _,c in z)
   B+=[[tuple(sorted((r-r0,c-c0)for r,c in z)),z,br,bc]]
 ib=set()
 for br,bc,er,ec in b:
  for r in range(br,er+1):
   for c in range(bc,ec+1):ib.add((r,c))
 C={}
 for r in range(10):
  for c in range(10):
   if m[r][c]not in(0,5)and(r,c)not in ib:C.setdefault(m[r][c],[]).append((r,c))
 for s,z,br,bc in B:
  for cl,cs in C.items():
   r0=min(r for r,_ in cs);c0=min(c for _,c in cs)
   if tuple(sorted((r-r0,c-c0)for r,c in cs))==s:
    for r,c in cs:o[r][c]=0
    for dr,dc in z:o[br+dr][bc+dc]=cl
    break
 return o
