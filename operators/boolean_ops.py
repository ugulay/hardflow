# Boolean from selected objects: use one already-existing object as the cutter
# against the other selected meshes -- no drawing. The
# active object is the cutter; every other selected mesh is a target. Honours the
# non-destructive preference (leave a live modifier + stash the cutter).
import bpy
from bpy.types import Operator
from bpy.props import EnumProperty

from ..core import boolean, command, geometry
from ..preferences import get_prefs
from . import base


_BOOL_MODES = [
    ('DIFFERENCE', "Difference", "Cut the cutter out of the targets (CUT)"),
    ('UNION', "Union", "Merge the cutter into the targets (MAKE)"),
    ('INTERSECT', "Intersect", "Keep only the overlap"),
    ('SLICE', "Slice", "Split each target in two along the cutter"),
]


class HARDFLOW_OT_boolean(Operator):
    bl_idname = "object.hardflow_boolean"
    bl_label = "Boolean (Selected)"
    bl_description = ("Boolean the selected meshes using the active object as the "
                      "cutter (Difference / Union / Intersect / Slice)")
    bl_options = {'REGISTER', 'UNDO'}

    operation: EnumProperty(name="Operation", items=_BOOL_MODES,
                            default='DIFFERENCE')

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        sel = [o for o in context.selected_objects if o.type == 'MESH']
        return (context.mode == 'OBJECT' and obj is not None
                and obj.type == 'MESH' and len(sel) >= 2)

    def execute(self, context):
        prefs = get_prefs(context)
        solver = prefs.default_solver
        nd = prefs.non_destructive
        cleanup = prefs.cleanup_after_cut
        cutter = context.active_object
        targets = [o for o in context.selected_objects
                   if o.type == 'MESH' and o is not cutter]
        if not targets:
            self.report({'WARNING'}, "Select target meshes plus an active cutter")
            return {'CANCELLED'}

        failures = []
        try:
            if nd:
                self._live(context, targets, cutter, solver)
            else:
                failures = self._apply(context, targets, cutter, solver, cleanup)
        except Exception as ex:  # noqa: BLE001
            self.report({'ERROR'}, "Hardflow Boolean: %s" % ex)
            return {'CANCELLED'}

        if failures:
            self.report({'WARNING'}, "%s (cutter kept)" % failures[0])
        else:
            self.report({'INFO'}, "Boolean %s on %d target(s)"
                        % (self.operation.capitalize(), len(targets)))
        return {'FINISHED'}

    def _apply(self, context, targets, cutter, solver, cleanup):
        """Destructive: cut every target, each one all-or-nothing (a Slice never
        leaves an uncut twin behind). The cutter is the user's own object, so it
        is only consumed when every cut succeeded. Returns the failure messages."""
        failures = []
        for t in targets:
            pairs = [(t, self.operation)]
            other = None
            if self.operation == 'SLICE':
                other = boolean.duplicate_object(context, t)
                pairs = [(t, 'DIFFERENCE'), (other, 'INTERSECT')]
            cuts = [base.BooleanCutCommand(context, ob, cutter, op, solver,
                                           snapshot_name="hf_boolean_%d" % i)
                    for i, (ob, op) in enumerate(pairs)]
            macro = command.MacroCommand(cuts, label="Boolean")
            try:
                macro.execute()
            except RuntimeError as ex:
                failures.append(str(ex))
                if other is not None:
                    mesh = other.data
                    bpy.data.objects.remove(other, do_unlink=True)
                    if mesh.users == 0:
                        bpy.data.meshes.remove(mesh)
            else:
                if cleanup:
                    for ob, _op in pairs:
                        geometry.cleanup_mesh(ob)
            finally:
                for cmd in cuts:
                    cmd.free()
        if not failures:
            bpy.data.objects.remove(cutter, do_unlink=True)
        return failures

    def _live(self, context, targets, cutter, solver):
        """Non-destructive: live modifiers. In a Slice the carved-out piece gets
        its own cutter, parented to it -- sharing one would break its cut as soon
        as it is moved away."""
        for t in targets:
            if self.operation != 'SLICE':
                boolean.add_boolean(t, cutter, self.operation, solver)
                continue
            other = boolean.duplicate_object(context, t)
            twin = boolean.duplicate_object(context, cutter, "_slice_cutter")
            boolean.add_boolean(t, cutter, 'DIFFERENCE', solver)
            boolean.add_boolean(other, twin, 'INTERSECT', solver)
            boolean.stash_cutter(context, twin, other)
        boolean.stash_cutter(context, cutter, targets[0])
