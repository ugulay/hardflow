# Parametric cuts: a non-destructive cutter remembers how it was drawn
# (`core.cutshape` recipe, stored on the object), so its size, depth, corners,
# rotation or array can be changed at any time from the N-panel and the live
# boolean follows. The panel (ui/panel.HARDFLOW_PT_cuts, ui/widgets) edits the
# properties; every change rebuilds the cutter mesh in place.
import json

import bpy
from bpy.types import Operator, PropertyGroup
from bpy.props import (BoolProperty, EnumProperty, FloatProperty, IntProperty,
                       PointerProperty, StringProperty)

from ..core import boolcheck, boolean, cutshape, geometry

# Set while code (not the user) writes the properties, so one edit rebuilds once.
_syncing = False

_VALUES = ('width', 'height', 'depth', 'corner_radius', 'corner_segments',
           'rotation', 'inset', 'sides', 'array_count', 'array_axis',
           'mirror_axis', 'chamfer')


def _on_edit(self, context):
    if not _syncing:
        apply_edit(self.id_data)


class HARDFLOW_CutParams(PropertyGroup):
    """How a cutter was drawn. `recipe` empty = not a parametric cutter."""
    recipe: StringProperty(options={'HIDDEN'})
    # Fingerprint of the mesh last built, to notice an edit made by hand.
    stamp: StringProperty(options={'HIDDEN'})
    # False when the current values give no buildable shape (mesh left as it was).
    valid: BoolProperty(default=True, options={'HIDDEN'})
    expanded: BoolProperty(name="Show Values", default=False,
                           description="Show this cut's values")
    # The other half's cutter after a non-destructive Slice.
    partner: PointerProperty(type=bpy.types.Object, options={'HIDDEN'})

    width: FloatProperty(name="Width", subtype='DISTANCE', min=1e-5,
                         update=_on_edit)
    height: FloatProperty(name="Height", subtype='DISTANCE', min=1e-5,
                          update=_on_edit)
    depth: FloatProperty(name="Depth", subtype='DISTANCE', min=1e-5,
                         update=_on_edit)
    corner_radius: FloatProperty(
        name="Corner Radius", subtype='DISTANCE', min=0.0, update=_on_edit,
        description="Round the outline's corners (limited to half an edge)")
    corner_segments: IntProperty(name="Corner Segments", default=6, min=1,
                                 max=64, update=_on_edit)
    rotation: FloatProperty(name="Rotation", subtype='ANGLE', update=_on_edit)
    inset: FloatProperty(name="Inset", subtype='DISTANCE', update=_on_edit,
                         description="Shrink (+) or grow (-) the outline")
    sides: IntProperty(name="Sides", default=6, min=1, max=256, update=_on_edit)
    array_count: IntProperty(name="Copies", default=1, min=1, max=64,
                             update=_on_edit)
    array_axis: EnumProperty(
        name="Array", update=_on_edit,
        items=[('X', "X", "Along world X"), ('Y', "Y", "Along world Y"),
               ('Z', "Z", "Along world Z"),
               ('RADIAL', "Radial", "Around the drawing plane's origin")])
    mirror_axis: EnumProperty(
        name="Mirror", update=_on_edit,
        items=[('NONE', "None", "No mirrored copy"), ('X', "X", ""),
               ('Y', "Y", ""), ('Z', "Z", "")])
    chamfer: BoolProperty(name="Bevelled Cutter", update=_on_edit,
                          description="Chamfer the walls the cut leaves")


def is_parametric(obj):
    return (obj is not None and obj.type == 'MESH'
            and bool(obj.hardflow_cut.recipe))


def attach(cutter, recipe):
    """Store `recipe` on a freshly built cutter and seed the editable values."""
    global _syncing
    p = cutter.hardflow_cut
    width, height = cutshape.extents(recipe['outline'])
    values = {
        'width': width, 'height': height, 'depth': recipe['depth'],
        'corner_radius': recipe['corner_radius'],
        'corner_segments': recipe['corner_segments'],
        'rotation': recipe['rotation'], 'inset': recipe['inset'],
        'sides': recipe['sides'], 'array_count': recipe['array_count'],
        'array_axis': recipe['array_axis'],
        'mirror_axis': recipe['mirror_axis'] or 'NONE',
        'chamfer': bool(recipe['chamfer']),
    }
    _syncing = True
    try:
        for key, value in values.items():
            setattr(p, key, value)
    finally:
        _syncing = False
    p.recipe = cutshape.dumps(recipe)
    p.valid = True
    _stamp(cutter)


