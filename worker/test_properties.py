"""Properties through the same journal/sync path used by Godot."""
import os, sys, tempfile, json
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
import test_load  # Configure the FreeCAD test runtime before loading worker modules.
import FreeCAD as App
from session import Session
from model import OpError
from object_properties import describe, inspect  # noqa: E402
passed = 0

def check(name, cond):
    global passed
    if not cond:
        print('FAIL ' + name, flush=True)
    assert cond, name
    passed += 1
    print('PASS ' + name, flush=True)

folder = os.environ.get('TESTDIR') or tempfile.mkdtemp(prefix='shop-properties-')
os.makedirs(folder, exist_ok=True)
s = Session(os.path.join(folder,'properties.FCStd'), fresh=True)
ops = [
 {'id':'r1','type':'rect','plane':{'normal':[0,0,1],'origin':[0,0,0]},'size':[100,50]},
 {'id':'pp1','type':'new_board','target':{'rect':'r1'},'distance':20,'body':'b1'},
 {'id':'r2','type':'rect','plane':{'normal':[0,0,1],'origin':[300,0,0]},'size':[80,40]},
 {'id':'pp2','type':'new_board','target':{'rect':'r2'},'distance':15,'body':'b2'},
]
s.sync(ops)
root = s.model.body('b1')
plane = s.model.rect_obj('r1')
plane2 = s.model.rect_obj('r2')
root_name, plane_name, other_name = root.Name, plane.Name, plane2.Name
snapshot = inspect(s.model,'b1')
check('snapshot is JSON serializable', bool(json.dumps(snapshot)))
check('board includes native rectangle feature', plane_name in [o['name'] for o in snapshot['objects']])
# H599: board profile coordinates stay local when its board moves or turns.
def shape_position():
    section = next(v for v in inspect(s.model, 'b1')['summary']['values'] if v['key'] == 'shape')
    return {f['key']: f for f in section['fields'] if f['key'].startswith('shape.position.')}
local_before = shape_position()
check('H599 main shape position is visible and read-only', set(local_before) == {'shape.position.x','shape.position.y','shape.position.z'} and all(f['edit'] is None and f['calculated'] for f in local_before.values()))
s.sync(ops + [{'id':'h599_move', 'type':'move', 'targets':['b1'], 'vector':[75, 30, 10]},
              {'id':'h599_rot', 'type':'rotate', 'targets':['b1'], 'centre':[75, 30, 10], 'axis':[0, 0, 1], 'angle':35}])
check('H599 moving and rotating board leaves its local shape position unchanged',
      s.status()[-1]['status']=='ok' and shape_position() == local_before)

def row(obj, path):
    return next(f for o in inspect(s.model,'b1')['objects'] if o['name']==obj for f in o['fields'] if f['path']==path)

def edit(obj, prop, text, mode='value', expected=None, default_unit=None):
    current = row(obj,prop)
    op = dict(id='pr'+str(len(ops)),type='property_edit',body='b1',object=obj,property=prop,value=text,mode=mode,
              expected=expected or {'value':current['value'],'expression':current['expression']})
    if default_unit: op['default_unit'] = default_unit
    ops.append(op); s.sync(ops)
    return s.status()[-1]

len_prop = 'Constraints.Length' if plane.TypeId == 'Sketcher::SketchObject' else 'Length'

def get_len(name):
    o = s.doc.getObject(name)
    if o.TypeId == 'Sketcher::SketchObject':
        return o.getDatum('Length').Value
    return o.Length.Value

check('native dimension is editable', row(plane_name, len_prop)['editable'])
check('metadata is read-only', not row(root_name,'BodyId')['editable'])
check('label edit succeeds',edit(root_name,'Label','Side rail')['status']=='ok')
check('label lives on native object', s.doc.getObject(root_name).Label=='Side rail')
check('mixed unit dimension succeeds',edit(plane_name,len_prop,'5in + 23mm')['status']=='ok')
check('geometry recomputes', abs(s.model.world_shape(s.model.body('b1')).Volume-150*50*20)<1e-6)
check('placement edit succeeds', edit(root_name,'Placement.Base.x','1in')['status']=='ok')
check('placement has exact value',abs(s.model.body('b1').Placement.Base.x-25.4)<1e-8)
# William, 2026-12-17: a bare number typed in Properties is in the model's units, as in the measurements box
check('a bare number is in the model units', edit(root_name,'Placement.Base.x','2',default_unit='in')['status']=='ok'
      and abs(s.model.body('b1').Placement.Base.x-50.8)<1e-8)
check("1' 6 is a foot and six inches", edit(root_name,'Placement.Base.x',"1' 6",default_unit='mm')['status']=='ok'
      and abs(s.model.body('b1').Placement.Base.x-457.2)<1e-8)
check('an old op with no unit still reads mm', edit(root_name,'Placement.Base.x','25.4')['status']=='ok'
      and abs(s.model.body('b1').Placement.Base.x-25.4)<1e-8)
check('linked expression succeeds',edit(plane_name,len_prop,other_name+'.'+len_prop+' * 2','expression')['status']=='ok')
check('expression result and formula exposed',row(plane_name,len_prop)['expression']!='' and abs(get_len(plane_name)-160)<1e-8)
# Editing referenced board through a native property op must update the first board.
ops.append(dict(id='ref1',type='property_edit',body='b2',object=other_name,property=len_prop,value='90mm',mode='value'))
s.sync(ops)
check('linked measurement follows source',abs(get_len(plane_name)-180)<1e-8)
s.save()
path=s.path;App.closeDocument(s.doc.Name)
s=Session(path)
check('saved expressions survive reopen',row(plane_name,len_prop)['expression']!='' and abs(get_len(plane_name)-180)<1e-8)
prior=len(ops)
check('explicit value replaces expression',edit(plane_name,len_prop,'200mm')['status']=='ok')
check('formula cleared only by explicit value mode',row(plane_name,len_prop)['expression']=='')
s.sync(ops[:prior])
check('undo restores expression',row(plane_name,len_prop)['expression']!='')
s.sync(ops)
check('redo restores value',abs(get_len(plane_name)-200)<1e-8)
check('stale edit rejected',edit(plane_name,len_prop,'300mm',expected={'value':'obsolete','expression':''})['status']=='failed')
ops.pop();s.sync(ops)
check('wrong units rejected',edit(plane_name,len_prop,'3kg')['status']=='failed')
ops.pop();s.sync(ops)
check('metadata edit rejected',edit(root_name,'BodyId','bad')['status']=='failed')
ops.pop();s.sync(ops)
check('cycle rejected',edit(plane_name,len_prop,plane_name+'.'+len_prop+' * 2','expression')['status']=='failed')
ops.pop();s.sync(ops)
check('failed expression leaves value intact',abs(get_len(plane_name)-200)<1e-8 and row(plane_name,len_prop)['expression']=='')
s.save()
path=s.path;App.closeDocument(s.doc.Name)
s=Session(path)
check('reopen retains label and geometry',s.doc.getObject(root_name).Label=='Side rail' and abs(get_len(plane_name)-200)<1e-8)
s.sync(ops[:prior])
check('reopened undo rebuild restores expression',row(plane_name,len_prop)['expression']!='')
# A component instance exposes its shared definition and dimension edits affect its family.
s.sync(ops[:prior])
family_ops=ops[:prior]+[dict(id='copy1',type='move',targets=['b1'],vector=[0,200,0],copy=True,new_ids=['b3'])]
s.sync(family_ops)
instance=inspect(s.model,'b3')
check('instance exposes shared definition',plane_name in [o['name'] for o in instance['objects']])
family_ops.append(dict(id='prop_family',type='property_edit',body='b3',object=plane_name,property=len_prop,value='210mm',mode='value'))
s.sync(family_ops)
check('instance dimension edit succeeds',s.status()[-1]['status']=='ok')
check('shared dimension updates both copies', all(abs(s.model.world_shape(s.model.body(b)).Volume-210000)<1e-6 for b in ['b1','b3']))
# H599: loose rectangle, circle, polygon, and unsupported line drawing behavior.
loose = Session(os.path.join(folder, 'h599_loose.FCStd'), fresh=True)
loose_ops = [
    {'id':'loose_rect','type':'rect','plane':{'normal':[0,0,1],'origin':[10,20,30]},'size':[60,40]},
    {'id':'loose_circle','type':'circle','plane':{'normal':[0,0,1],'origin':[110,20,30]},'radius':15},
    {'id':'loose_poly','type':'polygon','plane':{'normal':[0,0,1],'origin':[210,20,30]},'radius':25,'sides':6},
    {'id':'loose_line','type':'line','plane':{'normal':[0,0,1],'origin':[0,0,0]},'end':[40,0,0]},
]
loose.sync(loose_ops)
rect_values = inspect(loose.model, 'loose_rect')['summary']
circle_values = inspect(loose.model, 'loose_circle')['summary']
poly_values = inspect(loose.model, 'loose_poly')['summary']
line_values = inspect(loose.model, 'loose_line')['summary']
check('H599 loose rectangle shows editable dimensions', rect_values['context']=='Rectangle' and any(f['label']=='Length' and f['edit'] for f in rect_values['values'][0]['fields']))
check('H599 loose circle shows editable radius', circle_values['context']=='Circle' and any(f['label']=='Radius' and f['edit'] for f in circle_values['values'][0]['fields']))
check('H599 loose polygon shows editable radius and read-only sides',
      poly_values['context']=='Polygon'
      and any(f['label']=='Radius' and f['edit'] for f in poly_values['values'][0]['fields'])
      and any(f['label']=='Sides' and f['edit'] is None for f in poly_values['values'][0]['fields']))
check('H599 loose line exposes no editable values safely', line_values['context']=='Line' and line_values['values']==[])
rf = next(f for f in rect_values['values'][0]['fields'] if f['label']=='Length')
editop = {'id':'loose_edit','type':'property_edit','body':'loose_rect','object':rf['edit']['object'],'property':rf['edit']['property'],'value':'90 mm','mode':'value','expected':rf['edit']['expected']}
loose.sync(loose_ops + [editop])
check('H599 loose rectangle dimension edits successfully', loose.status()[-1]['status']=='ok')
loose.sync(loose_ops)
check('H599 loose rectangle undo restores original length',
      any(f['label']=='Length' and abs(float(f['value'])-60)<1e-8 for f in inspect(loose.model, 'loose_rect')['summary']['values'][0]['fields']))
loose_ops.append(editop)
loose.sync(loose_ops)
check('H599 loose rectangle redo reapplies edited length',
      any(f['label']=='Length' and abs(float(f['value'])-90)<1e-8 for f in inspect(loose.model, 'loose_rect')['summary']['values'][0]['fields']))
loose.save(); loose_path=loose.path; App.closeDocument(loose.doc.Name); loose=Session(loose_path)
reopened = inspect(loose.model, 'loose_rect')['summary']
check('H599 loose edit survives save and reopen', any(f['label']=='Length' and abs(float(f['value'])-90)<1e-8 for f in reopened['values'][0]['fields']))
stale = dict(editop, id='loose_stale', value='100 mm')
loose.sync(loose_ops + [stale])
check('H599 stale loose drawing edit is rejected', loose.status()[-1]['status']=='failed' and 'changed in FreeCAD' in loose.status()[-1]['message'])
bad_unrelated = dict(editop, id='loose_wrong', body='loose_circle', object=rf['edit']['object'])
loose.sync(loose_ops + [bad_unrelated])
check('H599 unrelated drawing edit is rejected', loose.status()[-1]['status']=='failed' and 'no longer belongs' in loose.status()[-1]['message'])
pf = next(f for f in poly_values['values'][0]['fields'] if f['label']=='Radius')
bad_sides = {'id':'loose_sides','type':'property_edit','body':'loose_poly','object':pf['edit']['object'],'property':'Sides','value':'8','mode':'value'}
loose.sync(loose_ops + [bad_sides])
check('H599 calculated polygon sides edit is rejected', loose.status()[-1]['status']=='failed')
loose.close()
non_standalone = {'id':'non_standalone','type':'property_edit','body':'r1','object':plane_name,'property':'Length','value':'90 mm','mode':'value'}
s.sync(ops + [non_standalone])
check('H599 non-standalone drawing edit is rejected', s.status()[-1]['status']=='failed' and 'not a stand-alone drawing' in s.status()[-1]['message'])

