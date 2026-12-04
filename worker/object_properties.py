"""Inspectable native properties and journalled edits, shared by the worker and tests.

`_summary()` checks `rectangular` so non-rectangular/cut boards keep read-only BoundBox dimensions. `apply()` checks
dependency chain, writability, and `expected` snapshot before mutating. Drawings and compounds (an `inspect_properties`
`group`) get a summary only: name, kind and overall size (H211).
Entry points: related, describe, inspect, apply."""
import math
import FreeCAD as App

SCALARS = {'App::PropertyLength', 'App::PropertyDistance', 'App::PropertyAngle',
           'App::PropertyFloat', 'App::PropertyFloatConstraint', 'App::PropertyInteger',
           'App::PropertyIntegerConstraint', 'App::PropertyBool', 'App::PropertyString',
           'App::PropertyEnumeration'}
PROTECTED = {'Name', 'Label2', 'Visibility', 'ExpressionEngine', 'Tip', 'Group',
             'BodyId', 'RectId', 'AssemblyId', 'LinkedObject', 'LinkTransform',
             'AttacherEngine', 'AttacherType', 'AttachmentSupport', 'MapMode'}

def related(model, body):
    root = model.body(body)
    found = {}
    def visit(obj):
        if obj is None or obj.Name in found:
            return
        found[obj.Name] = obj
        for child in obj.OutList:
            visit(child)
    visit(root)
    return [o for o in found.values() if not o.TypeId.startswith(('App::Origin', 'App::Line', 'App::Plane', 'App::Point'))]

def expressions(obj):
    try:
        return {path.lstrip('.'): text for path, text in getattr(obj, 'ExpressionEngine', [])}
    except Exception:  # Keep the other values visible without guessing which are driven by expressions.
        return None

def editable(obj, prop):
    if prop in PROTECTED or prop.startswith('SS'):
        return False
    try:
        if 'ReadOnly' in obj.getEditorMode(prop) or 'ReadOnly' in obj.getPropertyStatus(prop):
            return False
    except (AttributeError, TypeError):
        return False
    return True

def field(name, path, value, kind, writable, exprs, **extra):
    return dict(name=name, path=path, value=value, kind=kind, editable=writable,
                expression=exprs.get(path, ''), **extra)

def _property_fields(obj, prop, exprs):
    typ = obj.getTypeIdOfProperty(prop)
    val = getattr(obj, prop)
    write = exprs is not None and editable(obj, prop)
    exprs = exprs or {}
    if typ == 'App::PropertyPlacement':
        for axis in 'xyz':
            path = prop + '.Base.' + axis
            yield field(prop + ' ' + axis.upper() + ' (local)', path,
                        str(getattr(val.Base, axis)) + ' mm', 'length', write, exprs)
        yield field(prop + ' rotation', prop + '.Rotation', str(val.Rotation), 'read', False, exprs)
    elif typ == 'App::PropertyVector':
        for axis in 'xyz':
            yield field(prop + '.' + axis, prop + '.' + axis,
                        str(getattr(val, axis)) + (' mm' if prop in ('Origin', 'Step', 'Span') else ''),
                        'length' if prop in ('Origin', 'Step', 'Span') else 'number', write, exprs)
    elif typ in SCALARS:
        kind = 'text' if typ == 'App::PropertyString' else 'number'
        if typ in ('App::PropertyLength', 'App::PropertyDistance'): kind = 'length'
        if typ == 'App::PropertyAngle': kind = 'angle'
        if typ == 'App::PropertyBool': kind = 'bool'
        if typ == 'App::PropertyEnumeration': kind = 'enum'
        choices = obj.getEnumerationsOfProperty(prop) if kind == 'enum' else []
        yield field(prop, prop, str(val), kind, write, exprs, choices=choices)
    elif 'PropertyLink' in typ:
        def link_label(x):
            return x.Label + ' (' + x.Name + ')' if hasattr(x, 'Name') else str(x)
        value = ', '.join(link_label(x) for x in val) if isinstance(val, (list, tuple)) else link_label(val)
        yield field(prop, prop, value, 'link', False, exprs)
    else:
        if typ == 'Part::PropertyPartShape':
            value = ('Null shape' if val is None or val.isNull() else
                     'Shape: %d solids, volume %.6g mm³' % (len(val.Solids), val.Volume))
        elif prop == 'ExpressionEngine':
            value = '; '.join(path + ' = ' + expression for path, expression in val)
        else:
            value = str(val)[:1000]
        yield field(prop, prop, value, 'read', False, exprs)


