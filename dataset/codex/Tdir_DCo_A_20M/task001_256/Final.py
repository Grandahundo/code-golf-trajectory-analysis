p=lambda g:(R:=g.index(m:=max(g)),L:=sum(m)//2)and[([2+(r<R)-(r>R)]*(L+R-r)+[0]*len(m))[:len(m)]for r in range(len(g))]
