def p(g):c=sum(g,[]);d=sorted((c.count(x),x)for x in{*c})[::-1];return[[(i<n)*x for n,x in d]for i in range(d[0][0])]