# Sketcher's InternalShape can be null even when the polygon board and its linked copy are valid.
polygon_session = Session(os.path.join(folder, 'polygon_properties.FCStd'), fresh=True)
polygon_session.sync([
    dict(id='poly', type='polygon', plane={'origin': [0, 0, 0], 'normal': [0, 0, 1]}, radius=40, sides=6),
    dict(id='extrude', type='new_board', target={'rect': 'poly'}, distance=20, body='polygon'),
    dict(id='copy', type='move', targets=['polygon'], vector=[100, 0, 0], copy=True, new_ids=['polygon_copy']),
])
sketch = polygon_session.model.rect_obj('poly')
check('H230 polygon fixture has a null InternalShape', sketch.InternalShape.isNull())
for body in ('polygon', 'polygon_copy'):
    details = inspect(polygon_session.model, body)
    profile = next(obj for obj in details['objects'] if obj['name'] == sketch.Name)
    fields = {entry['path']: entry for entry in profile['fields']}
    check(f'H230 {body} reports the null InternalShape as a read-only row',
          fields['InternalShape']['value'] == 'Null shape' and not fields['InternalShape']['editable'])
    check(f'H230 {body} still exposes board dimensions and readable sketch properties',
          len(details['summary']['dimensions']) == 3 and fields['Label']['value'] == sketch.Label
          and fields['Shape']['value'].startswith('Shape: 0 solids'))

class UnreadableSketch:
    def __getattr__(self, name):
        if name == 'Geometry':
            raise RuntimeError('could not read geometry')
        return getattr(sketch, name)

fields = {entry['path']: entry for entry in describe(UnreadableSketch())['fields']}
check('H230 an unreadable non-shape getter leaves a read-only row and readable neighbours',
      fields['Geometry']['value'] == 'Unreadable' and not fields['Geometry']['editable']
      and fields['Label']['value'] == sketch.Label)
polygon_session.close()

# Tilt a target about Y: the near and far ends differ by 100 mm at 45 degrees.
fit_session = Session(os.path.join(folder,'fit.FCStd'), fresh=True)
base_ops = ops[:4]
fit_session.sync(base_ops)
target = fit_session.model.body('b2')
target.Placement = App.Placement(App.Vector(0,0,200), App.Rotation(App.Vector(0,1,0),45))
# Keep the target rectangle origin at its board origin.
pl = fit_session.model.rect_obj('r2')
pose = pl.Placement
pose.Base = App.Vector()
pl.Placement = pose
fit_session.doc.recompute()
import math as _m0
tilted_face = {'normal': [-_m0.sin(_m0.radians(45)), 0, -_m0.cos(_m0.radians(45))], 'point': [0, 0, 200]}
for mode, expected in enumerate([500000,750000,1000000]):
    fit = dict(type='fit',id='fit'+str(mode),body='b1',
               target_body='b2',axis=2,face=tilted_face,fit_mode=mode)
    fit_ops = base_ops + [fit]
    fit_session.sync(fit_ops)
    check('tilted fit mode '+str(mode),fit_session.status()[-1]['status']=='ok' and
          abs(fit_session.model.world_shape(fit_session.model.body('b1')).Volume-expected)<0.01)
fit_session.sync(fit_ops+[dict(type='move',id='translate',targets=['b2'],vector=[0,0,10])])
check('target movement updates fit',abs(fit_session.model.world_shape(fit_session.model.body('b1')).Volume-1050000)<0.01)
fit_session.save()
fit_path=fit_session.path
App.closeDocument(fit_session.doc.Name)
fit_session=Session(fit_path)
check('reopened fit retains target and result',fit_session.model.body('b1').Tip.SSTargetId=='b2' and
      'Bottom face' in fit_session.model.body('b1').Tip.SSFitResult)
detach = dict(type='unfit',id='replace',body='b1',axis=2,value='2 cm')
fit_session.sync([item["op"] for item in fit_session.applied] + [detach])
check('explicit length detaches fit',fit_session.model.body('b1').Tip.TypeId in ('PartDesign::Pad','Part::Extrusion') and
      abs(fit_session.model.world_shape(fit_session.model.body('b1')).Volume-100000)<0.01)
# A new extruded rectangle and its edge-inferred face tie share one journal entry.
edge_session = Session(os.path.join(folder,'edge.FCStd'), fresh=True)
rail = [dict(base_ops[2],plane={'normal':[0,0,1],'origin':[0,0,80]}),base_ops[3]]
new_leg = dict(base_ops[1],fit={'target_body':'b2','face':{'normal':[0,0,-1],'point':[300,0,80]}})
edge_ops = rail + [base_ops[0],new_leg]
edge_session.sync(edge_ops)
def piece_volume():
    return edge_session.model.world_shape(edge_session.model.body('b1')).Volume
check('rectangle edge push reaches rail underside', abs(piece_volume()-400000)<0.01)
edge_session.sync(edge_ops+[dict(type='move',id='raise',targets=['b2'],vector=[0,0,10])])
check('edge push follows raised rail',abs(piece_volume()-450000)<0.01)
edge_session.sync(edge_ops[:-1])
check('one undo removes the extruded piece and fit','b1' not in edge_session.model.bodies())
# The three end conditions through a push (I41), here to a level rail: all three give the same 400000 mm3.
for mode in (1, 2):
    edge_session.sync(rail + [base_ops[0], dict(new_leg, id='pp1_'+str(mode), fit={'target_body':'b2','face':{'normal':[0,0,-1],'point':[300,0,80]},'fit_mode':mode})])
    check('push end condition '+str(mode)+' is stored', edge_session.model.body('b1').Tip.SSMode == mode and abs(piece_volume()-400000)<0.01)
edge_session.sync(edge_ops)
# Pull the low end of a board down to a rail. Replacing its length keeps the high end fixed.
raised_leg = dict(base_ops[0],plane={'normal':[0,0,1],'origin':[0,0,200]})
low_fit = dict(type='fit',id='low',body='b1',target_body='b2',axis=2,face={'normal':[0,0,1],'point':[300,0,95]},fit_mode=0,reverse=True)
low_ops = rail+[raised_leg,base_ops[1],low_fit]
edge_session.sync(low_ops)
check('push from low end anchors the high end',abs(piece_volume()-625000)<0.01)
bad_face_fit = dict(type='push_pull',id='bad_fit',target={'face':{'body':'b1','normal':[0,0,-1],'point':[40,20,200]}},
                    distance=105,edge_fit={'target_body':'b2','face':5})
refused = False
try:
    edge_session.model.apply(bad_face_fit)
except OpError:
    refused = True
check('push_pull with edge_fit on face is refused', refused)
edge_session.sync(low_ops+[dict(detach,id='low_replace')])
bounds=edge_session.model.world_shape(edge_session.model.body('b1')).BoundBox
check('detaching low end preserves high end',abs(bounds.ZMax-220)<0.01 and abs(bounds.ZMin-200)<0.01)
# Detach to a numeric length, then pull the entire top another 990 mm.
test_board = edge_session.model.body('b1')
pick = test_board.Shape.BoundBox
repull = dict(type='resize_stock',id='repull',distance=990,
              target={'face':{'body':'b1','normal':[0,0,1],'point':[40,20,pick.ZMax]}})
recent = [item['op'] for item in edge_session.applied]
edge_session.sync(recent+[repull])
frame = inspect(edge_session.model,'b1')['boards']['b1']
check('numeric re-pull keeps dimensions editable',abs(frame['sizes'][2]-1010)<0.001 and
      abs(edge_session.model.world_shape(edge_session.model.body('b1')).BoundBox.ZMin-200)<0.001)
edge_session.sync(recent)
check('undo numeric re-pull restores dimension',abs(piece_volume()-100000)<0.01)
# Pushing a tied end again detaches it (I26b, I40). A leg fitted up to a rail's underside at 300, pushed 50 more:
# square ends go back to plain stock (dimensions editable), a sloped end keeps its shape; the rail no longer drags it.
re_session = Session(os.path.join(folder,'repush.FCStd'), fresh=True)
re_ops = [
 {'id':'r1','type':'rect','plane':{'normal':[0,0,1],'origin':[0,0,0]},'size':[40,20]},
 {'id':'pp1','type':'new_board','target':{'rect':'r1'},'distance':100,'body':'b1'},
 {'id':'r2','type':'rect','plane':{'normal':[0,0,1],'origin':[-50,-50,300]},'size':[200,200]},
 {'id':'pp2','type':'new_board','target':{'rect':'r2'},'distance':20,'body':'b2'},
 dict(type='fit',id='fit',body='b1',target_body='b2',axis=2,face={'normal':[0,0,-1],'point':[-50,-50,300]},fit_mode=0),
 {'id':'again','type':'push_pull','target':{'face':{'body':'b1','normal':[0,0,1],'point':[20,10,300]}},'distance':50},
]
re_session.sync(re_ops)
leg = lambda: re_session.model.world_shape(re_session.model.body('b1')).BoundBox
check('pushing the tied end again detaches it', re_session.status()[-1]['status']=='ok' and abs(leg().ZMax-350)<0.01
      and re_session.model.body('b1').Tip.TypeId in ('PartDesign::Pad','Part::Extrusion') and inspect(re_session.model,'b1')['boards']['b1']['sizes'][2]==350)
re_session.sync(re_ops+[dict(type='move',id='mv',targets=['b2'],vector=[0,0,100])])
check('a detached end stays put when the rail moves', abs(leg().ZMax-350)<0.01)
re_session.sync(re_ops[:-1])
check('undoing the push ties the end again', hasattr(re_session.model.body('b1').Tip,'SSStock') and abs(leg().ZMax-300)<0.01)
# A sloped (Slice) end pushed again: shape kept, tie gone, the push added on.
tilt = App.Placement(App.Vector(0,0,0), App.Rotation(App.Vector(0,1,0),20))
slice_ops = re_ops[:4]
re_session.sync(slice_ops)
rail = re_session.model.body('b2')
# H270 trial: the rail's Placement already says where it is (A46): turn it about the pivot from there
pivot_turn = App.Placement(App.Vector(-50,-50,300), App.Rotation(App.Vector(0,1,0),20)).multiply(App.Placement(App.Vector(50,50,-300), App.Rotation()))
rail.Placement = pivot_turn.multiply(rail.Placement)
re_session.doc.recompute()
import math as _m20
slice_face = {'normal': [-_m20.sin(_m20.radians(20)), 0, -_m20.cos(_m20.radians(20))],
              'point': list(pivot_turn.multVec(App.Vector(-50, -50, 300)))}
slice_fit = dict(re_ops[4], id='slicefit', face=slice_face, fit_mode=1)
re_session.sync(slice_ops+[slice_fit])
end = __import__('plane_fit').fitted_end(re_session.model.body('b1'))
check('slice fit has a sloped end', re_session.status()[-1]['status']=='ok' and end is not None and end[0].z < 0.99)
up = dict(id='slice_again',type='push_pull',distance=30,target={'face':{'body':'b1','normal':list(end[0]),'point':list(end[1])}})
re_session.sync(slice_ops+[slice_fit,up])
tip = re_session.model.body('b1').Tip
fit_obj = next(o for o in re_session.doc.Objects if hasattr(o,'SSFitResult'))
check('pushing a sloped tied end detaches it and adds the push', re_session.status()[-1]['status']=='ok' and fit_obj.SSTargetId=='' and not hasattr(tip,'SSStock'))
# Result lines are written in mm to 0.1, never as 1.05e+03.
import plane_fit
check('fit lengths read as millimetres', plane_fit.mm(1050.0)=='1050 mm' and plane_fit.mm(302.46)=='302.5 mm')

# T60: chains of face ties (A <- B <- C), sloped targets, cycle rejection, invalid move rollback, delete detach.
chain_session = Session(os.path.join(folder, 'chain.FCStd'), fresh=True)
# Create C (b3) before B (b2) in doc.Objects to verify topological propagation order.
chain_base = [
    {'id':'ca_r','type':'rect','plane':{'normal':[0,0,1],'origin':[0,0,300]},'size':[200,60]},
    {'id':'ca_p','type':'new_board','target':{'rect':'ca_r'},'distance':20,'body':'b1'},
    {'id':'cc_r','type':'rect','plane':{'normal':[0,0,1],'origin':[10,10,0]},'size':[40,20]},
    {'id':'cc_p','type':'new_board','target':{'rect':'cc_r'},'distance':20,'body':'b3'},
    {'id':'cb_r','type':'rect','plane':{'normal':[0,0,1],'origin':[0,0,100]},'size':[100,40]},
    {'id':'cb_p','type':'new_board','target':{'rect':'cb_r'},'distance':20,'body':'b2'},
]
fit_ba = dict(type='fit', id='fit_ba', body='b2', target_body='b1', axis=2, face={'normal': [0, 0, -1], 'point': [0, 0, 300]}, fit_mode=0)
fit_cb = dict(type='fit', id='fit_cb', body='b3', target_body='b2', axis=2, face={'normal': [0, 0, 1], 'point': [0, 0, 300]}, fit_mode=0)
chain_ops = chain_base + [fit_ba, fit_cb]
chain_session.sync(chain_ops)
cvol = lambda bid: chain_session.model.world_shape(chain_session.model.body(bid)).Volume
cbbox = lambda bid: chain_session.model.world_shape(chain_session.model.body(bid)).BoundBox
b_snap = plane_fit.snapshot(chain_session.model.body('b2'))
check('chain A <- B <- C initial volumes and snapshot fitted_end',
      all(e['status'] == 'ok' for e in chain_session.status())
      and abs(cvol('b2') - 100 * 40 * 200) < 0.01 and abs(cbbox('b2').ZMax - 300) < 0.01
      and abs(cvol('b3') - 40 * 20 * 300) < 0.01 and abs(cbbox('b3').ZMax - 300) < 0.01
      and b_snap.get('fitted_end', {}).get('face') == 5
      and abs(b_snap['fitted_end']['point'][2] - 300) < 0.01)
