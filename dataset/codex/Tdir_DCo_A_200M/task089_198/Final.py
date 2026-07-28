def p(G):
 W=len(G);v=max(sum(G,[]));r=range(W);R=[i for i in r if sum(G[i])//v>W//2];M=R[1]-R[0];S=(W+1)//M;O=[[3]*S for _ in[0]*S]
 for a in r:
  for b in r:
   if 1>G[a][b]and((a+1)%M<1 or(b+1)%M<1):
    i=a//M;j=b//M
    if(a+1)%M:O[i][j]=O[i][j+1]=4
    elif(b+1)%M:O[i][j]=O[i+1][j]=4
 return[[(G[i][j]or 4)if(i+1)%M<1 or(j+1)%M<1 else O[i//M][j//M]for j in r]for i in r]