def cuts_of(obj):
    """[(modifier, cutter)] for the live cuts on `obj`, in stack order."""
    if obj is None or obj.type != 'MESH':
        return []
    return [(m, m.object) for m in obj.modifiers
            if m.type == 'BOOLEAN' and m.name.startswith("HF_Bool")
            and m.object is not None]


def cut_target(obj):
    """The object whose cuts to list: the active one, or -- when a stashed cutter
    is active -- the object it cuts."""
    if is_parametric(obj) and obj.parent is not None and not cuts_of(obj):
        return obj.parent
    return obj


def current_recipe(obj):
    """The recipe a live cutter stands for right now, edited values included."""
    return _current(obj.hardflow_cut)


def pair(a, b):
    """Link the two cutters of a non-destructive Slice so the halves keep
    matching when either is edited."""
    a.hardflow_cut.partner = b
    b.hardflow_cut.partner = a


def can_resegment(params):
    """Does the Sides value do anything for this cut?"""
    recipe = cutshape.loads(params.recipe)
    return recipe is not None and (recipe['shape'] == 'VENT'
                                   or cutshape.can_resegment(recipe))


def _current(params):
    """The stored recipe with the panel's values applied, or None."""
    recipe = cutshape.loads(params.recipe)
    if recipe is None:
        return None
    w, h = cutshape.extents(recipe['outline'])
    recipe['scale'] = (params.width / w if w > 1e-9 else 1.0,
                       params.height / h if h > 1e-9 else 1.0)
    if recipe['shape'] == 'VENT':
        recipe['sides'] = params.sides
    else:
        recipe = cutshape.resegment(recipe, params.sides)
    for key in ('depth', 'corner_radius', 'corner_segments', 'rotation',
                'inset', 'array_count', 'array_axis', 'chamfer'):
        recipe[key] = getattr(params, key)
    recipe['mirror_axis'] = ('' if params.mirror_axis == 'NONE'
                             else params.mirror_axis)
    return recipe


def _stamp(obj):
    obj.hardflow_cut.stamp = json.dumps(boolean.mesh_signature(obj.data))


def hand_edited(obj):
    """Has the mesh changed since it was last built from the recipe (Edit Mode
    work, an applied transform)? Rebuilding would silently discard that, so the
    values are locked until the user asks for it."""
    try:
        n_verts, n_faces, stats = json.loads(obj.hardflow_cut.stamp)
    except (TypeError, ValueError):
        return True
    return not boolcheck.same_signature(
        (n_verts, n_faces, stats), boolean.mesh_signature(obj.data))


def rebuild(obj):
    """Rebuild the cutter mesh from its recipe + values, in place (materials,
    transform and the boolean pointing at it are untouched). Returns False, and
    leaves the mesh alone, when the values give no valid shape."""
    p = obj.hardflow_cut
    recipe = _current(p)
    mesh = None
    if recipe is not None and not obj.data.is_editmode:
        mesh = geometry.build_cutter(recipe, name="hf_cutter_edit")
    p.valid = mesh is not None
    if mesh is None:
        return False
    geometry.restore_mesh(obj, mesh)
    geometry.free_mesh(mesh)
    _stamp(obj)
    return True


def _partner(obj):
    """The Slice partner, only while the link is mutual -- a duplicated cutter
    still points at the original's partner and must not drive it."""
    other = obj.hardflow_cut.partner
    if is_parametric(other) and other.hardflow_cut.partner == obj:
        return other
    return None


def apply_edit(obj, force=False):
    """Rebuild `obj` after a value change and carry the values to its Slice
    partner. A hand-edited mesh is only overwritten with `force`."""
    global _syncing
    if not is_parametric(obj) or (hand_edited(obj) and not force):
        return False
    ok = rebuild(obj)
    other = _partner(obj)
    if other is not None and (force or not hand_edited(other)):
        _syncing = True
        try:
            for key in _VALUES:
                setattr(other.hardflow_cut, key, getattr(obj.hardflow_cut, key))
        finally:
            _syncing = False
        rebuild(other)
    return ok


class HARDFLOW_OT_rebuild_cut(Operator):
    bl_idname = "object.hardflow_rebuild_cut"
    bl_label = "Rebuild From Parameters"
    bl_description = ("Replace the cutter's mesh with the one its cut "
                      "parameters describe, discarding edits made by hand")
    bl_options = {'REGISTER', 'UNDO'}

    # Empty = the active object.
    cutter: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def execute(self, context):
        obj = (bpy.data.objects.get(self.cutter) if self.cutter
               else context.active_object)
        if not is_parametric(obj):
            self.report({'WARNING'}, "Not an editable cut")
            return {'CANCELLED'}
        if not apply_edit(obj, force=True):
            self.report({'WARNING'}, "These values give no valid shape")
            return {'CANCELLED'}
        return {'FINISHED'}