# Moving A updates both B and C even though C precedes B in doc.Objects.
move_a = dict(type='move', id='move_a', targets=['b1'], vector=[0, 0, 50])
chain_session.sync(chain_ops + [move_a])
check('chain moving A updates B and C',
      chain_session.status()[-1]['status'] == 'ok'
      and abs(cvol('b2') - 100 * 40 * 250) < 0.01 and abs(cbbox('b2').ZMax - 350) < 0.01
      and abs(cvol('b3') - 40 * 20 * 350) < 0.01 and abs(cbbox('b3').ZMax - 350) < 0.01)
# Undo restores both B and C.
chain_session.sync(chain_ops)
check('chain undo restores B and C',
      abs(cvol('b2') - 100 * 40 * 200) < 0.01 and abs(cvol('b3') - 40 * 20 * 300) < 0.01)
# Save + reopen preserves both ties and keeps following further moves of A.
chain_session.save()
chain_path = chain_session.path
App.closeDocument(chain_session.doc.Name)
chain_session = Session(chain_path)
check('chain reopen preserves both ties',
      chain_session.model.body('b2').Tip.SSTargetId == 'b1'
      and chain_session.model.body('b3').Tip.SSTargetId == 'b2')
chain_session.sync(chain_ops + [dict(type='move', id='move_a2', targets=['b1'], vector=[0, 0, 25])])
check('chain reopened follows further moves of A',
      abs(cvol('b2') - 100 * 40 * 225) < 0.01 and abs(cvol('b3') - 40 * 20 * 325) < 0.01)
chain_session.sync(chain_ops)
# Direct (A -> B -> A) and 3-board (A -> C -> B -> A) cycles are rejected cleanly.
cyc2 = dict(type='fit', id='cyc2', body='b1', target_body='b2', axis=2, face={'normal': [0, 0, 1], 'point': [0, 0, 300]}, fit_mode=0)
chain_session.sync(chain_ops + [cyc2])
check('direct 2-board cycle rejected and leaves prior fits intact',
      chain_session.status()[-1]['status'] == 'failed'
      and "already follows" in chain_session.status()[-1].get('message', '')
      and chain_session.model.body('b2').Tip.SSTargetId == 'b1'
      and chain_session.model.body('b3').Tip.SSTargetId == 'b2'
      and abs(cvol('b2') - 100 * 40 * 200) < 0.01 and abs(cvol('b3') - 40 * 20 * 300) < 0.01)
cyc3 = dict(type='fit', id='cyc3', body='b1', target_body='b3', axis=2, face={'normal': [0, 0, 1], 'point': [0, 0, 300]}, fit_mode=0)
chain_session.sync(chain_ops + [cyc3])
check('3-board cycle rejected and leaves prior fits intact',
      chain_session.status()[-1]['status'] == 'failed'
      and "already follows" in chain_session.status()[-1].get('message', '')
      and chain_session.model.body('b2').Tip.SSTargetId == 'b1'
      and chain_session.model.body('b3').Tip.SSTargetId == 'b2')
chain_session.sync(chain_ops)
# Moving A past B's start rejects the move and leaves A, B, and C at last valid geometry.
bad_move = dict(type='move', id='move_past_b', targets=['b1'], vector=[0, 0, -250])
chain_session.sync(chain_ops + [bad_move])
# H714 (I77, I125): the tie that can't hold lets go; the move goes ahead and the status line says which
check('moving A past B start lets B go and the move happens (H714)',
      chain_session.status()[-1]['status'] == 'ok'
      and 'let go' in chain_session.status()[-1].get('message', '')
      and abs(cbbox('b1').ZMin - 50) < 0.01)
chain_session.sync(chain_ops)
# Deleting intermediate B detaches C with unavailable message while keeping C's last geometry.
del_b = dict(type='delete', id='del_b', targets=['b2'])
chain_session.sync(chain_ops + [del_b])
check('deleting intermediate B detaches C and retains geometry',
      chain_session.status()[-1]['status'] == 'ok'
      and chain_session.model.body('b3').Tip.SSTargetId == ''
      and chain_session.model.body('b3').Tip.SSFitResult == ''
      and abs(cvol('b3') - 40 * 20 * 300) < 0.01 and abs(cbbox('b3').ZMax - 300) < 0.01)
App.closeDocument(chain_session.doc.Name)

# Chain through a sloped Slice at plane target: B sliced to tilted A, C sliced to B's sloped fitted end.
sloped_session = Session(os.path.join(folder, 'chain_sloped.FCStd'), fresh=True)
sloped_base = [
    {'id':'sa_r','type':'rect','plane':{'normal':[0,0,1],'origin':[0,0,0]},'size':[150,80]},
    {'id':'sa_p','type':'new_board','target':{'rect':'sa_r'},'distance':15,'body':'b1'},
    {'id':'sb_r','type':'rect','plane':{'normal':[0,0,1],'origin':[0,0,0]},'size':[100,50]},
    {'id':'sb_p','type':'new_board','target':{'rect':'sb_r'},'distance':20,'body':'b2'},
    {'id':'sc_r','type':'rect','plane':{'normal':[0,0,1],'origin':[20,0,0]},'size':[40,20]},
    {'id':'sc_p','type':'new_board','target':{'rect':'sc_r'},'distance':10,'body':'b3'},
]
sloped_session.sync(sloped_base)
sa = sloped_session.model.body('b1')
sa.Placement = App.Placement(App.Vector(0, 0, 200), App.Rotation(App.Vector(0, 1, 0), 45))
sloped_session.doc.recompute()
import math as _m
s_fit_ba = dict(type='fit', id='sfit_ba', body='b2', target_body='b1', axis=2,
                face={'normal': [-_m.sin(_m.radians(45)), 0, -_m.cos(_m.radians(45))], 'point': [0, 0, 200]}, fit_mode=1)
s_fit_cb = dict(type='fit', id='sfit_cb', body='b3', target_body='b2', axis=2,
                face={'normal': [_m.sin(_m.radians(45)), 0, _m.cos(_m.radians(45))], 'point': [0, 0, 200]}, fit_mode=1)
sloped_ops = sloped_base + [s_fit_ba, s_fit_cb]
sloped_session.sync(sloped_ops)
svol = lambda bid: sloped_session.model.world_shape(sloped_session.model.body(bid)).Volume
end_b = plane_fit.fitted_end(sloped_session.model.body('b2'))
end_c = plane_fit.fitted_end(sloped_session.model.body('b3'))
check('chain through sloped Slice target meets B actual sloped plane',
      all(e['status'] == 'ok' for e in sloped_session.status())
      and abs(svol('b2') - 100 * 50 * 150) < 0.01
      and abs(svol('b3') - 40 * 20 * 160) < 0.01
      and end_b is not None and end_c is not None and end_b[0].dot(end_c[0]) > 0.9999)
sloped_session.sync(sloped_ops + [dict(type='move', id='smove_a', targets=['b1'], vector=[0, 0, 20])])
check('chain through sloped Slice target follows when A moves',
      sloped_session.status()[-1]['status'] == 'ok'
      and abs(svol('b2') - 100 * 50 * 170) < 0.01
      and abs(svol('b3') - 40 * 20 * 180) < 0.01)
App.closeDocument(sloped_session.doc.Name)

# T61: face ties on linked copies (component definitions and instances).
lc_session = Session(os.path.join(folder, 'linked_copies.FCStd'), fresh=True)
lc_base = [
    {'id':'lt_r','type':'rect','plane':{'normal':[0,0,1],'origin':[0,0,200]},'size':[260,120]},
    {'id':'lt_p','type':'new_board','target':{'rect':'lt_r'},'distance':20,'body':'t1'},
    {'id':'lb_r','type':'rect','plane':{'normal':[0,0,1],'origin':[0,0,0]},'size':[40,20]},
    {'id':'lb_p','type':'new_board','target':{'rect':'lb_r'},'distance':50,'body':'b1'},
    {'id':'lb_cp','type':'move','targets':['b1'],'vector':[100,0,0],'copy':True,'new_ids':['b2']},
    {'id':'lc_r','type':'rect','plane':{'normal':[0,0,1],'origin':[100,40,0]},'size':[30,20]},
    {'id':'lc_p','type':'new_board','target':{'rect':'lc_r'},'distance':30,'body':'c1'},
]
lc_fit_b1 = dict(type='fit', id='lc_fit_b1', body='b1', target_body='t1', axis=2,
                 face={'normal': [0, 0, -1], 'point': [0, 0, 200]}, fit_mode=0)
lc_ops = lc_base + [lc_fit_b1]
lc_session.sync(lc_ops)
lvol = lambda bid: lc_session.model.world_shape(lc_session.model.body(bid)).Volume
lbbox = lambda bid: lc_session.model.world_shape(lc_session.model.body(bid)).BoundBox
check('T61 fit linked copy updates both siblings',
      all(e['status'] == 'ok' for e in lc_session.status())
      and abs(lvol('b1') - 40 * 20 * 200) < 0.01 and abs(lvol('b2') - 40 * 20 * 200) < 0.01
      and abs(lbbox('b1').ZMax - 200) < 0.01 and abs(lbbox('b2').ZMax - 200) < 0.01)
lc_move_t1 = dict(type='move', id='lc_mv_t1', targets=['t1'], vector=[0, 0, 30])
lc_session.sync(lc_ops + [lc_move_t1])
check('T61 moving target updates both linked siblings',
      lc_session.status()[-1]['status'] == 'ok'
      and abs(lvol('b1') - 40 * 20 * 230) < 0.01 and abs(lvol('b2') - 40 * 20 * 230) < 0.01)
lc_session.sync(lc_ops)
check('T61 undo restores both linked siblings',
      abs(lvol('b1') - 40 * 20 * 200) < 0.01 and abs(lvol('b2') - 40 * 20 * 200) < 0.01)
lc_session.save()
lc_path = lc_session.path
App.closeDocument(lc_session.doc.Name)
lc_session = Session(lc_path)
lc_dfn = lc_session.model.body('b1').LinkedObject
check('T61 save and reopen preserves shared tie on definition',
      lc_dfn.Tip.SSTargetId == 't1' and lc_dfn.Tip.SSSourceBodyId == 'b1')
lc_session.sync(lc_ops + [dict(type='move', id='lc_mv_t1_reopen', targets=['t1'], vector=[0, 0, 20])])
check('T61 reopened linked tie follows target movement',
      abs(lvol('b1') - 40 * 20 * 220) < 0.01 and abs(lvol('b2') - 40 * 20 * 220) < 0.01)
lc_session.sync(lc_ops)

# T61 Slice mode on linked copies with tilted target.
lc_slice_session = Session(os.path.join(folder, 'linked_slice.FCStd'), fresh=True)
lc_slice_base = lc_base[:5]
lc_slice_session.sync(lc_slice_base)
st1 = lc_slice_session.model.body('t1')
st1.Placement = App.Placement(App.Vector(0, 0, 200), App.Rotation(App.Vector(0, 1, 0), 45))
st1_pl = lc_slice_session.model.rect_obj('lt_r')
sp = st1_pl.Placement; sp.Base = App.Vector(); st1_pl.Placement = sp
lc_slice_session.doc.recompute()
lc_slice_fit = dict(type='fit', id='lc_sfit', body='b1', target_body='t1', axis=2,
                    face={'normal': [-_m.sin(_m.radians(45)), 0, -_m.cos(_m.radians(45))], 'point': [0, 0, 200]}, fit_mode=1)
lc_slice_session.sync(lc_slice_base + [lc_slice_fit])
lsvol = lambda bid: lc_slice_session.model.world_shape(lc_slice_session.model.body(bid)).Volume
check('T61 Slice mode updates both linked copies',
      lc_slice_session.status()[-1]['status'] == 'ok'
      and abs(lsvol('b1') - 40 * 20 * 180) < 0.01 and abs(lsvol('b2') - 40 * 20 * 180) < 0.01)
