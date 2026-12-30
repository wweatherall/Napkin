"""Inspectable native properties and journalled edits, shared by the worker and tests.

PanelValues resolves editable dimensions on the FreeCAD definition. Position acts on the selected instance or
group. apply() checks dependency chain, writability, and expected snapshot before mutating.
Entry points: related, describe, inspect, apply."""
import math
import FreeCAD as App
import unique_parts
from quantity import UnitMismatch, from_freecad
from board_kinds import BoardRef, is_assembly, is_row, row_answers, row_host, single_board_tip
from common import OpError, TOL, V, exact_box, rotation_from, unit
from edge_shapes import shape_of_feature
from fillet import feature_ops
from naming import ModelNames, _profile
from revolve import sphere_feature
from sitting import check_sunk, holder, sunk
from rotate import rotation_about
from scale_base import ACROSS, ELLIPSOID, FACTORS, RADII, factors_of, oval_sizes, scale_step, sized_axis

SCALARS = {'App::PropertyLength', 'App::PropertyDistance', 'App::PropertyAngle',
           'App::PropertyQuantityConstraint',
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
    if model.board(root).is_station:
        visit(root.arr)
        visit(model.row_spacing_obj(root.arr))
        visit(root.LinkedObject)
        st = root._entry.get("station", "")
        if st:
            visit(model.doc.getObject(st))
    else:
        visit(root)
        slot = model.row_slot(root)
        if is_row(slot):
            visit(slot)
            visit(model.row_spacing_obj(slot))
    visit(model.definition(root))
    return [o for o in found.values() if not o.TypeId.startswith(('App::Origin', 'App::Line', 'App::Plane', 'App::Point'))]

def expressions(obj):
    try:
        return {path.lstrip('.'): text for path, text in getattr(obj, 'ExpressionEngine', [])}
    except Exception:  # Keep the other values visible without guessing which are driven by expressions.
        return None

def editable(obj, prop):
    if prop in PROTECTED or prop.startswith('SS'):
        return False
    if prop in row_answers(obj).unlocked:
        return True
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
    elif typ in ('App::PropertyVector', 'App::PropertyVectorDistance'):
        is_dist = typ == 'App::PropertyVectorDistance' or prop in ('Origin', 'Step', 'Span')
        for axis in 'xyz':
            yield field(prop + '.' + axis, prop + '.' + axis,
                        str(getattr(val, axis)) + (' mm' if is_dist else ''),
                        'length' if is_dist else 'number', write, exprs)
    elif typ in SCALARS:
        kind = 'text' if typ == 'App::PropertyString' else 'number'
        if typ in ('App::PropertyLength', 'App::PropertyDistance'): kind = 'length'
        elif typ == 'App::PropertyQuantityConstraint':
            unit = getattr(val, 'Unit', None)
            if unit == App.Units.Quantity('1 mm').Unit: kind = 'length'
            elif unit == App.Units.Quantity('1 deg').Unit: kind = 'angle'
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


# ---------- Napkin's own values of a native object (H285): a sketch's radius, a profile's turn on its face ----------

def _radius_constraint(obj):
    if obj.TypeId != 'Sketcher::SketchObject':
        return None
    return next((i for i, c in enumerate(obj.Constraints) if c.Type == 'Radius'), None)


def _named_constraint(obj, name):
    if obj.TypeId != 'Sketcher::SketchObject':
        return None
    return next((i for i, c in enumerate(obj.Constraints) if c.Name == name), None)


def _is_rect_sketch(obj):
    return (_named_constraint(obj, 'Length') is not None
            and _named_constraint(obj, 'Width') is not None)


def _spin_frame(rotation):
    """The profile's normal and the level reference axes its turn is read from (as a new board's pose, A47)."""
    n = rotation.multVec(V(0, 0, 1))
    x_ref = V(1, 0, 0) if abs(n.z) > 0.9 else unit(V(0, 0, 1).cross(n))
    x_ref = unit(x_ref - n * x_ref.dot(n))
    return n, x_ref, n.cross(x_ref)


def spin_of(obj):
    """How far the profile is turned about its own normal, in degrees."""
    return _spin_degrees(obj.Placement.Rotation)


def _spin_degrees(rotation):
    n, x_ref, y_ref = _spin_frame(rotation)
    x = rotation.multVec(V(1, 0, 0))
    angle = math.degrees(math.atan2(x.dot(y_ref), x.dot(x_ref)))
    return 0.0 if abs(angle) < 1e-9 else angle


def _set_spin(obj, degrees):
    """Turn a profile to `degrees` about its normal, around its centre (a rectangle's middle, a circle's centre)."""
    place = obj.Placement
    n, x_ref, y_ref = _spin_frame(place.Rotation)
    a = math.radians(degrees)
    x = x_ref * math.cos(a) + y_ref * math.sin(a)
    rotation = rotation_from(x, n.cross(x), n)
    if obj.TypeId == 'Part::Plane':
        half = V(float(obj.Length) / 2, float(obj.Width) / 2, 0)
    elif _is_rect_sketch(obj):
        li, wi = _named_constraint(obj, 'Length'), _named_constraint(obj, 'Width')
        half = V(float(obj.Constraints[li].Value) / 2, float(obj.Constraints[wi].Value) / 2, 0)
    else:
        half = V()
    centre = place.Base + place.Rotation.multVec(half)
    obj.Placement = App.Placement(centre - rotation.multVec(half), rotation)


def board_profile(obj):
    """The 2D shape a board is made from: the first Pad's sketch in its Body (a Link's, its definition's)."""
    definition = BoardRef(None, obj).definition
    if getattr(definition, 'TypeId', '') != 'PartDesign::Body':
        return None
    main = next((o for o in definition.Group if o.TypeId == 'PartDesign::Pad' and not hasattr(o, 'SSStock')), None)
    profile = main.Profile[0] if main is not None and getattr(main, 'Profile', None) else None
    return profile if profile is not None and _is_profile(profile) else None


def _turns(obj):
    return hasattr(obj, 'BodyId') and BoardRef(None, obj).shown.turns


BOARD_ANGLES = ('Yaw', 'Pitch', 'Roll')
ANGLE_PATHS = tuple(f'Placement.{angle}' for angle in BOARD_ANGLES)
ROW_ROTATION_NOTE = 'Use Rotate to turn the row.'


def turn_rotation_row(obj, path, angle=None):
    """Properties edits target Euler components."""
    if path in ANGLE_PATHS and _turns(obj):
        index = ANGLE_PATHS.index(path)
        if angle is None:
            angle = obj.Placement.Rotation.toEuler()[index]
        return field(BOARD_ANGLES[index], path, '%.12g °' % angle, 'angle', True, {})
    return None


def can_turn_board(model, obj):
    return (model.board(obj).shown.turns and model.row_slot(obj) is None
            and not model.arrays_of(obj) and getattr(obj, 'SSOutsideScope', None) is None)


def board_turn_centre(model, obj):
    """Use H441's fixed sketch centre, or the local solid centre for boards without a supported base sketch."""
    profile = board_profile(obj)
    if profile is not None:
        return obj.Placement.multVec(profile.Shape.BoundBox.Center)
    shape = model.world_shape(obj).copy()
    shape.Placement = obj.Placement.inverse().multiply(shape.Placement)
    return obj.Placement.multVec(shape.BoundBox.Center)


def turn_board(model, bid, obj, path, degrees):
    if obj.Name != model.body(bid).Name or not can_turn_board(model, obj):
        raise OpError('Turn a mirror or a row with the Rotate tool', about=[bid])
    centre = board_turn_centre(model, obj)
    before = obj.Placement.Rotation
    angles = list(before.toEuler())
    angles[ANGLE_PATHS.index(path)] = math.fmod(degrees, 360.0)
    after = App.Rotation()
    after.setYawPitchRoll(*angles)
    model.apply_board_turn([bid], rotation_about(centre, after.multiply(before.inverted())))


def _is_profile(obj):
    return obj.TypeId == 'Part::Plane' or _radius_constraint(obj) is not None or _is_rect_sketch(obj)


def _constraint_expr(exprs, index, name=''):
    if not exprs:
        return ''
    if name and f'Constraints.{name}' in exprs:
        return exprs[f'Constraints.{name}']
    return exprs.get(f'Constraints[{index}]', '')


def napkin_fields(obj, exprs=None):
    rows = []
    if _is_rect_sketch(obj):
        li, wi = _named_constraint(obj, 'Length'), _named_constraint(obj, 'Width')
        e_len = {'Constraints.Length': _constraint_expr(exprs, li, 'Length')}
        e_wid = {'Constraints.Width': _constraint_expr(exprs, wi, 'Width')}
        rows.append(field('Length', 'Constraints.Length', '%.12g mm' % obj.Constraints[li].Value, 'length', True, e_len))
        rows.append(field('Width', 'Constraints.Width', '%.12g mm' % obj.Constraints[wi].Value, 'length', True, e_wid))
    if (index := _radius_constraint(obj)) is not None:
        e_rad = {'Constraints.Radius': _constraint_expr(exprs, index, obj.Constraints[index].Name)}
        rows.append(field('Radius', 'Constraints.Radius', '%.12g mm' % obj.Constraints[index].Value, 'length', True, e_rad))
    if (di := _named_constraint(obj, 'Diameter')) is not None:
        e_dia = {'Constraints.Diameter': _constraint_expr(exprs, di, 'Diameter')}
        rows.append(field('Diameter', 'Constraints.Diameter', '%.12g mm' % obj.Constraints[di].Value, 'length', True, e_dia))
    if (named := oval_sizes(obj)) is not None:
        rows += [field(name, f'Constraints.{name}', '%.12g mm' % obj.Constraints[i].Value, 'length', True,
                       {f'Constraints.{name}': _constraint_expr(exprs, i, name)}) for name, i in named.items()]
    if _is_profile(obj):
        rows.append(field('Rotation on its face', 'Placement.Spin', '%.12g °' % spin_of(obj), 'angle', True, {}))
    return rows


# A native row's word of warning, shown under it (H414): a modelled thread is a real helix, and slow.
NOTES = {'ModelThread': 'Slow: a modelled thread takes 0.6 to 1.6 s per hole to rebuild (needs Threaded and a ThreadType)'}


def _hole_thread_refusal(obj, path):
    """Why turning on a PartDesign::Hole thread property out of order is refused (T516)."""
    if obj.TypeId != 'PartDesign::Hole':
        return ''
    if path == 'Threaded' and str(getattr(obj, 'ThreadType', 'None')) == 'None':
        return 'Set ThreadType first (e.g. ISOMetricProfile), then set Threaded to true'
    if path == 'ModelThread':
        if str(getattr(obj, 'ThreadType', 'None')) == 'None':
            return 'Set ThreadType first (e.g. ISOMetricProfile), then Threaded to true, then ModelThread'
        if not bool(getattr(obj, 'Threaded', False)):
            return 'Set Threaded to true first before turning on ModelThread'
    return ''


def _hole_thread_note(obj, path):
    why = _hole_thread_refusal(obj, path)
    if path == 'ModelThread':
        base = 'Slow: a modelled thread takes 0.6 to 1.6 s per hole to rebuild'
        return f'{base} ({why})' if why else base
    if path == 'Threaded':
        return why
    return NOTES.get(path, '')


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
    rows.extend(napkin_fields(obj, exprs))
    if obj.TypeId == 'PartDesign::Hole':
        for row in rows:
            if (note := _hole_thread_note(obj, row['path'])):
                row['note'] = note
    priority = {'Label': 0, 'Length': 1, 'Width': 2, 'Height': 3, 'LengthFwd': 4, 'LengthRev': 5}
    rows.sort(key=lambda row: (priority.get(row['path'], 10 if row['path'].startswith('Placement.') else 20), row['path']))
    return dict(name=obj.Name, label=obj.Label, type=obj.TypeId, fields=rows)

FACE_NAMES = ['Left', 'Right', 'Front', 'Back', 'Bottom', 'Top']
AXIS_LABELS = ['Length', 'Width', 'Thickness']


def joined_pieces(model, definition):
    """The boards a Union (or a Subtract or Intersect of two) used up to make this one, in the order they were picked:
    they are hidden, not gone (solid_tools `_solid_consume`), so their sizes can still be typed (H898). A Trim's cutter
    stays a board of its own, and a row's or copied component's pieces aren't found this way."""
    found = {}

    def walk(obj):
        if obj.TypeId == 'PartDesign::Body' and getattr(obj, 'SSRole', '') == 'deleted':
            found[obj.Name] = obj
        elif getattr(obj, 'SSRole', '') == 'solid-support' and not getattr(obj, 'SSTrimBy', ''):
            if obj.TypeId == 'App::Link':
                walk(obj.LinkedObject)
            elif obj.TypeId in ('Part::MultiFuse', 'Part::MultiCommon'):
                for piece in obj.Shapes:
                    walk(piece)

    for feat in getattr(definition, 'Group', []):
        if feat.TypeId == 'PartDesign::Boolean':
            for tool in feat.Group:
                walk(tool)
    if (base := getattr(definition, 'BaseFeature', None)) is not None:
        walk(base)
    return list(found.values())


def _under_piece(sections, number, name):
    """A joined piece's sections under its heading (H898): their keys say which piece, so they don't meet the board's
    own, and none is `main` (the size grid stands for the board's own shape only). Where the piece's drawing sat on the
    piece isn't a size of it."""
    for section in sections:
        section.pop('main', None)
        section['key'] = f"piece{number}.{section['key']}"
        section['fields'] = [dict(f, key=f"piece{number}.{f['key']}") for f in section['fields']
                             if not f['key'].startswith('shape.position.')]
    if sections and not sections[0].get('heading'):
        sections[0]['heading'] = name
    else:
        sections.insert(0, dict(key=f'piece{number}', heading=name, title='', fields=[]))
    return sections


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
        if row is not None:
            return dict(label="Offset", value=list(position - model.row_position(row)),
                        slot=anchor.SSArrayIndex + 1, nudge=getattr(anchor, "SSArrayNudge", 0.0))
        return dict(label="Position", value=list(position))
    if arrays:
        source_assembly = model.assembly_of(model.body(group["source"]))
        arr = arrays[0]
        pose = model.assembly_pose(source_assembly)
        position = model.row_position(arr)
        nested = pose is not None and all(model.assembly_of(model.body(b)) is source_assembly
                                          for b in group["members"])
        return dict(label="Offset" if nested else "Position",
                    value=list(position - pose.Placement.Base if nested else position),
                    gap=list(model.row_step(arr)), count=model.row_total_count(arr))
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
    context = ' · '.join(parts) if parts else (
        'Sphere' if sphere_feature(defn) else 'Egg' if any(o.TypeId == ELLIPSOID for o in getattr(defn, 'Group', ())) else 'Board')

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
        bb = exact_box(root.Shape)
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


def _inspect_group(model, body, group, names, snapshot):
    members = [model.body(b) for b in group['members']]
    count = len(members)
    kind = group['kind']
    arrays = []
    if kind == 'assembly':
        context = f'Assembly of {count}'
    elif kind == 'row':
        source = model.body(group['source'])
        arrays = model.arrays_of(source)
        assemblies = [model.assembly_of(member) for member in members]
        if all(assemblies):
            count = len({a.Name for a in assemblies})
        context = f'Array of {count}'
    elif kind == 'component':
        context = f'Linked component ({count} instances)'
    else:
        raise ValueError('Unknown compound selection')
    bounds = exact_box(model.world_shape(members[0]))
    for member in members[1:]:
        bounds.add(exact_box(model.world_shape(member)))
    parametric = any((snapshot(member) or {}).get('fitted', False) for member in members)
    summary = dict(context=context, parametric=parametric, dimensions=_overall_dimensions(bounds),
                   **names.group_details(body, group))
    if (location := _group_location(model, group, arrays)) is not None:
        summary["location"] = location
    values = PanelValues(model)
    if kind == 'assembly':
        asm = model.assemblies()[group['source']]
        is_mirror = getattr(asm, 'SSKind', '') == 'mirror'
        location = summary.get('location') or dict(value=list(bounds.Center))
        note = 'Moves the mirror group together.' if is_mirror else 'Moves the assembly together.'
        pos = values.move_position(location['value'], group['members'], note, group['members'],
                                  title=location.get('label', 'Position'))
        summary.update(names.group_steps(members, body))     # Group history (T347): the board's formula, for every shape
        if is_mirror and all(model.definition(member) == model.definition(members[0]) for member in members):
            # William's table leg is selected as a pair from outside its group.
            summary.update(_shared_shape(model, members[0]))
            summary['values'] = values.board(members[0]) + [pos] + values.joined(members[0], names)
        else:
            summary['values'] = [pos]
    elif kind == 'row' and arrays:
        master = next((a for a in arrays if a.SSSource == source.BodyId), arrays[0])
        sections = values.array(master, model.body(master.SSSource))
        position = next((section for section in sections if section['key'] == 'position'), sections[0])
        position['note'] += '. ' + ROW_ROTATION_NOTE
        position['affected'] = group['members']
        summary.update(names.group_steps([source] + members, body))   # Group history (T347): the board's formula
        if not any(assemblies):          # a row of boards: the member's own values follow, shared by all (H285)
            sections += values.board(source) + values.joined(source, names)
            summary['shared'] = _shared_note(model, source)
        summary['values'] = sections
    elif kind == 'component':
        summary.update(names.group_steps(members, body))
        summary['values'] = values.board(members[0]) + [values.move_position(
            list(bounds.Center), group['members'], 'Moves the selected instances together.', group['members'])]
        summary['values'] += values.joined(members[0], names)
        summary['shared'] = _shared_note(model, members[0])
    if kind in ('row', 'component') and summary.get('shared'):
        summary['affected'] = _shared_shape(model, members[0]).get('affected', [])
    own = unique_parts.sections(values, names, members)
    at = 1 if kind == 'row' and arrays else 0               # after the Array's own numbers
    summary['values'] = summary['values'][:at] + own + summary['values'][at:]
    return dict(body=body, summary=summary, boards={}, objects=[], references=[])


# ---------- The panel's values (H285, T181): what a person edits, each traced to the native property it writes ----------

FACE_WORDS = {(0, -1): 'left', (0, 1): 'right', (1, -1): 'front', (1, 1): 'back', (2, -1): 'bottom', (2, 1): 'top'}


def _face_word(n):
    i = max(range(3), key=lambda k: abs(n[k]))
    return FACE_WORDS[(i, 1 if n[i] > 0 else -1)] if abs(n[i]) > 0.999 else 'a sloping'


class PanelValues:
    """Sections of values for the Properties panel. A field's `edit` names the native property a typed value is
    written to through `property_edit` (with `template` around the typed text when the value is worked out from
    another one), `{"type": "move"}` for a copy's position, which takes it out of its row (I32), or
    `{"type": "array_number"}` for a row's Number (H292). A calculated field says what it comes from (`source`, its `{N}` standing for `source_mm[N]` in display units)."""

    def __init__(self, model):
        self.model = model
        self.rows = {}

    def row(self, obj, path):
        rows = self.rows.get(obj.Name)
        if rows is None:
            rows = self.rows[obj.Name] = {f['path']: f for f in describe(obj)['fields']}
        return rows.get(path)

    def source_of(self, expression):
        import re
        sources = [self.model.doc.getObject(name) for name in re.findall(r'([A-Za-z_]\w*)\.', expression)]
        if any(map(is_row, sources)):
            return 'from the row'
        if any(map(is_assembly, sources)) or 'SSPose' in expression:
            return 'from the assembly'
        return '= ' + expression

    def edit(self, obj, path, template='{}'):
        row = self.row(obj, path)
        if row is None or not row['editable'] or row['expression']:
            return None
        return dict(object=obj.Name, property=path, template=template,
                    expected=dict(value=row['value'], expression=row['expression']))

    def field(self, key, label, value, obj=None, path=None, *, unit='mm', calculated=False, source='',
              source_mm=(), edit=None):
        if obj is not None and (link := self.model.tape_link(obj, path)) is not None:
            return self.taped(key, label, value, obj, path, link)
        if obj is not None and edit is None:
            row = self.row(obj, path)
            if row is not None and row['expression'] and not calculated:
                calculated, source, source_mm = True, self.source_of(row['expression']), ()
            elif not calculated:
                edit = self.edit(obj, path)
        return dict(key=key, label=label, value=value, unit=unit, calculated=calculated, source=source,
                    source_mm=list(source_mm), edit=edit)

    def taped(self, key, label, value, obj, path, link):
        """A value tied to a tape measurement: a linked cell like T345's, its formula `= Board 2 to Board 3 tape ÷ 2`;
        ÷3 there changes the share, a number breaks the link."""
        cell = self.model.tape_cell(link)
        row = self.row(obj, path)
        expected = dict(value=row['value'], expression=row['expression']) if row is not None else None
        share = '' if cell['factor'] == 1.0 else f" ÷ {cell['divisor']:.10g}"
        field = self.field(key, label, value, calculated=True, source=f"= {cell['label']} tape{share}",
                           source_mm=[cell['distance_mm']],
                           edit=dict(object=obj.Name, property=path, template='{}', expected=expected))
        field['link'] = cell
        return field

    def length(self, key, label, feat):
        """A Pad's or Pocket's Length: a plain value, or a cell linked to another board's face (T345, T334). A linked
        cell says what it comes from like a spreadsheet formula (`= Board 2 top face ÷ 2`) and carries `link` for the
        panel's chip; typing a number there makes it a plain number (the link breaks, as William's rule says), typing
        ÷3 keeps the link and changes its share (`apply`)."""
        target = self.model.bodies().get(getattr(feat, 'SSTiedBoard', '') or '')
        if target is None:
            return self.field(key, label, float(feat.Length), feat, 'Length')
        import plane_fit
        _, normal = plane_fit._frame_to_world(plane_fit._target_frame(target), V(), feat.SSTieNormal)
        factor = float(getattr(feat, 'SSTieFactor', 1.0) or 1.0)
        divisor = round(1.0 / factor, 9)     # /3 is 3, not 3.0000000000000004; ÷1.0000001 still shows
        face = _face_word(normal) + ' face'
        share = '' if factor == 1.0 else f' ÷ {divisor:.10g}'
        row = self.row(feat, 'Length')
        expected = dict(value=row['value'], expression=row['expression']) if row is not None else None
        field = self.field(key, label, float(feat.Length), calculated=True,
                           source=f'= {target.Label} {face}{share}', source_mm=[float(feat.Length) / abs(factor)],
                           edit=dict(object=feat.Name, property='Length', template='{}', expected=expected))
        field['link'] = dict(board=target.BodyId, label=target.Label, face=face, factor=factor, divisor=divisor,
                             distance_mm=float(feat.Length) / abs(factor),
                             can_share=hasattr(feat, 'SSTieFactor'))
        return field

    FIT_FIELDS = {0: 'shape.length', 1: 'shape.width', 2: 'pull.length'}   # a fit's stock axis -> the size it drives

    def fitted_sizes(self, obj, definition, sections):
        """A board pulled up to another board's face (a fit, I40) shows that size as a linked cell, like a T345 pull:
        `= Board 1 left face`, its value the fitted length, whatever the profile (a circle too) and wherever the fit
        sits in the board's history (a cut after it leaves the Tip elsewhere, H619). While the fit is the last step a
        number typed there removes it (`unfit`), as a fitted board's size grid does; under later steps it is shown,
        `covered`, not typed in. A fit keeps no share yet, so ÷2 there is refused (the panel says so)."""
        import plane_fit
        fields = {f['key']: (section, i) for section in sections for i, f in enumerate(section['fields'])}
        for fit in getattr(definition, 'Group', []):
            target = self.model.bodies().get(getattr(fit, 'SSTargetId', '') or '')
            axis = int(getattr(fit, 'SSAxis', -1)) if hasattr(fit, 'SSStock') else -1
            if target is None or self.FIT_FIELDS.get(axis) not in fields or getattr(fit, 'SSFitPaused', False):
                continue
            section, i = fields[self.FIT_FIELDS[axis]]
            corners = list(getattr(fit, 'SSFitCorners', []) or [])
            if len(corners) == 8:
                length = max((corners[k + 4] - corners[k]).Length for k in range(4))
            else:
                length = float(section['fields'][i]['value'])
            _, normal = plane_fit._frame_to_world(plane_fit._target_frame(target), V(), fit.SSTargetNormal)
            face = _face_word(normal) + ' face'
            last = single_board_tip(definition) == fit     # `unfit` takes off a fit that is the last step
            field = self.field(section['fields'][i]['key'], section['fields'][i]['label'], length, calculated=True,
                               source=f'= {target.Label} {face}', source_mm=[length],
                               edit=dict(type='unfit', body=getattr(obj, 'BodyId', ''), axis=axis) if last else None)
            field['link'] = dict(board=target.BodyId, label=target.Label, face=face, factor=1.0, divisor=1.0,
                                 distance_mm=length, can_share=False, kind='fit', covered=not last)
            section['fields'][i] = field

    def shape(self, base, key):
        """A 2D shape's own values: its sizes and its turn on its face.

        Supports Part::Plane rectangles (Length, Width), Sketcher rectangles (Constraints.Length,
        Constraints.Width), and Sketcher circles/polygons (Constraints.Radius; polygon Sides is read-only).
        Other 2D geometry (lines, arcs, curves) returns no editable fields."""
        if base is None:
            return 'Outline', [], '', []
        kind = _profile({}, base)[0]
        kind = 'Outline' if kind == 'Drawing' else kind
        fields, summary, summary_mm = [], '', []
        if base.TypeId == 'Part::Plane':
            fields += [self.field(key + '.length', 'Length', float(base.Length), base, 'Length'),
                       self.field(key + '.width', 'Width', float(base.Width), base, 'Width')]
            summary, summary_mm = '{0} × {1}', [float(base.Length), float(base.Width)]
        elif _is_rect_sketch(base):
            kind = 'Rectangle'
            li, wi = _named_constraint(base, 'Length'), _named_constraint(base, 'Width')
            length, width = float(base.Constraints[li].Value), float(base.Constraints[wi].Value)
            fields += [self.field(key + '.length', 'Length', length, base, 'Constraints.Length'),
                       self.field(key + '.width', 'Width', width, base, 'Constraints.Width')]
            summary, summary_mm = '{0} × {1}', [length, width]
        elif (named := oval_sizes(base)) is not None:
            across = [float(base.Constraints[named[name]].Value) for name in ACROSS]
            fields += [self.field(f'{key}.{name.lower()}', word, size, base, f'Constraints.{name}')
                       for name, word, size in zip(ACROSS, ('Length', 'Width'), across)]
            summary, summary_mm = '{0} × {1}', across
        elif (index := _radius_constraint(base)) is not None:
            radius = float(base.Constraints[index].Value)
            fields.append(self.field(key + '.radius', 'Radius', radius, base, 'Constraints.Radius'))
            summary, summary_mm = 'radius {0}', [radius]
            if getattr(base, 'SSRole', '') == 'polygon-profile':
                fields.append(self.field(key + '.sides', 'Sides', len(base.Geometry) - 1, unit='',
                                         source='The polygon drawing sets the number of sides.'))
        return kind, fields, summary, summary_mm

    def turn(self, base, key, kind):
        """A shape drawn on the board keeps its own turn on its face (H441), named for the shape so it can't be
        mistaken for the board's Rotation (under Position); a circle's turn changes nothing, so it has none."""
        return [self.field(key + '.rotation', f'{kind} rotation', spin_of(base), base, 'Placement.Spin', unit='deg')] \
            if base is not None and _is_profile(base) and _radius_constraint(base) is None else []

    def joined(self, obj, names):
        """The sections of each board joined into this one (H898), under what it was: its own `board` sections, then
        those of what had been joined into it. `names`: the panel's ModelNames."""
        sections = []
        pieces = joined_pieces(self.model, self.model.definition(obj))
        called = [names.piece_name(piece) for piece in pieces]
        for number, (piece, name) in enumerate(zip(pieces, called), 1):
            if called.count(name) > 1:
                name = f'{name} {called[:number].count(name)}'
            sections += _under_piece(self.board(piece) + self.joined(piece, names), number, name)
        return sections

    def board(self, obj):
        """The shape a board is made from: its 2D shape, its pull, then each shape drawn on it with its cut or pull."""
        definition = self.model.definition(obj)
        steps = [o for o in getattr(definition, 'Group', []) if o.TypeId in (
                     'PartDesign::Pad', 'PartDesign::Pocket', 'PartDesign::Revolution', 'PartDesign::Groove')
                 and not hasattr(o, 'SSStock') and not getattr(o, 'SSOutsideTarget', '')]
        spun = lambda feat: feat.TypeId in ('PartDesign::Revolution', 'PartDesign::Groove')
        made = self.scaled_shape(next((o for o in getattr(definition, 'Group', []) if o.isDerivedFrom('PartDesign::Feature')), None))
        if not steps and not made:
            return []
        main = steps.pop(0) if not made else None
        if made:
            sections = made
        elif spun(main):
            sections = [self.spun(main)]
            if under := self.model.sunk_into(obj):       # a ball on something (sitting.py, H861)
                sections[0]['fields'].append(self.field('shape.sunk', f'Sunk into {under}', sunk(obj), holder(obj), 'Sunk'))
        else:
            base = main.Profile[0] if getattr(main, 'Profile', None) else None
            kind, fields, _, _ = self.shape(base, 'shape')
            if base is not None:
                at = base.Placement.Base
                fields += [self.field(f'shape.position.{c}', c.upper(), float(at[i]), calculated=True,
                                      source='Position on the board (local coordinates).')
                           for i, c in enumerate('xyz')]
            sections = [dict(key='shape', title=kind, main=True, fields=fields),
                        dict(key='pull', title='Pull', main=True,
                             fields=[self.length('pull.length', 'Length', main)])]
            self.fitted_sizes(obj, definition, sections)
        sections += [self.spun(feat, f'feature{number}') if spun(feat) else self.drawn(feat, f'feature{number}')
                     for number, feat in enumerate(steps, 1)]
        dressups = [o for o in getattr(definition, 'Group', []) if o.TypeId in ('PartDesign::Fillet', 'PartDesign::Chamfer')
                    and not getattr(o, 'SSOutsideTarget', '')]          # one copy's own are under Unique parts
        for idx, feat in enumerate(dressups, 1):
            base_edges = feat.Base[1] if getattr(feat, 'Base', None) and len(feat.Base) >= 2 else []
            n_edges = len(base_edges)
            note = f'{n_edges} edge' + ('' if n_edges == 1 else 's')
            if feat.TypeId == 'PartDesign::Fillet':
                key = f'fillet{idx}'
                r = float(feat.Radius.Value)
                sections.append(dict(key=key, title='Fillet', note=note, fold=True, summary='{0}', summary_mm=[r],
                                     fields=[self.field(f'{key}.radius', 'Radius', r, feat, 'Radius')]))
            else:
                key = f'chamfer{idx}'
                sz = float(feat.Size.Value)
                ctype = str(getattr(feat, 'ChamferType', 'Equal distance'))
                if ctype == 'Two distances':
                    sz2 = float(feat.Size2.Value)
                    cfields = [self.field(f'{key}.size', 'Size', sz, feat, 'Size'),
                               self.field(f'{key}.size2', 'Size 2', sz2, feat, 'Size2')]
                    csum, cmm = '{0} × {1}', [sz, sz2]
                elif ctype == 'Distance and Angle':
                    ang = float(feat.Angle.Value)
                    cfields = [self.field(f'{key}.size', 'Size', sz, feat, 'Size'),
                               self.field(f'{key}.angle', 'Angle', ang, feat, 'Angle', unit='deg')]
                    csum, cmm = '{0}', [sz]
                else:
                    cfields = [self.field(f'{key}.size', 'Size', sz, feat, 'Size')]
                    csum, cmm = '{0}', [sz]
                sections.append(dict(key=key, title='Chamfer', note=note, fold=True, summary=csum, summary_mm=cmm,
                                     fields=cfields))
            if base_edges and not getattr(feat, 'SSChamferToPoint', False):
                sections[-1]["edge_step"] = dict(feature=feat.Name, made_by=feature_ops(feat))
        holes = [o for o in getattr(definition, 'Group', []) if o.TypeId == 'PartDesign::Hole' and not getattr(o, 'SSOutsideTarget', '')]
        for idx, feat in enumerate(holes, 1):
            sections.append(self.drilled(feat, f'hole{idx}'))
        return sections

    def scaled_shape(self, base):
        """The sizes of an egg, or of a shape FreeCAD's Scale made bigger: how many times as big it is each way."""
        if getattr(base, 'TypeId', '') == ELLIPSOID:
            fields = [self.field(f'shape.{name.lower()}', name, 2 * float(getattr(base, prop).Value), base, prop,
                                 edit=self.edit(base, prop, '({})/2')) for name, prop in zip(('Length', 'Width', 'Height'), RADII)]
            return [dict(key='shape', title='Egg', main=True, fields=fields)]
        step = scale_step(base)
        if step is None:
            return []
        fields = [self.field(f'scale.{axis}', f'Times as big, {axis.upper()}', float(f), step, prop, unit='')
                  for axis, prop, f in zip('xyz', FACTORS, factors_of(step))]
        return [dict(key='shape', title='Scale', main=True, fields=fields,
                     note='Its own sizes stay as it was made; type how many times as big.')]

    def drilled(self, feat, key):
        """A screw hole's sizes (H864: a double-click on its wall puts you in the first one)."""
        across = float(feat.Diameter.Value)
        fields, summary, mm = [self.field(f'{key}.diameter', 'Diameter', across, feat, 'Diameter')], '{0}', [across]
        if str(feat.DepthType) == 'Dimension':
            deep = float(feat.Depth.Value)
            fields.append(self.field(f'{key}.depth', 'Depth', deep, feat, 'Depth'))
            summary, mm = '{0} × {1}', [across, deep]
        if str(feat.HoleCutType) != 'None':
            fields.append(self.field(f'{key}.head', 'Head', float(feat.HoleCutDiameter.Value), feat, 'HoleCutDiameter'))
        return dict(key=key, title=feat.Label, fold=True, summary=summary, summary_mm=mm, fields=fields)

    def spin_sizes(self, base, key):
        """Named dimensions when present, otherwise measure along and out from the sketch's horizontal axis."""
        fields = self.shape(base, key)[1]
        if fields or base is None or base.Shape.isNull():
            return fields
        outline = base.Shape.copy()
        outline.Placement = App.Placement()
        box = exact_box(outline)
        return [self.field(key + '.' + name, label, size, calculated=True, source='from the outline')
                for name, label, size in [('length', 'Length', box.XLength),
                                          ('outer_radius', 'Outer radius', max(abs(box.YMin), abs(box.YMax)))]]

    def spun(self, rev, key=''):
        """A revolved shape: the board's own (no `key`), or one joined to it or cut out of it."""
        base = rev.Profile[0] if getattr(rev, 'Profile', None) else None
        di = _named_constraint(base, 'Diameter') if base is not None else None
        angle = float(getattr(rev.Angle, 'Value', rev.Angle))
        turn = self.field((key or 'revolve') + '.angle', 'Angle', angle, rev, 'Angle', unit='deg')
        sizes = self.spin_sizes(base, key or 'revolve') if di is None else []
        if key:
            return dict(key=key, title='Revolve cut' if rev.TypeId == 'PartDesign::Groove' else 'Revolve', note='',
                        fold=True, summary=f'{angle:g}°', summary_mm=[], fields=sizes + [turn])
        if getattr(rev, 'SSRevolveKind', '') == 'sphere' and di is not None:
            diam = float(base.Constraints[di].Value)
            fields = [self.field('shape.diameter', 'Diameter', diam, base, 'Constraints.Diameter')]
            return dict(key='shape', title='Sphere', main=True, fields=fields + [turn] * (abs(angle - 360.0) > 1e-3))
        return dict(key='revolve', title='Revolve', main=True, fields=sizes + [turn])

    def drawn(self, feat, key):
        """A shape drawn on the board, with its cut or pull."""
        base = feat.Profile[0] if getattr(feat, 'Profile', None) else None
        cut = feat.TypeId == 'PartDesign::Pocket'
        kind, fields, summary, summary_mm = self.shape(base, key)
        if base is not None:
            sk_n = unit(base.Placement.Rotation.multVec(V(0, 0, 1)))
            normal = sk_n * (-1 if feat.Reversed else 1)
        else:
            normal = V(0, 0, 1)
        if base is not None and _is_profile(base):
            at = base.Placement.Base
            fields += [self.field(f'{key}.{c}', f'{c.upper()} on face', float(at[i]), base, f'Placement.Base.{c}')
                       for i, c in enumerate('xyz') if abs(normal[i]) < 0.999]
        fields += self.turn(base, key, kind)
        if getattr(feat, 'SSThrough', False) or getattr(feat, 'Type', '') == 'ThroughAll':
            fields.append(self.field(key + '.depth', 'Depth', float(feat.Length), calculated=True,
                                     source='through the board'))
        else:
            fields.append(self.length(key + '.depth', 'Depth' if cut else 'Length', feat))
        return dict(key=key, title=f"{kind} and {'cut' if cut else 'pull'}",
                    note=f'on the {_face_word(normal)} face', fold=True, summary=summary,
                    summary_mm=summary_mm, fields=fields)

    def holder_position(self, holder, key='position'):
        return [self.field(f'{key}.{c}', c.upper(), float(holder.Placement.Base[i]), holder, f'Placement.Base.{c}')
                for i, c in enumerate('xyz')]

    def row_position_fields(self, holder, first):
        """Where the first board of a row stands. The row's own placement says it while the two are in one place; a row
        of parts holds its boards away from itself (H876), so there a typed number moves the row by the difference."""
        at = self.model.board(first).world_placement.Base
        if (holder.Placement.Base - at).Length <= TOL:
            return self.holder_position(holder)
        return self.move_position(at, [first.BodyId], '', [])['fields']

    def move_position(self, at, targets, note, affected, title='Position'):
        fields = [self.field(f'position.{axis}', axis.upper(), float(at[i]),
                             edit=dict(type='move', body=targets[0], targets=targets, axis=i))
                  for i, axis in enumerate('xyz')]
        return dict(key='position', title=title, fields=fields, note=note, affected=affected)

    def position(self, obj):
        """A board's position (A47): a copy's comes from its row, Board 1's is the row's, a free board holds its own."""
        model, bid = self.model, obj.BodyId
        ref = model.board(obj)
        policy = ref.shown.position
        mirrors = [other for other in model.bodies().values() if model.board(other).is_mirror
                   and model.board(other).mirror_root.id == ref.mirror_root.id]
        if policy == 'mirror' or mirrors and model.row_slot(obj) is None and not model.arrays_of(obj):
            from plane_fit import _frame_to_world
            origin, _ = _frame_to_world(ref.definition_frame()[1], V(), V(0, 0, 1))
            family = [ref.mirror_root.id, *(other.BodyId for other in mirrors)]
            note = 'Moves the original by reflection.' if policy == 'mirror' else 'The mirrored boards follow this move.'
            return self.with_rotation(obj, self.move_position(origin, [bid], note, family))
        slot = model.row_slot(obj)
        rows = [a for a in model.arrays_of(obj) if getattr(a, 'SSSource', '') == bid] if slot is None else []
        row_ids = list(dict.fromkeys([bid] + [m.BodyId for arr in rows for m in model.row_members(arr)]))
        at = obj.Placement.Base
        if slot is not None:
            if policy == 'polar' and bid != slot.SSSource:
                reason = 'The row angle fixes this station on its circle. Edit Angle on the row to reposition the copies.'
                fields = [self.field(f'position.{c}', c.upper(), float(at[i]), calculated=True, source=reason)
                          for i, c in enumerate('xyz')]
            else:
                fields = [self.field(f'position.{c}', c.upper(), float(at[i]), calculated=True, source='from the row',
                                 edit=dict(type='move', body=bid, axis=i)) for i, c in enumerate('xyz')]
            return [dict(key='position', title='Position', fields=fields, note=ROW_ROTATION_NOTE,
                         buttons=[dict(label='Take out of the row', action='detach', body=bid),
                                  dict(label='Select the row', action='select_row', body=bid)])]
        if rows and not hasattr(rows[0], 'Origin'):
            pos_holder = row_host(rows[0])
            return [dict(key='position', title='Position',
                         note=f'{obj.Label} sits at the start of the row. {ROW_ROTATION_NOTE}',
                         fields=self.row_position_fields(pos_holder, obj), affected=row_ids)]
        fields = [self.field(f'position.{c}', c.upper(), float(at[i]), obj, f'Placement.Base.{c}')
                  for i, c in enumerate('xyz')]
        section = dict(key='position', title='Position', fields=fields)
        if rows:
            section['affected'] = row_ids
        if rows or getattr(obj, 'SSOutsideScope', None) is not None:
            section['note'] = ROW_ROTATION_NOTE
        return self.with_rotation(obj, section)

    def with_rotation(self, obj, section):
        if can_turn_board(self.model, obj):
            rotation = obj.Placement.Rotation
            angles = list(rotation.toEuler())
            section['rotation'] = dict(angles=angles, quaternion=list(rotation.Q),
                                       centre=list(board_turn_centre(self.model, obj)))
            for angle, label, path in zip(angles, BOARD_ANGLES, ANGLE_PATHS):
                row = turn_rotation_row(obj, path, angle)
                edit = dict(object=obj.Name, property=path, template='{}',
                            expected=dict(value=row['value'], expression=row['expression']))
                section['fields'].append(self.field(f'position.{label.lower()}', label, angle, unit='deg', edit=edit))
        return [section]

    def array(self, arr, first):
        """An array's Number (the boards in it, I87; typed, it adds or deletes copies at the end of the row through
        `array_number`, H292), Offset and Span (each worked out from the other, T180) and its position (A47: the row
        holds it)."""
        return getattr(self, row_answers(arr).panel)(arr, first)

    def number(self, arr, first, total, fixed=False, respace=None):
        """A row's Number: typed, it adds or deletes copies, unless a mirrored or repeated row sets it. `respace`
        tells the viewport's draft (T280) what a new Number does to the copies it keeps: True, they spread over the
        span again (/N); False, they stay where they are (×N); None, neither for sure, so it draws no draft."""
        fixed = fixed or self.model.board(first).is_mirror
        edit = None if fixed else dict(type='array_number', body=first.BodyId, row=getattr(arr, 'SSOp', ''), number=total)
        out = self.field('number', 'Number', total, unit='', edit=edit, source='The parent row sets the number of copies.' if fixed else '')
        out['respace'] = respace
        return out

    def _spacing_field(self, arr, first, step_world):
        vals = [float(step_world.x), float(step_world.y), float(step_world.z)]
        return dict(key='spacing', label='Spacing', value=vals, unit='vector', calculated=False, source='',
                    edit=dict(type='array_spacing', body=first.BodyId, row=getattr(arr, 'SSOp', ''), vector=vals))

    def array_sections(self, arr, first, fields, note):
        return [dict(key='array', title='Array', note=note, fields=fields),
                dict(key='position', title='Position', note=f'{first.Label} sits at its start',
                     fields=self.row_position_fields(row_host(arr) or arr, first),
                     buttons=[dict(label=f'Select {first.Label}', action='select_board', body=first.BodyId)])]

    def linear_array(self, arr, first):
        model = self.model
        total = model.row_total_count(arr)
        count = max(total - 1, 0)
        distributed = (str(getattr(arr, 'Mode', 'Spacing')) == 'Extent' or bool(getattr(arr, 'Distributed', False)))
        step_vec = model.row_step(arr)
        span_vec = model.row_span(arr)
        step_len = model.linear_row_default_gap(arr)
        span_len = float(arr.Length.Value) if distributed else step_len * count
        extent = str(getattr(arr, 'Mode', 'Spacing')) in ('Extent', '0')
        held = bool(getattr(arr, 'Distributed', False))   # _recount_linear: Extent spreads over Length, kept if Distributed
        entries = model.draft_entries(arr)                 # a slot made unique or deleted, or nudged: no even step
        even = all(not e.get('external') and not e.get('deleted') and int(e.get('index', i)) == i
                   and not float(e.get('nudge', 0.0) or 0.0) for i, e in enumerate(entries))
        respace = (True if extent and held else False if not (extent or held) else None) if even else None
        fields = [self.number(arr, first, total, respace=respace)]
        axes = [i for i in range(3) if abs(step_vec[i]) > TOL or abs(span_vec[i]) > TOL] or [0]
        c = 'xyz'[axes[0]]
        suffix = '' if len(axes) == 1 and axes[0] == 0 else f' {c.upper()}'
        if count < 1:
            fields.append(self.field(f'offset.{c}', 'Offset' + suffix, step_len, arr, 'Offset'))
        elif distributed:
            fields += [self.field(f'offset.{c}', 'Offset' + suffix, step_len, calculated=True,
                                  source=f'= {{0}} / {count}', source_mm=[span_len],
                                  edit=self.edit(arr, 'Length', f'({{}}) * {count}')),
                       self.field(f'span.{c}', 'Span' + suffix, span_len, arr, 'Length')]
        else:
            fields += [self.field(f'offset.{c}', 'Offset' + suffix, step_len, arr, 'Offset'),
                       self.field(f'span.{c}', 'Span' + suffix, span_len, calculated=True,
                                  source=f'= {count} × {{0}}', source_mm=[step_len],
                                  edit=self.edit(arr, 'Offset', f'({{}}) / {count}'))]
        fields.append(self._spacing_field(arr, first, step_vec))
        return self.array_sections(arr, first, fields, f"made with {'/' if distributed else '×'}{count}")

    def polar_array(self, arr, first):
        model = self.model
        total = model.row_total_count(arr)
        count = max(total - 1, 0)
        distributed = bool(getattr(arr, 'Distributed', False))
        raw_angle = getattr(arr, 'Angle', 0.0)
        angle = float(raw_angle.Value) if hasattr(raw_angle, 'Value') else float(raw_angle)
        fields = [self.number(arr, first, total, respace=distributed),
                  self.field('angle', 'Angle', angle, arr, 'Angle', unit='deg')]
        return self.array_sections(arr, first, fields, f"made with {'/' if distributed else '×'}{count}")

    def draft_array(self, arr, first):
        """A Draft Link Array's: even steps, or (an array of station points) each copy where it stands."""
        model = self.model
        even = not row_answers(arr).point_stations
        total = model.row_total_count(arr)
        count = max(total - 1, 0)
        distributed = bool(getattr(arr, 'Distributed', False))
        spacing = model.row_spacing_obj(arr)
        step = V(spacing.IntervalX) if hasattr(spacing, 'IntervalX') else V(getattr(arr, 'SSStep', V()))
        span = V(getattr(arr, 'Span', V())) if distributed else step * count
        fields = [self.number(arr, first, total, respace=distributed if even else None)]
        if hasattr(spacing, 'IntervalX'):
            axes = [i for i in range(3) if abs(step[i]) > TOL or abs(span[i]) > TOL] or [0]
            for i in axes:
                c = 'xyz'[i]
                suffix = f' {c.upper()}' if len(axes) > 1 or i else ''
                if count < 1:
                    fields.append(self.field(f'offset.{c}', 'Offset' + suffix, float(step[i]), spacing, f'IntervalX.{c}'))
                elif distributed and even:
                    fields += [self.field(f'offset.{c}', 'Offset' + suffix, float(step[i]), calculated=True,
                                          source=f'= {{0}} / {count}', source_mm=[float(span[i])],
                                          edit=self.edit(arr, f'Span.{c}', f'({{}}) * {count}')),
                               self.field(f'span.{c}', 'Span' + suffix, float(span[i]), arr, f'Span.{c}')]
                else:
                    fields += [self.field(f'offset.{c}', 'Offset' + suffix, float(step[i]), spacing, f'IntervalX.{c}'),
                               self.field(f'span.{c}', 'Span' + suffix, float(span[i]), calculated=True,
                                          source=f'= {count} × {{0}}', source_mm=[float(step[i])],
                                          edit=self.edit(spacing, f'IntervalX.{c}', f'({{}}) / {count}'))]
            fields.append(self._spacing_field(arr, first, model.row_step(arr)))
        return self.array_sections(arr, first, fields,
                                   f"made with {'/' if distributed else '×'}{count}" if even else "irregular stations")



def _shared_shape(model, obj):
    definition = model.definition(obj)
    family = [bid for bid, other in model.bodies().items() if model.definition(other) == definition]
    if len(family) < 2:
        return {}
    who = 'both boards' if len(family) == 2 else f'all {len(family)} copies'
    return dict(shared=f'Dimensions and history change {who}.', affected=family)


def _shared_note(model, obj):
    definition = model.definition(obj)
    count = sum(1 for o in model.bodies().values() if model.definition(o).Name == definition.Name)
    return f'Changes here change all {count}' if count > 1 else ''


def _shape_reference(obj):
    if 'Shape' in obj.PropertiesList:
        return True
    # Some containers and links expose a Shape that is not in PropertiesList.
    try:
        return hasattr(obj, 'Shape')
    except Exception:
        return False


def inspect(model, body, group=None, *, applied=(), frames=None):
    """The Properties panel's snapshot of one piece or group. `frames` is the session's `frame_cache`: the board
    snapshots export already keeps (H811), only read here."""
    from plane_fit import cached_snapshot, snapshot as fresh
    snapshot = fresh if frames is None else lambda board: cached_snapshot(board, frames)
    names = ModelNames(model, applied)
    return names.spoken_in(_inspect(model, body, group, names, snapshot))


def _inspect(model, body, group, names, snapshot):
    if group is not None:
        return _inspect_group(model, body, group, names, snapshot)
    if body not in names.bodies and (drawing := names.drawings.get(body)) is not None:
        values = PanelValues(model)
        if not model.editable_drawing(body):
            raise ValueError('This drawing is not stand-alone')
        kind = ('Rectangle' if drawing.TypeId == 'Part::Plane' else
                'Polygon' if getattr(drawing, 'SSRole', '') == 'polygon-profile' else
                {'Part::GeomLineSegment': 'Line', 'Part::GeomArcOfCircle': 'Arc',
                 'Part::GeomBSplineCurve': 'Curve', 'Part::GeomCircle': 'Circle'}.get(
                     drawing.Geometry[0].TypeId if getattr(drawing, 'Geometry', []) else '', 'Drawing'))
        shape_kind, fields, summary_text, summary_mm = values.shape(drawing, 'shape')
        fields += values.turn(drawing, 'shape', shape_kind)
        drawing_section = dict(key='shape', title=kind, main=True, fields=fields)
        summary = dict(context=kind, parametric=False, dimensions=_overall_dimensions(model.world_shape(drawing).BoundBox),
                       values=[drawing_section] if fields else [],
                       coordinate_note='Shape position is in model-space millimetres; board profile position is local to the board.',
                       **names.drawing_details(body, drawing))
        if summary_text and fields:
            drawing_section.update(summary=summary_text, summary_mm=summary_mm)
        return dict(body=body, summary=summary, boards={}, objects=[], references=[])
    boards = {key: info for key, obj in names.bodies.items() if (info := snapshot(obj))}
    objs = related(model, body)
    summary = _summary(model, body, boards, objs)
    summary.update(names.board_details(body))
    root = model.body(body)
    values = PanelValues(model)
    summary['values'] = (values.board(root) + unique_parts.sections(values, names, [root]) + values.position(root)
                         + values.joined(root, names))
    summary['tape_links'] = model.tape_summary(objs)     # cells the panel draws itself (sizes, position)
    summary.update(_shared_shape(model, root))
    return dict(body=body, boards=boards, summary=summary,
                objects=[describe(o) for o in objs],
                references=[dict(name=o.Name, label=o.Label) for o in model.doc.Objects if _shape_reference(o)])

# ---------- units probe: a cell takes only its own kind of value (docs/probes/2026-12-17-units-probe.md) ----------
def _require_row_kind(q, row):
    """The value of Quantity `q` for a Properties row: a length row takes a length (or a bare number, in mm, as
    FreeCAD does), an angle row an angle (or a bare number, in degrees), a number row a plain number."""
    if q.kind == 'number':
        return q.value
    return q.require(row['kind'], f"{row['name']}")


def check_expression_kind(obj, row, text):
    """Refuse an expression whose answer is the wrong kind for its cell (an area in a length) before FreeCAD stores
    it: FreeCAD 1.1 itself stores `B.Length * B.Width` in a Length as '100 mm^2' and a Placement x as 100 mm, with no
    error. An expression FreeCAD can't evaluate yet is left for setExpression to judge, as before."""
    try:
        answer = obj.evalExpression(text)
    except Exception:
        return
    try:
        _require_row_kind(from_freecad(answer), row)
    except UnitMismatch:
        raise
    except (ValueError, TypeError, OverflowError):
        return    # not finite, or not a number at all (text, a vector, True): FreeCAD's own rules decide, as before


def step_back_to_edit(model, bid, obj):
    """An edit to a shape step before the one a stepped-back board is shown at happens at that step (H426, T323):
    Tip moves there in the edit's own transaction, and the steps after it are later steps, each put back by clicking
    it (William: "it should just be rolled back to a working step"). A board at its last step keeps its later steps
    (an ordinary resize keeps the cuts), and so does an edit at or past the shown step. Says so in the op's note."""
    if bid not in model.bodies():
        return
    from naming import board_shape_chain
    root = model.body(bid)
    if obj.Name == root.Name:   # the board's own Placement (its Position, its Rotation) is no step (H441)
        return
    ref = model.board(root)
    definition = ref.definition
    if not ref.shown.steps_back:
        return
    chain = board_shape_chain(definition)
    names = [f.Name for f in chain]
    tip = single_board_tip(definition)
    if tip is None or tip.Name not in names or tip.Name == names[-1]:
        return
    shown = names.index(tip.Name)
    # The step an object belongs to: the feature itself, or the first step built straight from it (its sketch).
    at = next((i for i, f in enumerate(chain) if f == obj or obj in f.OutList), None)
    if at is None:      # a size of a joined piece (H898) happens at the Union that used it
        at = next((i for i, f in enumerate(chain) if f.TypeId == 'PartDesign::Boolean'
                   and any(obj in tool.OutListRecursive for tool in f.Group)), None)
    if at is None or at >= shown:
        return
    model.set_board_step(definition, chain[at], chain)
    from common import board_label
    model.add_status_note(f"{board_label(bid)} is at step {at + 1} now: click the later steps to put them back")


def typed_share(text):
    """The divisor of a typed share of the way to a linked face (T345): ÷2 or /2 is 2, ÷1.5 is 1.5. None for anything
    else. Any number but 0 (T345 PR #10): ÷0.5 ends twice as far, past the face, ÷-2 half the way the other way;
    the viewport's `Units.parse_share` agrees."""
    import re
    m = re.fullmatch(r'\s*[÷/]\s*(-?[0-9]*\.?[0-9]+)\s*', text)
    if m is None:
        if re.match(r'\s*[÷/]', text):
            # ÷2 mm would make a length into a ratio: a share divides by a plain number (William, PR #10)
            raise OpError('Divide by a plain number, like /2: dividing a length by a length leaves no length')
        return None
    divisor = float(m.group(1))
    if not math.isfinite(divisor) or divisor == 0.0:
        raise OpError("Can't divide by 0")
    return divisor



def _check_expression_units(obj, text, kind, model=None, path=None):
    """A length stays a length (William, 2026-12-17: no cell ends up an area by the arithmetic): an expression for a
    length must work out to a length, an angle to an angle, a number to a plain number. FreeCAD itself would take
    100 mm^2 into a length and drop the unit. A bare number (50) is read as mm; a plain number that comes out of
    other values (a length over a length) is refused, since it isn't a length either. A condition (a ? b : c) has
    both of its answers checked, so a later change can't switch the cell to an area."""
    _check_units(obj, text, kind)
    import re
    if model is not None:   # a reference to another cell's tape link would dangle or read the wrong value once it breaks
        for link in model.tape_links():
            if re.search(rf'(?<![A-Za-z0-9_]){re.escape(link.Name)}(?![A-Za-z0-9_])', text) \
                    or f'<<{link.Label}>>' in text:
                if link.SSTarget != obj.Name or link.SSPath != path:
                    raise OpError('A tape link fills only the cell it was measured into: use the tape for this cell')


def _check_units(obj, text, kind):
    text = _strip_brackets(text)
    branches = _condition_answers(text)
    if branches is not None:
        for branch in branches:
            try:
                obj.evalExpression(branch)
            except Exception:
                raise OpError("One answer of that condition can't be worked out, so its units can't be checked")
            _check_units(obj, branch, kind)
        return
    masked = _mask(text)
    if '?' in masked:
        raise OpError("Put the condition (?:) around the whole formula, so both of its answers can be checked")
    if kind in ('length', 'angle') and _variable_power(masked):
        raise OpError("A power whose exponent can change can't be checked for units: write it out (x * x)")
    try:
        q = obj.evalExpression(text)
    except Exception:
        return                    # FreeCAD's own error comes when it is set
    plain = App.Units.Quantity('1').Unit
    unit = getattr(q, 'Unit', None)
    if unit is None:
        if isinstance(q, (int, float)):
            unit = plain          # pi * 10, max(50; 60): FreeCAD hands back a bare Python number
        else:
            return
    want = {'length': App.Units.Quantity('1 mm').Unit, 'angle': App.Units.Quantity('1 deg').Unit}.get(kind, plain)
    what = {'length': 'a length', 'angle': 'an angle'}.get(kind, 'this value')
    if unit == want:
        return
    if unit == plain:
        if kind == 'number' or _bare_number(text):
            return
        raise OpError(f"That works out to a plain number, not {what}: give it a unit (mm)"
                      if kind == 'length' else f"That works out to a plain number, not {what}: give it a unit (°)")
    if unit == App.Units.Quantity('1 mm^2').Unit:
        raise OpError(f"That works out to an area (mm²), not {what}")
    if unit == App.Units.Quantity('1 mm^3').Unit:
        raise OpError(f"That works out to a volume (mm³), not {what}")
    if kind == 'length' and unit == (App.Units.Quantity('1') / App.Units.Quantity('1 mm')).Unit:
        raise OpError('That works out to one over a length: for a fraction of an inch write (3/4) in or 0.75 in')
    raise OpError(f"That works out to the wrong units for {what}")


def _bare_number(text):
    """True for arithmetic on plain numbers only (50, 2*25, 1e3): no units, no other values, no functions."""
    import re
    rest = re.sub(r'[0-9]*\.?[0-9]+(?:[eE][-+]?[0-9]+)?', '', text)
    return re.fullmatch(r'[\s+\-*/().^%]*', rest) is not None


def _mask(text):
    """The text with labels and strings (<<...>>) blanked out, same length: their : and ? aren't the formula's."""
    out, i = [], 0
    while i < len(text):
        if text.startswith('<<', i):
            j = text.find('>>', i + 2)
            j = len(text) if j < 0 else j + 2
            out.append('_' * (j - i)); i = j
        else:
            out.append(text[i]); i += 1
    return ''.join(out)


def _strip_brackets(text):
    """`(a ? b : c)` -> `a ? b : c`: brackets around the whole formula."""
    text = text.strip()
    while text.startswith('(') and text.endswith(')'):
        masked, depth = _mask(text), 0
        for i, ch in enumerate(masked):
            depth += ch == '('
            depth -= ch == ')'
            if depth == 0 and i < len(text) - 1:
                return text
        text = text[1:-1].strip()
    return text


def _variable_power(masked):
    """True when the formula raises something to a power that isn't a plain number (pow, or ^ with a formula)."""
    import re
    if re.search(r'(?<![A-Za-z0-9_])pow\s*\(', masked):
        return True
    for m in re.finditer(r'\^', masked):
        num = r'-?[0-9]*\.?[0-9]+(?:[eE][-+]?[0-9]+)?'
        if not re.match(rf'\s*(?:\(\s*{num}\s*\)|{num})(?!\s*[A-Za-z0-9_.(])', masked[m.end():]):
            return True
    return False


def _condition_answers(text):
    """The two answers of a top-level condition `c ? a : b` (nested conditions count inside an answer), or None."""
    masked = _mask(text)
    depth, q, nest = 0, None, 0
    for i, ch in enumerate(masked):
        if ch in '([{':
            depth += 1
        elif ch in ')]}':
            depth -= 1
        elif depth == 0 and ch == '?':
            if q is None:
                q = i
            else:
                nest += 1
        elif depth == 0 and ch == ':' and q is not None:
            if nest:
                nest -= 1
            else:
                return [text[q + 1:i], text[i + 1:]]
    return None


def _same_shown(expected, row):
    """Whether the value and formula the panel showed are still the field's. A value is compared as a number: a rebuilt
    model (a sync replaying the ops) lands on the same place a few digits off, which isn't a change (H689)."""
    if expected.get('expression') != row['expression']:
        return False
    old, new = expected.get('value'), row['value']
    if old == new:
        return True
    try:
        (a, unit_a), (b, unit_b) = (str(v).rsplit(' ', 1) if ' ' in str(v) else (str(v), '') for v in (old, new))
        return unit_a == unit_b and abs(float(a) - float(b)) <= TOL
    except ValueError:
        return False


def _same_part(model, op):
    """The object an edit brought back from another path means (H862): its board was made anew there, so FreeCAD has
    numbered the board's objects afresh. The board's own object of that name, else its only one of that kind of name."""
    root = model.body(op['body'])
    definition = model.definition(root)
    own = {o.Name: o for o in (root, definition, *getattr(definition, 'Group', ())) if o is not None}
    if op['object'] in own:
        return own[op['object']]
    digits = '0123456789'
    alike = [o for name, o in own.items() if name.rstrip(digits) == op['object'].rstrip(digits)]
    return alike[0] if len(alike) == 1 else None


def apply(model, op):
    if op['property'].startswith(unique_parts.PREFIX):
        return unique_parts.resize(model, op)
    if op['body'] not in model.bodies():
        drawing = model.editable_drawing(op['body'])
        candidates = {drawing.Name: drawing}
    else:
        candidates = {o.Name: o for o in related(model, op['body'])}
    obj = candidates.get(op['object'])
    if 'history_apply' in op and op['body'] in model.bodies():
        obj = _same_part(model, op) or obj
    one_board = unique_parts.one_board_feature(model, op['object']) if op['body'] in model.bodies() else None
    if one_board is not None:
        obj = model.doc.getObject(op['object'])
        others = unique_parts.others(model, one_board)
    if obj is None:
        raise OpError('The feature no longer belongs to this piece', about=[op['body']])
    path = op['property']
    face = op.get('face')           # H628: a picked face as the reference (mode "token"), measured along its normal
    token_name = op.get('token')     # H625: the reference a mode "token" edit adds (read here, so every field is)
    turn = path in ANGLE_PATHS
    row = turn_rotation_row(obj, path) if turn else next((f for f in describe(obj)['fields'] if f['path'] == path), None)
    if row is None or not row['editable']:
        why = _hole_thread_refusal(obj, path) if row is not None else ''
        raise OpError(why or 'This property is read-only', about=[op['body']])
    # A stale form must not overwrite a changed value or silently remove a new expression.
    expected = op.get('expected')
    if expected is not None and not _same_shown(expected, row):
        raise OpError('This changed in FreeCAD; the panel now shows its value', about=[op['body']])
    text = str(op['value']).strip()
    if op.get('mode') == 'expression':
        if turn or row['kind'] not in ('number', 'length', 'angle') or not text:
            raise OpError('Enter a numeric FreeCAD expression', about=[op['body']])
        # Check both branches and give specific formula advice before the general dimension check.
        _check_expression_units(obj, text, row['kind'], model, path)
        check_expression_kind(obj, row, text)
    step_back_to_edit(model, op['body'], obj)
    if op['body'] in model.bodies():      # a refusal of the Union says what to keep (later_steps.refusal, H898)
        model._piece_typed = any(obj in piece.OutListRecursive
                                 for piece in joined_pieces(model, model.definition(model.body(op['body']))))
    tape = op.get('tape')
    sizing = op['body'] in model.bodies() and sized_axis(obj, path) is not None
    if sizing and (tape is not None or face is not None or op.get('mode') != 'value'):
        raise OpError('Type a plain size here: this one can\'t follow another', about=[op['body']])
    if op.get('mode') == 'token':
        # H625: a tape measurement becomes a reference in this cell's formula (the formula names it in the next edit)
        if (tape is None) == (face is None) or turn or row['kind'] != 'length':
            raise OpError("A reference is a tape measurement or a face in a length cell", about=[op['body']])
        if face is not None:
            tape = model.face_tape(obj, path, op['body'], face)
        model.link_tape(obj, path, op['body'], tape, name=token_name, expression=False)
        return list(model.bodies()) + ([op['body']] if op['body'] not in model.bodies() else [])
    own = model.tape_links_of(obj, path)
    if op.get('mode') == 'expression' and tape is None and own:
        # H625: a formula that names this cell's references keeps them; any other formula takes them off
        if not model.referenced_tape_names(text) & {link.Name for link in own}:
            for link in own:
                model.doc.removeObject(link.Name)
            own = []
    taped = own[0] if own else None
    if tape is not None:
        # The tape measure's first reading after a click in this cell (William, 2026-12-17): written as a typed
        # value, then tied live (links.py `link_tape`).
        if op.get('mode') != 'value' or turn or row['kind'] != 'length':
            raise OpError("The tape measure gives a length, and this value isn't one", about=[op['body']])
        text = f"{model.tape_value(tape)!r} mm"
    elif taped is not None and op.get('mode') == 'expression':
        pass                              # H625: the formula names this cell's references; they stay live
    elif taped is not None:
        share = model.tape_share(text) if op.get('mode') == 'value' else None
        if share is not None and len(own) > 1:
            raise OpError('A share goes after one reference in the formula: type ÷N there', about=[op['body']])
        if share is not None:             # ÷3 in a tape-linked cell: the same link, another share
            model.set_tape_share(taped, share)
            return list(model.bodies())
        if op.get('mode') == 'value' and text[:1] in ('÷', '/'):
            import re
            if re.search(r'[A-Za-z\'"]', text):
                raise OpError('A share is a plain number: ÷2, with no unit', about=[op['body']])
            raise OpError('Type the share as one plain number, like ÷2 or ÷0.5', about=[op['body']])
        for link in own:                  # a number of its own: the links break, as William's rule says (H625: each)
            model.unlink_tape(link)
        row = dict(row, expression='')
    if path == 'Length' and getattr(obj, 'SSTiedBoard', ''):
        divisor = typed_share(text) if op.get('mode') == 'value' else None
        if divisor is not None:            # ÷3 in a linked cell: the same link, another share of the way (T345)
            if not hasattr(obj, 'SSTieFactor'):
                raise OpError('Pull this end to the face again to give it a share', about=[op['body']])
            factor = float(obj.SSTieFactor or 1.0)
            way = obj.SSTieLength.Value / abs(factor)
            if way / abs(divisor) <= TOL:
                raise OpError('That share is too small to make: the end would barely move', about=[op['body']])
            if (divisor > 0) != (factor > 0):
                # ÷2 to ÷-2: the end goes the other way from the face, still linked (William, 2026-12-18)
                model.turn_tie_round(obj, 1.0 / divisor)
            else:
                obj.SSTieFactor = 1.0 / divisor
            return list(model.bodies())
        # a plain number or an expression of its own: the link breaks, as William's rule says (T345)
        model.break_length_link(obj, obj.Length)
    if op.get('mode') == 'expression':
        from links import _expr_path
        obj.setExpression(_expr_path(obj, path), text)
        model.drop_unreferenced_tape_links(obj, path)
    elif op.get('mode') == 'value':
        unit = op.get('default_unit') or 'mm'    # a bare number is in the model's units (bare-numbers probe)
        if row['kind'] == 'text':
            value = str(op['value'])
        elif row['kind'] == 'bool':
            if text.lower() not in ('true', 'false'): raise OpError('Use true or false', about=[op['body']])
            value = text.lower() == 'true'
        elif row['kind'] == 'enum':
            if text not in row['choices']: raise OpError('Choose a listed value', about=[op['body']])
            value = text
        elif row['kind'] == 'length':
            from length_input import evaluate
            try:
                value = evaluate(text, unit)
            except ValueError as exc:
                raise OpError(str(exc), about=[op['body']]) from None
        else:
            answer = obj.evalExpression(text)
            try:
                if isinstance(answer, bool) or not hasattr(answer, 'Unit'):
                    answer = float(answer)      # True, or anything float() reads, as before the probe
                value = _require_row_kind(from_freecad(answer), row)
            except UnitMismatch:
                raise
            except (ValueError, TypeError, OverflowError):
                raise OpError('Enter a finite value', about=[op['body']])
            typ = obj.getTypeIdOfProperty(path.split('.')[0])
            if 'Integer' in typ:
                if value != int(value): raise OpError('Enter a whole number', about=[op['body']])
                value = int(value)
        if row['expression']:
            if path in ('Constraints.Length', 'Constraints.Width', 'Constraints.Radius', 'Constraints.Diameter'):
                idx = (_radius_constraint(obj) if path == 'Constraints.Radius'
                       else _named_constraint(obj, path.split('.', 1)[1]))
                from links import _expr_path
                if _expr_path(obj, path) == path:
                    obj.setExpression(path, None)
                if idx is not None:
                    obj.setExpression(f'Constraints[{idx}]', None)
            else:
                obj.setExpression(path, None)
        parts = path.split('.')
        if sizing:
            return model.resize_shape(op['body'], obj, path, value)
        if path == 'Constraints.Radius':
            if value < TOL: raise OpError('Enter a radius above zero', about=[op['body']])
            obj.setDatum(_radius_constraint(obj), App.Units.Quantity(f'{value} mm'))
        elif path == 'Constraints.Diameter':
            if value < TOL: raise OpError('Enter a diameter above zero', about=[op['body']])
            obj.setDatum(_named_constraint(obj, 'Diameter'), App.Units.Quantity(f'{value} mm'))
        elif path in ('Constraints.Length', 'Constraints.Width'):
            if value < TOL: raise OpError('Enter a length above zero', about=[op['body']])
            cname = path.split('.', 1)[1]
            obj.setDatum(_named_constraint(obj, cname), App.Units.Quantity(f'{value} mm'))
        elif path == 'Placement.Spin':
            _set_spin(obj, value)
        elif turn:
            turn_board(model, op['body'], obj, path, value)
        elif len(parts) == 1:
            if obj.TypeId == 'PartDesign::Hole' and path == 'ModelThread' and value and not bool(getattr(obj, 'Threaded', False)):
                raise OpError(_hole_thread_refusal(obj, path), about=[op['body']])
            if obj.TypeId == 'Part::Plane' and path in ('Length', 'Width') and value < TOL:
                raise OpError('Enter a length above zero', about=[op['body']])
            if obj.TypeId == 'Part::Extrusion' and path == 'LengthFwd' and value < TOL:
                raise OpError('Enter a size above zero', about=[op['body']])
            if obj.TypeId == 'PartDesign::Fillet' and path == 'Radius' and value < TOL:
                raise OpError('Enter a radius above zero', about=[op['body']])
            if obj.TypeId == 'PartDesign::Chamfer' and path in ('Size', 'Size2') and value < TOL:
                raise OpError('Enter a distance above zero', about=[op['body']])
            if obj.TypeId == 'PartDesign::Chamfer' and path == 'Angle' and not 0.0 < value < 90.0:
                raise OpError('Enter an angle between 0 and 90 degrees', about=[op['body']])
            if path == 'Sunk':
                check_sunk(model, op['body'], value)
            dressup = obj.TypeId in ('PartDesign::Fillet', 'PartDesign::Chamfer')
            held = model.hold_blind_holes(obj.getParentGeoFeatureGroup(), obj) if dressup else []   # H632
            setattr(obj, path, value)
            if path == 'Angle' and obj.TypeId in ('PartDesign::Revolution', 'PartDesign::Groove') and not model.settle_spin(obj):
                raise OpError("FreeCAD couldn't spin it by that angle", about=[op['body']])
            if dressup:
                model.doc.recompute()
                if not obj.isValid() or obj.Shape.isNull() or not obj.Shape.Solids:
                    from common import board_label
                    label = board_label(op['body'])
                    base_obj = obj.Base[0] if getattr(obj, 'Base', None) else None
                    base_edges = list(obj.Base[1]) if getattr(obj, 'Base', None) and len(obj.Base) >= 2 else []
                    if base_obj is not None and base_edges:
                        raise OpError(shape_of_feature(obj).refusal(model, base_obj.Shape, base_edges, label), about=[op['body']])
                    raise OpError(f"FreeCAD couldn't update {obj.Label} on {label}", about=[op['body']])
                from common import board_label
                model.move_blind_holes(held, obj, board_label(op['body']), op['body'])
                obj.Label = shape_of_feature(obj).label
            if (respace := row_answers(obj).typed.get(path)) is not None:
                getattr(model, respace)(obj, value)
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
        raise OpError('Choose value or expression', about=[op['body']])
    if tape is not None:
        model.link_tape(obj, path, op['body'], tape)
    if one_board is not None:
        unique_parts.check_others(model, others)
    return list(model.bodies()) + ([op['body']] if op['body'] not in model.bodies() else [])  # references may update other pieces too
