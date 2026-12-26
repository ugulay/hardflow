# Keymap registration + rebind UI for preferences.
#
# Defaults: pie menu = Alt+Q, direct cut = Ctrl+Shift+D,
# polygon knife = Ctrl+Shift+X, mirror = Alt+X.
# The user can change these from the standard Blender keymap editor in
# Edit > Preferences > Add-ons > Hardflow; changes are written to the user
# keyconfig and persist across sessions.
import bpy
import rna_keymap_ui

# (km, kmi) pairs -- populated in register, used in draw.
addon_keymaps = []

# Shortcuts owned by this addon: (idname, {property: value}). The properties tell
# two shortcuts of the same operator apart.
_OWNED = (
    ('wm.call_menu_pie', {'name': 'HARDFLOW_MT_pie'}),
    ('mesh.hardflow_draw', {'mode': 'CUT'}),
    ('mesh.hardflow_draw', {'mode': 'KNIFE'}),
    ('object.hardflow_mirror', {}),
)


def register_keymaps():
    wm = bpy.context.window_manager
    kc = wm.keyconfigs.addon
    if not kc:
        return
    from .operators import draw_cut, mirror
    from .ui import pie

    km = kc.keymaps.new(name='3D View', space_type='VIEW_3D')

    # Pie menu -> Alt+Q  (Alt+D conflicts with Duplicate Linked in Object Mode)
    kmi = km.keymap_items.new('wm.call_menu_pie', 'Q', 'PRESS', alt=True)
    kmi.properties.name = pie.HARDFLOW_MT_pie.__name__
    addon_keymaps.append((km, kmi))

    # Direct cut -> Ctrl+Shift+D
    kmi = km.keymap_items.new(
        draw_cut.HARDFLOW_OT_draw.bl_idname, 'D', 'PRESS', ctrl=True, shift=True)
    addon_keymaps.append((km, kmi))

    # Polygon knife -> Ctrl+Shift+X: the Draw tool, started with a polygon on
    # the Knife operation; Tab goes on to the others.
    kmi = km.keymap_items.new(
        draw_cut.HARDFLOW_OT_draw.bl_idname, 'X', 'PRESS', ctrl=True, shift=True)
    kmi.properties.shape = 'POLY'
    kmi.properties.mode = 'KNIFE'
    addon_keymaps.append((km, kmi))

    # Mirror -> Alt+X, the shortcut a HardOps user already has in their fingers.
    # Object Mode only (the operator polls for it), and Blender itself binds
    # nothing to Alt+X in the 3D View.
    kmi = km.keymap_items.new(
        mirror.HARDFLOW_OT_mirror.bl_idname, 'X', 'PRESS', alt=True)
    addon_keymaps.append((km, kmi))


def unregister_keymaps():
    for km, kmi in addon_keymaps:
        try:
            km.keymap_items.remove(kmi)
        except RuntimeError:
            pass
    addon_keymaps.clear()


def _find_user_kmi(km, idname, props):
    """Find the relevant keymap item in the user keyconfig (rebinds are written
    here; the addon keyconfig is a read-only layer)."""
    for kmi in km.keymap_items:
        if kmi.idname != idname:
            continue
        if all(getattr(kmi.properties, key, None) == value
               for key, value in props.items()):
            return kmi
    return None


def draw_keymap_prefs(layout, context):
    """Draw the shortcuts in preferences with the standard Blender keymap widget."""
    kc = context.window_manager.keyconfigs.user
    km = kc.keymaps.get('3D View')
    if km is None:
        layout.label(text="Shortcuts could not load (no keyconfig)", icon='ERROR')
        return
    for idname, props in _OWNED:
        kmi = _find_user_kmi(km, idname, props)
        if kmi is None:
            continue
        layout.context_pointer_set("keymap", km)
        rna_keymap_ui.draw_kmi([], kc, km, kmi, layout, 0)