lc_slice_session.sync(lc_slice_base + [lc_slice_fit, dict(type='move', id='lc_smv', targets=['t1'], vector=[0, 0, 10])])
check('T61 Slice mode follows moved tilted target on both copies',
      abs(lsvol('b1') - 40 * 20 * 190) < 0.01 and abs(lsvol('b2') - 40 * 20 * 190) < 0.01)
App.closeDocument(lc_slice_session.doc.Name)

# T61 Check 2: chain t1 <- (b1, b2) <- c1 (c1 fitted to linked sibling b2's fitted end).
lc_fit_c1 = dict(type='fit', id='lc_fit_c1', body='c1', target_body='b2', axis=2,
                 face={'normal': [0, 0, 1], 'point': [100, 0, 200]}, fit_mode=0)
lc_chain_ops = lc_ops + [lc_fit_c1]
lc_session.sync(lc_chain_ops)
check('T61 board c1 fits to linked sibling b2 fitted end',
      lc_session.status()[-1]['status'] == 'ok'
      and abs(lvol('c1') - 30 * 20 * 200) < 0.01 and abs(lbbox('c1').ZMax - 200) < 0.01)
lc_session.sync(lc_chain_ops + [dict(type='move', id='lc_mv_chain', targets=['t1'], vector=[0, 0, 40])])
check('T61 moving t1 ripples through linked family (b1, b2) to c1',
      abs(lvol('b1') - 40 * 20 * 240) < 0.01 and abs(lvol('b2') - 40 * 20 * 240) < 0.01
      and abs(lvol('c1') - 30 * 20 * 240) < 0.01)
lc_session.sync(lc_chain_ops)

# T61 Check 3: self-sibling fit (b1 -> b2) and cross-sibling cycle (b1 -> c1 -> b2) rejected cleanly.
lc_self_sib = dict(type='fit', id='lc_self_sib', body='b1', target_body='b2', axis=0,
                   face={'normal': [-1, 0, 0], 'point': [100, 0, 0]}, fit_mode=0)
lc_session.sync(lc_chain_ops + [lc_self_sib])
check('T61 self-sibling fit rejected without mutating',
      lc_session.status()[-1]['status'] == 'failed'
      and 'different board' in lc_session.status()[-1].get('message', '')
      and lc_session.model.body('b1').LinkedObject.Tip.SSTargetId == 't1'
      and abs(lvol('b1') - 40 * 20 * 200) < 0.01)
lc_cross_cyc = dict(type='fit', id='lc_cross_cyc', body='b1', target_body='c1', axis=2,
                    face={'normal': [0, 0, 1], 'point': [100, 40, 200]}, fit_mode=0)
lc_session.sync(lc_chain_ops + [lc_cross_cyc])
check('T61 cross-sibling cycle b1 -> c1 -> b2 rejected without mutating',
      lc_session.status()[-1]['status'] == 'failed'
      and "already follows" in lc_session.status()[-1].get('message', '')
      and lc_session.model.body('b1').LinkedObject.Tip.SSTargetId == 't1'
      and lc_session.model.body('c1').Tip.SSTargetId == 'b2'
      and abs(lvol('b1') - 40 * 20 * 200) < 0.01)
lc_session.sync(lc_ops)

# T61 Check 4: Make unique on non-driving b2 and on driving b1 (with b2 & b3 remaining).
lc_cp3 = {'id':'lb_cp3','type':'move','targets':['b1'],'vector':[200,0,0],'copy':True,'new_ids':['b3']}
lc_three = lc_ops + [lc_cp3]
lc_session.sync(lc_three + [dict(type='make_unique', id='lc_uniq_b2', targets=['b2']),
                            dict(type='move', id='lc_mv_after_u2', targets=['t1'], vector=[0, 0, 25])])
check('T61 make unique on non-driving b2 detaches b2 while b1 and b3 follow t1',
      lc_session.status()[-1]['status'] == 'ok'
      and lc_session.model.body('b2').TypeId in ('PartDesign::Body', 'App::Part')
      and lc_session.model.body('b2').Tip.SSTargetId == ''
      and lc_session.model.body('b2').Tip.SSFitResult == 'Detached · shape kept'
      and abs(lvol('b2') - 40 * 20 * 200) < 0.01
      and abs(lvol('b1') - 40 * 20 * 225) < 0.01
      and abs(lvol('b3') - 40 * 20 * 225) < 0.01)
lc_session.sync(lc_three + [dict(type='make_unique', id='lc_uniq_b1', targets=['b1']),
                            dict(type='move', id='lc_mv_after_u1', targets=['t1'], vector=[0, 0, 25])])
check('T61 make unique on driving b1 hands driving duty to surviving sibling so b2 and b3 follow t1',
      lc_session.status()[-1]['status'] == 'ok'
      and lc_session.model.body('b1').TypeId in ('PartDesign::Body', 'App::Part')
      and lc_session.model.body('b1').Tip.SSTargetId == ''
      and lc_session.model.body('b2').LinkedObject.Tip.SSSourceBodyId in ('b2', 'b3')
      and abs(lvol('b1') - 40 * 20 * 200) < 0.01
      and abs(lvol('b2') - 40 * 20 * 225) < 0.01
      and abs(lvol('b3') - 40 * 20 * 225) < 0.01)

# T61 Check 5: push_fitted_end and replace_fit on linked copy detach and update all siblings.
lc_push_end = {'id':'lc_push_end','type':'push_pull','distance':30,
               'target':{'face':{'body':'b2','normal':[0,0,1],'point':[120,10,200]}}}
lc_session.sync(lc_ops + [lc_push_end])
check('T61 pushing linked copy tied end detaches and updates all siblings',
      lc_session.status()[-1]['status'] == 'ok'
      and lc_session.model.body('b1').LinkedObject.Tip.TypeId in ('PartDesign::Pad', 'Part::Extrusion')
      and abs(lvol('b1') - 40 * 20 * 230) < 0.01 and abs(lvol('b2') - 40 * 20 * 230) < 0.01)
lc_session.sync(lc_ops + [lc_push_end, dict(type='move', id='lc_mv_detached', targets=['t1'], vector=[0, 0, 50])])
check('T61 detached linked siblings stay put when former target moves',
      abs(lvol('b1') - 40 * 20 * 230) < 0.01 and abs(lvol('b2') - 40 * 20 * 230) < 0.01)
lc_replace = dict(type='unfit', id='lc_replace', body='b2', axis=2, value='120 mm')
lc_session.sync(lc_ops + [lc_replace])
check('T61 replace_fit on linked copy detaches and updates all siblings',
      lc_session.status()[-1]['status'] == 'ok'
      and lc_session.model.body('b1').LinkedObject.Tip.TypeId in ('PartDesign::Pad', 'Part::Extrusion')
      and abs(lvol('b1') - 40 * 20 * 120) < 0.01 and abs(lvol('b2') - 40 * 20 * 120) < 0.01)
App.closeDocument(lc_session.doc.Name)

# T127: enriched summary in inspect() for plain, assembly, linked, fitted, and cut/non-rectangular boards.
sum_session = Session(os.path.join(folder, 'summary.FCStd'), fresh=True)
sum_ops = [
    {'id': 'sr1', 'type': 'rect', 'plane': {'normal': [0, 0, 1], 'origin': [0, 0, 0]}, 'size': [120, 60]},
    {'id': 'sp1', 'type': 'new_board', 'target': {'rect': 'sr1'}, 'distance': 20, 'body': 'b1'},
    {'id': 'sr2', 'type': 'rect', 'plane': {'normal': [0, 0, 1], 'origin': [0, 0, 200]}, 'size': [150, 80]},
    {'id': 'sp2', 'type': 'new_board', 'target': {'rect': 'sr2'}, 'distance': 20, 'body': 'b2'},
]
sum_session.sync(sum_ops)
s_plain = inspect(sum_session.model, 'b1')['summary']
check('plain board summary has label, Board context, non-parametric, 3 editable dims',
      s_plain['label'] == 'Rectangular board'
      and s_plain['context'] == 'Board'
      and s_plain['parametric'] is False
      and len(s_plain['dimensions']) == 3
      and all(d['editable'] and not d['linked'] for d in s_plain['dimensions']))

sum_session.sync(sum_ops + [
    {'id': 'scp', 'type': 'move', 'targets': ['b1'], 'vector': [200, 0, 0], 'copy': True, 'new_ids': ['b3']},
    {'id': 'sas', 'type': 'make_assembly', 'targets': ['b1'], 'new_id': 'a1', 'name': 'Leg Frame'},
    {'id': 'sfit', 'type': 'fit', 'body': 'b1', 'target_body': 'b2', 'axis': 2, 'face': {'normal': [0, 0, -1], 'point': [0, 0, 200]}, 'fit_mode': 0},
])
s_linked_asm = inspect(sum_session.model, 'b1')['summary']
check('linked + assembly + fitted summary has context, parametric=True, and target info',
      'Part within Leg Frame' in s_linked_asm['context']
      and 'Linked component (2 instances)' in s_linked_asm['context']
      and s_linked_asm['parametric'] is True
      and s_linked_asm['dimensions'][2]['linked'] is True
      and s_linked_asm['dimensions'][2]['target_label'] == sum_session.model.body('b2').Label
      and s_linked_asm['dimensions'][2]['target_face'] == 'Bottom face')

# Cut/non-rectangular board (no plane_fit snapshot) still gets read-only BoundBox summary dimensions.
cut_shape = sum_session.model.body('b2').Tip.Shape.cut(
    __import__('Part').makeBox(30, 30, 30, App.Vector(0, 0, 195))
)
cut_feat = sum_session.doc.addObject('Part::Feature', 'CutBoard')
cut_feat.Shape = cut_shape
b2_body = sum_session.model.body('b2')
b2_body.Tip = cut_feat
sum_session.doc.recompute()
s_cut = inspect(sum_session.model, 'b2')['summary']
check('cut board summary falls back to read-only BoundBox extents',
      not inspect(sum_session.model, 'b2')['boards']['b2'].get('rectangular', True)
      and len(s_cut['dimensions']) == 3
      and all(not d['editable'] and d['value_mm'] > 0 for d in s_cut['dimensions']))
App.closeDocument(sum_session.doc.Name)

# T62: face ties to and from circular, closed-line, and cut boards.
t62_session = Session(os.path.join(folder, 't62.FCStd'), fresh=True)
t62_ops = [
    {'id': 'r1', 'type': 'rect', 'plane': {'normal': [0, 0, 1], 'origin': [0, 0, 0]}, 'size': [40, 40]},
    {'id': 'p1', 'type': 'new_board', 'target': {'rect': 'r1'}, 'distance': 20, 'body': 'b_rect'},
    {'id': 'c1', 'type': 'circle', 'plane': {'normal': [0, 0, 1], 'origin': [20, 20, 120]}, 'radius': 30},
    {'id': 'p2', 'type': 'new_board', 'target': {'rect': 'c1'}, 'distance': 20, 'body': 'b_cyl'},
    {'id': 'r2', 'type': 'rect', 'plane': {'normal': [0, 0, 1], 'origin': [120, 0, 0]}, 'size': [80, 60]},
    {'id': 'p3', 'type': 'new_board', 'target': {'rect': 'r2'}, 'distance': 30, 'body': 'b_cut'},
    {'id': 'rp', 'type': 'rect', 'plane': {'on': {'body': 'b_cut', 'normal': [0, 0, 1], 'point': [160, 30, 30]}}, 'corner': [-10, -10], 'size': [20, 20]},
    {'id': 'pp', 'type': 'push_pull', 'target': {'rect': 'rp'}, 'distance': -10},
    {'id': 'r3', 'type': 'rect', 'plane': {'normal': [0, 0, 1], 'origin': [0, 0, 220]}, 'size': [250, 120]},
    {'id': 'p4', 'type': 'new_board', 'target': {'rect': 'r3'}, 'distance': 20, 'body': 'b_top'},
]
t62_session.sync(t62_ops)
check('T62 snapshots expose planar faces for circular and cut boards',
      not plane_fit.snapshot(t62_session.model.body('b_cyl'))['rectangular']
      and len(plane_fit.planar_faces(t62_session.model.body('b_cyl'))) == 2
      and not plane_fit.snapshot(t62_session.model.body('b_cut'))['rectangular']
      and len(plane_fit.planar_faces(t62_session.model.body('b_cut'))) >= 6)

