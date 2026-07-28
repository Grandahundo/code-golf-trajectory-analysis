def p(g):
 L=len(g);R={i for i in range(L)if g[i].count(0)*2<L};C={j for j,c in enumerate(zip(*g))if c.count(0)*2<L}
 q=[(r,c)for r in range(L)for c in range(L)if g[r][c]<1and(r in R or c in C)]
 while q:x,y=q.pop();g[x][y]=4;q+=[(nx,ny)for nx,ny in((x-1,y),(x+1,y),(x,y-1),(x,y+1))if 0<=nx<L>ny>=0and g[nx][ny]<1]
 return[[v or 3for v in r]for r in g]
