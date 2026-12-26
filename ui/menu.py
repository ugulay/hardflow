# 3D-View header dropdown: a classic "Hardflow" menu next to View/Select/Add.
#
# Complements the Alt+Q pie (ui/pie.py): the pie is fast for the modeling tools;
# this dropdown is the discoverable, keyboard-free home for EVERY tool -- it adds
# the Decals and Assets categories the pie has no room for. Both are thin: they
# only fire operators that already exist.
#
# The categories are data-driven (see the *_ITEMS tables) so adding a tool is a
# one-line edit; each submenu just renders its table.
import bpy
from bpy.types import Menu

from ..core import decal, presets as preset_core
from ..operators import cut_params, presets


# Each item is (operator_idname, label, icon, {properties}); None = separator.
# Lead with the hero (Cut), then the other operations, then the Polyline and
# shape variants, then the selected-object boolean + finalize.
_BOOLEAN_ITEMS = (
    ("mesh.hardflow_draw", "Cut", 'MOD_BOOLEAN', {'mode': 'CUT'}),
    ("mesh.hardflow_draw", "Slice", 'MOD_EDGESPLIT', {'mode': 'SLICE'}),
    ("mesh.hardflow_draw", "Make (Union)", 'MESH_PLANE', {'mode': 'MAKE'}),
    ("mesh.hardflow_draw", "Join (Add Solid)", 'MESH_CUBE', {'mode': 'JOIN'}),
    ("mesh.hardflow_draw", "Intersect", 'MOD_BOOLEAN', {'mode': 'INTERSECT'}),
    ("mesh.hardflow_draw", "Knife (Score)", 'MOD_LINEART', {'mode': 'KNIFE'}),
    None,
    ("mesh.hardflow_draw", "Polyline Trim", 'IPO_LINEAR', {'shape': 'POLY', 'mode': 'CUT'}),
    ("mesh.hardflow_draw", "Polyline Add", 'IPO_LINEAR', {'shape': 'POLY', 'mode': 'MAKE'}),
    None,
    ("mesh.hardflow_draw", "Circle Cut", 'MESH_CIRCLE', {'shape': 'CIRCLE', 'mode': 'CUT'}),
    ("mesh.hardflow_draw", "N-gon Cut", 'MESH_CYLINDER', {'shape': 'NGON', 'mode': 'CUT'}),
    ("mesh.hardflow_draw", "Slot Cut", 'MESH_CAPSULE', {'shape': 'SLOT', 'mode': 'CUT'}),
    ("mesh.hardflow_draw", "Star Cut", 'SOLO_ON', {'shape': 'STAR', 'mode': 'CUT'}),
    ("mesh.hardflow_draw", "Arc Cut", 'MOD_SIMPLEDEFORM', {'shape': 'ARC', 'mode': 'CUT'}),
    ("mesh.hardflow_draw", "Vent Cut", 'ALIGN_JUSTIFY', {'shape': 'VENT', 'mode': 'CUT'}),
    None,
    ("object.hardflow_boolean", "Boolean (Selected)", 'MOD_BOOLEAN', {}),
    ("object.hardflow_apply_cutters", "Apply Cutters", 'CHECKMARK', {}),
)

# Build = create geometry: primitives, sketch faces, construction helpers.
_BUILD_ITEMS = (
    ("object.hardflow_add_primitive", "Cube", 'MESH_CUBE', {'kind': 'CUBE'}),
    ("object.hardflow_add_primitive", "Plane", 'MESH_PLANE', {'kind': 'PLANE'}),
    ("object.hardflow_add_primitive", "Cylinder", 'MESH_CYLINDER',
     {'kind': 'CYLINDER'}),
    ("object.hardflow_add_primitive", "Cone", 'CONE', {'kind': 'CONE'}),
    ("object.hardflow_add_primitive", "Sphere", 'MESH_UVSPHERE',
     {'kind': 'SPHERE'}),
    ("object.hardflow_add_primitive", "Tube", 'MESH_CYLINDER', {'kind': 'TUBE'}),
    None,
    ("mesh.hardflow_draw", "Rectangle", 'MESH_PLANE', {'shape': 'BOX', 'mode': 'FACE'}),
    ("mesh.hardflow_draw", "Polygon", 'MESH_DATA', {'shape': 'POLY', 'mode': 'FACE'}),
    ("mesh.hardflow_draw", "Circle", 'MESH_CIRCLE', {'shape': 'CIRCLE', 'mode': 'FACE'}),
    ("mesh.hardflow_draw", "N-gon", 'MESH_CYLINDER', {'shape': 'NGON', 'mode': 'FACE'}),
    None,
    ("object.hardflow_add_grid", "Construction Grid", 'MESH_GRID', {}),
    ("object.hardflow_add_guide", "Guide Line", 'IPO_LINEAR', {}),
    ("object.hardflow_loft", "Loft / Bridge", 'MOD_SIMPLEDEFORM', {}),
)

