# Cut presets (core/presets.py) on the Blender side: the built-in list plus the
# user's own, kept in one JSON file, and the operators that save and remove them.
# Placing one is the Draw tool's job (`mesh.hardflow_draw` with `preset` set).
import os

import bpy
from bpy.props import StringProperty
from bpy.types import Operator

from ..core import cutshape, presets as core
from ..translations import tr
from . import cut_params

scaled = core.scaled

# Prefix of a user preset's id, so a user name can never shadow a built-in id.
USER = "user:"

_cache = {'stamp': None, 'items': {}}


def _path(create=False):
    """The user's preset file. An installed extension has a folder of its own;
    a plain add-on uses the user config folder."""
    package = __package__.rpartition('.')[0]
    try:
        folder = bpy.utils.extension_path_user(package, create=create)
    except (AttributeError, ValueError):
        folder = bpy.utils.user_resource('CONFIG', path="hardflow", create=create)
    return os.path.join(folder, "cut_presets.json") if folder else ""


def user_presets():
    """{name: preset}. Re-read only when the file changed: menus call this on
    every redraw."""
    path = _path()
    try:
        info = os.stat(path)
        stamp = (path, info.st_mtime_ns, info.st_size)
    except OSError:
        _cache.update(stamp=None, items={})
        return {}
    if stamp != _cache['stamp']:
        try:
            with open(path, encoding="utf-8") as fh:
                items = core.loads(fh.read())
        except (OSError, UnicodeDecodeError):
            items = {}
        _cache.update(stamp=stamp, items=items)
    return _cache['items']


def _write(items):
    path = _path(create=True)
    tmp = path + ".tmp"
    with open(tmp, 'w', encoding="utf-8") as fh:   # never leave half a file
        fh.write(core.dumps(items))
    os.replace(tmp, path)
    _cache['stamp'] = None


def recipe(context, preset_id):
    """The preset as a recipe in Blender units (no basis yet), or None."""
    if preset_id.startswith(USER):
        data = user_presets().get(preset_id[len(USER):])
    else:
        data = next((r for i, _label, r in core.BUILTIN if i == preset_id), None)
    built = core.build(data) if data is not None else None
    if built is None:
        return None
    return core.scaled(built, 1.0 / (context.scene.unit_settings.scale_length
                                     or 1.0))


class HARDFLOW_OT_save_cut_preset(Operator):
    bl_idname = "object.hardflow_save_cut_preset"
    bl_label = "Save Cut as Preset"
    bl_description = "Keep this cut's shape and values to place it again anywhere"
    bl_options = {'REGISTER'}

    name: StringProperty(name="Name", default="My Cut", options={'SKIP_SAVE'})
    cutter: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def invoke(self, context, _event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        obj = (bpy.data.objects.get(self.cutter) if self.cutter
               else context.active_object)
        name = self.name.strip()
        data = (cut_params.current_recipe(obj)
                if cut_params.is_parametric(obj) else None)
        if data is None or not name:
            self.report({'WARNING'}, "Pick a live cut and give the preset a name")
            return {'CANCELLED'}
        items = dict(user_presets())
        items[name] = core.from_recipe(
            dict(cutshape.DEFAULTS, **data),
            context.scene.unit_settings.scale_length or 1.0)
        try:
            _write(items)
        except OSError as ex:
            self.report({'ERROR'}, "Preset not saved: %s" % ex)
            return {'CANCELLED'}
        self.report({'INFO'}, tr("Cut preset saved: %s") % name)
        return {'FINISHED'}


class HARDFLOW_OT_remove_cut_preset(Operator):
    bl_idname = "object.hardflow_remove_cut_preset"
    bl_label = "Remove Cut Preset"
    bl_description = "Delete this preset of yours from the list"
    bl_options = {'REGISTER'}

    name: StringProperty(options={'HIDDEN', 'SKIP_SAVE'})

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, _context):
        items = dict(user_presets())
        if items.pop(self.name, None) is None:
            return {'CANCELLED'}
        try:
            _write(items)
        except OSError as ex:
            self.report({'ERROR'}, "Preset not removed: %s" % ex)
            return {'CANCELLED'}
        return {'FINISHED'}
