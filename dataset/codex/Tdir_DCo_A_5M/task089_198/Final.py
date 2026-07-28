def p(M):
 L=len(M);n=max(map(max,M));s=next(d for d in range(2,L)if(L+1)%d<1 and sum(M[d-1])>n*L//2);C={c for i in range(L)for j in range(L)if M[i][j]<1 and(i%s==s-1)^(j%s==s-1)for c in[(i//s,j//s)]+(i%s==s-1)*[(i//s+1,j//s)]+(j%s==s-1)*[(i//s,j//s+1)]}
 return[[[n,4][M[i][j]<1]if i%s==s-1 or j%s==s-1 else[3,4][(i//s,j//s)in C]for j in range(L)]for i in range(L)]