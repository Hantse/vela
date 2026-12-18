"""Contrôle du modèle source à 0°. Les assemblages mobiles font l'objet de contrôles séparés."""
from Scanner import composants
from itertools import combinations
import build123d as b
p = composants()
def bb(s):
    k=s.bounding_box()
    return tuple(k.min),tuple(k.max)
def voisins(a,b):
    (lo,hi),(ll,hh)=bb(a),bb(b)
    return all(min(i,j)-max(k,l)>1e-4 for i,j,k,l in zip(hi,hh,lo,ll))
for n,s,c in p:
    assert s.is_valid and len(s.solids())==1,n
    a,b0 = bb(s)
    print(n,*[round(x,3) for x in a+b0],round(s.volume,2),flush=True)
    if not n.startswith('R'):
        assert max(s.bounding_box().size)<=256.01, n
erreurs = []
visites = 0
for (n,s,c),(m,t,d) in combinations(p,2):
    if voisins(s,t):
        visites += 1
        z=s.intersect(t)
        v=sum(u.volume for u in z.solids()) if z is not None else 0
        if v>0.001:
            print("Interference",n,m,v,flush=True)
            erreurs.append((n,m,v))
print(len(p),"composants,",visites,"paires testées après filtrage des boîtes, seuil 0,001 mm³")
assert not erreurs, erreurs
