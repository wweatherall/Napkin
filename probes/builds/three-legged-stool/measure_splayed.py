"""Measures the splayed stool: F=stool-splayed.FCStd freecadcmd measure_splayed.py (its output is measured-splayed.txt).

The legs on screen are the "Trim by Board 10" result; "Board 5" is only their source, and stands where it was before."""
import FreeCAD as A, os, sys, math
d=A.openDocument(os.environ['F']); k=25.4; up=A.Vector(0,0,1)
tilt=lambda v: math.degrees(min(v.getAngle(up),v.getAngle(up*-1)))
def z(f):
    zs=[p.z/k for e in f.Edges if e.Length > 0.01 for p in e.discretize(60)]; return min(zs),max(zs)
seat=d.getObject('Board').Shape; legs=d.getObject('SolidCut').Shape
sz=[z(f) for f in seat.Faces]; print('seat valid',seat.isValid(),'z %.4f..%.4f'%(min(a for a,_ in sz),max(b for _,b in sz)))
for i,l in enumerate(legs.Solids):
    zs=[z(f) for f in l.Faces]
    print('leg',i+1,'valid',l.isValid(),'z %.4f..%.4f'%(min(a for a,_ in zs),max(b for _,b in zs)),'overlap with seat %.6f cubic inches'%(l.common(seat).Volume/k**3))
    for f in l.Faces:
        if type(f.Surface).__name__=='Plane':
            c=f.CenterOfMass; print('    flat face z %.4f..%.4f, %.3f from the middle at %.0f deg, tilted %.2f deg'%(*z(f),math.hypot(c.x,c.y)/k,math.degrees(math.atan2(c.y,c.x)),tilt(f.normalAt(0,0))))
sys.stdout.flush(); os._exit(0)