# Edit = direct-modeling tools that reshape existing geometry.
_EDIT_ITEMS = (
    ("mesh.hardflow_push_pull", "Push/Pull", 'EMPTY_SINGLE_ARROW', {}),
    ("mesh.hardflow_offset", "Offset", 'MOD_SOLIDIFY', {}),
    None,
    ("mesh.hardflow_edge_bevel", "Edge Bevel", 'MOD_BEVEL', {}),
    ("mesh.hardflow_loop_cut", "Loop Cut", 'MOD_MULTIRES', {}),
    ("mesh.hardflow_panel_line", "Panel Line (Edit)", 'MOD_SCREW', {}),
    ("mesh.hardflow_extract_cutter", "Extract Cutter (Edit)", 'MOD_BOOLEAN', {}),
    None,
    ("object.hardflow_mirror", "Mirror (Alt+X)", 'MOD_MIRROR', {}),
    ("mesh.hardflow_unwrap", "Hard-Surface Unwrap", 'UV', {}),
    ("mesh.hardflow_mark_seams", "Mark Cut Seams", 'UV_DATA', {}),
    ("object.hardflow_smart_sharpen", "Smart Sharpen", 'MOD_BEVEL', {}),
    ("object.hardflow_fix_shading", "Fix Boolean Shading", 'NODE_MATERIAL', {}),
    ("object.hardflow_sort_modifiers", "Sort Modifier Stack", 'SORTSIZE', {}),
)

_DISPLAY_ITEMS = (
    ("object.hardflow_display_toggle", "Wireframe", 'SHADING_WIRE',
     {'mode': 'WIRE'}),
    ("object.hardflow_display_toggle", "Sharp Edges", 'SNAP_EDGE',
     {'mode': 'SHARP'}),
    ("object.hardflow_display_toggle", "Cutters", 'MOD_BOOLEAN',
     {'mode': 'CUTTERS'}),
    ("object.hardflow_cutter_scroll", "Cutter Scroll", 'LOOP_FORWARDS', {}),
    None,
    ("object.hardflow_random_color", "Random Colors", 'COLOR', {}),
    ("object.hardflow_copy_material", "Copy Material", 'MATERIAL', {}),
    ("mesh.hardflow_edge_weight", "Edge Weight (Edit)", 'MOD_BEVEL', {}),
    None,
    ("object.hardflow_recalc_normals", "Recalculate Normals", 'NORMALS_FACE', {}),
)

_CURVE_ITEMS = (
    ("mesh.hardflow_pipe", "Pipe", 'MOD_SCREW', {}),
    ("mesh.hardflow_cable", "Cable / Rope", 'FORCE_CURVE', {}),
    ("mesh.hardflow_sweep", "Sweep (Follow Me)", 'MOD_SIMPLEDEFORM', {}),
    ("object.hardflow_path_detail", "Detail Along Path", 'MOD_ARRAY', {}),
    None,
    ("object.hardflow_surface", "Surface From Curves", 'SURFACE_DATA', {}),
    ("object.hardflow_surface", "Surface: Two Rails", 'SURFACE_NCURVE',
     {'method': 'RAILS'}),
)

_ASSET_ITEMS = (
    ("object.hardflow_load_asset", "Place INSERT...", 'IMPORT', {}),
    ("object.hardflow_material_insert", "Material INSERT...", 'MATERIAL', {}),
    None,
    ("object.hardflow_mark_asset", "Mark as Asset", 'OBJECT_DATA', {}),
    ("object.hardflow_export_asset", "Export INSERT...", 'EXPORT', {}),
)


def _render(layout, items):
    """Render an item table into a menu/column layout."""
    for entry in items:
        if entry is None:
            layout.separator()
            continue
        idname, text, icon, props = entry
        op = layout.operator(idname, text=text, icon=icon)
        for key, val in props.items():
            setattr(op, key, val)


