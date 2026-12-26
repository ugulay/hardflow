# Pieces of interface shown in more than one place (panel, tool header).
from .. import preferences
from ..operators import cut_params


def live_toggle(layout, context, icons_only=False):
    """Live | Permanent: does the next cut stay editable, or is it applied? One
    preference drawn as the two choices it is."""
    prefs = preferences.get_prefs(context)
    if not preferences.is_real_prefs(prefs):
        return
    row = layout.row(align=True)
    row.prop(prefs, "non_destructive", toggle=True, icon='MODIFIER',
             text="" if icons_only else "Live")
    row.prop(prefs, "non_destructive", toggle=True, icon='CHECKMARK',
             text="" if icons_only else "Permanent", invert_checkbox=True)


def cut_values(layout, cutter):
    """The editable values of a live cut (operators/cut_params.py)."""
    p = cutter.hardflow_cut
    edited = cut_params.hand_edited(cutter)
    if edited:
        layout.label(text="Cutter mesh was edited by hand", icon='INFO')
        layout.operator("object.hardflow_rebuild_cut",
                        icon='FILE_REFRESH').cutter = cutter.name
    elif not p.valid:
        layout.label(text="Not a valid shape", icon='ERROR')
    col = layout.column()
    col.use_property_split = True
    col.use_property_decorate = False
    col.enabled = not edited
    sub = col.column(align=True)
    sub.prop(p, "width")
    sub.prop(p, "height")
    sub.prop(p, "depth")
    sub = col.column(align=True)
    sub.prop(p, "corner_radius")
    if p.corner_radius > 0.0:
        sub.prop(p, "corner_segments")
    sub = col.column(align=True)
    sub.prop(p, "rotation")
    sub.prop(p, "inset")
    if cut_params.can_resegment(p):
        sub.prop(p, "sides")
    sub = col.column(align=True)
    sub.prop(p, "array_count")
    if p.array_count > 1:
        sub.prop(p, "array_axis")
    sub.prop(p, "mirror_axis")
    col.prop(p, "chamfer")
    layout.operator("object.hardflow_save_cut_preset",
                    icon='ADD').cutter = cutter.name
