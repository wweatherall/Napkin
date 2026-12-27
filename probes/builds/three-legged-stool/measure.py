"""Measures the finished stool: F=three-legged-stool.FCStd freecadcmd measure.py (its output is measured.txt)."""
import FreeCAD as A, os, Part
d=A.openDocument(os.environ['F'])
V=A.Vector
def rep(n,s):
    b=s.BoundBox
    print(n,'valid',s.isValid(),'solids',len(s.Solids),'size in',[round(x/25.4,4) for x in (b.XLength,b.YLength,b.ZLength)],'z',round(b.ZMin/25.4,4),round(b.ZMax/25.4,4),'vol in3',round(s.Volume/25.4**3,3))
    for f in s.Faces:
        t=type(f.Surface).__name__
        r=getattr(f.Surface,'Radius',None)
        print('   ',t,'' if r is None else 'r %.4f in'%(r/25.4),'z %.4f..%.4f'%(f.BoundBox.ZMin/25.4,f.BoundBox.ZMax/25.4))
for o in d.Objects:
    if o.TypeId=='PartDesign::Body' or 'Pattern' in o.TypeId or o.TypeId.startswith('App::Link') or 'Part::' in o.TypeId:
        try: s=o.getGlobalPlacement().multiply(o.Placement.inverse()); sh=o.Shape
        except Exception as e: print(o.Name,e); continue
        print('==',o.Name,o.Label,o.TypeId)
        if o.TypeId=='PartDesign::Body':
            rep(o.Name,sh)
bs=[o.Shape for o in d.Objects if o.TypeId=='PartDesign::Body']
if len(bs)>1:
    for i in range(len(bs)):
        for j in range(i): print('overlap in3',i,j,round(bs[i].common(bs[j]).Volume/25.4**3,5))
import sys; sys.stdout.flush(); os._exit(0)