class HARDFLOW_MT_menu_boolean(Menu):
    bl_label = "Boolean"

    def draw(self, context):
        _render(self.layout, _BOOLEAN_ITEMS)
        self.layout.menu("HARDFLOW_MT_cut_presets", icon='PRESET')


class HARDFLOW_MT_cut_presets(Menu):
    """Ready-made cuts: pick one, then click where it goes. They follow the
    panel's operation (Cut, Make, ...)."""
    bl_label = "Cut Presets"

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'
        mode = getattr(context.scene, "hardflow_draw_mode", 'CUT')

        def entry(preset_id, label, translate=True):
            op = layout.operator("mesh.hardflow_draw", text=label,
                                 translate=translate)
            op.preset = preset_id
            op.mode = mode

        for preset_id, label, _recipe in preset_core.BUILTIN:
            entry(preset_id, label)
        layout.separator()
        mine = presets.user_presets()
        for name in sorted(mine):
            entry(presets.USER + name, name, translate=False)
        if mine:
            layout.menu("HARDFLOW_MT_cut_presets_remove", icon='X')
        else:
            layout.label(text="Save your own from a live cut", icon='INFO')


class HARDFLOW_MT_cut_presets_remove(Menu):
    bl_label = "Remove Preset"

    def draw(self, _context):
        layout = self.layout
        layout.operator_context = 'INVOKE_DEFAULT'
        for name in sorted(presets.user_presets()):
            layout.operator("object.hardflow_remove_cut_preset", text=name,
                            translate=False).name = name


# Right-click: at most a handful of tools, and only ones that fit the selection.
_CONTEXT_EDGES = (
    ("mesh.hardflow_panel_line", "Panel Line", 'MOD_SCREW', {}),
    ("mesh.hardflow_edge_weight", "Edge Weight", 'MOD_BEVEL', {}),
    ("mesh.hardflow_draw", "Draw on These Edges", 'GREASEPENCIL', {}),
)
_CONTEXT_FACES = (
    ("mesh.hardflow_push_pull", "Push/Pull", 'EMPTY_SINGLE_ARROW', {}),
    ("mesh.hardflow_offset", "Offset", 'MOD_SOLIDIFY', {}),
    ("mesh.hardflow_extract_cutter", "Extract Cutter", 'MOD_BOOLEAN', {}),
    ("mesh.hardflow_panel_line", "Panel Line", 'MOD_SCREW', {}),
)
_CONTEXT_CURVE = (
    ("object.hardflow_surface", "Surface From Curves", 'SURFACE_DATA', {}),
    ("object.hardflow_path_detail", "Detail Along Path", 'MOD_ARRAY', {}),
)
_CONTEXT_MESH = (
    ("mesh.hardflow_push_pull", "Push/Pull", 'EMPTY_SINGLE_ARROW', {}),
    ("mesh.hardflow_edge_bevel", "Edge Bevel", 'MOD_BEVEL', {}),
    ("object.hardflow_mirror", "Mirror", 'MOD_MIRROR', {}),
    ("object.hardflow_smart_sharpen", "Smart Sharpen", 'MOD_BEVEL', {}),
)


class HARDFLOW_MT_context(Menu):
    bl_label = "Hardflow"

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj is not None and obj.type in {'MESH', 'CURVE'}

    def draw(self, context):
        layout = self.layout
        layout.operator_context = 'INVOKE_REGION_WIN'
        obj = context.active_object
        if context.mode == 'EDIT_MESH':
            faces = context.tool_settings.mesh_select_mode[2]
            _render(layout, _CONTEXT_FACES if faces else _CONTEXT_EDGES)
        elif obj.type == 'CURVE':
            _render(layout, _CONTEXT_CURVE)
        else:
            op = layout.operator("mesh.hardflow_draw", text="Draw / Cut",
                                 icon='GREASEPENCIL')
            op.mode = getattr(context.scene, "hardflow_draw_mode", 'CUT')
            layout.menu("HARDFLOW_MT_cut_presets", icon='PRESET')
            if sum(o.type == 'MESH' for o in context.selected_objects) >= 2:
                layout.operator("object.hardflow_boolean",
                                text="Boolean (Selected)", icon='MOD_BOOLEAN')
            _render(layout, _CONTEXT_MESH)
            if cut_params.cuts_of(obj):
                layout.operator("object.hardflow_apply_cutters",
                                text="Apply Cutters", icon='CHECKMARK')