# 1. Tie rectangular board to circular board's bottom face (z=120), then move circular board.
cyl_faces = plane_fit.planar_faces(t62_session.model.body('b_cyl'))
cyl_bot_pt, cyl_bot_n = next((pt, n) for pt, n in cyl_faces if n.z < -0.9)
fit_to_cyl = {'id': 'f_cyl', 'type': 'fit', 'body': 'b_rect',
              'target_body': 'b_cyl', 'axis': 2, 'face': {'normal': list(cyl_bot_n), 'point': list(cyl_bot_pt)}, 'fit_mode': 0}
t62_session.sync(t62_ops + [fit_to_cyl])
check('T62 rectangular board ties to circular board planar face',
      t62_session.status()[-1]['status'] == 'ok'
      and abs(t62_session.model.body('b_rect').Shape.Volume - 40 * 40 * 120) < 0.01)
t62_session.sync(t62_ops + [fit_to_cyl, {'id': 'mv_cyl', 'type': 'move', 'targets': ['b_cyl'], 'vector': [0, 0, 30]}])
check('T62 moving circular target updates tied rectangular board live',
      abs(t62_session.model.body('b_rect').Shape.Volume - 40 * 40 * 150) < 0.01)

# 2. Tie rectangular board to cut board's top face (z=30 -> 130 after moving cut board), then move cut board.
cut_faces = plane_fit.planar_faces(t62_session.model.body('b_cut'))
cut_top_pt, cut_top_n = next((pt, n) for pt, n in cut_faces if n.z > 0.9 and abs(pt.z - 30) < 0.01)
fit_to_cut = {'id': 'f_cut', 'type': 'fit', 'body': 'b_rect',
              'target_body': 'b_cut', 'axis': 2, 'face': {'normal': list(cut_top_n), 'point': [cut_top_pt.x, cut_top_pt.y, cut_top_pt.z + 80]}, 'fit_mode': 0}
mv_cut_up = {'id': 'mv_cut0', 'type': 'move', 'targets': ['b_cut'], 'vector': [0, 0, 80]}
t62_session.sync(t62_ops + [mv_cut_up, fit_to_cut])
check('T62 rectangular board ties to cut board planar face',
      t62_session.status()[-1]['status'] == 'ok'
      and abs(t62_session.model.body('b_rect').Shape.Volume - 40 * 40 * 110) < 0.01)
t62_session.sync(t62_ops + [mv_cut_up, fit_to_cut, {'id': 'mv_cut1', 'type': 'move', 'targets': ['b_cut'], 'vector': [0, 0, 25]}])
check('T62 moving cut target updates tied rectangular board live',
      abs(t62_session.model.body('b_rect').Shape.Volume - 40 * 40 * 135) < 0.01)

# 3. Circular board as source tied to b_top (z=220), moves live, and detaches cleanly on push.
fit_cyl_src = {'id': 'f_csrc', 'type': 'fit', 'body': 'b_cyl',
               'target_body': 'b_top', 'axis': 2, 'face': {'normal': [0, 0, -1], 'point': [0, 0, 220]}, 'fit_mode': 0}
t62_session.sync(t62_ops + [fit_cyl_src])
import math
cyl_area = math.pi * 30 * 30
check('T62 circular board ties its extrusion end to target face',
      t62_session.status()[-1]['status'] == 'ok'
      and abs(t62_session.model.body('b_cyl').Shape.Volume - cyl_area * 100) < 1.0)
t62_session.sync(t62_ops + [fit_cyl_src, {'id': 'mv_top', 'type': 'move', 'targets': ['b_top'], 'vector': [0, 0, 40]}])
check('T62 moving target updates circular board extrusion length live',
      abs(t62_session.model.body('b_cyl').Shape.Volume - cyl_area * 140) < 1.0)
push_cyl_end = {'id': 'p_cend', 'type': 'push_pull',
                'target': {'face': {'body': 'b_cyl', 'normal': [0, 0, 1], 'point': [20, 20, 220]}},
                'distance': 15}
t62_session.sync(t62_ops + [fit_cyl_src, push_cyl_end])
check('T62 pushing tied circular end detaches cleanly and resizes',
      t62_session.status()[-1]['status'] == 'ok'
      and t62_session.model.body('b_cyl').Tip.TypeId in ('PartDesign::Pad', 'Part::Extrusion')
      and abs(t62_session.model.body('b_cyl').Shape.Volume - cyl_area * 115) < 1.0)

# 4. Cut board as source tied along its extrusion axis to b_top (z=220), moves live.
fit_cut_src = {'id': 'f_cutsrc', 'type': 'fit', 'body': 'b_cut',
               'target_body': 'b_top', 'axis': 2, 'face': {'normal': [0, 0, -1], 'point': [0, 0, 220]}, 'fit_mode': 0}
t62_session.sync(t62_ops + [fit_cut_src])
check('T62 cut board ties its extrusion end to target face while keeping its pocket',
      t62_session.status()[-1]['status'] == 'ok'
      and abs(t62_session.model.body('b_cut').Shape.Volume - (80 * 60 * 220 - 20 * 20 * 10)) < 1.0)
t62_session.sync(t62_ops + [fit_cut_src, {'id': 'mv_top2', 'type': 'move', 'targets': ['b_top'], 'vector': [0, 0, 30]}])
check('T62 moving target updates cut board extrusion length live',
      abs(t62_session.model.body('b_cut').Shape.Volume - (80 * 60 * 250 - 20 * 20 * 10)) < 1.0)


# H619: every pull made up to a face shows its link in Properties, whatever the profile and wherever the fit sits.
def linked_fields(body):
    return {f['key']: f for sec in inspect(t62_session.model, body)['summary']['values'] for f in sec['fields']
            if 'link' in f}


# A circle pulled up to a board's face as it is made (William's bundle 222701: `new_board` with `fit`).
cyl_made_up = [{'id': 'c9', 'type': 'circle', 'plane': {'normal': [0, 0, 1], 'origin': [20, 20, 120]}, 'radius': 30},
               {'id': 'p9', 'type': 'new_board', 'target': {'rect': 'c9'}, 'distance': 20, 'body': 'b_cyl9',
                'fit': {'target_body': 'b_top', 'face': {'normal': [0, 0, -1], 'point': [0, 0, 220]}, 'fit_mode': 0}}]
for name, ops, body, length in (('fit', t62_ops + [fit_cyl_src], 'b_cyl', 100),
                                ('pulled up as it is made', t62_ops + cyl_made_up, 'b_cyl9', 100),
                                ('after the target moves', t62_ops + [fit_cyl_src, {'id': 'mv_top', 'type': 'move',
                                 'targets': ['b_top'], 'vector': [0, 0, 40]}], 'b_cyl', 140)):
    t62_session.sync(ops)
    pull = linked_fields(body).get('pull.length', {})
    check(f'H619 a circle {name} shows its Pull length linked to the face',
          t62_session.status()[-1]['status'] == 'ok' and abs(pull.get('value', 0) - length) < 0.01
          and pull['link']['label'] == t62_session.model.body('b_top').Label and pull['link']['face'] == 'bottom face'
          and pull['link']['kind'] == 'fit' and not pull['link']['can_share']
          and pull['source'] == f"= {t62_session.model.body('b_top').Label} bottom face"
          and pull['edit'] == {'type': 'unfit', 'body': body, 'axis': 2})

# A board fitted along its length, then its top face pulled up to another board's underside: both links show, the fit
# after the later step `covered` (not typed in: unfit takes off only a last-step fit), the tie as a T345 cell (bundle 222837).
fit_len = {'id': 'f_len', 'type': 'fit', 'body': 'b_rect', 'target_body': 'b_cut', 'axis': 0,
           'face': {'normal': [-1, 0, 0], 'point': [120, 30, 15]}, 'fit_mode': 0}
top_up = {'id': 'p_top', 'type': 'push_pull', 'distance': 200.0,
          'target': {'face': {'body': 'b_rect', 'normal': [0, 0, 1], 'point': [60, 20, 20]}},
          'to_face': {'body': 'b_top', 'normal': [0, 0, -1], 'point': [60, 20, 220]}}
t62_session.sync(t62_ops + [fit_len])
alone = linked_fields('b_rect')
t62_session.sync(t62_ops + [fit_len, top_up])
both = linked_fields('b_rect')
check('H619 a rectangle fitted along its length shows that size linked, typed in while the fit is the last step',
      abs(alone['shape.length']['value'] - 120) < 0.01 and alone['shape.length']['link']['face'] == 'left face'
      and alone['shape.length']['edit']['type'] == 'unfit' and not alone['shape.length']['link']['covered'])
check('H619 its top pulled up to another face after the fit: both links show',
      t62_session.status()[-1]['status'] == 'ok' and abs(both['shape.length']['value'] - 120) < 0.01
      and both['shape.length']['link']['covered'] and both['shape.length']['edit'] is None
      and both['feature1.depth']['link']['label'] == t62_session.model.body('b_top').Label
      and both['feature1.depth']['link']['face'] == 'bottom face' and abs(both['feature1.depth']['value'] - 200) < 0.01)
App.closeDocument(t62_session.doc.Name)

# T162: property_edit refuses plane_fit/replace_fit; the updater upgrades fits and dropped entries in the journal.
import shutil
from session import read_journal, write_meta_journal

upg_dir = os.path.join(folder, 't162_upgrade')
shutil.rmtree(upg_dir, ignore_errors=True)
os.makedirs(upg_dir)
upg_path = os.path.join(upg_dir, 'model.FCStd')
upg_s = Session(upg_path, fresh=True)
upg_base = [
    {'id': 'ur1', 'type': 'rect', 'plane': {'normal': [0, 0, 1], 'origin': [0, 0, 0]}, 'size': [100, 100]},
    {'id': 'upp1', 'type': 'new_board', 'target': {'rect': 'ur1'}, 'distance': 20, 'body': 'b1'},
    {'id': 'ur2', 'type': 'rect', 'plane': {'normal': [0, 0, 1], 'origin': [0, 0, 100]}, 'size': [100, 100]},
    {'id': 'upp2', 'type': 'new_board', 'target': {'rect': 'ur2'}, 'distance': 20, 'body': 'b2'},
]
upg_fit = {'id': 'ufit1', 'type': 'fit', 'body': 'b1', 'target_body': 'b2', 'axis': 2,
           'face': {'normal': [0, 0, -1], 'point': [0, 0, 100]}, 'fit_mode': 0}
upg_s.sync(upg_base + [{'id': 'bad_pf', 'type': 'property_edit', 'mode': 'plane_fit', 'body': 'b1',
                        'target_body': 'b2', 'axis': 2, 'face': 4, 'fit_mode': 0}])
check('T162 property_edit refuses mode=plane_fit',
      upg_s.status()[-1]['status'] == 'failed' and 'unknown property_edit mode' in upg_s.status()[-1]['message'])
upg_s.sync(upg_base + [{'id': 'bad_rf', 'type': 'property_edit', 'mode': 'replace_fit', 'body': 'b1',
                        'axis': 2, 'value': '50 mm'}])
check('T162 property_edit refuses mode=replace_fit',
      upg_s.status()[-1]['status'] == 'failed' and 'unknown property_edit mode' in upg_s.status()[-1]['message'])
upg_s.sync(upg_base + [upg_fit])
fitted_vol = upg_s.model.world_shape(upg_s.model.body('b1')).Volume
upg_s.save()
upg_s.close()

# A file without NapkinFormat (saved by an older Napkin) is refused on open and left untouched (A77, H841).
import xml.etree.ElementTree as ET, zipfile
from journal_file import FORMAT_KEY, OLD_FILE_MSG
with zipfile.ZipFile(upg_path, 'r') as zin:
    root = ET.fromstring(zin.read('Document.xml'))
    mmap = root.find("./Properties/Property[@name='Meta']/Map")
    for it in list(mmap.findall('Item')):
        if it.get('key') == FORMAT_KEY:
            mmap.remove(it)
    mmap.set('count', str(len(mmap.findall('Item'))))
    old_xml = ET.tostring(root, encoding='utf-8', xml_declaration=True)
    others = [(i, zin.read(i.filename)) for i in zin.infolist() if i.filename != 'Document.xml']
with zipfile.ZipFile(upg_path, 'w', zipfile.ZIP_DEFLATED) as zout:
    zout.writestr('Document.xml', old_xml)
    for i, d in others:
        zout.writestr(i, d)
upg_before = open(upg_path, 'rb').read()
old_open_err = ''
try:
    Session(upg_path).close()
except OpError as e:
    old_open_err = str(e)
check('H841 old-format file without NapkinFormat is rejected on open with OLD_FILE_MSG',
      old_open_err == OLD_FILE_MSG and open(upg_path, 'rb').read() == upg_before)

