# Hardflow - open-source hard-surface boolean modeling tool.
# Registration orchestration: gathers submodules, registers classes and shortcuts.
import bpy
from bpy.props import PointerProperty

from . import preferences, keymaps, gizmos, translations
from .operators import (draw_cut, cutters, pipe, decals,
                        boolean_ops, assets, push_pull, offset,
                        construction, hardops, edge_tool, presets,
                        trim_editor, mirror, drop, gameready,
                        unwrap, bake, cut_params, surface)
from .ui import (pie, menu, panel, decal_panel, decal_library, asset_panel,
                 trim_panel, shelf)

# Registration order doesn't matter, but keep it tidy:
_classes = (
    preferences.HARDFLOW_Preferences,
    cut_params.HARDFLOW_CutParams,
    cut_params.HARDFLOW_OT_rebuild_cut,
    draw_cut.HARDFLOW_OT_draw,
    boolean_ops.HARDFLOW_OT_boolean,
    pipe.HARDFLOW_OT_pipe,
    pipe.HARDFLOW_OT_cable,
    pipe.HARDFLOW_OT_sweep,
    pipe.HARDFLOW_OT_path_detail,
    surface.HARDFLOW_OT_surface,
    push_pull.HARDFLOW_OT_push_pull,
    offset.HARDFLOW_OT_offset,
    edge_tool.HARDFLOW_OT_edge_bevel,
    edge_tool.HARDFLOW_OT_loop_cut,
    mirror.HARDFLOW_OT_mirror,
    bake.HARDFLOW_OT_make_cage,
    bake.HARDFLOW_OT_bake_highlow,
    unwrap.HARDFLOW_OT_mark_seams,
    unwrap.HARDFLOW_OT_unwrap,
    gameready.HARDFLOW_OT_audit,
    gameready.HARDFLOW_OT_audit_fix,
    presets.HARDFLOW_OT_save_cut_preset,
    presets.HARDFLOW_OT_remove_cut_preset,
    construction.HARDFLOW_OT_add_primitive,
    construction.HARDFLOW_OT_add_guide,
    construction.HARDFLOW_OT_add_grid,
    construction.HARDFLOW_OT_loft,
    hardops.HARDFLOW_OT_edge_weight,
    hardops.HARDFLOW_OT_display_toggle,
    hardops.HARDFLOW_OT_random_color,
    hardops.HARDFLOW_OT_copy_material,
    hardops.HARDFLOW_OT_smart_sharpen,
    hardops.HARDFLOW_OT_sort_modifiers,
    hardops.HARDFLOW_OT_fix_shading,
    hardops.HARDFLOW_OT_panel_line,
    hardops.HARDFLOW_OT_recalc_normals,
    cutters.HARDFLOW_OT_apply_cutters,
    cutters.HARDFLOW_OT_select_cutter,
    cutters.HARDFLOW_OT_remove_cutter,
    cutters.HARDFLOW_OT_extract_cutter,
    cutters.HARDFLOW_OT_cutter_scroll,
    decals.HARDFLOW_OT_place_decal,
    decals.HARDFLOW_OT_select_decal,
    decals.HARDFLOW_OT_remove_decal,
    decals.HARDFLOW_OT_bake_decal,
    decals.HARDFLOW_OT_load_decal_image,
    decals.HARDFLOW_OT_load_height_map,
    decals.HARDFLOW_OT_library_place,
    decals.HARDFLOW_OT_load_trim_sheet,
    decals.HARDFLOW_OT_atlas_decals,
    decals.HARDFLOW_OT_match_decal,
    decals.HARDFLOW_OT_retrim_decal,
    decals.HARDFLOW_OT_conform_decal,
    decals.HARDFLOW_OT_transfer_decal,
    decals.HARDFLOW_OT_create_decal,
    decals.HARDFLOW_OT_library_rename,
    decals.HARDFLOW_OT_library_delete,
    trim_editor.HARDFLOW_TrimRegion,
    trim_editor.HARDFLOW_TrimSheet,
    trim_editor.HARDFLOW_OT_trim_editor,
    trim_editor.HARDFLOW_OT_load_trim_image,
    trim_editor.HARDFLOW_OT_trim_chroma_key,
    trim_editor.HARDFLOW_OT_trim_region_add,
    trim_editor.HARDFLOW_OT_trim_region_remove,
    trim_editor.HARDFLOW_OT_trim_grid_regions,
    trim_editor.HARDFLOW_OT_place_trim_region,
    trim_editor.HARDFLOW_OT_retrim_region,
    assets.HARDFLOW_OT_place_asset,
    assets.HARDFLOW_OT_load_asset,
    assets.HARDFLOW_OT_asset_library_place,
    assets.HARDFLOW_OT_material_insert,
    assets.HARDFLOW_OT_export_asset,
    assets.HARDFLOW_OT_mark_asset,
    pie.HARDFLOW_MT_pie,
    pie.HARDFLOW_MT_pie_boolean,
    pie.HARDFLOW_MT_pie_build,
    pie.HARDFLOW_MT_pie_edit,
    pie.HARDFLOW_MT_pie_curves,
    menu.HARDFLOW_MT_menu,
    menu.HARDFLOW_MT_menu_boolean,
    menu.HARDFLOW_MT_menu_build,
    menu.HARDFLOW_MT_menu_edit,
    menu.HARDFLOW_MT_menu_curves,
    menu.HARDFLOW_MT_menu_display,
    menu.HARDFLOW_MT_menu_decals,
    menu.HARDFLOW_MT_menu_assets,
    menu.HARDFLOW_MT_cut_presets,
    menu.HARDFLOW_MT_cut_presets_remove,
    menu.HARDFLOW_MT_context,
    # Panels, grouped by the sidebar tab they live in. A sub-panel's parent
    # must already be registered, so every parent precedes its children.
    # --- tab "Hardflow": model it ---
    panel.HARDFLOW_PT_tools,
    panel.HARDFLOW_PT_cuts,
    panel.HARDFLOW_PT_build,
    panel.HARDFLOW_PT_edit,
    panel.HARDFLOW_PT_curves,
    panel.HARDFLOW_PT_settings,
    panel.HARDFLOW_PT_snap,
    panel.HARDFLOW_PT_cutter_options,
    panel.HARDFLOW_PT_gizmos,
    panel.HARDFLOW_PT_help,
    # --- tab "HF Detail": dress it ---
    decal_panel.HARDFLOW_PT_decals,
    decal_library.HARDFLOW_PT_decal_library,
    trim_panel.HARDFLOW_PT_trim,
    asset_panel.HARDFLOW_PT_assets,
    asset_panel.HARDFLOW_PT_asset_library,
    # --- tab "HF Output": finish it ---
    panel.HARDFLOW_PT_gameready,
    panel.HARDFLOW_PT_cutters,
    panel.HARDFLOW_PT_modifiers,
    panel.HARDFLOW_PT_display,
    # Viewport Asset Shelf: the operator first, so the shelf's
    # bl_activate_operator resolves to something that exists.
    shelf.HARDFLOW_OT_shelf_place,
    shelf.HARDFLOW_AST_library,
    # Drag-and-drop handlers last: each names an import operator by idname, so
    # the operators it points at must already be registered.
    drop.HARDFLOW_FH_decal_image,
    drop.HARDFLOW_FH_asset_blend,
)

