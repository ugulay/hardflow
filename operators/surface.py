# Freeform surfaces from curves: loft through sections, fill a four-sided
# boundary, or sweep a profile along two rails. All the shape math is pure
# (core/surface.py); this reads the selected curves and links the result.
import bpy
from bpy.types import Operator
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty
from mathutils import Matrix, Vector

from ..core import geometry, surface, transform

_METHODS = [
    ('AUTO', "Auto", "Patch when four curves close a loop, otherwise Loft"),
    ('LOFT', "Loft", "Skin through all the selected curves, in spatial order"),
    ('PATCH', "Patch", "Fill four curves that meet at their ends"),
    ('RAILS', "Two Rails", "Sweep the ACTIVE curve along the other two"),
]


def _edge_chains(mesh, matrix):
    """World-space poly-lines of a wire mesh, as (points, closed) pairs."""
    out = []
    for chain in transform.order_edge_paths(
            [tuple(e.vertices) for e in mesh.edges]):
        closed = len(chain) > 3 and chain[0] == chain[-1]
        if closed:
            chain = chain[:-1]
        out.append(([tuple(matrix @ mesh.vertices[i].co) for i in chain], closed))
    return out


def curve_paths(context, obj):
    """The poly-lines an object contributes: every spline of a curve (its bevel
    ignored -- only the centre line matters) or every edge chain of a mesh
    without faces. [] for anything else."""
    if obj.type == 'MESH':
        if obj.data.polygons:
            return []
        return _edge_chains(obj.data, obj.matrix_world)
    if obj.type != 'CURVE':
        return []
    # Evaluate a bare copy: bevel / extrude / 2D fill would turn the line into a
    # tube or a face.
    data = obj.data.copy()
    data.dimensions = '3D'
    data.bevel_mode = 'ROUND'
    data.bevel_depth = data.extrude = data.offset = 0.0
    data.bevel_object = None
    temp = bpy.data.objects.new("hf_curve_probe", data)
    context.scene.collection.objects.link(temp)
    try:
        ev = temp.evaluated_get(context.evaluated_depsgraph_get())
        mesh = ev.to_mesh()
        try:
            return _edge_chains(mesh, obj.matrix_world) if mesh else []
        finally:
            ev.to_mesh_clear()
    finally:
        bpy.data.objects.remove(temp, do_unlink=True)
        bpy.data.curves.remove(data)


class HARDFLOW_OT_surface(Operator):
    bl_idname = "object.hardflow_surface"
    bl_label = "Surface From Curves"
    bl_description = ("Build a smooth quad surface from the selected curves: "
                      "loft through sections, fill a four-sided boundary, or "
                      "sweep the active curve along two rails")
    bl_options = {'REGISTER', 'UNDO'}

    method: EnumProperty(name="Method", items=_METHODS, default='AUTO')
    spans: IntProperty(name="Along Curves", default=24, min=1, max=512,
                       description="Faces along each curve")
    steps: IntProperty(name="Between Curves", default=8, min=1, max=512,
                       description="Faces between two sections (Loft), or along "
                                   "the other direction (Patch, Two Rails)")
    smooth: BoolProperty(name="Smooth Loft", default=True,
                         description="Curve the surface through the sections "
                                     "instead of running straight between them")
    flip: BoolProperty(name="Flip", default=False,
                       description="Turn the surface over")
    thickness: FloatProperty(name="Thickness", subtype='DISTANCE', default=0.0,
                             min=0.0, soft_max=1.0,
                             description="Solidify the sheet (live modifier) so "
                                         "it can be cut; 0 leaves it open")

    @classmethod
    def poll(cls, context):
        return (context.mode == 'OBJECT'
                and any(o.type in {'CURVE', 'MESH'}
                        for o in context.selected_objects))

    def _rows(self, context):
        """(grid rows, wraps around) or raise ValueError with the reason."""
        paths = [(o, p) for o in context.selected_objects
                 for p in curve_paths(context, o)]
        lines = [pts for _o, (pts, closed) in paths if not closed]
        if self.method in {'AUTO', 'PATCH'} and len(paths) == len(lines) == 4:
            size = max(max(p[i] for c in lines for p in c)
                       - min(p[i] for c in lines for p in c) for i in range(3))
            sides = surface.boundary_loop(lines, tol=size * 0.01)
            if sides is not None:
                return surface.coons_patch(*sides, spans_u=self.spans,
                                           spans_v=self.steps), False
        if self.method == 'PATCH':
            raise ValueError("Patch needs four open curves whose ends meet")
        if self.method == 'RAILS':
            active = context.active_object
            profile = [pts for o, (pts, c) in paths if o == active and not c]
            rails = [pts for o, (pts, c) in paths if o != active and not c]
            if len(profile) != 1 or len(rails) != 2:
                raise ValueError("Two Rails needs three open curves: two rails, "
                                 "then the profile as the active one")
            rows = surface.birail_grid(profile[0], *rails, spans=self.spans,
                                       steps=self.steps)
            if rows is None:
                raise ValueError("The profile must span the gap between the rails")
            return rows, False
        if len(paths) < 2:
            raise ValueError("Select two or more curves (or edge-only meshes)")
        closed = not lines
        if lines and len(lines) != len(paths):
            raise ValueError("Loft can't mix open and closed curves")
        sections = [pts for _o, (pts, _c) in paths]
        sections = [sections[i] for i in surface.order_sections(sections)]
        return surface.loft_grid(sections, self.spans, self.steps, self.smooth,
                                 closed), closed

    def execute(self, context):
        try:
            rows, wrap = self._rows(context)
            if not rows:
                raise ValueError("These curves give no surface")
        except ValueError as ex:
            self.report({'WARNING'}, str(ex))
            return {'CANCELLED'}
        # Object origin at the middle of the surface, not at the world origin.
        count = sum(len(r) for r in rows)
        centre = sum((Vector(p) for r in rows for p in r), Vector()) / count
        mesh = geometry.build_surface(
            [[Vector(p) - centre for p in r] for r in rows], wrap=wrap,
            flip=self.flip)
        if mesh is None:
            self.report({'WARNING'}, "These curves give no surface")
            return {'CANCELLED'}
        obj = bpy.data.objects.new("Hardflow_Surface", mesh)
        obj.matrix_world = Matrix.Translation(centre)
        context.collection.objects.link(obj)
        if self.thickness > 0.0:
            mod = obj.modifiers.new("HF_Thickness", 'SOLIDIFY')
            mod.thickness = self.thickness
            mod.use_even_offset = True
        for o in list(context.selected_objects):
            o.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj
        return {'FINISHED'}

    def draw(self, context):
        col = self.layout.column()
        col.use_property_split = True
        for name in ("method", "spans", "steps"):
            col.prop(self, name)
        if self.method in {'AUTO', 'LOFT'}:
            col.prop(self, "smooth")
        col.prop(self, "thickness")
        col.prop(self, "flip")