class HARDFLOW_MT_menu_build(Menu):
    bl_label = "Build"

    def draw(self, context):
        _render(self.layout, _BUILD_ITEMS)


class HARDFLOW_MT_menu_edit(Menu):
    bl_label = "Edit"

    def draw(self, context):
        _render(self.layout, _EDIT_ITEMS)


class HARDFLOW_MT_menu_curves(Menu):
    bl_label = "Curves"

    def draw(self, context):
        _render(self.layout, _CURVE_ITEMS)


class HARDFLOW_MT_menu_display(Menu):
    bl_label = "Display & Mesh"

    def draw(self, context):
        _render(self.layout, _DISPLAY_ITEMS)


class HARDFLOW_MT_menu_decals(Menu):
    bl_label = "Decals"

    def draw(self, context):
        layout = self.layout
        for type_id, label, _desc in decal.DECAL_TYPES:
            layout.operator("object.hardflow_place_decal",
                            text=label, icon='TEXTURE').decal_type = type_id
        layout.separator()
        layout.operator("object.hardflow_load_decal_image",
                        text="Place Image...", icon='IMAGE_DATA')
        layout.operator("object.hardflow_load_trim_sheet",
                        text="Load Trim Sheet...", icon='UV_DATA')
        layout.operator("object.hardflow_load_trim_image",
                        text="Trim Sheet Editor...", icon='UV_DATA')
        layout.separator()
        layout.operator("object.hardflow_create_decal",
                        text="Create from High-poly", icon='RENDER_STILL')
        layout.operator("object.hardflow_match_decal",
                        text="Match to Surface", icon='NODE_MATERIAL')
        layout.operator("object.hardflow_conform_decal",
                        text="Auto-cut to Surface", icon='MOD_SHRINKWRAP')
        layout.operator("object.hardflow_transfer_decal",
                        text="Transfer to Surface", icon='EXPORT')
        layout.operator("object.hardflow_atlas_decals",
                        text="Atlas Decals", icon='IMGDISPLAY')


class HARDFLOW_MT_menu_assets(Menu):
    bl_label = "Assets"

    def draw(self, context):
        _render(self.layout, _ASSET_ITEMS)


class HARDFLOW_MT_menu(Menu):
    bl_label = "Hardflow"

    def draw(self, context):
        layout = self.layout
        # Same category order as the pie + the N-panel: learn it once.
        layout.menu("HARDFLOW_MT_menu_boolean", icon='MOD_BOOLEAN')
        layout.menu("HARDFLOW_MT_menu_build", icon='MESH_GRID')
        layout.menu("HARDFLOW_MT_menu_edit", icon='TOOL_SETTINGS')
        layout.menu("HARDFLOW_MT_menu_curves", icon='MOD_SCREW')
        layout.menu("HARDFLOW_MT_menu_display", icon='OVERLAY')
        layout.separator()
        layout.menu("HARDFLOW_MT_menu_decals", icon='TEXTURE')
        layout.menu("HARDFLOW_MT_menu_assets", icon='FILE_BLEND')
        layout.separator()
        layout.operator("wm.call_menu_pie", text="Pie Menu",
                        icon='COLLAPSEMENU').name = "HARDFLOW_MT_pie"


def _draw_header(self, context):
    """Inject the top-level menu into the 3D-View header menu bar."""
    self.layout.menu("HARDFLOW_MT_menu")


def _draw_context(self, context):
    """One Hardflow entry at the end of the viewport's right-click menus."""
    if HARDFLOW_MT_context.poll(context):
        self.layout.separator()
        self.layout.menu("HARDFLOW_MT_context", icon='MOD_BOOLEAN')


_CONTEXT_MENUS = ("VIEW3D_MT_object_context_menu",
                  "VIEW3D_MT_edit_mesh_context_menu")


def register():
    bpy.types.VIEW3D_MT_editor_menus.append(_draw_header)
    for name in _CONTEXT_MENUS:
        getattr(bpy.types, name).append(_draw_context)


def unregister():
    bpy.types.VIEW3D_MT_editor_menus.remove(_draw_header)
    for name in _CONTEXT_MENUS:
        getattr(bpy.types, name).remove(_draw_context)
