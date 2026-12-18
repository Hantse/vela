import plateau as p
from shapely import Polygon
from shapely.affinity import rotate,translate
from math import *
A=Polygon(p.profil(120))
B=Polygon(p.profil(20,pi/20))
assert A.is_valid and B.is_valid
D=[]
for i in range(361):
    A1=rotate(A,i/120,origin=(0,0))
    B1=translate(rotate(B,-i/20,origin=(0,0)),p.X_MOTEUR,0)
    assert not A1.intersects(B1)
    D.append(A1.distance(B1))
print("361 samples, distance",min(D),max(D))