# H441: a board's Rotation (under Position) turns the whole board with all its edits: the Body's Placement, about the
# board's normal through its middle, never its first sketch alone (William: "should not the whole board with all its
# edits be rotated?"). A rectangle drawn on it and pulled keeps its own "Rectangle rotation".
import Part
turn_s = Session(os.path.join(folder, 'turn.FCStd'), fresh=True)
TX = 1000.0
top = lambda p: {'body': 'tb', 'normal': [0, 0, 1], 'point': p}
turn_ops = [
    {'id': 't_r', 'type': 'rect', 'plane': {'normal': [0, 0, 1], 'origin': [TX, 0, 0]}, 'size': [200, 100]},
    {'id': 't_p', 'type': 'new_board', 'target': {'rect': 't_r'}, 'distance': 20, 'body': 'tb'},
    {'id': 't_h', 'type': 'hole', 'face': top([TX + 40, 50, 20]), 'center': [TX + 40, 50, 20], 'diameter': 8,
     'depth_type': 'through', 'cut_type': 'plain', 'preset': ''},
    {'id': 't_r2', 'type': 'rect', 'plane': {'on': top([TX + 120, 20, 20])}, 'size': [60, 40]},
    {'id': 't_pp', 'type': 'push_pull', 'target': {'rect': 't_r2'}, 'distance': 30},
]
turn_s.sync(turn_ops)
check('H441 the board with a hole and a pull is made', all(e['status'] == 'ok' for e in turn_s.status()), )
tb = turn_s.model.body('tb')
before = turn_s.model.world_shape(tb).copy()
check('H441 the hole and the pull are in the board', abs(before.Volume - (200 * 100 * 20 - 3.14159 * 16 * 20 + 60 * 40 * 30)) < 5)
def turn_values():
    snap = inspect(turn_s.model, 'tb')
    return {sec['key']: sec for sec in snap['summary']['values']}


def euler_edit(op_id, axis, value):
    entry = next(f for f in turn_values()['position']['fields'] if f['key'] == f'position.{axis}')
    edit = entry['edit']
    return dict(id=op_id, type='property_edit', body='tb', object=edit['object'],
                property=edit['property'], value=value, mode='value', expected=edit['expected'])


def same_rotation(actual, expected):
    return all((actual.multVec(v) - expected.multVec(v)).Length < 1e-8
               for v in (App.Vector(1, 0, 0), App.Vector(0, 1, 0), App.Vector(0, 0, 1)))


def check_pose(name, angles):
    expected = App.Rotation()
    expected.setYawPitchRoll(*angles)
    placement = turn_s.model.body('tb').Placement
    check(name, turn_s.status()[-1]['status'] == 'ok' and same_rotation(placement.Rotation, expected)
          and (placement.multVec(local_centre) - centre).Length < 1e-8)


values = turn_values()
check('H449 Position shows editable Yaw, Pitch, Roll in FreeCAD order',
      [f['label'] for f in values['position']['fields'] if f['unit'] == 'deg' and f['edit']] == ['Yaw', 'Pitch', 'Roll'])
check('H441 its first rectangle has no Rotation of its own', all('rotation' not in f['key'] for f in values['shape']['fields']))
labels = [f['label'] for sec in values.values() if sec['key'].startswith('feature') for f in sec['fields']]
check('H441 a rectangle drawn on it and pulled keeps a Rectangle rotation', 'Rectangle rotation' in labels)
centre = App.Vector(TX + 100, 50, 0)
local_centre = tb.Placement.inverse().multVec(centre)
start = App.Placement(tb.Placement)
turn_ops.append(euler_edit('t_yaw', 'yaw', '30'))
turn_s.sync(turn_ops)
check_pose('H449 yaw 30 turns the whole board about its fixed centre', (30, 0, 0))
turn_ops.append(euler_edit('t_pitch', 'pitch', '20 deg'))
turn_s.sync(turn_ops)
check_pose('H449 pitch 20 keeps yaw 30 and roll 0, with FreeCAD placement and the same centre', (30, 20, 0))
after = turn_s.model.world_shape(turn_s.model.body('tb'))
expected = before.copy()
expected.Placement = tb.Placement.multiply(start.inverse()).multiply(expected.Placement)
check('H449 every feature turns with it: hole and pull, with volume unchanged',
      abs(after.Volume - before.Volume) < 1e-3 and abs(after.common(expected).Volume - before.Volume) < 1e-2)
from object_properties import board_profile
check('H441 the sketch is untouched: only the Body turned', board_profile(tb).Placement.Rotation.Angle < 1e-9)

turn_ops.append(euler_edit('t_roll', 'roll', '45'))
turn_s.sync(turn_ops)
check_pose('H449 roll 45 keeps yaw 30 and pitch 20', (30, 20, 45))
for pole, combined_roll in ((90, 15), (-90, 75)):
    locked_ops = turn_ops + [euler_edit('t_pole', 'pitch', str(pole))]
    turn_s.sync(locked_ops)
    now = turn_values()['position']['rotation']['angles']
    check(f'H449 at pitch {pole} FreeCAD shows 0 yaw and the combined roll',
          all(abs(a - b) < 1e-8 for a, b in zip(now, (0, pole, combined_roll))))
    turn_s.sync(locked_ops + [euler_edit('t_pole_yaw', 'yaw', '12')])
    check_pose(f'H449 typing yaw at pitch {pole} applies the exact Euler triple typed', (12, pole, combined_roll))
    turn_s.sync(turn_ops)
turn_s.sync(turn_ops[:-1])
check_pose('H449 undo restores roll without taking away yaw or pitch', (30, 20, 0))
turn_s.sync(turn_ops[:-3])
undone = turn_s.model.world_shape(turn_s.model.body('tb'))
check('H449 undoing Euler turns restores the board cleanly', abs(undone.common(before).Volume - before.Volume) < 1e-2
      and (undone.BoundBox.Center - before.BoundBox.Center).Length < 1e-6)
turn_s.close()

# William's recorded table. His screenshot selects the pair from outside its group.
table_ops = json.loads((HERE.parent / 'viewport/tests/quick/mirrored_table_legs.json').read_text())
table = Session(os.path.join(folder, 'table.FCStd'), fresh=True)
table.sync(table_ops)
legs = ['b2', 'b3']
pair = dict(kind='assembly', source='a1', members=legs)

def leg_field(body, group, key):
    summary = inspect(table.model, body, group)['summary']
    return next(f for section in summary['values'] for f in section['fields'] if f['key'] == key)

def leg_shapes():
    return [table.model.world_shape(table.model.body(b)).copy() for b in legs]

def leg_move(body, group):
    edit = leg_field(body, group, 'position.y')['edit']
    return dict(id='table_move', type='move', targets=edit['targets'], vector=[0, 10, 0])

def leg_lengths():
    return [shape.BoundBox.XLength for shape in leg_shapes()]

baseline = leg_shapes()
for body, group in [('b2', pair), ('b3', None)]:
    summary = inspect(table.model, body, group)['summary']
    check('H519 shared leg history and preview ' + body,
          summary['step'] == 1 and summary['steps'][0]['label'] == 'Rectangle & Pull'
          and set(summary['affected']) == set(legs))
    target = leg_field(body, group, 'shape.width')['edit']
    resize = dict(id='leg_length', type='property_edit', body=body, object=target['object'],
                  property=target['property'], expected=target['expected'], value='90 mm', mode='value')
    table.sync(table_ops + [resize])
    check('H519 editing either selection resizes both legs ' + body,
          table.status()[-1]['status'] == 'ok' and all(abs(x - 90) < 0.001 for x in leg_lengths()))
    table.save()
    table.close()
    table = Session(os.path.join(folder, 'table.FCStd'))
    check('H519 both leg dimensions survive reopen ' + body, all(abs(x - 90) < 0.001 for x in leg_lengths()))
    table.sync(table_ops)
    move = leg_move(body, group)
    table.sync(table_ops + [move])
    signs = [1, 1] if group else [-1, 1]
    check('H519 moving the pair or its reflected leg follows Move ' + body,
          table.status()[-1]['status'] == 'ok' and all(abs(after.BoundBox.Center.y - before.BoundBox.Center.y - sign * 10) < 0.001
          for after, before, sign in zip(leg_shapes(), baseline, signs)))
    table.sync(table_ops)
    check('H519 undo restores both original leg shapes ' + body, all(abs(a.common(b).Volume - b.Volume) < 0.01
          and abs(a.Volume - b.Volume) < 0.01 for a, b in zip(leg_shapes(), baseline)))
table.close()

# H567: Assembly and mixed-definition mirrored groups expose editable Position X/Y/Z.
asm_ops = [
    dict(id='r1', type='rect', plane=dict(origin=[0, 0, 0], normal=[0, 0, 1]), size=[100, 40]),
    dict(id='b1op', type='new_board', target=dict(rect='r1'), distance=20, body='b1'),
    dict(id='r2', type='rect', plane=dict(origin=[120, 0, 0], normal=[0, 0, 1]), size=[60, 30]),
    dict(id='b2op', type='new_board', target=dict(rect='r2'), distance=10, body='b2'),
    dict(id='a1op', type='make_assembly', targets=['b1', 'b2'], new_id='a1', name='Mixed Frame'),
]
asm_s = Session(os.path.join(folder, 'asm_pos.FCStd'), fresh=True)
asm_s.sync(asm_ops)
asm_group = dict(kind='assembly', source='a1', members=['b1', 'b2'])
asm_summary = inspect(asm_s.model, 'b1', asm_group)['summary']
asm_pos = {f['key']: f for s in asm_summary.get('values', []) for f in s['fields']}
check('H567 assembly exposes editable Position X/Y/Z for all members',
      all(k in asm_pos and asm_pos[k].get('edit', {}).get('type') == 'move'
          and asm_pos[k]['edit'].get('targets') == ['b1', 'b2']
          for k in ('position.x', 'position.y', 'position.z')))
b1_before = asm_s.model.world_shape(asm_s.model.body('b1')).BoundBox.Center.x
b2_before = asm_s.model.world_shape(asm_s.model.body('b2')).BoundBox.Center.x
asm_s.sync(asm_ops + [dict(id='mv_asm', type='move', targets=asm_pos['position.x']['edit']['targets'], vector=[25, 0, 0])])
check('H567 moving assembly from Position moves all members together',
      abs(asm_s.model.world_shape(asm_s.model.body('b1')).BoundBox.Center.x - (b1_before + 25)) < 1e-3
      and abs(asm_s.model.world_shape(asm_s.model.body('b2')).BoundBox.Center.x - (b2_before + 25)) < 1e-3)

mir_ops = asm_ops[:-1] + [
    dict(id='m1op', type='mirror', targets=['b1', 'b2'],
         plane=dict(point=[0, 100, 0], normal=[0, 1, 0]), new_ids=['b3', 'b4'], group='am'),
]
asm_s.sync(mir_ops)
mir_members = ['b1', 'b2', 'b3', 'b4']
mir_group = dict(kind='assembly', source='am', members=mir_members)
mir_summary = inspect(asm_s.model, 'b1', mir_group)['summary']
mir_pos = {f['key']: f for s in mir_summary.get('values', []) for f in s['fields']}
check('H567 mixed-definition mirror group exposes editable Position X/Y/Z for all members',
      all(k in mir_pos and mir_pos[k].get('edit', {}).get('type') == 'move'
          and mir_pos[k]['edit'].get('targets') == mir_members
          for k in ('position.x', 'position.y', 'position.z')))

# T347: a group of two boards has the board's clickable history, both boards' steps in the order they were made.
cut_ops = asm_ops[:-1] + [
    dict(id='t347_r', type='rect', plane=dict(on=dict(body='b1', normal=[0, 0, 1], point=[50, 20, 20])),
         corner=[-10, -10], size=[20, 20]),
    dict(id='t347_cut', type='push_pull', target=dict(rect='t347_r'), distance=-5),
] + mir_ops[-1:]
asm_s.sync(cut_ops)

def group_history():
    return inspect(asm_s.model, 'b1', mir_group)['summary']

g = group_history()
labels = [(st['board'], st['label']) for st in g['steps']]
check('T347 a mirrored group of two boards lists both boards\' steps in the order they were made',
      len(labels) == 3 and labels[0][0] != labels[1][0] and labels[2][0] == labels[0][0]
      and labels[2][1] != labels[0][1] and g['step'] == 3)
check('T347 each group step says where a click leaves each board, never before its first step',
      [st['at'] for st in g['steps']] == [{'b1': 1, 'b2': 1}, {'b1': 1, 'b2': 1}, {'b1': 2, 'b2': 1}])
check('T347 the group\'s title names its boards, not their IDs',
      g['label'].startswith('Mirrored ') and 'b1' not in g['label'] and 'b2' not in g['label'])
full = asm_s.model.world_shape(asm_s.model.body('b1')).Volume
tip_ops = cut_ops + [dict(id='t347_tip', type='set_board_tip', body='b1', step=1, prev_step=3,
                          members={'b1': 1.0, 'b2': 1})]