def describe(obj):
    rows = []
    exprs = expressions(obj)
    for prop in obj.PropertiesList:
        try:
            # Collect a compound property before adding rows so a failed component leaves one read-only row.
            fields = list(_property_fields(obj, prop, exprs))
        except Exception:
            fields = [field(prop, prop, 'Unreadable', 'read', False, exprs or {})]
        rows.extend(fields)
    priority = {'Label': 0, 'Length': 1, 'Width': 2, 'Height': 3, 'LengthFwd': 4, 'LengthRev': 5}
    rows.sort(key=lambda row: (priority.get(row['path'], 10 if row['path'].startswith('Placement.') else 20), row['path']))
    return dict(name=obj.Name, label=obj.Label, type=obj.TypeId, fields=rows)

FACE_NAMES = ['Left', 'Right', 'Front', 'Back', 'Bottom', 'Top']
AXIS_LABELS = ['Length', 'Width', 'Thickness']


def _board_location(model, obj):
    position = model.board_position(obj)
    slot = model.row_slot(obj)
    if slot is not None:
        return dict(label="Offset", value=list(position - model.row_position(slot)),
                    slot=obj.SSArrayIndex + 1, nudge=getattr(obj, "SSArrayNudge", 0.0))
    if model.arrays_of(obj):
        return dict(label="Offset", value=[0.0, 0.0, 0.0])
    pose = model.assembly_pose(model.assembly_of(obj))
    if pose is not None:
        return dict(label="Offset", value=list(position - pose.Placement.Base))
    return dict(label="Position", value=list(position))


def _group_location(model, group, arrays=()):
    if group["kind"] == "assembly":
        assembly = model.assemblies()[group["source"]]
        pose = model.assembly_pose(assembly)
        if pose is None:
            return None
        anchor = model.body(assembly.SSAnchor)
        row = model.row_slot(anchor)
        position = pose.Placement.Base
        parent = model.doc.getObject(assembly.SSParentArray) if assembly.SSParentArray else None
        if row is not None:
            return dict(label="Offset", value=list(position - model.row_position(row)),
                        slot=anchor.SSArrayIndex + 1, nudge=getattr(anchor, "SSArrayNudge", 0.0))
        if parent is not None:
            return dict(label="Offset", value=list(position - model.row_position(parent)))
        return dict(label="Position", value=list(position))
    if arrays:
        source_assembly = model.assembly_of(model.body(group["source"]))
        master = getattr(source_assembly, "SSParentArray", "")
        arr = model.doc.getObject(master) if master else arrays[0]
        pose = model.assembly_pose(source_assembly)
        position = model.row_position(arr)
        nested = pose is not None and all(model.assembly_of(model.body(b)) is source_assembly
                                          for b in group["members"])
        return dict(label="Offset" if nested else "Position",
                    value=list(position - pose.Placement.Base if nested else position),
                    gap=list(arr.Step), count=arr.Count + 1)
    return None


