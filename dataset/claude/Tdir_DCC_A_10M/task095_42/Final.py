def p(G):
    H=len(G);W=len(G[0])
    O=[r[:]for r in G]
    S=[[0]*W for _ in range(H)]
    for i in range(H):
        for j in range(W):
            if G[i][j]==3 and not S[i][j]:
                m=1
                while j+m<W and G[i][j+m]==3:m+=1
                if i+m<H and j+m<W and G[i+m][j+m]==3:
                    for dr in range(m):
                        for dc in range(m):
                            S[i+dr][j+dc]=1
                            S[i+m+dr][j+m+dc]=1
                            if i-m+dr>=0 and j+2*m+dc<W:O[i-m+dr][j+2*m+dc]=8
                            if i+2*m+dr<H and j-m+dc>=0:O[i+2*m+dr][j-m+dc]=8
                elif i+m<H and j-m>=0 and G[i+m][j-m]==3:
                    b=j-m
                    for dr in range(m):
                        for dc in range(m):
                            S[i+dr][j+dc]=1
                            S[i+m+dr][b+dc]=1
                            if i-m+dr>=0 and b-m+dc>=0:O[i-m+dr][b-m+dc]=8
                            if i+2*m+dr<H and b+2*m+dc<W:O[i+2*m+dr][b+2*m+dc]=8
    return O