asm_s.sync(tip_ops)
back = asm_s.model.world_shape(asm_s.model.body('b1')).Volume
g = group_history()
check('T347 a click on an early group step takes the cut away and shows the last step that leaves it so',
      asm_s.status()[-1]['status'] == 'ok' and back > full + 1 and g['step'] == 2)
asm_s.sync(cut_ops)
check('T347 undo puts the group back at its last step',
      abs(asm_s.model.world_shape(asm_s.model.body('b1')).Volume - full) < 1e-6 and group_history()['step'] == 3)
alone = cut_ops + [dict(id='t347_alone', type='set_board_tip', body='b1', step=1, prev_step=2)]
asm_s.sync(alone)
check('T347 a board stepped back on its own shows in its group as the last step both boards are at',
      group_history()['step'] == 2)
asm_s.sync(alone + [dict(id='t347_fwd', type='set_board_tip', body='b1', step=3, prev_step=2,
                         members={'b1': 2, 'b2': 1})])
check('T347 a click on the group\'s last step then brings the board forward again',
      asm_s.status()[-1]['status'] == 'ok' and group_history()['step'] == 3
      and abs(asm_s.model.world_shape(asm_s.model.body('b1')).Volume - full) < 1e-6)
asm_s.sync(cut_ops)
from op_contracts import validate
check('T347 a members map of anything but whole steps is refused',
      validate(dict(tip_ops[-1], members={'b1': 'one'})) and validate(dict(tip_ops[-1], members={}))
      and not validate(tip_ops[-1]))
asm_s.close()

# T347, challenger round 2: a group whose boards sit between its steps, and a component reached through its copy.
t347_s = Session(os.path.join(folder, 't347_groups.FCStd'), fresh=True)
on = lambda body, point: dict(on=dict(body=body, normal=[0, 0, 1], point=point))
t347_ops = [
    dict(id='g_r1', type='rect', plane=dict(origin=[0, 0, 0], normal=[0, 0, 1]), size=[100, 40]),
    dict(id='g_b1', type='new_board', target=dict(rect='g_r1'), distance=20, body='b1'),
    dict(id='g_r2', type='rect', plane=dict(origin=[120, 0, 0], normal=[0, 0, 1]), size=[60, 30]),
    dict(id='g_b2', type='new_board', target=dict(rect='g_r2'), distance=10, body='b2'),
    dict(id='g_a1', type='make_assembly', targets=['b1', 'b2'], new_id='a1', name='Frame'),
    dict(id='g_c1r', type='rect', plane=on('b1', [50, 20, 20]), corner=[-10, -10], size=[20, 20]),
    dict(id='g_c1', type='push_pull', target=dict(rect='g_c1r'), distance=-5),
    dict(id='g_c2r', type='rect', plane=on('b2', [150, 15, 10]), corner=[-5, -5], size=[10, 10]),
    dict(id='g_c2', type='push_pull', target=dict(rect='g_c2r'), distance=-3),
    dict(id='g_cp', type='move', targets=['b1'], vector=[0, 200, 0], copy=True, new_ids=['b3']),
]
t347_s.sync(t347_ops)
frame = dict(kind='assembly', source='a1', members=['b1', 'b2'])
g = inspect(t347_s.model, 'b1', frame)['summary']
check('T347 a group whose boards are all at their last step is not between steps', g['step'] == 4 and not g['mixed'])
t347_s.sync(t347_ops + [dict(id='g_alone', type='set_board_tip', body='b1', step=1, prev_step=2)])
g = inspect(t347_s.model, 'b1', frame)['summary']
check('T347 a board stepped back on its own leaves its group between steps, so a click on the step shown still counts',
      g['step'] == 2 and g['mixed'])
copy = dict(kind='component', source='b1', members=['b1', 'b3'])
via_copy = inspect(t347_s.model, 'b3', copy, applied=t347_s.applied)['summary']['steps']
check('T347 a component reached through its copy keeps the copy\'s history and Apply just this step',
      [st['at'] for st in via_copy] == [{'b3': 1}, {'b3': 2}] and all(st['ops'] for st in via_copy[1:]))
t347_s.close()

# H577: Mirrored legs + double-fitted apron (trim fit on chained Pad extending past trimmed stock).
h577_path = os.path.join(folder, 'h577_fit_extend.FCStd')
h577_s = Session(h577_path, fresh=True)
h577_base = [
    dict(id='h577_r_leg', type='rect', plane=dict(origin=[76.2, 63.5, 0], normal=[0, 0, 1]), size=[76.2, 38.1]),
    dict(id='h577_leg2', type='new_board', target=dict(rect='h577_r_leg'), distance=812.8, body='leg2'),
    dict(id='h577_m_y', type='mirror', targets=['leg2'],
         plane=dict(point=[0, 323.85, 0], normal=[0, 1, 0]), new_ids=['leg4']),
    dict(id='h577_m_x', type='mirror', targets=['leg4', 'leg2'],
         plane=dict(point=[609.6, 0, 0], normal=[1, 0, 0]), new_ids=['leg6', 'leg7']),
    dict(id='h577_r_apr', type='rect', plane=dict(origin=[101.6, 150, 457.2], normal=[0, 1, 0]), size=[50.8, 25.4]),
    dict(id='h577_apr', type='new_board', target=dict(rect='h577_r_apr'), distance=200, body='apron'),
    dict(id='h577_ft1', type='fit', body='apron', target_body='leg2', axis=2,
         face=dict(normal=[0, 1, 0], point=[100, 101.6, 400]), fit_mode=0, reverse=True),
]
h577_s.sync(h577_base)
h577_apr_box = h577_s.model.world_shape(h577_s.model.body('apron')).BoundBox
h577_ops = h577_base + [
    dict(id='h577_pp', type='push_pull',
         target=dict(face=dict(body='apron', normal=[0, 1, 0],
                               point=[h577_apr_box.Center.x, h577_apr_box.YMax, h577_apr_box.Center.z])),
         distance=272.3),
    dict(id='h577_ft2', type='fit', body='apron', target_body='leg4', axis=2,
         face=dict(normal=[0, -1, 0], point=[114.3, 546.1, 400]), fit_mode=0, reverse=True),
]
h577_s.sync(h577_ops)
check('H577 initial double-fitted apron built', all(st['status'] == 'ok' for st in h577_s.status()))
apr_box0 = h577_s.model.world_shape(h577_s.model.body('apron')).BoundBox
check('H577 initial apron trimmed to leg4', abs(apr_box0.YMin - 101.6) < 0.01 and abs(apr_box0.YMax - 546.1) < 0.01)

# Move leg2 in -Y -> leg4 mirrors in +Y past Pad003's original Y=622.3 end.
mv_leg2 = dict(id='h577_mv2', type='move', targets=['leg2'], vector=[0, -188.394515991, 0])
h577_s.sync(h577_ops + [mv_leg2])
check('H577 moving leg2 past trimmed stock succeeds', h577_s.status()[-1]['status'] == 'ok')
apr_box1 = h577_s.model.world_shape(h577_s.model.body('apron')).BoundBox
leg4_box1 = h577_s.model.world_shape(h577_s.model.body('leg4')).BoundBox
check('H577 apron extends to mirrored leg4 after leg2 move',
      abs(apr_box1.YMin - (101.6 - 188.394515991)) < 0.01 and abs(apr_box1.YMax - leg4_box1.YMin) < 0.01)

# Save and reopen after switching from trim to extend, then test leg7 move and genuine inversion.
h577_s.save()
h577_s.close()
h577_s = Session(h577_path)
apr_reopen = h577_s.model.world_shape(h577_s.model.body('apron')).BoundBox
check('H577 save/reopen preserves extended apron geometry',
      abs(apr_reopen.YMin - apr_box1.YMin) < 0.01 and abs(apr_reopen.YMax - apr_box1.YMax) < 0.01)

mv_leg7 = dict(id='h577_mv7', type='move', targets=['leg7'], vector=[0, -609.599975586, 0])
h577_s.sync(h577_ops + [mv_leg7])
check('H577 moving mirrored leg7 past trimmed stock succeeds', h577_s.status()[-1]['status'] == 'ok')
apr_box2 = h577_s.model.world_shape(h577_s.model.body('apron')).BoundBox
leg4_box2 = h577_s.model.world_shape(h577_s.model.body('leg4')).BoundBox
check('H577 apron extends to mirrored leg4 after leg7 move',
      abs(apr_box2.YMax - leg4_box2.YMin) < 0.01)

# Genuine inversion: moving leg2 in +Y pushes leg4 across the chained Pad's fixed sketch end (Y=350).
mv_invert = dict(id='h577_mv_inv', type='move', targets=['leg2'], vector=[0, 250, 0])
h577_s.sync(h577_ops + [mv_invert])
# H714 (I77, I125): the inverted tie lets go and the move happens; it never refuses
check('H714 genuine inverted target lets go, the move goes ahead', h577_s.status()[-1]['status'] == 'ok')
h577_s.close()

# H689: a value the panel showed that a rebuilt model lands a few digits off is not a change; a real change still refuses
from object_properties import _same_shown
shown = {'value': '127.00000354003906 mm', 'expression': ''}
check('H689 same number, other digits, is not stale', _same_shown(shown, {'value': '127.000003540039 mm', 'expression': ''}))
check('H689 another number is stale', not _same_shown(shown, {'value': '120.65 mm', 'expression': ''}))
check('H689 a new formula is stale', not _same_shown(shown, {'value': '127.000003540039 mm', 'expression': 'a+1'}))
check('H689 another unit is stale', not _same_shown({'value': '5 mm', 'expression': ''}, {'value': '5 deg', 'expression': ''}))
check('H689 text compares as text', _same_shown({'value': 'Pad', 'expression': ''}, {'value': 'Pad', 'expression': ''})
      and not _same_shown({'value': 'Pad', 'expression': ''}, {'value': 'Pocket', 'expression': ''}))

# H784 (T557): a trimmed board keeps its sizes in Properties, and the trim is its last step, named after what cut it.
t_s = Session(os.path.join(folder, 'h784_trim.FCStd'), fresh=True)
t_ops = [
    {'id':'t_r1','type':'rect','plane':{'normal':[0,0,1],'origin':[0,0,0]},'size':[1000,100]},
    {'id':'t_n1','type':'new_board','target':{'rect':'t_r1'},'distance':40,'body':'stile'},
    {'id':'t_r2','type':'rect','plane':{'normal':[0,0,1],'origin':[400,50,10]},'size':[60,300]},
    {'id':'t_n2','type':'new_board','target':{'rect':'t_r2'},'distance':20,'body':'rail'},
]
def sizes(view):
    return {f['key']: f['value'] for v in view['summary']['values'] for f in v['fields'] if f['edit'] is not None}
def steps(view):
    return [step['label'] for step in view['summary']['steps']]
t_s.sync(t_ops)
t_before = inspect(t_s.model, 'stile')
t_ops.append({'id':'t_sb','type':'solid','kind':'trim','targets':['rail','stile'],'cutters':1})
t_s.sync(t_ops)
t_after = inspect(t_s.model, 'stile')
check('H784 a trimmed board keeps every size it had in Properties', sizes(t_before) and sizes(t_after) == sizes(t_before))
check('H784 its trim is a step after its own, named after the cutter',
      steps(t_after) == steps(t_before) + ['Trim by ' + t_s.model.body('rail').Label])
t_ops.append({'id':'t_rs','type':'resize_stock','distance':50.0,
              'target':{'face':{'body':'stile','normal':[1,0,0],'point':[1000,50,20]}}})
t_s.sync(t_ops)
t_shape = t_s.model.world_shape(t_s.model.body('stile'))
check('H784 a trimmed board is still made longer by its end, the mortise staying put',
      t_s.status()[-1]['status'] == 'ok' and abs(t_shape.Volume - (1050 * 100 * 40 - 60 * 50 * 20)) < 0.01)
t_s.close()


# H898 (William, 2026-12-27): after a Union, the joined pieces' sizes are under a heading each, and still editable.
u_s = Session(os.path.join(folder, 'h898_union.FCStd'), fresh=True)
UP = [0, 0, 1]
def u_box(ident, body, x, y, w, d, h):
    return [{'id': ident + 'r', 'type': 'rect', 'plane': {'normal': UP, 'origin': [x, y, 0]}, 'size': [w, d]},
            {'id': ident + 'p', 'type': 'new_board', 'target': {'rect': ident + 'r'}, 'distance': h, 'body': body}]
