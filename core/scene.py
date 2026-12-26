# Collections Hardflow keeps its generated objects in (cutters, helpers, decals,
# assets, trims). bpy-data only, no bpy.ops.
import bpy


def ensure_collection(context, name, hidden=False):
    """Get / create collection `name` and make sure the CURRENT scene shows it.
    Collections are file-wide: one created while working in another scene exists
    but isn't linked here, and anything put in it would never appear. `hidden`
    hides it in viewport and render when it is first created."""
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
        coll.hide_render = coll.hide_viewport = hidden
    root = context.scene.collection
    if not any(c == coll for c in root.children_recursive):
        root.children.link(coll)
    return coll
