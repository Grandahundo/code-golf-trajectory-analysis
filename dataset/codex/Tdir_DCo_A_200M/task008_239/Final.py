p=lambda m:(l:=sum(m,[]),d:={l.count(x):x for x in l})and[[d[c]*(i<c)for c in sorted(d)[::-1]]for i in range(max(d))]