u_ops = (u_box('w1', 'wing1', 5, -5, 60, 10, 4) + u_box('w2', 'wing2', -65, -5, 60, 10, 4)
         + u_box('w3', 'wing3', -5, 5, 10, 60, 4)
         + [{'id': 'hc', 'type': 'circle', 'radius': 12, 'plane': {'normal': UP, 'origin': [0, 0, 0]}},
            {'id': 'hp', 'type': 'new_board', 'target': {'rect': 'hc'}, 'distance': 10, 'body': 'hub'},
            {'id': 'u', 'type': 'solid', 'kind': 'union', 'targets': ['wing1', 'wing2', 'wing3', 'hub']}])
u_s.sync(u_ops)
check('H898 the wings and hub join', u_s.status()[-1]['status'] == 'ok')
def u_sections():
    return inspect(u_s.model, 'wing1')['summary']['values']
def u_radius():
    return next((f for v in u_sections() if v.get('heading') == 'Cylinder' or v['key'].startswith('piece')
                 for f in v['fields'] if f['label'] == 'Radius'), None)
def u_joined(body='wing1', session=None):
    """{heading: {label: field}} of what was joined into `body`."""
    out, heading = {}, None
    for v in inspect((session or u_s).model, body)['summary']['values']:
        heading = v.get('heading', heading)
        if v['key'].startswith('piece'):
            out.setdefault(heading, {}).update({f['label']: f for f in v['fields']})
    return out
def u_volume(body='wing1', session=None):
    return (session or u_s).model.world_shape((session or u_s).model.body(body)).Volume
def u_type(ops, label, text, heading='Cylinder', body='wing1', session=None):
    """Type `text` in the panel's `label` under `heading`; returns the ops with that edit."""
    edit = u_joined(body, session)[heading][label]['edit']
    op = dict(id='ue' + str(len(ops)), type='property_edit', body=body, object=edit['object'],
              property=edit['property'], value=text, mode='value', expected=edit['expected'])
    (session or u_s).sync(ops + [op])
    return ops + [op]

check('H898 every piece joined in has its heading and sizes',
      list(u_joined()) == ['Rectangular board 1', 'Rectangular board 2', 'Cylinder']
      and u_joined()['Cylinder']['Radius']['value'] == 12.0 and u_joined()['Cylinder']['Length']['value'] == 10.0
      and u_joined()['Rectangular board 1']['Width']['value'] == 10.0)
keys = [f['key'] for v in inspect(u_s.model, 'wing1')['summary']['values'] for f in v['fields']]
check('H898 no two values share a key', len(keys) == len(set(keys)))
before = u_volume()
typed = u_type(u_ops, 'Radius', '14 mm')
def u_fresh(name, ops, body='wing1'):
    fresh = Session(os.path.join(folder, name), fresh=True)
    fresh.sync(ops)
    volume = u_volume(body, fresh)
    fresh.close()
    return volume
bigger = [dict(op, radius=14) if op['id'] == 'hc' else op for op in u_ops]
check("H898 the hub's radius typed there remakes the joined board as if it had been drawn so",
      u_s.status()[-1]['status'] == 'ok' and u_volume() > before + 500
      and abs(u_volume() - u_fresh('h898_bigger.FCStd', bigger)) < 1e-3
      and u_joined()['Cylinder']['Radius']['value'] == 14.0)
u_s.sync(u_ops)
check('H898 undo puts the radius back', abs(u_volume() - before) < 1e-3 and u_joined()['Cylinder']['Radius']['value'] == 12.0)
u_s.sync(typed)
after = u_volume()
u_s.save(folder)
u_s.close()
u_s = Session(os.path.join(folder, 'h898_union.FCStd'))
check('H898 it is still so, and still listed, after save and reopen',
      abs(u_volume() - after) < 1e-3 and u_joined()['Cylinder']['Radius']['value'] == 14.0)
typed = u_type(typed, 'Width', '70 mm', 'Rectangular board 2')   # the third wing's long side
check("H898 a size typed after reopening still remakes it", u_s.status()[-1]['status'] == 'ok' and u_volume() > after + 100)
apart = u_volume()
u_type(typed, 'Radius', '3 mm')
refused = u_s.status()[-1]
check('H898 a radius that parts the pieces is refused in words that say what to keep, and changes nothing',
      refused['status'] == 'failed' and 'step 2, Union, ' in refused['message']
      and refused['message'].endswith('Keep the joined pieces touching.') and abs(u_volume() - apart) < 1e-3)
u_s.sync(typed)

# A rounding made after the Union, on the corner where the hub meets a wing: that edge moves with the radius.
X = (12 ** 2 - 5 ** 2) ** 0.5
def u_round(ops):
    return ops + [{'id': 'uf', 'type': 'fillet', 'radius': 1, 'targets': [{'body': 'wing1', 'a': [X, 5, 0], 'b': [X, 5, 4]}]}]
u_s.sync(u_round(u_ops))
rounded = u_volume()
u_type(u_round(u_ops), 'Radius', '14 mm')
check('H898 a rounding made after the Union follows its edge when the hub grows',
      rounded > before + 0.1 and u_s.status()[-1]['status'] == 'ok'
      and u_volume() > u_fresh('h898_bigger2.FCStd', bigger) + 0.1)

# Stepped back: a piece's size belongs to the Union's step, as any step's size does (H426).
def u_shown(ops):
    u_s.sync(ops)
    return inspect(u_s.model, 'wing1')['summary']['step']
later = u_round(u_ops) + [{'id': 'uf2', 'type': 'fillet', 'radius': 1, 'targets': [{'body': 'wing1', 'a': [-X, 5, 0], 'b': [-X, 5, 4]}]}]
back = later + [{'id': 'us', 'type': 'set_board_tip', 'body': 'wing1', 'step': 3}]
check('H898 (two roundings after the Union, shown at the first)', u_shown(back) == 3)
u_type(back, 'Radius', '14 mm')
check("H898 a piece's size typed past the Union goes back to the Union's step",
      u_s.status()[-1]['status'] == 'ok' and inspect(u_s.model, 'wing1')['summary']['step'] == 2)
back = u_ops + [{'id': 'us', 'type': 'set_board_tip', 'body': 'wing1', 'step': 1}]
u_shown(back)
forward = u_type(back, 'Radius', '14 mm') + [{'id': 'uw', 'type': 'set_board_tip', 'body': 'wing1', 'step': 2}]
kept = u_shown(forward)
check('H898 typed while stepped back before the Union, it is there when clicked forward',
      kept == 2 and abs(u_volume() - u_fresh('h898_bigger3.FCStd', bigger)) < 1e-3)

# A union of a union, a copy and a row's board, and the other Boolean tools.
def u_case(name, ops, body, radius=14, grows=True):
    session = Session(os.path.join(folder, name + '.FCStd'), fresh=True)
    session.sync(ops)
    assert all(x['status'] == 'ok' for x in session.status()), (name, session.status())
    start = u_volume(body, session)
    heads = list(u_joined(body, session))
    u_type(ops, 'Radius', f'{radius} mm', next(h for h in heads if h.startswith('Cylinder')), body, session)
    done = session.status()[-1]['status'] == 'ok' and (u_volume(body, session) > start + 1) == grows \
        and abs(u_volume(body, session) - start) > 1
    boards = sorted(session.model.bodies())
    session.close()
    return heads, done, boards

hub = [op for op in u_ops if op['id'] in ('hc', 'hp')]
wing = u_box('w1', 'wing1', 5, -5, 60, 10, 4)
def u_union(ident, *targets):
    return {'id': ident, 'type': 'solid', 'kind': 'union', 'targets': list(targets)}
heads, done, _ = u_case('h898_nested', wing + u_box('w2', 'wing2', -65, -5, 60, 10, 4) + hub
                        + [u_union('u', 'wing1', 'hub'), u_union('v', 'wing2', 'wing1')], 'wing2')
check('H898 a union of a union lists what was joined into each piece', heads == ['Rectangular board', 'Cylinder'] and done)
for name, count in (('h898_copy', 1), ('h898_row', 3)):
    ids = [f'hub{i}' for i in range(2, 2 + count)]
    heads, done, boards = u_case(name, wing + hub + [
        {'id': 'm', 'type': 'move', 'targets': ['hub'], 'vector': [0, 100, 0], 'copy': True, 'count': count,
         'new_ids': ids}, u_union('u', 'wing1', 'hub')], 'wing1')
    check(f'H898 a piece that was one of {count + 1} copies is listed and edited, the others staying',
          heads == ['Cylinder'] and done and set(ids) <= set(boards))
heads, done, _ = u_case('h898_two_discs', wing + hub + [
    {'id': 'c2', 'type': 'circle', 'radius': 9, 'plane': {'normal': UP, 'origin': [65, 0, 0]}},
    {'id': 'p2', 'type': 'new_board', 'target': {'rect': 'c2'}, 'distance': 6, 'body': 'end'},
    u_union('u', 'wing1', 'hub', 'end')], 'wing1')
check('H898 two pieces of one name are numbered', heads == ['Cylinder 1', 'Cylinder 2'] and done)
heads, done, _ = u_case('h898_intersect', u_box('w1', 'wing1', -30, -5, 60, 10, 4) + hub
                        + [dict(u_union('u', 'wing1', 'hub'), kind='intersect')], 'wing1', radius=3, grows=False)
check('H898 Intersect lists its piece too', heads == ['Cylinder'] and done)
small_hub = [dict(op, radius=4) if op['id'] == 'hc' else op for op in hub]
heads, done, _ = u_case('h898_subtract', u_box('w1', 'wing1', -30, -10, 60, 20, 4) + small_hub
                        + [dict(u_union('u', 'hub', 'wing1'), kind='subtract')], 'wing1', radius=6, grows=False)
check('H898 so does Subtract of one board from another', heads == ['Cylinder'] and done)
heads, done, _ = u_case('h898_component', u_box('a', 'wing1', 0, 0, 40, 20, 4) + u_box('far', 'far', 200, 0, 20, 20, 4)
                        + [u_union('g', 'wing1', 'far'),
                           {'id': 'hc', 'type': 'circle', 'radius': 8, 'plane': {'normal': UP, 'origin': [40, 10, 0]}},
                           hub[1], u_union('u', 'wing1', 'hub')], 'wing1', radius=9)
check("H898 a Union inside a component lists both its pieces", heads == ['Rectangular board', 'Cylinder'] and done)
# A copy of a joined board shares its pieces; made unique, it has its own.
copied = wing + hub + [u_union('u', 'wing1', 'hub'),
                       {'id': 'm', 'type': 'move', 'targets': ['wing1'], 'vector': [0, 100, 0], 'copy': True, 'new_ids': ['w9']}]
for name, extra, mine in (('h898_linked', [], True),
                          ('h898_unique', [{'id': 'mu', 'type': 'make_unique', 'targets': ['w9']}], False)):
    pair = Session(os.path.join(folder, name + '.FCStd'), fresh=True)
    pair.sync(copied + extra)
    both = (u_volume('wing1', pair), u_volume('w9', pair))
    check(f'H898 its piece is still called a cylinder ({name})', list(u_joined('w9', pair)) == ['Cylinder'])
    u_type(copied + extra, 'Radius', '14 mm', 'Cylinder', 'w9', pair)
    check(f"H898 a radius typed on a {'linked copy changes both boards' if mine else 'board made unique leaves the other'}",
          pair.status()[-1]['status'] == 'ok' and u_volume('w9', pair) > both[1] + 500
          and (u_volume('wing1', pair) > both[0] + 500) == mine)
    pair.close()
row_of = Session(os.path.join(folder, 'h898_row_picked.FCStd'), fresh=True)
row_of.sync(wing + hub + [u_union('u', 'wing1', 'hub'),
                          {'id': 'm', 'type': 'move', 'targets': ['wing1'], 'vector': [0, 100, 0], 'copy': True, 'count': 3,
                           'new_ids': ['w7', 'w8', 'w9']}])
picked = inspect(row_of.model, 'wing1', {'kind': 'row', 'members': ['wing1', 'w7', 'w8', 'w9'], 'source': 'wing1'})
check('H898 a whole row of a joined board picked lists its pieces too',
      [v['heading'] for v in picked['summary']['values'] if v.get('heading')] == ['Cylinder'])
row_of.close()
trimmed = Session(os.path.join(folder, 'h898_trim.FCStd'), fresh=True)
trimmed.sync(wing + hub + [{'id': 't', 'type': 'solid', 'kind': 'trim', 'targets': ['hub', 'wing1'], 'cutters': 1},
                           {'id': 'd', 'type': 'delete', 'targets': ['hub']}])
check("H898 a Trim's cutter is no piece of the board, even once deleted",
      all(x['status'] == 'ok' for x in trimmed.status()) and u_joined('wing1', trimmed) == {})
trimmed.close()
u_s.close()

print('PROPERTY TESTS: %d passed, 0 failed' % passed)