def _summary(model, body, boards, objs):
    root = model.body(body)
    all_bodies = model.bodies()
    parts = []
    asm = model.assembly_of(root)
    if asm is not None:
        parts.append('Part within ' + asm.Label)
    defn = model.definition(root)
    n_instances = sum(1 for o in all_bodies.values() if model.definition(o).Name == defn.Name)
    if n_instances >= 2:
        parts.append('Linked component (%d instances)' % n_instances)
    context = ' · '.join(parts) if parts else 'Board'

    board = boards.get(body)
    is_fitted = bool(board and board.get('fitted', False))
    has_expr = any(expressions(o) for o in objs)
    parametric = is_fitted or has_expr

    dimensions = []
    if board and board.get('rectangular', True):
        linked_axis = board.get('linked_axis', -1)
        tip = getattr(defn, 'Tip', None)
        target_label = ''
        target_face = ''
        offset_mm = 0.0
        if is_fitted and linked_axis >= 0 and tip is not None:
            target_id = getattr(tip, 'SSTargetId', '') or ''
            target_obj = all_bodies.get(target_id)
            target_label = target_obj.Label if target_obj is not None else target_id
            face_idx = int(getattr(tip, 'SSFace', -1))
            if 0 <= face_idx < len(FACE_NAMES):
                target_face = FACE_NAMES[face_idx] + ' face'
            offset_mm = float(getattr(tip, 'SSOffset', 0.0) or 0.0)
        for i, size in enumerate(board['sizes'][:3]):
            linked = (linked_axis == i)
            dimensions.append({
                'axis': i,
                'label': AXIS_LABELS[i],
                'value_mm': float(size),
                'editable': True,
                'linked': linked,
                'target_label': target_label if linked else '',
                'target_face': target_face if linked else '',
                'offset_mm': offset_mm if linked else 0.0,
            })
    else:
        bb = root.Shape.BoundBox
        for i, extent in enumerate([bb.XLength, bb.YLength, bb.ZLength]):
            dimensions.append({
                'axis': i,
                'label': AXIS_LABELS[i],
                'value_mm': float(extent),
                'editable': False,
                'linked': False,
                'target_label': '',
                'target_face': '',
                'offset_mm': 0.0,
            })

    return {
        'label': root.Label,
        'context': context,
        'parametric': parametric,
        'dimensions': dimensions,
        'location': _board_location(model, root),
    }


def _overall_dimensions(bounds):
    return [
        dict(axis=i, label=label, value_mm=extent, editable=False, linked=False,
             target_label='', target_face='', offset_mm=0.0)
        for i, (label, extent) in enumerate(zip(('X', 'Y', 'Z'),
                                                (bounds.XLength, bounds.YLength, bounds.ZLength)))
    ]


def _inspect_group(model, body, group):
    from plane_fit import snapshot
    members = [model.body(b) for b in group['members']]
    count = len(members)
    kind = group['kind']
    arrays = []
    if kind == 'assembly':
        label = model.assemblies()[group['source']].Label
        context = f'Assembly of {count}'
    elif kind == 'row':
        source = model.body(group['source'])
        assembly = model.assembly_of(source)
        label = assembly.Label if assembly is not None else source.Label
        arrays = model.arrays_of(source)
        if len(arrays) == 1 and arrays[0].Label != f'{arrays[0].SSOp} array':
            label = arrays[0].Label
        assemblies = [model.assembly_of(member) for member in members]
        if all(assemblies):
            count = len({a.Name for a in assemblies})
        context = f'Array of {count}'
    elif kind == 'component':
        source = model.body(body)
        definition = model.definition(source)
        name = definition.Label
        label = name if name and name != getattr(definition, 'BodyId', '') else source.Label
        context = f'Linked component ({count} instances)'
    else:
        raise ValueError('Unknown compound selection')
    bounds = model.world_shape(members[0]).BoundBox
    for member in members[1:]:
        bounds.add(model.world_shape(member).BoundBox)
    parametric = any((snapshot(member) or {}).get('fitted', False) for member in members)
    summary = dict(label=label, context=context, parametric=parametric, dimensions=_overall_dimensions(bounds))
    if (location := _group_location(model, group, arrays)) is not None:
        summary["location"] = location
    return dict(body=body, summary=summary, boards={}, objects=[], references=[])


def _shape_reference(obj):
    if 'Shape' in obj.PropertiesList:
        return True
    # Some containers and links expose a Shape that is not in PropertiesList.
    try:
        return hasattr(obj, 'Shape')
    except Exception:
        return False


