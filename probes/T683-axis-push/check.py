"""Run via Napkin/tools/freecad_probe.py. All distances in mm."""
from pathlib import Path
import FreeCAD as App, Part, Sketcher
V = App.Vector
import tempfile
out = Path(tempfile.mkdtemp(prefix='axis-study-'))
print('Models',out)
tilt = App.Rotation(V(0,1,0),45)
plane = App.Placement(V(), tilt)

def verify(doc, kind, length, stage):
    doc.recompute()
    feature = doc.getObject(kind)
    assert feature.isValid() and feature.Shape.isValid(), feature.State
    assert feature.UseCustomVector and not feature.AlongSketchNormal
    assert abs(feature.Length.Value-length)<1e-7
    sign = 1 if kind == 'Pad' else -1
    travel = V(sign*length,0,0)
    face = Part.Face(doc.Sketch.Shape.Wires[0])
    prism = face.extrude(travel)
    base = doc.BaseBox.Shape
    expected = base.fuse(prism) if sign==1 else base.cut(prism)
    actual = feature.Shape
    error = expected.cut(actual).Volume + actual.cut(expected).Volume
    print(kind,stage,'length',length,'vector',feature.Direction,'volume delta',round(actual.Volume-base.Volume,6),'mismatch',error,flush=True)
    assert abs(actual.Volume-base.Volume-sign*face.Area*length/2**0.5)<1e-5
    assert abs(error)<1e-5 and len(actual.Solids)==1

for kind in ('Pad','Pocket'):
    d=App.newDocument('Axis'+kind)
    b=d.addObject('PartDesign::Body','Body')
    box=b.newObject('PartDesign::AdditiveBox','BaseBox')
    box.Length=60; box.Width=40; box.Height=25
    box.Placement=plane.multiply(App.Placement(V(-30,-20,-25),App.Rotation()))
    d.recompute()
    sk=b.newObject('Sketcher::SketchObject','Sketch')
    top=next(i for i,face in enumerate(box.Shape.Faces,1) if face.CenterOfMass.Length<1e-6)
    sk.AttachmentSupport=[(box,'Face%d'%top)]
    sk.MapMode='FlatFace'
    d.recompute()
    sk.AttachmentOffset=sk.Placement.inverse().multiply(plane)
    d.recompute()
    corners=[V(x,y,0) for x,y in [(-6,-4),(6,-4),(6,4),(-6,4)]]
    for i,p in enumerate(corners):
        sk.addGeometry(Part.LineSegment(p,corners[(i+1)%4]),False)
    for i in range(4):
        sk.addConstraint(Sketcher.Constraint('Coincident',i,2,(i+1)%4,1))
        sk.addConstraint(Sketcher.Constraint('Horizontal' if i%2==0 else 'Vertical',i))
    sk.addConstraint(Sketcher.Constraint('Distance',0,12.0))
    sk.addConstraint(Sketcher.Constraint('Distance',1,8.0))
    d.recompute()
    f=b.newObject('PartDesign::'+kind,kind)
    f.Profile=sk
    f.UseCustomVector=True
    f.Direction=V(1 if kind=='Pad' else -1,0,0)
    f.AlongSketchNormal=False
    f.Length=10
    sk.Visibility=False
    box.Visibility=False
    verify(d,kind,10,'initial')
    path=str(out/(kind+'.FCStd'))
    d.saveAs(path)
    App.closeDocument(d.Name)
    d=App.openDocument(path)
    verify(d,kind,10,'reopened')
    d.getObject(kind).Length=15
    verify(d,kind,15,'length edit')
    d.Sketch.setDatum(8,14.0)
    verify(d,kind,15,'sketch edit')
    assert abs(Part.Face(d.Sketch.Shape.Wires[0]).Area-112)<1e-6
    d.BaseBox.Height=28
    verify(d,kind,15,'support edit')
    assert (d.Sketch.Placement.Base-tilt.multVec(V(0,0,3))).Length<1e-6
    rotation=App.Rotation(V(0,0,1),90)
    d.Body.Placement=App.Placement(V(),rotation)
    d.recompute()
    world_face=Part.Face(d.Sketch.Shape.Wires[0])
    world_face.Placement=d.Body.Placement.multiply(world_face.Placement)
    world_base=d.BaseBox.Shape.copy()
    world_base.Placement=d.Body.Placement.multiply(world_base.Placement)
    sweep=world_face.extrude(V(0,15 if kind=='Pad' else -15,0))
    expected=world_base.fuse(sweep) if kind=='Pad' else world_base.cut(sweep)
    actual=d.Body.Shape
    err=expected.cut(actual).Volume+actual.cut(expected).Volume
    print(kind,'rotated body mismatch',err)
    assert abs(err)<1e-5
    App.closeDocument(d.Name)

# Separate piece attached as in worker/push.py, with a local XY profile.
d=App.newDocument('Separate')
host=d.addObject('PartDesign::Body','Host')
box=host.newObject('PartDesign::AdditiveBox','BaseBox')
box.Length=60; box.Width=40; box.Height=25
box.Placement=plane.multiply(App.Placement(V(-30,-20,-25),App.Rotation()))
d.recompute()
top=next(i for i,face in enumerate(host.Shape.Faces,1) if face.CenterOfMass.Length<1e-6)
piece=d.addObject('PartDesign::Body','Piece')
piece.addExtension('Part::AttachExtensionPython')
piece.AttachmentSupport=[(host,'Face%d'%top)]
piece.MapMode='FlatFace'
d.recompute()
piece.AttachmentOffset=piece.getGlobalPlacement().inverse().multiply(plane)
d.recompute()
sk=piece.newObject('Sketcher::SketchObject','Sketch')
for i,p in enumerate(corners):
    sk.addGeometry(Part.LineSegment(p,corners[(i+1)%4]),False)
d.recompute()
f=piece.newObject('PartDesign::Pad','Pad')
f.Profile=sk
f.UseCustomVector=True
f.Direction=piece.getGlobalPlacement().Rotation.inverted().multVec(V(1,0,0))
f.AlongSketchNormal=False
f.Length=10
sk.Visibility=False
box.Visibility=True
host.Visibility=True
for delta in (0,3):
    d.BaseBox.Height=25+delta
    d.recompute()
    vertices=[plane.multVec(p+V(0,0,delta)) for p in corners]
    wanted=Part.Face(Part.makePolygon(vertices+[vertices[0]])).extrude(V(10,0,0))
    got=d.Piece.Shape
    mismatch=wanted.cut(got).Volume+got.cut(wanted).Volume
    print('Separate',delta,'mismatch',mismatch)
    assert got.isValid() and abs(mismatch)<1e-5
    if not delta:
        path=str(out/'Separate.FCStd')
        d.saveAs(path)
        App.closeDocument(d.Name)
        d=App.openDocument(path)
App.closeDocument(d.Name)
print('PASS')