def register():
    translations.register()   # UI localization catalog (tr_TR); before the UI
    for cls in _classes:
        bpy.utils.register_class(cls)
    # Trim-sheet region data lives on the Image datablock (travels with the
    # sheet, saves with the .blend); the scene points at the active sheet. The
    # TrimSheet/TrimRegion groups are registered above, so the pointers resolve.
    bpy.types.Image.hardflow_trim = PointerProperty(
        type=trim_editor.HARDFLOW_TrimSheet)
    bpy.types.Scene.hardflow_trim_image = PointerProperty(type=bpy.types.Image)
    # How a non-destructive cutter was drawn, so the cut stays editable.
    bpy.types.Object.hardflow_cut = PointerProperty(
        type=cut_params.HARDFLOW_CutParams)
    panel.register()       # the persistent Boolean draw-mode Scene property
    decal_library.register()
    menu.register()        # header dropdown (after the menu classes exist)
    keymaps.register_keymaps()
    # Point Blender's asset system at the bundled library so the Asset Shelf
    # and the Asset Browser can see the shipped content (preference-gated).
    if preferences.get_prefs().use_asset_library:
        preferences.register_asset_library()
    # Gizmos last + guarded: gizmo/Workspace-Tool registration can raise in
    # headless or edge contexts, and that must not strand the rest of the add-on
    # half-registered (menus/keymaps already wired up above).
    try:
        gizmos.register()  # gizmo groups + Workspace Tools + scene settings
    except Exception as ex:  # noqa: BLE001
        print("Hardflow: gizmo registration skipped (%s)" % ex)


def unregister():
    preferences.unregister_asset_library()
    keymaps.unregister_keymaps()
    menu.unregister()
    decal_library.unregister()
    panel.unregister()
    gizmos.unregister()
    translations.unregister()
    if hasattr(bpy.types.Object, "hardflow_cut"):
        del bpy.types.Object.hardflow_cut
    if hasattr(bpy.types.Scene, "hardflow_trim_image"):
        del bpy.types.Scene.hardflow_trim_image
    if hasattr(bpy.types.Image, "hardflow_trim"):
        del bpy.types.Image.hardflow_trim
    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
