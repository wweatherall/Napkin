import os, sys, math, time, random
sys.path.insert(0, os.path.join(os.environ["REPO"], "worker"))
import test_load
import FreeCAD as App, Part
from revolve import RevolveActions as RA
V=App.Vector; X=V(1,0,0); O=V(0,0,0)
random.seed(int(os.environ["SEED"])); R=random.uniform
def poly(*p): return [Part.makeLine(V(*a),V(*b)) for a,b in zip(p,p[1:])]
def leg():
    k=random.choice(["spline","spline","arc","cone"]); a,b=R(14,40),R(14,40)
    if k=="spline":
        c=Part.BSplineCurve(); c.buildFromPoles([V(-70,a,0),V(-20,R(15,50),0),V(40,R(15,50),0),V(150,b,0)],False,3); e=[c.toShape()]
    elif k=="arc": e=[Part.Arc(V(-70,a,0),V(40,(a+b)/2+R(2,15),0),V(150,b,0)).toShape()]
    else: e=poly((-70,a,0),(150,b,0))
    return k,Part.Face(Part.Wire(Part.__sortEdges__(e+poly((150,b,0),(150,0,0),(-70,0,0),(-70,a,0)))))
def tool():
    x,y=R(-40,120),R(18,45)
    k=random.choice(["circle","circle","rect","vee","poly"])
    if k=="circle": w=Part.Wire(Part.makeCircle(R(3,min(14,y-2)),V(x,y,0),V(0,0,1)))
    elif k=="rect": w=Part.makePolygon([V(x,y,0),V(x+12,y,0),V(x+12,y+40,0),V(x,y+40,0),V(x,y,0)])
    elif k=="vee": w=Part.makePolygon([V(x-9,60,0),V(x,y,0),V(x+9,60,0),V(x-9,60,0)])
    else: w=Part.makePolygon([V(x-8,y+3,0),V(x,y-6,0),V(x+9,y,0),V(x+4,y+9,0),V(x-8,y+3,0)])
    return k,Part.Face(w)
N=0; bad={}; t0=time.time()
while time.time()-t0<40:
    lk,lf=leg(); tk,tf=tool(); com=lf.common(tf); ex=sum(f.Area*2*math.pi*f.CenterOfMass.y for f in com.Faces)
    if ex<50: continue
    own=tf.Area*2*math.pi*tf.CenterOfMass.y; L=lf.revolve(O,X,360); N+=1
    res={}
    for o in (0,180):
        c=tf.copy(); c.rotate(O,X,o); t=c.revolve(O,X,360)
        a=L.cut(t); f=L.fuse(t)
        w=RA._points_within([tf],O,X,360.0); sz=RA._spun_size([tf],O,X,360.0)
        ca,cb=RA.spin_took(L,a,w,sz,True),RA.spin_took(L,f,w,sz,False)
        res["cut",o]=a.isValid() and abs(L.Volume-a.Volume-ex)<max(2,ex*4e-3)
        res["fuse",o]=f.isValid() and abs(f.Volume-L.Volume-own+ex)<max(2,ex*4e-3)
        for k,c1 in(("cut",ca),("fuse",cb)):
            if c1!=res[k,o]: bad["check wrong",k,"said",c1]=bad.get(("check wrong",k,"said",c1),0)+1; print("PROBE check",k,o,lk,tk,"said",c1)
    for k in ("cut","fuse"):
        for o in (0,180):
            if not res[k,o]: bad[k,o]=bad.get((k,o),0)+1
        if not res[k,0] and not res[k,180]: bad[k,"both"]=bad.get((k,"both"),0)+1; print("PROBE both",k,lk,tk)
print("PROBE seed",os.environ["SEED"],"cases",N,bad)