def inspect(model, body, group=None):
    if group is not None:
        return _inspect_group(model, body, group)
    if body not in model.bodies() and (drawing := model.drawing(body)) is not None:
        if drawing.TypeId == 'Part::Plane':
            kind = 'Rectangle'
        elif getattr(drawing, 'SSRole', '') == 'polygon-profile':
            kind = 'Polygon'
        else:
            geometry = drawing.Geometry[0].TypeId if getattr(drawing, 'Geometry', []) else ''
            kind = {'Part::GeomLineSegment': 'Line', 'Part::GeomArcOfCircle': 'Arc',
                    'Part::GeomCircle': 'Circle'}.get(geometry, 'Drawing')
        summary = dict(label=drawing.Label, context=kind, parametric=False,
                       dimensions=_overall_dimensions(model.world_shape(drawing).BoundBox))
        return dict(body=body, summary=summary, boards={}, objects=[], references=[])
    from plane_fit import snapshot
    boards = {key: info for key, obj in model.bodies().items() if (info := snapshot(obj))}
    objs = related(model, body)
    return dict(body=body, boards=boards, summary=_summary(model, body, boards, objs),
                objects=[describe(o) for o in objs],
                references=[dict(name=o.Name, label=o.Label) for o in model.doc.Objects if _shape_reference(o)])

def apply(model, op):
    candidates = {o.Name: o for o in related(model, op['body'])}
    obj = candidates.get(op['object'])
    if obj is None:
        raise ValueError('The feature no longer belongs to this piece')
    path = op['property']
    row = next((f for f in describe(obj)['fields'] if f['path'] == path), None)
    if row is None or not row['editable']:
        raise ValueError('This property is read-only')
    # A stale form must not overwrite a changed value or silently remove a new expression.
    expected = op.get('expected')
    if expected is not None and expected != {'value': row['value'], 'expression': row['expression']}:
        raise ValueError('Property changed; refresh before editing it')
    text = str(op['value']).strip()
    if op.get('mode') == 'expression':
        if row['kind'] not in ('number', 'length', 'angle') or not text:
            raise ValueError('Enter a numeric FreeCAD expression')
        obj.setExpression(path, text)
    elif op.get('mode') == 'value':
        if row['kind'] == 'text':
            value = str(op['value'])
        elif row['kind'] == 'bool':
            if text.lower() not in ('true', 'false'): raise ValueError('Use true or false')
            value = text.lower() == 'true'
        elif row['kind'] == 'enum':
            if text not in row['choices']: raise ValueError('Choose a listed value')
            value = text
        elif row['kind'] == 'length':
            from length_input import evaluate
            value = evaluate(text)
        else:
            q = obj.evalExpression(text)
            if hasattr(q, 'Unit'):
                unit = App.Units.Quantity('1 deg').Unit if row['kind'] == 'angle' else App.Units.Quantity('1').Unit
                if q.Unit not in (unit, App.Units.Quantity('1').Unit):
                    raise ValueError('The result has the wrong units')
                value = q.Value
            else:
                value = float(q)
            if not math.isfinite(value): raise ValueError('Enter a finite value')
            typ = obj.getTypeIdOfProperty(path.split('.')[0])
            if 'Integer' in typ:
                if value != int(value): raise ValueError('Enter a whole number')
                value = int(value)
        if row['expression']:
            obj.setExpression(path, None)
        parts = path.split('.')
        if len(parts) == 1:
            setattr(obj, path, value)
        elif len(parts) == 3:  # placement translation; reassign the native Placement
            place = getattr(obj, parts[0])
            vector = place.Base
            setattr(vector, parts[2], value)
            place.Base = vector
            setattr(obj, parts[0], place)
        else:
            vector = getattr(obj, parts[0])
            setattr(vector, parts[1], value)
            setattr(obj, parts[0], vector)
    else:
        raise ValueError('Choose value or expression')
    return list(model.bodies())  # references may update other pieces too
