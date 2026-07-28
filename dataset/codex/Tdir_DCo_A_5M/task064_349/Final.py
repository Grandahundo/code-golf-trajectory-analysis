import numpy as n,scipy.ndimage as s
def p(g):
 o=n.array(g)
 for b in s.find_objects(s.label(o)[0]):(y,x)=b;c=x.start;R=(w:=x.stop-c)//2;o[y.stop:,c:c+w]=1;o[max(0,y.start-R):y.stop+R,max(0,c-R):c+3*R]=3;o[y.start:y.stop,c:c+w]=9
 return o.tolist()