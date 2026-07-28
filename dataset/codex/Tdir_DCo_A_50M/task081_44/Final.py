def p(g):
	i=0
	while i<10:
		if 5 in g[i]:
			l=g[i].index(5);m=9-g[i][::-1].index(5);h=[]
			while i<10 and 5 in g[i]:h+=[(i,c)for c in range(l+1,m)if g[i][c]==0];i+=1
			if h:
				for v in{*range(1,10)}-{5}:
					if(P:=[(k//10,k%10)for k in range(100)if g[k//10][k%10]==v])and{*((r-h[0][0],c-h[0][1])for r,c in h)}=={*((r-P[0][0],c-P[0][1])for r,c in P)}:
						for r,c in h:g[r][c]=v
						for r,c in P:g[r][c]=0
		else:i+=1
	return g