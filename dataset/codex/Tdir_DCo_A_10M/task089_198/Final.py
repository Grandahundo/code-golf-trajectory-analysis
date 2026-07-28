def p(g):
 h=len(g);C=max(map(max,g));R=[i for i,r in enumerate(g)if r.count(C)>h/2];s=R[1]-R[0];m=R[0];B=~-h//s+1;Y={x for r in range(h)for c in range(h)if 1>g[r][c]and(r%s==m)^(c%s==m)for x in(r//s*B+c//s,r//s*B+c//s+(B,1)[c%s==m])}
 return[[[C,4][1>g[r][c]]if m in(r%s,c%s)else[3,4][r//s*B+c//s in Y]for c in range(h)]for r in range(h)]
