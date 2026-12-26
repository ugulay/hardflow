# Main draw operator: draw a shape on screen, project to 3D, apply boolean.
#
# SHAPE: BOX / CIRCLE / POLY / NGON / SLOT / STAR / ARC / VENT
# MODE: CUT / SLICE / MAKE / JOIN / INTERSECT / FACE / KNIFE
#
# The gesture has two steps: the outline on the drawing plane, then the depth
# with the mouse (`_frozen` holds the finished outline meanwhile). A click without
# moving cuts all the way through. A cut preset skips the first step: its outline
# follows the cursor and one click places it.
#
# Every key is listed once, in ui/keys.py.
import contextlib
import math

import bpy
from bpy.types import Operator
from bpy.props import BoolProperty, EnumProperty, StringProperty
from mathutils import Vector

from ..core import (raycast, geometry, boolean, grid, snap, snapping, decal_math,
                    command, preview_cache, path, cutshape, transform)
from ..core.scene import ensure_collection
from ..preferences import get_prefs
from ..translations import tr
from ..ui import draw as hud, keys
from . import base, cut_params, presets


_SHAPES = [
    ('BOX', "Box", "Rectangle"),
    ('CIRCLE', "Circle", "Circle"),
    ('POLY', "Polygon", "Freeform polygon"),
    ('NGON', "N-gon", "Regular polygon (side count from preferences / [ ])"),
    ('SLOT', "Slot", "Rounded-rectangle / stadium (cap segments from [ ])"),
    ('STAR', "Star", "N-pointed star (point count from [ ])"),
    ('ARC', "Arc", "Filled circular sector / pie wedge (sweep from [ ])"),
    ('VENT', "Vent", "Vent / grill: parallel louvre slots filling the drawn "
                     "rectangle (slat count from [ ], slot ratio from "
                     "preferences)"),
]
_MODES = [
    ('CUT', "Cut", "Boolean DIFFERENCE"),
    ('SLICE', "Slice", "Slice the object in two"),
    ('MAKE', "Make", "Add geometry (UNION)"),
    ('JOIN', "Join", "Add the drawn shape as a separate solid (no boolean)"),
    ('INTERSECT', "Intersect", "Boolean INTERSECT (keep only what's inside the drawn volume)"),
    ('FACE', "Face", "Create a new face (create face, not boolean)"),
    ('KNIFE', "Knife", "Score the surface only (zero-depth cut, no boolean)"),
]

# Boolean solver for the CUT/MAKE/INTERSECT modes. DEFAULT defers to the
# preferences solver; the rest mirror Blender's native Polyline Trim choices.
_SOLVERS = [
    ('DEFAULT', "Default", "Use the Boolean Solver set in the preferences"),
    ('EXACT', "Exact", "Accurate, handles overlaps, slower"),
    ('FAST', "Fast", "Fast, no overlap support"),
    ('MANIFOLD', "Manifold", "Fastest; manifold meshes only (Blender 4.5+)"),
]

# Cutter extrude orientation (Blender's Polyline Trim Project/Fixed):
#   FIXED   -- extrude every corner along one shared direction (the drawing
#              plane normal): a straight prism.
#   PROJECT -- extrude each corner along its own camera ray, so the cut tapers
#              with perspective and matches the screen-space drawing exactly.
#              Identical to FIXED in an orthographic view (rays are parallel).
_ORIENTS = [
    ('FIXED', "Fixed", "Straight extrude along the drawing plane normal"),
    ('PROJECT', "Project", "Taper the cut along the camera rays (perspective)"),
]

_SHAPE_NAMES = {s[0]: s[1] for s in _SHAPES}
_MODE_NAMES = {m[0]: m[1] for m in _MODES}
_PLANE_NAMES = {'VIEW': "View", 'SURFACE': "Surface", 'EDGES': "Edges",
                'X': "X", 'Y': "Y", 'Z': "Z"}

# Vertex/edge snap cursor colors live in ui.draw so every tool shares them.
_SNAP_COLORS = hud.SNAP_COLORS


class HARDFLOW_OT_draw(Operator):
    bl_idname = "mesh.hardflow_draw"
    bl_label = "Hardflow Draw"
    bl_options = {'REGISTER', 'UNDO'}

    shape: EnumProperty(name="Shape", items=_SHAPES, default='BOX')
    mode: EnumProperty(name="Mode", items=_MODES, default='CUT')
    use_scene_mode: BoolProperty(
        name="Use Panel Mode",
        description="Take the operation from the N-panel's Mode dropdown "
                    "(Scene.hardflow_draw_mode) instead of this property -- the "
                    "toolbar tool sets this so one dropdown drives both",
        default=False, options={'SKIP_SAVE'},
    )
    solver: EnumProperty(name="Solver", items=_SOLVERS, default='DEFAULT')
    orientation: EnumProperty(name="Orientation", items=_ORIENTS, default='FIXED')
    preset: StringProperty(
        name="Preset", description="Cut preset to place instead of drawing",
        default="", options={'SKIP_SAVE'})

    # Modes that extrude the outline into a volume, so they have a depth.
    _VOLUME_MODES = ('CUT', 'SLICE', 'MAKE', 'JOIN', 'INTERSECT')
    # Modes that need no mesh to work on.
    _FREE_MODES = ('JOIN', 'FACE')

    _LAST_DEPTH = 0.0     # class-level: the last explicit depth, for R

    @classmethod
    def poll(cls, context):
        # No active mesh is fine: the drawing then becomes a new solid or face.
        return context.mode in {'OBJECT', 'EDIT_MESH'}

    @staticmethod
    def _active_mesh(context):
        obj = context.active_object
        return obj if obj is not None and obj.type == 'MESH' else None

    def _home(self, context):
        """Where a plane goes without a picked face: through the active mesh's
        origin, or through the 3D cursor when there is no mesh."""
        obj = self._active_mesh(context)
        if obj is not None:
            return obj.matrix_world.translation
        return context.scene.cursor.location.copy()

    def _mode_order(self, context):
        """The modes Tab steps through right now."""
        order = [m[0] for m in _MODES]
        if self._active_mesh(context) is None:
            order = [m for m in order if m in self._FREE_MODES]
        if self._frozen is not None:
            order = [m for m in order if m in self._VOLUME_MODES]
        return order

    # Live in-draw settings carried from one draw to the next *within this
    # Blender session* (the toolbar tool stays armed, so every cut would
    # otherwise re-seed from preferences and throw away what the user just dialed
    # in). Written on cleanup, read on invoke, gated by draw_remember_session.
    # Deliberately NOT persisted to the .blend or the prefs: Ctrl+S is still what
    # makes a setting the default.
    _SESSION_KEYS = ('inset', 'array_count', 'array_axis', 'mirror_axis',
                     'bevel_cut', 'cutter_bevel', 'live_bool', 'shape',
                     'sides', 'plane', 'grid_size', 'depth', 'orientation')
    _session_state = {}

    @classmethod
    def _store_session(cls, op):
        """Snapshot the live in-draw settings for the next draw in this session.
        Pure dict work on the operator's own attributes -- unit-testable on a
        stand-in self, like _record_placement."""
        cls._session_state = {k: getattr(op, k) for k in cls._SESSION_KEYS
                              if hasattr(op, k)}
        return cls._session_state

    @classmethod
    def _apply_session(cls, op):
        """Re-apply the stored in-draw settings over the preference-seeded
        defaults. Unknown/absent keys are skipped, so adding a key is safe."""
        for k, v in cls._session_state.items():
            if k in cls._SESSION_KEYS:
                setattr(op, k, v)
        return op

    def invoke(self, context, event):
        if context.area is None or context.area.type != 'VIEW_3D':
            self.report({'WARNING'}, "Run inside View3D")
            return {'CANCELLED'}

        prefs = get_prefs(context)
        if self.use_scene_mode:          # launched from the toolbar tool
            self.mode = getattr(context.scene, "hardflow_draw_mode", self.mode)
        if self._active_mesh(context) is None and self.mode not in self._FREE_MODES:
            self.mode = 'JOIN'
            self.report({'INFO'}, tr("No active mesh: drawing a new solid"))
        stamp = None
        if self.preset:
            stamp = presets.recipe(context, self.preset)
            if stamp is None:
                self.report({'WARNING'}, tr("Cut preset not found"))
                return {'CANCELLED'}
            if context.mode != 'OBJECT':
                self.report({'WARNING'}, tr("Presets are placed in Object Mode"))
                return {'CANCELLED'}
            if self.mode not in self._VOLUME_MODES:
                self.mode = 'CUT'
        self.edit = context.mode == 'EDIT_MESH'  # draw into the active edit-mesh
        self.snap = prefs.snap_enabled
        self.geo = prefs.geo_snap        # vertex/edge snap (overrides grid)
        self.nd = prefs.non_destructive  # non-destructive: leave a live modifier
        self.plane = prefs.default_plane  # saved plane (Ctrl+S saves it)
        self.plane_spin = 0.0            # live in-plane grid rotation (Shift+arrows)
        self.sides = prefs.ngon_sides    # N-gon side count (adjust live with [ ])
        self.arc_sweep = 1.5707963267948966  # ARC sector sweep (rad); [ ] adjusts
        # In-draw operations (v1.4): all baked into one cutter at commit. The
        # defaults are seeded from the "Cutter Options" preferences so they can be
        # preset from the N-panel, then live-tweaked with the modal keys.
        self.inset = prefs.draw_inset       # offset the drawn loop in/out; -/= adjust
        self.rotation = 0.0       # in-plane shape rotation (rad); , / . adjust
        self.array_count = prefs.draw_array_count   # stamp N copies; A adjusts
        self.array_axis = prefs.draw_array_axis     # array world axis; D cycles
        self.mirror_axis = ''     # live mirror across a world axis; M cycles
        self.bevel_cut = prefs.draw_bevel_cut       # bevel the cut edge; B toggles
        self.cutter_bevel = prefs.draw_cutter_bevel  # chamfer the cutter; C toggles
        self.live_bool = prefs.live_boolean_preview  # live boolean result; J toggles
        self._live_cmd = None     # base.LivePreviewCommand owning the temp mod(s)
        # Distance gate for the live boolean re-sync: skip re-pointing the temp
        # modifier(s) until the cutter cage has moved a little, so a high-poly
        # target isn't re-evaluated on sub-pixel jitter (core/preview_cache).
        self._live_gate = preview_cache.PreviewGate(prefs.grid_world * 0.1)
        self._live_targets = None  # last target set the gate accepted (id set)
        self.grid_size = prefs.grid_world  # live grid spacing (Ctrl+Wheel adjusts)
        self.depth = 0.0          # explicit cutter depth (0 = auto pierce)
        self._depth_side = 0      # side of the plane a drag chose (0 = both)
        self._depth_set = False   # PgUp/PgDn already set the depth: skip the step
        self._depth_from = (0, 0)  # screen point a depth drag is measured from
        self._depth_view = None   # view the drag was anchored in
        self._frozen = None       # finished outline (recipe) while setting depth
        self._stamping = stamp is not None   # placing a preset
        self.points = []          # confirmed screen points (current view)
        self.world_points = []    # anchored 3D point per click; keeps a fixed
        #                           plane's shape locked in space when the view
        #                           changes mid-draw (parallel to self.points)
        # Per-session journal for the placement clicks (screen + world lists move
        # together as one PlacePointCommand macro), so Backspace = undo() and the
        # reset keys = clear(). Same command vocabulary as face_tool.
        self._commands = command.CommandManager()
        self.cursor = (0, 0)      # current (snapped) mouse point
        self._mouse_px = (event.mouse_region_x, event.mouse_region_y)
        self.typed = ""           # numeric size buffer: type an exact dimension
        self._raw_cursor = (0, 0)  # snapped cursor before any typed-size lock
        self._snap_hit = None     # (screen_point, kind) -- for visual marker
        self._surface_basis = None  # locked (origin,right,up,normal) in SURFACE
        self._surface_hold = None   # last good SURFACE plane, held over a ray miss
        self._surface_miss = False  # SURFACE ray missed -> fell back to VIEW
        self._edges_basis = None    # locked basis from selected edges (EDGES plane)
        self._forced_main_key = None  # Ctrl+Click main-edge override (vert-idx set)
        self.grid_origin = None     # H: re-anchor the snap grid to a chosen point
        self._preview = None        # live 3D cutter/face volume object
        self._preview_sig = None    # last-built preview signature (dirty check)
        self._press_px = None       # LMB press position; None = button is up
        self._collect_snap_geometry(context)

        # Carry the previous draw's live settings over (toolbar tool stays
        # armed, so this is what stops every cut from resetting the array /
        # mirror / inset / depth the user just set). Applied after the
        # preference seeding above and before the EDGES auto-detect below, so an
        # explicit edge selection still wins.
        if prefs.draw_remember_session:
            explicit = {k: getattr(self, k) for k in ('shape', 'orientation')
                        if self.properties.is_property_set(k)}
            self._apply_session(self)
            # A button that names a shape means that shape, not the last one.
            for k, v in explicit.items():
                setattr(self, k, v)
        if self.use_scene_mode:      # the tool header's shape and plane
            scene = context.scene
            self.shape = getattr(scene, "hardflow_draw_shape", self.shape)
            plane = getattr(scene, "hardflow_draw_plane", 'AUTO')
            if plane != 'AUTO':
                self.plane = plane
        # With the mouse setting it, a depth never carries over by itself: R
        # brings the last one back.
        if prefs.depth_by_mouse:
            self.depth = 0.0
        if stamp is not None:
            self._start_stamp(context, stamp)
        else:                        # a key pressed before the mouse moves
            self.cursor = self._raw_cursor = self._snap_screen(
                context, self._mouse_px)

        # Edge-grid workflow: if you enter with edge(s) selected in Edit Mode,
        # start on the EDGES plane (grid laid on the selection).
        if self.edit:
            self._edges_basis = self._capture_edges_basis(context)
            if self._edges_basis is not None:
                self.plane = 'EDGES'

        # Launched by the toolbar tool's own LMB press? That press IS the first
        # corner -- without seeding it here the gesture would start a click
        # short (invoke eats the press, so a press-drag-release would place
        # nothing and the user would have to click again). use_scene_mode is
        # set only by the tool keymap, so a pie / menu / panel button -- whose
        # invoking click happens over the menu, not the model -- never seeds.
        if (self.use_scene_mode and event.type == 'LEFTMOUSE'
                and event.value == 'PRESS' and stamp is None):
            press_px = (event.mouse_region_x, event.mouse_region_y)
            self._raw_cursor = self._snap_screen(context, press_px)
            self._apply_numeric(context)         # -> self.cursor
            if self.plane == 'SURFACE' and self._surface_basis is None:
                self._lock_surface_basis(context, self.cursor)
            self._place_point(context, self.cursor)
            self._press_px = press_px

        self._handle = bpy.types.SpaceView3D.draw_handler_add(
            self._draw_px, (context,), 'WINDOW', 'POST_PIXEL')
        try:
            context.window_manager.modal_handler_add(self)
        except Exception:  # never orphan the draw handler if the modal won't start
            self._cleanup(context)
            raise
        # Native status-bar hint (mirrors the premium bar for discoverability).
        try:
            context.workspace.status_text_set(
                tr("Draw    LMB place    Tab operation    Q-I shape    "
                   "0-9 exact size    F1 all keys    Esc cancel"))
        except Exception:
            pass
        return {'RUNNING_MODAL'}

    # --- event loop ------------------------------------------------------

    def modal(self, context, event):
        # A raise anywhere in the modal body would otherwise leave the registered
        # GPU draw handler firing against a dead operator and any HF_LivePreview
        # temp modifiers stuck on the targets. Guard it: clean up and bail.
        try:
            return self._modal(context, event)
        except Exception as ex:  # noqa: BLE001
            self.report({'ERROR'}, "Hardflow: %s" % ex)
            try:
                self._cleanup(context)
            except Exception:  # noqa: BLE001
                pass
            return {'CANCELLED'}

    def _modal(self, context, event):
        if context.area is not None:
            context.area.tag_redraw()
        # Re-anchor placed points to the current view before doing anything, so an
        # orbit/zoom on a fixed plane leaves the shape where it was drawn.
        self._sync_points_from_world(context)

        self._mouse_px = (event.mouse_region_x, event.mouse_region_y)
        if event.type == 'F1' and event.value == 'PRESS':
            hud.toggle_keys()
            return {'RUNNING_MODAL'}
        if self._frozen is not None:
            result = (self._modal_stamp if self._stamping
                      else self._modal_depth)(context, event)
            if result is not None:
                if 'RUNNING_MODAL' in result:
                    self._update_preview(context)
                return result

        if event.type == 'MOUSEMOVE':
            # Ctrl held = force incremental grid snap for this move even when the
            # persistent snap toggle is off (and bypass geometry snap), so Ctrl is
            # a momentary "snap precisely to the grid" the way BoxCutter does it.
            co = self._snap_screen(
                context, (event.mouse_region_x, event.mouse_region_y),
                force_grid=event.ctrl)
            # Shift: lock draw direction to angle steps relative to last point
            if event.shift and self.points:
                anchor = self.points[-1] if self.shape == 'POLY' else self.points[0]
                step = get_prefs(context).angle_step
                co = grid.snap_angle(anchor, co, step, True)
                self._snap_hit = None  # angle lock invalidates the geometry marker
            self._raw_cursor = co
            self._apply_numeric(context)  # lock size to a typed value, else = raw

        # Ctrl+Click on the EDGES plane: set the main grid axis to the selected
        # edge under the cursor (override the automatic longest-edge pick),
        # instead of placing a draw point.
        elif (event.type == 'LEFTMOUSE' and event.value == 'PRESS'
              and event.ctrl and self.plane == 'EDGES'):
            key = self._pick_selected_edge(
                context, (event.mouse_region_x, event.mouse_region_y))
            if key is not None:
                self._forced_main_key = key
                self._edges_basis = self._capture_edges_basis(context)

        elif event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            p = self.cursor
            # SURFACE mode: lock the construction plane to the face under the
            # first click so the whole shape stays on one stable plane.
            if (self.plane == 'SURFACE' and not self.points
                    and self._surface_basis is None):
                self._lock_surface_basis(context, p)
            self._place_point(context, p)
            self.typed = ""   # next POLY segment starts a fresh numeric entry
            # Remember where the button went down, so the matching release can
            # tell a click from a drag (see the RELEASE branch below).
            self._press_px = (event.mouse_region_x, event.mouse_region_y)
            # BOX / CIRCLE / NGON finish on the second click; POLY keeps going.
            if self.shape != 'POLY' and len(self.points) >= 2:
                return self._finish_shape(context, event)

        # Press-drag-release: one gesture draws the shape, which is the first
        # muscle memory a BoxCutter/Fluent user brings -- the press placed the
        # first corner, and if the pointer travelled past the gate before the
        # button came up, this release places the opposite one and commits.
        # A shorter travel is just a click, so the original click-click flow is
        # untouched (and a drag that returns to where it started is a click
        # too). POLY stays click-click: there, dragging means "place a point
        # and keep going", and its close gestures are Enter / Z / double-click.
        elif event.type == 'LEFTMOUSE' and event.value == 'RELEASE':
            finish = self._is_drag_release(
                (event.mouse_region_x, event.mouse_region_y))
            self._press_px = None            # the button is up either way
            if finish:
                self._place_point(context, self.cursor)
                return self._finish_shape(context, event)

        # Double-click closes an in-progress polyline (parity with Blender's
        # native Polyline Trim finish). The triggering second press already
        # placed the final point, so just close on >=3 points.
        elif event.type == 'LEFTMOUSE' and event.value == 'DOUBLE_CLICK':
            if self.shape == 'POLY' and len(self.points) >= 3:
                return self._finish_shape(context, event)

        elif event.type in {'RET', 'NUMPAD_ENTER'} and event.value == 'PRESS':
            if self.shape == 'POLY' and len(self.points) >= 3:
                return self._finish_shape(context, event)

        # Z: close the in-progress polygon immediately (quick-close).
        elif event.type == 'Z' and event.value == 'PRESS':
            if self.shape == 'POLY' and len(self.points) >= 3:
                return self._finish_shape(context, event)

        elif event.type == 'BACK_SPACE' and event.value == 'PRESS':
            if self.typed:                 # editing a typed size? trim it
                self.typed = self.typed[:-1]
                self._apply_numeric(context)
            elif self.points:
                self._commands.undo()   # pops the screen + world point together

        # Numeric size entry: type a distance to lock the shape's size (radius /
        # extent / segment length) in the scene's unit, along the cursor
        # direction. Before the letter keys: after a number, M is the start of
        # "mm", not the mirror.
        elif self._type_key(event):
            self._apply_numeric(context)

        elif event.type in {'Q', 'W', 'E', 'R', 'T', 'Y', 'U', 'I'} \
                and event.value == 'PRESS':
            self.shape = {'Q': 'BOX', 'W': 'CIRCLE', 'E': 'POLY', 'R': 'NGON',
                          'T': 'SLOT', 'Y': 'STAR', 'U': 'ARC',
                          'I': 'VENT'}[event.type]
            self.points = []
            self.world_points = []
            self._commands.clear()   # drop the half-drawn shape's journal
            self.typed = ""
            self._publish(context)

        elif (event.type in {'LEFT_BRACKET', 'RIGHT_BRACKET'}
              and event.value == 'PRESS'):
            self._step_sides(1 if event.type == 'RIGHT_BRACKET' else -1)

        # The bracket keys sit behind AltGr on many layouts: Shift+Wheel too.
        elif (event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'} and event.shift
              and not event.ctrl and event.value == 'PRESS'):
            self._step_sides(1 if event.type == 'WHEELUPMOUSE' else -1)

        # Tab / Shift+Tab cycle the boolean mode.
        elif event.type == 'TAB' and event.value == 'PRESS':
            self._cycle_mode(context, -1 if event.shift else 1)
            self.typed = ""

        # --- in-draw operations (v1.4) -----------------------------------
        elif (event.type in {'MINUS', 'EQUAL', 'NUMPAD_MINUS', 'NUMPAD_PLUS'}
              and event.value == 'PRESS'):
            step = self.grid_size
            grow = event.type in {'EQUAL', 'NUMPAD_PLUS'}
            self.inset += step if grow else -step

        elif event.type in {'COMMA', 'PERIOD'} and event.value == 'PRESS':
            step = math.radians(get_prefs(context).angle_step)
            self.rotation += step if event.type == 'PERIOD' else -step

        elif event.type == 'A' and event.value == 'PRESS':
            self.array_count = self.array_count % 6 + 1  # cycle 1..6

        elif event.type == 'D' and event.value == 'PRESS':
            # X / Y / Z linear rails, then RADIAL: spin the copies about the
            # construction-plane origin (re-anchor it with H for bolt circles).
            self.array_axis = {'X': 'Y', 'Y': 'Z', 'Z': 'RADIAL',
                               'RADIAL': 'X'}[self.array_axis]

        elif event.type == 'M' and event.value == 'PRESS':
            self.mirror_axis = {'': 'X', 'X': 'Y', 'Y': 'Z', 'Z': ''}[self.mirror_axis]

        elif event.type == 'B' and event.value == 'PRESS':
            self.bevel_cut = not self.bevel_cut

        elif event.type == 'C' and event.value == 'PRESS':
            self.cutter_bevel = not self.cutter_bevel  # chamfer the cutter walls

        elif event.type == 'O' and event.value == 'PRESS':
            # Toggle Fixed <-> Project extrude (perspective taper).
            self.orientation = ('PROJECT' if self.orientation == 'FIXED'
                                else 'FIXED')

        elif event.type == 'G' and event.value == 'PRESS':
            return self._stamp_last(context)   # repeat the previous shape

        elif event.type == 'X' and event.value == 'PRESS':
            self.snap = not self.snap

        elif event.type == 'N' and event.value == 'PRESS':
            self.nd = not self.nd

        elif event.type == 'J' and event.value == 'PRESS':
            # Toggle the live boolean RESULT preview (temp modifier on the target).
            self.live_bool = not self.live_bool
            if not self.live_bool:
                self._clear_live_boolean(context)

        elif event.type == 'V' and event.value == 'PRESS':
            self.geo = not self.geo

        # H: set / clear the grid origin. Re-anchors the snap lattice (and the
        # visible grid) to the point under the cursor on the current plane --
        # 'move the grid origin'. Press again to revert to the default.
        elif event.type == 'H' and event.value == 'PRESS':
            if self.grid_origin is not None:
                self.grid_origin = None
            elif self.plane != 'VIEW':
                region, rv3d = context.region, context.region_data
                origin, _r, _u, normal = self._plane_basis(context)
                self.grid_origin = raycast.ray_to_plane(
                    region, rv3d, self.cursor, origin, normal)

        # Ctrl+S: persist the live HUD settings (snap/geo/ND, grid, sides,
        # plane) as the defaults for the next draw session. Deliberately NOT a
        # bare S: that is Blender's Scale key, and a reflex press used to
        # rewrite the user's preferences with no confirmation and no undo.
        elif event.type == 'S' and event.value == 'PRESS' and event.ctrl:
            self._save_settings(context)

        elif event.type in {'LEFT_ARROW', 'RIGHT_ARROW'} and event.value == 'PRESS':
            direction = 1 if event.type == 'RIGHT_ARROW' else -1
            if event.shift:
                # Shift + arrows: rotate the grid plane in place.
                self.plane_spin += direction * math.radians(
                    get_prefs(context).angle_step)
            else:
                order = self._PLANE_ORDER
                self.plane = order[(order.index(self.plane) + direction)
                                   % len(order)]
                self.points = []  # plane changed -> reset the half-drawn shape
                self.world_points = []
                self._commands.clear()      # and drop its placement journal
                self._surface_basis = None  # re-pick the surface on next click
                self._surface_hold = None   # drop any held plane from the old pass
                self._edges_basis = None    # re-read the selected edges for EDGES
                self._forced_main_key = None  # drop the Ctrl+Click main-edge pick
                self.grid_origin = None     # the old origin is off the new plane
                self._publish(context)

        elif event.type in {'RIGHTMOUSE', 'ESC'} and event.value == 'PRESS':
            self._cleanup(context)
            return {'CANCELLED'}

        # Ctrl+Wheel: live grid density (otherwise the wheel navigates the view).
        elif (event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'} and event.ctrl
              and event.value == 'PRESS'):
            factor = 2.0 if event.type == 'WHEELUPMOUSE' else 0.5
            self.grid_size = max(0.001, min(100.0, self.grid_size * factor))

        elif event.type in {'PAGE_UP', 'PAGE_DOWN'} and event.value == 'PRESS':
            # Depth steps by one grid cell; Shift = a fine 1/10-cell step for
            # measured, incremental depth control.
            self._step_depth(event)
            self._depth_set = self.depth > 1e-6

        # Allow viewport navigation while drawing (orbit/zoom/pan).
        elif event.type in {'MIDDLEMOUSE', 'WHEELUPMOUSE', 'WHEELDOWNMOUSE',
                            'TRACKPADPAN', 'TRACKPADZOOM'}:
            return {'PASS_THROUGH'}

        self._update_preview(context)
        return {'RUNNING_MODAL'}

    def _step_sides(self, step):
        """[ ] / Shift+Wheel: the sector sweep on ARC (15 degree steps), the slat
        count on VENT, the side / point / cap-segment count otherwise."""
        if self.shape == 'ARC':
            self.arc_sweep = max(math.radians(15), min(
                math.tau, self.arc_sweep + step * math.radians(15)))
        elif self.shape == 'VENT':
            self.sides = max(1, min(64, self.sides + step))
        else:
            self.sides = max(3, min(64, self.sides + step))

    def _step_depth(self, event):
        """PgUp / PgDn: one grid cell, or a tenth of one with Shift."""
        step = self.grid_size * (0.1 if event.shift else 1.0)
        self.depth = max(0.0, self.depth
                         + (step if event.type == 'PAGE_UP' else -step))

    def _cycle_mode(self, context, step):
        order = self._mode_order(context)
        i = order.index(self.mode) if self.mode in order else 0
        self.mode = order[(i + step) % len(order)]
        self._publish(context)

    def _publish(self, context):
        """Write the shape, plane and mode back to the scene when the toolbar tool
        runs this draw, so its header shows what the keys chose and the next cut
        starts from it."""
        if not self.use_scene_mode:
            return
        scene = context.scene
        values = {"hardflow_draw_shape": self.shape,
                  "hardflow_draw_plane": self.plane}
        if self._active_mesh(context) is not None and self.mode != 'FACE':
            values["hardflow_draw_mode"] = self.mode
        for name, value in values.items():
            if hasattr(scene, name) and getattr(scene, name) != value:
                setattr(scene, name, value)

    # --- depth step: the outline is done, the mouse sets how deep --------

    def _wants_depth(self, context):
        """Does this shape go through the depth step? Not when it has no depth,
        when PgUp/PgDn already set one, or for a perspective cut, whose taper is
        anchored on the plane."""
        return (get_prefs(context).depth_by_mouse and not self.edit
                and not self._depth_set and self.mode in self._VOLUME_MODES
                and self.orientation == 'FIXED')

    def _finish_shape(self, context, event):
        """The outline is closed: go on to its depth, or cut right away."""
        if not self._wants_depth(context):
            return self._commit(context)
        pts = (list(self.points) if self.shape == 'POLY'
               else self._shape_screen_points(context))
        bad = len(pts) < 3 or (self.shape == 'POLY'
                               and grid.is_self_intersecting(pts))
        recipe = None if bad else self._plane_recipe(context, pts)
        if recipe is None:
            return self._commit(context)     # reports what is wrong
        self._frozen = recipe
        self.typed = ""
        self._snap_hit = None
        self._press_px = None
        self._depth_from = (event.mouse_region_x, event.mouse_region_y)
        self._depth_view = self._view_key(context)
        self._update_preview(context)
        return {'RUNNING_MODAL'}

    @staticmethod
    def _view_key(context):
        return tuple(round(c, 6)
                     for row in context.region_data.perspective_matrix for c in row)

    def _depth_axis_px(self, context):
        """(screen vector of one unit along the depth axis, pixels one unit takes
        across the view), measured at the middle of the outline."""
        region, rv3d = context.region, context.region_data
        origin, right, up, normal = (Vector(v) for v in self._frozen['basis'])
        u, v = grid.centroid(self._frozen['outline'])
        mid = raycast.plane_uv_to_world(u, v, origin, right, up)
        side, _up = raycast.view_right_up(rv3d)
        unit = max(1e-6, rv3d.view_distance * 0.01)
        c, a, s = (raycast.world_to_screen(region, rv3d, p)
                   for p in (mid, mid + normal * unit, mid + side * unit))
        if c is None or a is None or s is None:
            return (0.0, 0.0), 0.0
        return ((a[0] - c[0]) / unit, (a[1] - c[1]) / unit), (s - c).length / unit

    def _hold_depth(self, context, px):
        """Measure the drag from a point that makes the cursor at `px` mean the
        current depth: after a key set it, or after the view changed under it."""
        axis, side = self._depth_axis_px(context)
        if abs(axis[0]) + abs(axis[1]) >= 0.25 * side:
            d = self.depth * (self._depth_side or 1)
            self._depth_from = (px[0] - axis[0] * d, px[1] - axis[1] * d)
        else:
            self._depth_from = (px[0] - side * self.depth, px[1])
        self._depth_view = self._view_key(context)

    def _drag_depth(self, context, px, force_grid=False):
        """Set the depth from the cursor. Still at the start = straight through;
        once moved it is at least one snap step, so it never flips back."""
        if self._view_key(context) != self._depth_view:
            self._hold_depth(context, px)
            return
        axis, side = self._depth_axis_px(context)
        delta = (px[0] - self._depth_from[0], px[1] - self._depth_from[1])
        value, way = transform.drag_depth(delta, axis, side, self._DRAG_GATE_PX)
        if value > 0.0:
            step = self.grid_size if (self.snap or force_grid) else 0.0
            if step:
                value = max(step, grid.snap_scalar(value, step, True))
            value = max(value, 1e-5)
        self.depth, self._depth_side = value, way

    # Keys that work the same in the depth step as while drawing the outline.
    _DEPTH_KEYS = {'A', 'D', 'M', 'B', 'C', 'J', 'N', 'MINUS', 'EQUAL',
                   'NUMPAD_MINUS', 'NUMPAD_PLUS', 'COMMA', 'PERIOD',
                   'MIDDLEMOUSE', 'WHEELUPMOUSE', 'WHEELDOWNMOUSE',
                   'TRACKPADPAN', 'TRACKPADZOOM', 'RIGHTMOUSE', 'ESC'}

    def _modal_depth(self, context, event):
        """One event of the depth step. None = let `_modal` handle the key."""
        px = (event.mouse_region_x, event.mouse_region_y)
        running = {'RUNNING_MODAL'}
        if event.type == 'MOUSEMOVE':
            if not self.typed:        # a typed depth stays put
                self._drag_depth(context, px, event.ctrl)
            return running
        if event.type == 'LEFTMOUSE':
            if event.value in {'PRESS', 'DOUBLE_CLICK'}:
                return self._commit(context)
            return running
        if event.value != 'PRESS':
            return None if event.type in self._DEPTH_KEYS else running
        if event.type in {'RET', 'NUMPAD_ENTER'}:
            return self._commit(context)
        if event.type == 'BACK_SPACE' and self.typed:
            self.typed = self.typed[:-1]
            self._apply_typed_depth()
        elif event.type == 'BACK_SPACE':
            self._reopen_shape()
        elif self._type_key(event):
            self._apply_typed_depth()
        elif event.type == 'T':
            self.depth, self._depth_side = 0.0, 0
            return self._commit(context)
        elif event.type == 'R':
            if HARDFLOW_OT_draw._LAST_DEPTH > 0.0:
                self.typed = ""
                self.depth = HARDFLOW_OT_draw._LAST_DEPTH
                self._hold_depth(context, px)
        elif event.type == 'X':
            self.snap = not self.snap
        elif event.type == 'TAB':
            self._cycle_mode(context, -1 if event.shift else 1)
        elif event.type in {'PAGE_UP', 'PAGE_DOWN'}:
            self.typed = ""
            self._step_depth(event)
            self._hold_depth(context, px)
        elif event.type in self._DEPTH_KEYS:
            return None
        return running

    def _apply_typed_depth(self):
        value = self._numeric_value()
        if value is not None:
            self.depth = value

    def _reopen_shape(self):
        """Back from the depth to the outline, minus its last point."""
        self._frozen = None
        self.depth, self._depth_side = 0.0, 0
        if self.points:
            self._commands.undo()

    # --- preset: an outline that follows the cursor ----------------------

    def _start_stamp(self, context, recipe):
        """Take the preset's values and start with it under the cursor."""
        self.shape = recipe['shape']
        self.plane = 'SURFACE'
        self.orientation = 'FIXED'
        for key in ('rotation', 'inset', 'array_count', 'array_axis', 'depth'):
            setattr(self, key, recipe[key])
        self.cutter_bevel = bool(recipe['chamfer'])
        self.mirror_axis = ''
        self._frozen = recipe
        self.cursor = self._mouse_px
        self._move_stamp(context)

    def _move_stamp(self, context):
        region, rv3d = context.region, context.region_data
        origin, right, up, normal = self._plane_basis(context)
        at = raycast.ray_to_plane(region, rv3d, self.cursor, origin, normal)
        if at is not None:
            self._frozen = dict(self._frozen, basis=tuple(
                tuple(v) for v in (at, right, up, normal)))

    def _modal_stamp(self, context, event):
        """One event while a preset is placed. None = `_modal` handles it."""
        if event.type == 'MOUSEMOVE':
            with (self._live_cmd.paused(context) if self._live_cmd is not None
                  else contextlib.nullcontext()):
                self.cursor = self._snap_screen(
                    context, (event.mouse_region_x, event.mouse_region_y),
                    force_grid=event.ctrl)
                self._move_stamp(context)
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE':
            if event.value in {'PRESS', 'DOUBLE_CLICK'}:
                return self._commit(context)
            return {'RUNNING_MODAL'}
        if (event.type in {'WHEELUPMOUSE', 'WHEELDOWNMOUSE'} and event.ctrl
                and event.value == 'PRESS'):
            factor = 1.1 if event.type == 'WHEELUPMOUSE' else 1.0 / 1.1
            self._frozen = presets.scaled(self._frozen, factor)
            self.depth *= factor
            self.inset *= factor
            return {'RUNNING_MODAL'}
        if event.value == 'PRESS':
            if event.type in {'RET', 'NUMPAD_ENTER'}:
                return self._commit(context)
            if event.type in {'X', 'V'}:
                return None
            if event.type == 'TAB':
                self._cycle_mode(context, -1 if event.shift else 1)
                return {'RUNNING_MODAL'}
            if event.type in {'PAGE_UP', 'PAGE_DOWN'}:
                self._step_depth(event)
                return {'RUNNING_MODAL'}
        return None if event.type in self._DEPTH_KEYS else {'RUNNING_MODAL'}

    # --- world-scale snap (v0.2) ----------------------------------------

    _PLANE_ORDER = ['VIEW', 'SURFACE', 'EDGES', 'X', 'Y', 'Z']

    # World bases (right, up, normal) for axis-aligned planes.
    _AXIS_BASIS = {
        'X': (Vector((0, 1, 0)), Vector((0, 0, 1)), Vector((1, 0, 0))),
        'Y': (Vector((1, 0, 0)), Vector((0, 0, 1)), Vector((0, 1, 0))),
        'Z': (Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))),
    }

    def _view_basis(self, context):
        return raycast.view_basis(context.region_data, self._home(context))

    def _surface_basis_at(self, context, screen_co):
        """Construction basis aligned to the face under screen_co (delegates to
        the shared raycast.surface_basis_at). Ignores the live preview cage so the
        ray hits the real model, not the wire overlay."""
        ignore = [self._preview] if self._preview else None
        return raycast.surface_basis_at(
            context, context.region, context.region_data, screen_co, ignore)

    def _lock_surface_basis(self, context, screen_co):
        """Capture and cache the surface basis at the first click so the whole
        shape stays on one plane. If the click just missed the surface, fall back
        to the last face hovered (the held plane) rather than dropping to the
        object-centre VIEW plane; only a click that never saw a surface falls to
        VIEW."""
        self._surface_basis = (self._surface_basis_at(context, screen_co)
                               or self._surface_hold)

    def _capture_edges_basis(self, context):
        """'Grid plane on edge(s)': build a construction basis from
        the selected edit-mesh edges -- one edge gives a plane along that edge +
        its face normal, two edges give the plane they span. Cached because the
        selection doesn't change during the draw. Returns the basis tuple or None
        (not in Edit Mode / nothing selected)."""
        if context.mode != 'EDIT_MESH':
            return None
        import bmesh
        obj = context.active_object
        bm = bmesh.from_edit_mesh(obj.data)
        sel = [e for e in bm.edges if e.select]
        if not sel:
            return None
        mw = obj.matrix_world
        rot = mw.to_3x3()

        def edge_vec(e):
            return rot @ (e.verts[1].co - e.verts[0].co)

        def edge_mid(e):
            return (e.verts[0].co + e.verts[1].co) * 0.5

        # Pick the main (longest) edge + its most-perpendicular partner, so the
        # grid axis is the dominant selected edge regardless of bmesh order, and
        # parallel selections degrade cleanly to a single-edge plane. A Ctrl+Click
        # main-edge override (self._forced_main_key, an edge's vertex-index set)
        # forces that edge as the main axis when it's part of the selection.
        vecs = [tuple(edge_vec(e)) for e in sel]
        forced = None
        forced_key = getattr(self, "_forced_main_key", None)
        if forced_key is not None:
            for i, e in enumerate(sel):
                if frozenset((e.verts[0].index, e.verts[1].index)) == forced_key:
                    forced = i
                    break
        main_i, partner_i = decal_math.best_edge_pair(vecs, forced_main=forced)
        if partner_i is not None:
            r, u, n = decal_math.basis_from_two_edges(vecs[main_i], vecs[partner_i])
            origin = mw @ ((edge_mid(sel[main_i]) + edge_mid(sel[partner_i])) * 0.5)
        else:
            e = sel[main_i]
            if e.link_faces:
                nrm = rot @ e.link_faces[0].normal
            else:
                nrm = raycast.view_direction(context.region_data)
            r, u, n = decal_math.basis_from_edge(vecs[main_i], tuple(nrm))
            origin = mw @ edge_mid(e)
        return (origin, Vector(r), Vector(u), Vector(n))

    def _pick_selected_edge(self, context, screen_co):
        """The selected edit-mesh edge nearest `screen_co`, as its vertex-index
        frozenset -- the Ctrl+Click 'set main edge' target. Projects each selected
        edge to the screen and takes the closest segment. None outside Edit Mode /
        with no selection / when every endpoint projects off-screen."""
        if context.mode != 'EDIT_MESH':
            return None
        import bmesh
        obj = context.active_object
        bm = bmesh.from_edit_mesh(obj.data)
        sel = [e for e in bm.edges if e.select]
        if not sel:
            return None
        region, rv3d = context.region, context.region_data
        mw = obj.matrix_world
        segs = []
        for e in sel:
            a = raycast.world_to_screen(region, rv3d, mw @ e.verts[0].co)
            b = raycast.world_to_screen(region, rv3d, mw @ e.verts[1].co)
            segs.append((a, b) if a is not None and b is not None else (None, None))
        hit = snap.nearest_on_segments((screen_co[0], screen_co[1]), segs, 1e9)
        if hit is None:
            return None
        e = sel[hit[0]]
        return frozenset((e.verts[0].index, e.verts[1].index))

    def _plane_basis(self, context):
        """Origin, local axes and normal of the projection plane, after the live
        in-plane spin (Shift + arrows). VIEW = perpendicular to view; SURFACE =
        aligned to the picked face; EDGES = aligned to the selected edit-mesh
        edge(s); X/Y/Z = world-axis aligned (world grid)."""
        if self.plane == 'VIEW':
            self._surface_miss = False
            basis = self._view_basis(context)
        elif self.plane == 'EDGES':
            b = self._edges_basis or self._capture_edges_basis(context)
            self._surface_miss = b is None
            basis = b if b is not None else self._view_basis(context)
        elif self.plane == 'SURFACE':
            b = self._surface_basis
            if b is None:
                # Before the first click, preview-track the face under the cursor.
                live = self._surface_basis_at(context, self.cursor)
                if live is not None:
                    self._surface_hold = live   # remember the last face hovered
                # On a miss, hold the last good surface plane instead of dropping
                # to the object-centre VIEW plane -- that jump reads as the cursor
                # "going behind" the surface.
                b = live if live is not None else self._surface_hold
            self._surface_miss = b is None
            basis = b if b is not None else self._view_basis(context)
        else:
            self._surface_miss = False
            right, up, normal = self._AXIS_BASIS[self.plane]
            basis = (self._home(context), right, up, normal)
        basis = self._apply_spin(basis)
        # H 'move grid origin': re-anchor the lattice to a chosen on-plane point
        # (kept coplanar by capture + cleared on plane change). VIEW tracks the
        # camera, so a fixed origin there wouldn't stay on-plane -- skip it.
        if self.grid_origin is not None and self.plane != 'VIEW':
            o, r, u, n = basis
            basis = (self.grid_origin, r, u, n)
        return basis

    def _apply_spin(self, basis):
        """Rotate the plane's right/up axes around its normal by the live grid
        spin (Shift + arrows) -- 'rotate the grid plane'. The
        normal and origin are unchanged."""
        if abs(self.plane_spin) < 1e-9:
            return basis
        from mathutils import Matrix
        origin, right, up, normal = basis
        rot = Matrix.Rotation(self.plane_spin, 3, normal)
        return origin, rot @ right, rot @ up, normal

    def _place_point(self, context, screen_co):
        """Record a clicked point as both its screen position and its anchored 3D
        world position on the current construction plane. The world anchor lets a
        fixed plane (SURFACE/EDGES/X/Y/Z) keep the shape locked in space when the
        view changes mid-draw; VIEW plane ignores it and follows the camera. Both
        lists move together as one journal entry, so Backspace undoes both."""
        region, rv3d = context.region, context.region_data
        origin, right, up, normal = self._plane_basis(context)
        w = raycast.ray_to_plane(region, rv3d, screen_co, origin, normal)
        if w is None:
            # Plane edge-on to the view: fall back to a view-facing plane through
            # the same origin so the anchor is never None -- a None anchor would
            # desync this point from the rest on the next orbit.
            w = raycast.ray_to_plane(
                region, rv3d, screen_co, origin, raycast.view_direction(rv3d))
        self._record_placement((screen_co[0], screen_co[1]), w)

    def _is_drag_release(self, now_px):
        """Whether this left-button release should finish the shape in one
        press-drag-release gesture.

        True only when a two-point shape already has its first corner down and
        the pointer travelled past the gate since the press; everything else is
        a plain click, which leaves the original click-click flow alone. No bpy
        or context here -- just the operator's own state, so it is unit-testable
        on a stand-in self (same trick as _record_placement)."""
        return (self.shape != 'POLY' and len(self.points) == 1
                and path.is_drag(self._press_px, now_px, self._DRAG_GATE_PX))

    def _record_placement(self, screen_pt, world_pt):
        """Append one click to the screen + world point lists as a single journal
        entry (a two-child MacroCommand), so Backspace (undo) removes both
        together and the reset keys (clear) drop them cleanly. No bpy/context
        here -> unit-testable on a stand-in self."""
        self._commands.do(command.MacroCommand([
            base.PlacePointCommand(self.points, screen_pt),
            base.PlacePointCommand(self.world_points, world_pt),
        ]))

    def _sync_points_from_world(self, context):
        """Re-project the anchored 3D points back to screen for the *current*
        view, so a shape on a fixed plane stays put when the user orbits/zooms
        mid-draw. VIEW plane intentionally tracks the camera, so it is left
        alone. A point that projects off-screen keeps its last screen value."""
        if self.plane == 'VIEW' or not self.world_points:
            return
        region, rv3d = context.region, context.region_data
        for i, w in enumerate(self.world_points):
            if w is None or i >= len(self.points):
                continue
            s = raycast.world_to_screen(region, rv3d, w)
            if s is not None:
                self.points[i] = (s[0], s[1])

    def _snap_screen(self, context, screen_co, force_grid=False):
        """Snap the cursor in order: 1) vertex/edge geometry, 2) world grid,
        3) raw. self._snap_hit is set for the visual marker. `force_grid` (Ctrl
        held) forces the world-grid snap on and skips geometry snap -- a momentary
        precise incremental snap regardless of the persistent toggles."""
        self._snap_hit = None

        # 1) geometry snap -- if present overrides grid (precision snap). Ctrl
        # (force_grid) bypasses it to lock straight onto the grid.
        if self.geo and self._geo_enabled and not force_grid:
            hit = self._geo_snap(context, screen_co)
            if hit is not None:
                self._snap_hit = hit
                return (hit[0][0], hit[0][1])

        # 2) world-scale grid snap
        if self.snap or force_grid:
            region, rv3d = context.region, context.region_data
            origin, right, up, normal = self._plane_basis(context)
            p3d = raycast.ray_to_plane(region, rv3d, screen_co, origin, normal)
            if p3d is not None:
                u, v = raycast.world_to_plane_uv(p3d, origin, right, up)
                u, v = grid.snap_world(u, v, self.grid_size, True)
                world = raycast.plane_uv_to_world(u, v, origin, right, up)
                screen = raycast.world_to_screen(region, rv3d, world)
                if screen is not None:
                    return (screen[0], screen[1])

        # 3) raw mouse point
        return (screen_co[0], screen_co[1])

    # --- numeric size entry (type an exact dimension) -------------------

    # Implicit click-vs-drag gate (screen px). Deliberately the same value and
    # the same core.path.is_drag test the curve tools use for their freehand
    # stroke, so a press-drag means the same thing in every Hardflow tool.
    _DRAG_GATE_PX = 8

    _DIGIT_KEYS = {
        'ZERO': '0', 'ONE': '1', 'TWO': '2', 'THREE': '3', 'FOUR': '4',
        'FIVE': '5', 'SIX': '6', 'SEVEN': '7', 'EIGHT': '8', 'NINE': '9',
        'NUMPAD_0': '0', 'NUMPAD_1': '1', 'NUMPAD_2': '2', 'NUMPAD_3': '3',
        'NUMPAD_4': '4', 'NUMPAD_5': '5', 'NUMPAD_6': '6', 'NUMPAD_7': '7',
        'NUMPAD_8': '8', 'NUMPAD_9': '9',
    }

    def _type_key(self, event):
        """Append a digit, a decimal point or a unit letter to the typed number.
        Returns True when the key was used."""
        if event.value != 'PRESS' or event.ctrl or event.alt:
            return False
        char = self._DIGIT_KEYS.get(event.type)
        if char is None and event.type == 'NUMPAD_PERIOD' and not self.typed:
            char = "0."
        elif char is None and event.type in {'PERIOD', 'NUMPAD_PERIOD'}:
            char = hud.typed_char(self.typed, '.')
        elif char is None:
            char = hud.typed_char(self.typed, event.unicode)
        if not char:
            return False
        self.typed += char
        return True

    def _numeric_value(self):
        """The positive length currently typed, or None for an empty / partial /
        non-positive entry."""
        v = hud.parse_length(self.typed)
        return v if v is not None and v > 0.0 else None

    def _apply_numeric(self, context):
        """Lock self.cursor so the drawn shape's size (anchor -> cursor) equals
        the typed distance in plane metres, along the current cursor direction.
        With no valid number typed, the cursor is just the snapped raw point."""
        v = self._numeric_value()
        if v is None or not self.points:
            self.cursor = self._raw_cursor
            return
        region, rv3d = context.region, context.region_data
        origin, right, up, normal = self._plane_basis(context)
        anchor = self.points[-1] if self.shape == 'POLY' else self.points[0]
        a3 = raycast.ray_to_plane(region, rv3d, anchor, origin, normal)
        c3 = raycast.ray_to_plane(region, rv3d, self._raw_cursor, origin, normal)
        if a3 is None or c3 is None:
            self.cursor = self._raw_cursor
            return
        a_uv = raycast.world_to_plane_uv(a3, origin, right, up)
        c_uv = raycast.world_to_plane_uv(c3, origin, right, up)
        lu, lv = grid.lock_distance(a_uv, c_uv, v)
        world = raycast.plane_uv_to_world(lu, lv, origin, right, up)
        screen = raycast.world_to_screen(region, rv3d, world)
        self.cursor = (screen[0], screen[1]) if screen is not None \
            else self._raw_cursor

    # --- vertex / edge snap (v0.2) --------------------------------------

    def _collect_snap_geometry(self, context):
        """Gather the snap targets once (nothing moves during the modal)."""
        self._geo = snapping.collect_geo(context, get_prefs(context).snap_target)
        self._geo_enabled = self._geo.enabled
        if (self.geo and not self._geo.enabled
                and self._active_mesh(context) is not None):
            self.report({'INFO'}, tr("Vertex snap: mesh too dense, disabled"))

    def _geo_snap(self, context, screen_co):
        """Nearest vertex / midpoint / edge to the cursor as ((x, y), kind)."""
        region, rv3d = context.region, context.region_data
        hit = snapping.geo_snap_3d(region, rv3d, screen_co, self._geo,
                                   get_prefs(context).snap_pixels)
        if hit is None:
            return None
        s = raycast.world_to_screen(region, rv3d, hit[0])
        return ((s[0], s[1]), hit[1]) if s is not None else None

    def _grid_screen_verts(self, context):
        """Convert the visible world grid into a screen-space LINES vertex list."""
        region, rv3d = context.region, context.region_data
        origin, right, up, normal = self._plane_basis(context)
        us, vs = [], []
        for c in ((0, 0), (region.width, 0),
                  (0, region.height), (region.width, region.height)):
            p = raycast.ray_to_plane(region, rv3d, c, origin, normal)
            if p is None:
                return []  # plane edge-on: grid cannot be drawn
            u, v = raycast.world_to_plane_uv(p, origin, right, up)
            us.append(u); vs.append(v)
        segs = grid.world_grid_segments(min(us), max(us), min(vs), max(vs),
                                        self.grid_size)
        verts = []
        for (u1, v1), (u2, v2) in segs:
            a = raycast.world_to_screen(
                region, rv3d, raycast.plane_uv_to_world(u1, v1, origin, right, up))
            b = raycast.world_to_screen(
                region, rv3d, raycast.plane_uv_to_world(u2, v2, origin, right, up))
            if a is not None and b is not None:
                verts.append((a[0], a[1]))
                verts.append((b[0], b[1]))
        return verts

    # --- visual feedback ------------------------------------------------

    def _shape_corners(self, a, b):
        """The two-point shape corners from diagonal/center a and edge b, in
        whatever 2D space a and b live in (screen pixels or plane u,v meters).
        POLY is handled by the caller."""
        return cutshape.shape_points(self.shape, a, b, self._shape_sides(),
                                     self.arc_sweep)

    def _shape_sides(self):
        """A circle is always smooth; [ ] only changes the sided shapes."""
        return cutshape.CIRCLE_SEGMENTS if self.shape == 'CIRCLE' else self.sides

    def _shape_screen_points(self, context):
        if self.shape == 'POLY':
            pts = list(self.points)
            if pts:
                pts = pts + [self.cursor]
            return pts
        if not self.points:
            return []
        a = self.points[0]
        b = self.points[1] if len(self.points) > 1 else self.cursor
        # VIEW faces the camera -> a screen-aligned outline is correct. On a
        # fixed plane (SURFACE/EDGES/X/Y/Z) build the shape in the plane's (u, v)
        # meter space instead, so its edges line up with the surface grid and the
        # preview foreshortens onto the plane (in-plane, on-surface feel)
        # rather than reading as a flat screen overlay.
        if self.plane == 'VIEW':
            return self._shape_corners(a, b)
        return self._plane_shape_screen(context, a, b)

    def _plane_shape_screen(self, context, a, b):
        """Build a two-point shape on the active fixed plane: convert the two
        screen anchors to the plane's (u, v) meters, lay out the box/circle/n-gon
        there (so it is plane-axis-aligned), then project each corner back to
        screen for display. Falls back to a screen-space outline if the plane is
        edge-on or a corner projects off-screen."""
        region, rv3d = context.region, context.region_data
        origin, right, up, normal = self._plane_basis(context)
        a3 = raycast.ray_to_plane(region, rv3d, a, origin, normal)
        b3 = raycast.ray_to_plane(region, rv3d, b, origin, normal)
        if a3 is None or b3 is None:
            return self._shape_corners(a, b)
        a_uv = raycast.world_to_plane_uv(a3, origin, right, up)
        b_uv = raycast.world_to_plane_uv(b3, origin, right, up)
        out = []
        for u, v in self._shape_corners(a_uv, b_uv):
            w = raycast.plane_uv_to_world(u, v, origin, right, up)
            s = raycast.world_to_screen(region, rv3d, w)
            if s is None:
                return self._shape_corners(a, b)
            out.append((s[0], s[1]))
        return out

    def _draw_px(self, context):
        prefs = get_prefs(context)
        region = context.region
        self._sync_points_from_world(context)  # keep a fixed-plane shape anchored

        if self.snap and self._frozen is None:
            hud.draw_grid(self._grid_screen_verts(context),
                          tuple(prefs.grid_color))

        # Dynamic alignment guides: light up a full-span dashed line whenever the
        # live cursor is square (same screen X or Y) with a placed point -- the
        # BoxCutter-style hint that the next corner lines up with an earlier one.
        if self.points and self.cursor is not None and self._frozen is None:
            hud.draw_alignment_guides(region, self.points, self.cursor)

        width = prefs.line_width * context.preferences.system.ui_scale
        if self._frozen is not None:
            for loop in self._frozen_screen_loops(context):
                hud.draw_shape(loop, tuple(prefs.line_color), closed=True,
                               width=width)
        else:
            pts = self._shape_screen_points(context)
            closed = self.shape != 'POLY' or len(self.points) >= 2
            hud.draw_shape(pts, tuple(prefs.line_color), closed=closed,
                           width=width)
            hud.draw_points(self.points, tuple(prefs.line_color))

        # if vertex/edge snap caught, mark the cursor with the premium ring + dot
        # marker, colored by its kind (shared with every other draw tool).
        if self._snap_hit is not None:
            point, kind = self._snap_hit
            col = _SNAP_COLORS.get(kind, (1.0, 1.0, 1.0, 1.0))
            hud.draw_snap_marker(point, color=col)

        accent = tuple(prefs.line_color)[:3] + (1.0,)
        lines = [self._status_line()]
        active = self._active_settings()
        if active:
            lines.append(("   ".join(active), accent))
        measure = (self._depth_label() if self._frozen is not None
                   else self._measure(context))
        if measure:
            lines.insert(0, (measure, accent))
            # ...and at the cursor, where the eyes already are.
            at = self._mouse_px if self._frozen is not None else self.cursor
            hud.draw_cursor_label(at, measure, accent=accent)
        edge = hud.draw_hud(region, lines, title="Draw", accent=accent)
        hud.draw_shortcut_bar(region, self._chips(), accent=accent, left=edge)
        if hud.keys_shown():
            hud.draw_key_list(region, keys.DRAW_KEYS, accent=accent)

    def _frozen_screen_loops(self, context):
        """The finished outline's loops (vent slats, copies and all) on screen."""
        region, rv3d = context.region, context.region_data
        out = []
        for corners, _d in self._corner_sets(self._cut_recipe(context, ())):
            pts = [raycast.world_to_screen(region, rv3d, c) for c in corners]
            if all(p is not None for p in pts):
                out.append([(p[0], p[1]) for p in pts])
        return out

    def _depth_label(self):
        if self.typed:
            return tr("Depth: %s") % self.typed
        if self.depth <= 1e-6:
            return tr("Depth: automatic") if self.mode == 'JOIN' \
                else tr("Depth: all the way through")
        return tr("Depth: %s") % hud.length(self.depth)

    def _status_line(self):
        """Operation, shape and plane in words, plus where the plane came from
        when that needs saying."""
        plane = tr("Plane: %s") % tr(_PLANE_NAMES[self.plane])
        if self.plane == 'SURFACE' and self._surface_miss:
            plane += "  " + tr("(no face here: using the view)")
        elif self.plane == 'EDGES':
            plane += "  " + tr("(Ctrl+Click an edge to align to it)")
        return "  ·  ".join((tr(_MODE_NAMES[self.mode]),
                             tr(_SHAPE_NAMES[self.shape]), plane,
                             tr("Live") if self.nd else tr("Permanent")))

    def _active_settings(self):
        """The in-draw settings that differ from a plain cut."""
        bits = []
        if self.typed and self._frozen is None:
            bits.append(tr("Size: %s") % self.typed)
        if abs(self.inset) > 1e-9:
            bits.append(tr("Inset %s") % hud.length(self.inset))
        if abs(self.rotation) > 1e-9:
            bits.append(tr("Rotated %.0f°") % math.degrees(self.rotation))
        if self.array_count > 1:
            axis = (tr("Radial") if self.array_axis == 'RADIAL'
                    else self.array_axis)
            bits.append(tr("Array x%d %s") % (self.array_count, axis))
        if self.mirror_axis:
            bits.append(tr("Mirror %s") % self.mirror_axis)
        if abs(self.plane_spin) > 1e-9:
            bits.append(tr("Grid rotated %.0f°") % math.degrees(self.plane_spin))
        for on, text in ((self._forced_main_key is not None, "Main edge set"),
                         (self.grid_origin is not None, "Grid origin set"),
                         (self.bevel_cut, "Bevelled edge"),
                         (self.cutter_bevel, "Bevelled cutter"),
                         (self.live_bool, "Boolean preview"),
                         (self.orientation == 'PROJECT', "Perspective cut")):
            if on:
                bits.append(tr(text))
        if self.depth > 1e-6 and self._frozen is None:
            bits.append(tr("Depth: %s") % hud.length(self.depth))
        if self.snap:
            bits.append(tr("Grid %s") % hud.length(self.grid_size))
        return bits

    def _chips(self):
        """The few keys that matter in this step; F1 lists the rest."""
        tail = [("F1", "All Keys", hud.keys_shown()), ("Esc", "Cancel")]
        if self._stamping:
            return [("Click", "Place"), (", .", "Rotate"),
                    ("Ctrl+Wheel", "Size"), ("PgUp/Dn", "Depth")] + tail
        if self._frozen is not None:
            return [("Click", "Apply"), ("0-9", "Exact"), ("T", "Through"),
                    ("R", "Last Depth"), ("Backspace", "Shape")] + tail
        chips = [("Tab", _MODE_NAMES[self.mode]),
                 ("Q-I", _SHAPE_NAMES[self.shape]),
                 ("< >", _PLANE_NAMES[self.plane])]
        if self.shape == 'POLY':
            chips.append(("Enter", "Close"))
        elif self.shape in {'NGON', 'SLOT', 'STAR', 'ARC', 'VENT'}:
            chips.append(("[ ]", "Sides"))
        return chips + tail

    def _measure(self, context):
        """Return the world-scale size of the shape being drawn, in meters."""
        if not self.points:
            return ""
        region, rv3d = context.region, context.region_data
        origin, right, up, normal = self._plane_basis(context)

        def uv(screen_co):
            p = raycast.ray_to_plane(region, rv3d, screen_co, origin, normal)
            if p is None:
                return None
            return raycast.world_to_plane_uv(p, origin, right, up)

        a = uv(self.points[0])
        b = uv(self.points[1] if len(self.points) > 1 else self.cursor)
        if a is None or b is None:
            return ""
        size = tr("Size: %s x %s") % (hud.length(abs(b[0] - a[0])),
                                      hud.length(abs(b[1] - a[1])))
        r = ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5
        radius = tr("Radius: %s") % hud.length(r)
        if self.shape in {'BOX', 'SLOT'}:
            return size
        if self.shape == 'VENT':
            return size + "   " + tr("Slats: %d") % self.sides
        if self.shape == 'CIRCLE':
            return radius + "   " + tr("Diameter: %s") % hud.length(2 * r)
        if self.shape == 'NGON':
            return tr("Sides: %d") % self.sides + "   " + radius
        if self.shape == 'STAR':
            return tr("Points: %d") % self.sides + "   " + radius
        if self.shape == 'ARC':
            return (tr("Sweep: %.0f°") % math.degrees(self.arc_sweep)
                    + "   " + radius)
        # POLY: point count + last segment length
        text = tr("Points: %d") % len(self.points)
        last = uv(self.points[-1])
        cur = uv(self.cursor)
        if last is not None and cur is not None:
            text += "   " + tr("Segment: %s") % hud.length(
                ((cur[0] - last[0]) ** 2 + (cur[1] - last[1]) ** 2) ** 0.5)
        return text

    # --- live 3D preview -------------------------------------------------

    def _preview_screen_points(self, context):
        """Screen points defining the in-progress shape, including the hovering
        cursor (so the volume previews the segment being drawn)."""
        if self.shape == 'POLY':
            pts = list(self.points)
            if self.points:
                pts = pts + [self.cursor]
            return pts
        return self._shape_screen_points(context)

    def _plane_recipe(self, context, screen_pts):
        """The drawn outline on its plane as a `core.cutshape` recipe, without the
        live settings; None when it can't be projected (plane edge-on)."""
        region, rv3d = context.region, context.region_data
        origin, right, up, normal = self._plane_basis(context)

        def to_uv(p):
            c = raycast.ray_to_plane(region, rv3d, p, origin, normal)
            if c is None:
                return None
            return tuple(raycast.world_to_plane_uv(c, origin, right, up))

        outline = [to_uv(p) for p in screen_pts]
        if any(p is None for p in outline):
            return None
        anchors = (None, None)
        if self.shape != 'POLY' and self.points:
            b = self.points[1] if len(self.points) > 1 else self.cursor
            anchors = (to_uv(self.points[0]), to_uv(b))
        return dict(
            cutshape.DEFAULTS, shape=self.shape, a=anchors[0], b=anchors[1],
            sides=self._shape_sides(), sweep=self.arc_sweep, outline=outline,
            basis=tuple(tuple(v) for v in (origin, right, up, normal)))

    def _cut_recipe(self, context, screen_pts):
        """The outline -- the finished one, else `screen_pts` -- plus every live
        setting, or None when it can't be projected. All the shape math runs from
        this dict, and a non-destructive cutter keeps it so the cut stays
        editable."""
        recipe = self._frozen or self._plane_recipe(context, screen_pts)
        if recipe is None:
            return None
        apex = self._project_apex(context.region_data)
        return dict(
            recipe, rotation=self.rotation, inset=self.inset,
            vent_ratio=(recipe['vent_ratio'] if self._stamping
                        else get_prefs(context).draw_vent_ratio),
            array_count=self.array_count, array_axis=self.array_axis,
            array_step=self.grid_size, mirror_axis=self.mirror_axis,
            mirror_origin=tuple(self._home(context)),
            depth=self._thickness(context, recipe['basis']), side=self._cut_side(),
            apex=tuple(apex) if apex is not None else None,
            chamfer=self.cutter_bevel and self.mode != 'JOIN')

    def _cut_side(self):
        """Which side of the plane an explicit depth lies on. A picked SURFACE has
        an inside and an outside: cuts go in, added volume stands out. On the
        other planes it is the side the mouse went to (a new solid stands on its
        plane by default). Auto depth pierces both ways, and a PROJECT taper is
        anchored on the plane, so both stay centred."""
        if self.depth <= 1e-6 or self.orientation == 'PROJECT':
            return 0
        if self.plane == 'SURFACE' and not self._surface_miss:
            return 1 if self.mode in {'MAKE', 'JOIN'} else -1
        if self._depth_side == 0 and self.mode == 'JOIN' and self.plane != 'VIEW':
            return 1
        return self._depth_side

    @staticmethod
    def _corner_sets(recipe):
        """The recipe's world corner loops as [(Vector corners, direction)]."""
        return [([Vector(c) for c in loop], Vector(d))
                for loop, d in cutshape.world_sets(recipe)]

    def _build_preview_mesh(self, context):
        """Build the real 3D cutter volume (or FACE mesh) for the shape currently
        on screen, in world space. Returns mesh data or None when the shape is not
        yet valid (too few points, edge-on plane, self-intersecting, ...)."""
        screen_pts = ()
        if self._frozen is None:
            screen_pts = self._preview_screen_points(context)
            if len(screen_pts) < 3:
                return None
            if self.shape == 'POLY' and grid.is_self_intersecting(screen_pts):
                return None
        if self.mode == 'KNIFE':
            return None  # scoring only -> the 2D outline is the whole preview
        recipe = self._cut_recipe(context, screen_pts)
        if recipe is None:
            return None
        if self.mode == 'FACE':
            return geometry.build_faces(self._corner_sets(recipe),
                                        name="hf_preview")
        # The chamfer is left out of the cage: it would bevel on every move.
        return geometry.build_cutter(dict(recipe, chamfer=False),
                                     name="hf_preview")

    # Fallback cutter depth when there is no target to measure (the active
    # object vanished mid-draw): a metre pierces anything at hand-drawn scale.
    _FALLBACK_THICKNESS = 1.0

    def _thickness(self, context, basis):
        """Cutter depth: the explicit live thickness (PgUp/PgDn) when set, else a
        depth large enough to pierce all targets."""
        if self.depth > 1e-6:
            return self.depth
        origin, _right, _up, normal = basis
        t = geometry.pierce_thickness(self._targets(context), origin, normal,
                                      self._FALLBACK_THICKNESS)
        # Along slanted camera rays the same thickness reaches less deep.
        return t * 1.5 if self.orientation == 'PROJECT' else t

    def _project_apex(self, rv3d):
        """World-space camera position for PROJECT orientation, else None. Each
        cutter corner is extruded along its own ray from this apex, giving the
        perspective taper of Blender's Polyline Trim Project mode. Returns None
        for FIXED, or in an orthographic view (parallel rays -> same as FIXED)."""
        if (self.orientation != 'PROJECT' or rv3d is None
                or not rv3d.is_perspective):
            return None
        return rv3d.view_matrix.inverted_safe().translation.copy()

    def _preview_signature(self):
        """A cheap hashable snapshot of everything that determines the live cutter
        volume. Two consecutive modal events with an equal signature build an
        identical cage, so the rebuild can be skipped. The placed points are kept
        in current-view screen space (re-anchored every event by
        `_sync_points_from_world`), so an orbit/zoom changes them and forces a
        rebuild; the world-space cage is regenerated from those + the cursor."""
        origin = self.grid_origin
        return (
            self.shape, self.mode, self.sides, round(self.arc_sweep, 5),
            round(self.inset, 5), round(self.rotation, 5),
            self.array_count, self.array_axis, self.mirror_axis,
            self.cutter_bevel, self.orientation, round(self.depth, 5),
            round(self.grid_size, 6), self.plane, round(self.plane_spin, 5),
            None if origin is None
            else (round(origin.x, 4), round(origin.y, 4), round(origin.z, 4)),
            (round(self.cursor[0], 1), round(self.cursor[1], 1)),
            tuple((round(p[0], 1), round(p[1], 1)) for p in self.points),
            self.live_bool, self._depth_side,
            None if self._frozen is None
            else (self._frozen['basis'], tuple(self._frozen['outline'])),
        )

    def _update_preview(self, context):
        """Refresh the live preview object. Shown as a wireframe drawn in front,
        non-selectable, so it reads as a cutter cage over the model and never
        interferes with picking. When the live boolean preview is on, a temporary
        Boolean modifier on the target then shows the actual cut result."""
        if self.edit:
            return  # Edit Mode: the 2D shape outline is the preview (no cage)
        # The modal rebuilds the preview on every event (mouse-move included). Within
        # one snapped grid cell the signature is stable, so skip the bmesh rebuild +
        # live-boolean re-evaluation when nothing relevant changed -- the dominant
        # responsiveness win while dragging. A missing cage forces a rebuild even on
        # a stable signature.
        sig = self._preview_signature()
        if sig == self._preview_sig and self._preview is not None:
            return
        self._preview_sig = sig
        try:
            mesh = self._build_preview_mesh(context)
        except Exception:  # noqa: BLE001 -- preview must never break the modal
            mesh = None
        if mesh is None:
            self._clear_preview()
        elif self._preview is None:
            self._preview = bpy.data.objects.new("hf_preview", mesh)
            context.collection.objects.link(self._preview)
            self._preview.display_type = 'WIRE'
            self._preview.show_in_front = True
            self._preview.hide_select = True
        else:
            old = self._preview.data
            self._preview.data = mesh
            if old is not None and old.users == 0:
                bpy.data.meshes.remove(old)
        self._sync_live_boolean(context)

    def _clear_preview(self):
        if self._preview is not None and self._preview.name in bpy.data.objects:
            data = self._preview.data
            bpy.data.objects.remove(self._preview, do_unlink=True)
            if data is not None and data.users == 0:
                bpy.data.meshes.remove(data)
        self._preview = None

    # --- live boolean preview (the actual cut result, drawn before commit) ----

    @staticmethod
    def _world_aabb(obj):
        """World-space axis-aligned bounding box of `obj` (its local bound_box
        corners transformed by matrix_world), as (min, max) for the pure
        core.preview_cache overlap test. None for an object with no bounds."""
        mw = obj.matrix_world
        corners = [mw @ Vector(c) for c in obj.bound_box]
        return preview_cache.aabb([(c.x, c.y, c.z) for c in corners])

    @staticmethod
    def _eval_vert_count(context, obj):
        """The vertex count the live boolean will actually be evaluated against.
        `obj.data.vertices` is the wrong measure: a target carrying Subdivision /
        Array / Mirror -- the very stack core.modifiers sorts for us -- passes any
        cap on its base cage while the evaluated mesh is orders of magnitude
        heavier, which is exactly the case the cap exists to skip. Falls back to
        the base mesh if the evaluated copy is unavailable."""
        try:
            dg = context.evaluated_depsgraph_get()
            return len(obj.evaluated_get(dg).data.vertices)
        except (AttributeError, ReferenceError, RuntimeError):
            return len(obj.data.vertices)

    def _clear_live_boolean(self, context):
        """Strip the live-preview boolean modifier(s) via the LivePreviewCommand.
        Idempotent; called before the real cut on commit and on cancel."""
        if self._live_cmd is not None:
            self._live_cmd.clear(context)
        self._live_targets = None
        self._live_gate.reset()

    def _sync_live_boolean(self, context):
        """Show the actual boolean RESULT on the target(s) while drawing, through
        the named base.LivePreviewCommand: a temporary Boolean modifier pointing
        at the live cutter cage, so Blender's viewport evaluates the real
        subtraction/union as the shape changes. Active only for the boolean modes
        (Cut/Make/Intersect) with a valid cutter, the live preview on, and the
        target light enough; stripped otherwise. The temp modifier is always
        removed before the real cut (see `_commit`).

        High-poly guard (core/preview_cache): a target is previewed only when it
        is under the vertex cap AND its world bounding box actually overlaps the
        cutter cage's -- so a heavy mesh the cut isn't near never carries the temp
        modifier. A distance gate then skips re-pointing the modifiers on sub-grid
        cursor jitter, so the boolean isn't re-evaluated every frame while idle."""
        op = {'CUT': 'DIFFERENCE', 'MAKE': 'UNION',
              'INTERSECT': 'INTERSECT'}.get(self.mode)
        if not (self.live_bool and op is not None and self._preview is not None):
            self._clear_live_boolean(context)
            return
        cap = get_prefs(context).live_preview_max_verts
        # Pad the cutter box a touch so a target just grazing the cut still counts.
        cutter_box = preview_cache.expand_aabb(
            self._world_aabb(self._preview), self.grid_size * 0.5)
        targets = [
            t for t in self._targets(context)
            if self._eval_vert_count(context, t) <= cap
            and preview_cache.boxes_overlap(cutter_box, self._world_aabb(t))]

        if self._live_cmd is None:
            self._live_cmd = base.LivePreviewCommand(self._preview, op)
            self._live_cmd.execute()
        # Always re-sync when the target set, the operation, or the cutter object
        # changed (a modifier must be added / stripped / retargeted); otherwise
        # let the distance gate throttle redundant re-points on tiny cursor moves.
        # (The preview object keeps its identity across frames -- only its mesh
        # data is swapped -- so Blender re-evaluates the boolean when the cage
        # changes even on a gated frame.)
        # Identify the target set by name (stable across frames -- bpy wrapper
        # identity / id() is not), so the gate can actually recognise "same set".
        target_ids = frozenset(t.name for t in targets)
        changed = (target_ids != self._live_targets
                   or op != self._live_cmd.operation
                   or self._live_cmd.cutter is not self._preview)
        center = None
        if cutter_box is not None:
            lo, hi = cutter_box
            center = tuple((lo[i] + hi[i]) * 0.5 for i in range(3))
        if not changed and center is not None \
                and not self._live_gate.should_update(center):
            return
        self._live_targets = target_ids
        # The wire cutter cage is rebuilt each frame, so re-point every sync.
        self._live_cmd.cutter = self._preview
        self._live_cmd.operation = op
        self._live_cmd.refresh(targets)

    # --- geometry application -------------------------------------------

    def _commit(self, context):
        self._clear_live_boolean(context)  # strip temp preview mods before the cut
        self._clear_preview()  # drop the visual cage before building the real one
        try:
            self._build_and_apply(context)
        except Exception as ex:  # close the draw mode cleanly
            self.report({'ERROR'}, f"Hardflow: {ex}")
        self._cleanup(context)
        return {'FINISHED'}

    def _build_and_apply(self, context):
        prefs = get_prefs(context)

        screen_pts = ()
        if self._frozen is None:
            # POLY: on commit only the clicked points; do not include the
            # hovering cursor.
            if self.shape == 'POLY':
                screen_pts = list(self.points)
            else:
                screen_pts = self._shape_screen_points(context)
            if len(screen_pts) < 3:
                return
            # A self-intersecting polygon produces a broken cutter.
            if self.shape == 'POLY' and grid.is_self_intersecting(screen_pts):
                self.report({'WARNING'},
                            "Polygon self-intersects; cut cancelled")
                return

        recipe = self._cut_recipe(context, screen_pts)
        if recipe is None:
            self.report({'WARNING'}, "Plane edge-on; shape could not be projected")
            return
        sets = self._corner_sets(recipe)
        if not self._stamping:
            self._remember()         # for the G stamp/repeat key
        if self.depth > 1e-6:
            HARDFLOW_OT_draw._LAST_DEPTH = self.depth

        # Edit Mode: write the shape straight into the active edit-mesh -- faces
        # for MAKE/FACE, knife scores for CUT/SLICE/KNIFE -- no cutter object.
        if self.edit:
            self._build_and_apply_edit(context, sets)
            return

        # FACE: not boolean; create a face object from the drawn shape(s).
        if self.mode == 'FACE':
            self._build_face(context, sets)
            return

        # KNIFE: zero-depth score on the active mesh, no boolean.
        if self.mode == 'KNIFE':
            self._knife_object(context, sets)
            return

        # JOIN: add the drawn volume as its own solid object, no boolean (parity
        # with Blender's Polyline Trim "Join" mode).
        if self.mode == 'JOIN':
            self._build_solid(context, recipe)
            return

        targets = self._targets(context)
        if not targets:
            # The active mesh went away mid-draw (selection changed, object
            # deleted): say so instead of building a cutter nothing can cut.
            self.report({'WARNING'}, "No mesh target to cut -- select one")
            return
        # Array/Mirror copies are baked into one cutter mesh.
        cutter_mesh = geometry.build_cutter(recipe)
        if cutter_mesh is None:
            self.report({'WARNING'}, "Invalid shape")
            return
        cutter = bpy.data.objects.new("hf_cutter", cutter_mesh)
        context.collection.objects.link(cutter)

        solver = prefs.default_solver if self.solver == 'DEFAULT' else self.solver
        if self.nd:
            cut_params.attach(cutter, recipe)   # keeps the cut editable
            self._apply_nondestructive(context, targets, cutter, solver)
        else:
            self._apply_destructive(context, targets, cutter, solver)
        if self.bevel_cut:
            self._bevel_on_cut(targets)
        # Cut-to-Trim bridge: route a pipe / panel line along the drawn boundary,
        # draped onto the (now cut) surface -- the Hard-Surface -> Decal link.
        self._auto_trim(context, sets, targets)

    # --- Cut-to-Trim bridge (Hard-Surface -> Decal) ---------------------

    def _trim_collection(self, context):
        """Get/create the collection that gathers the auto cut-boundary trims."""
        return ensure_collection(context, "Hardflow Trim")

    def _auto_trim(self, context, sets, targets):
        """Route a pipe / panel line along the drawn cut boundary (draped onto the
        active target so it hugs the recess) -- so a boolean cut is instantly
        detailed with a panel line / cable, like scoring with a knife and having
        the seam appear. The drawn footprint IS the boundary, so it always matches
        the cut. Non-destructive: separate curve objects in a 'Hardflow Trim'
        collection, parented to the target. Wrapped so a failure never aborts the
        cut that already succeeded."""
        prefs = get_prefs(context)
        mode = prefs.auto_trim_after_cut
        if mode == 'OFF' or not sets or not targets:
            return
        radius = prefs.auto_trim_radius
        lift = prefs.auto_trim_lift
        if mode == 'PANEL' and lift == 0.0:
            lift = -radius            # a panel line sits slightly recessed
        target = targets[0]
        try:
            coll = self._trim_collection(context)
            made = 0
            for corners, _vd in sets:
                ring = transform.dedup_ring([(c.x, c.y, c.z) for c in corners])
                if len(ring) < 3:
                    continue
                draped = snapping.drape_path(context, ring, segments=4,
                                             lift=lift, target='ACTIVE')
                pts = [(v.x, v.y, v.z) for v in draped]
                curve = geometry.build_pipe(pts, radius=radius, name="HF_Trim",
                                            closed=True)
                if curve is None:
                    continue
                obj = bpy.data.objects.new("HF_Trim", curve)
                coll.objects.link(obj)
                obj.parent = target
                obj.matrix_parent_inverse = target.matrix_world.inverted_safe()
                made += 1
            if made:
                self.report({'INFO'},
                            "Cut-to-Trim: %d boundary line(s) added" % made)
        except Exception as ex:  # noqa: BLE001 -- the cut already committed
            self.report({'WARNING'}, "Cut-to-Trim skipped: %s" % ex)

    # --- stamp / repeat last shape (v1.4, repeat / stamp) ---------------

    _LAST = None  # class-level: the last committed shape, replayed with G

    _STAMP_KEYS = ('shape', 'mode', 'sides', 'plane', 'inset', 'rotation',
                   'array_count', 'array_axis', 'mirror_axis', 'bevel_cut',
                   'orientation', 'depth', '_depth_side')

    def _remember(self):
        """Snapshot the just-committed shape (clicked points + all parameters) so
        the next draw session can replay it with G."""
        data = {'points': list(self.points)}
        for key in self._STAMP_KEYS:
            data[key] = getattr(self, key)
        HARDFLOW_OT_draw._LAST = data

    def _stamp_last(self, context):
        """Replay the previous shape+size+params at the same screen location."""
        last = HARDFLOW_OT_draw._LAST
        if last is None or len(last['points']) < 2:
            self.report({'INFO'}, "No previous shape to stamp")
            return {'RUNNING_MODAL'}
        for key in self._STAMP_KEYS:
            setattr(self, key, last[key])
        self.points = list(last['points'])
        # Stamp replays the stored screen points in the current view and commits
        # immediately, so there are no live anchors to keep in sync.
        self.world_points = []
        self._clear_live_boolean(context)
        self._clear_preview()
        try:
            self._build_and_apply(context)
        except Exception as ex:  # noqa: BLE001
            self.report({'ERROR'}, f"Hardflow: {ex}")
        self._cleanup(context)
        return {'FINISHED'}

    def _save_settings(self, context):
        """Write the live HUD toggles back to the addon preferences so the next
        draw session starts with them. Saves the session-level settings shown in
        the status line (snap/geo/ND, grid spacing, N-gon sides, plane); shape
        and mode stay per-entry-point (driven by the menu/pie item)."""
        prefs = get_prefs(context)
        prefs.snap_enabled = self.snap
        prefs.geo_snap = self.geo
        prefs.non_destructive = self.nd
        prefs.grid_world = self.grid_size
        prefs.ngon_sides = self.sides
        prefs.default_plane = self.plane
        self.report({'INFO'}, "Hardflow: draw settings saved as default")

    def _targets(self, context):
        """If multi-object mode is on, all selected meshes (CUT/MAKE); otherwise
        only the active object. SLICE/FACE always operate on the active one.

        Always a list of real meshes: the active object can be None (or a
        non-mesh) when the selection changes mid-draw, and every caller used to
        have to filter that out -- _sync_live_boolean did, _thickness did not,
        so measuring it raised inside the preview."""
        if (get_prefs(context).multi_object
                and self.mode in {'CUT', 'MAKE', 'INTERSECT'}):
            sel = [o for o in context.selected_objects if o.type == 'MESH']
            if sel:
                return sel
        active = context.active_object
        if active is not None and active.type == 'MESH':
            return [active]
        return []

    def _build_face(self, context, sets):
        """Create a new face object from the drawn shape(s) -- one n-gon per
        Array/Mirror copy, all in one mesh (create face)."""
        mesh = geometry.build_faces(sets)
        if mesh is None:
            self.report({'WARNING'}, "Invalid face")
            return
        obj = bpy.data.objects.new("Hardflow_Face", mesh)
        context.collection.objects.link(obj)
        for o in list(context.selected_objects):
            o.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj

    def _build_solid(self, context, recipe):
        """JOIN: create a separate solid object from the drawn shape(s) -- the
        extruded prism volume, added to the scene without any boolean. The
        Polyline Trim "Join" mode: block out new geometry next to the model."""
        mesh = geometry.build_cutter(recipe)
        if mesh is None:
            self.report({'WARNING'}, "Invalid shape")
            return
        obj = bpy.data.objects.new("Hardflow_Solid", mesh)
        context.collection.objects.link(obj)
        for o in list(context.selected_objects):
            o.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj

    def _knife_object(self, context, sets):
        """KNIFE in Object Mode: score the drawn loop(s) onto the active mesh
        (zero-depth, no boolean). Prefers Blender's view-accurate `knife_project`,
        which clips the score to the exact drawn outline; falls back to the
        footprint-restricted object-data knife when the viewport operator can't
        run (no region / edge-on plane / projection failure)."""
        if self._knife_project_object(context, sets):
            return
        obj = context.active_object
        mw_inv = obj.matrix_world.inverted_safe()
        rot = mw_inv.to_3x3()
        scored = 0
        for corners, vd in sets:
            local = [mw_inv @ c for c in corners]
            scored += geometry.knife_polygon(obj, local, (rot @ vd).normalized())
        if scored == 0:
            self.report({'WARNING'}, "Knife cut scored nothing")

    def _knife_project_object(self, context, sets):
        """Pixel-accurate knife via `bpy.ops.mesh.knife_project`: build a wire
        cutter from the drawn loop(s) and project it along the *current* view onto
        the active mesh, so the score follows the exact drawn silhouette instead of
        a full-width bisect per face. Returns True on success, False to let
        `_knife_object` fall back to the footprint knife.

        Runs in the modal's own VIEW_3D context. The cutter must be the only OTHER
        selected object (the target alone enters Edit Mode -- both entering at once
        would leave knife_project with no projector), so we add it after the mode
        switch. Always restores Object Mode + the user's active object."""
        region = context.region
        rv3d = context.region_data
        obj = context.active_object
        if (region is None or rv3d is None or context.area is None
                or context.area.type != 'VIEW_3D' or obj is None
                or context.mode != 'OBJECT'):
            return False
        import bmesh
        cme = bpy.data.meshes.new("HF_KnifeCutter")
        bm = bmesh.new()
        built = 0
        for corners, _vd in sets:
            if len(corners) < 2:
                continue
            vs = [bm.verts.new((c.x, c.y, c.z)) for c in corners]
            for i in range(len(vs)):
                try:
                    bm.edges.new((vs[i], vs[(i + 1) % len(vs)]))
                except ValueError:
                    pass               # duplicate edge from a repeated corner
            built += 1
        if built == 0:
            bm.free()
            bpy.data.meshes.remove(cme)
            return False
        bm.to_mesh(cme)
        bm.free()
        cutter = bpy.data.objects.new("HF_KnifeCutter", cme)
        context.collection.objects.link(cutter)
        context.view_layer.update()
        ok = False
        try:
            with context.temp_override(area=context.area, region=region,
                                       region_data=rv3d):
                bpy.ops.object.select_all(action='DESELECT')
                context.view_layer.objects.active = obj
                obj.select_set(True)             # ONLY the target enters Edit Mode
                bpy.ops.object.mode_set(mode='EDIT')
                cutter.select_set(True)          # the projector (object-level)
                bpy.ops.mesh.select_all(action='SELECT')
                bpy.ops.mesh.knife_project(cut_through=False)
                bpy.ops.object.mode_set(mode='OBJECT')
            ok = True
        except Exception as ex:
            self.report({'WARNING'}, "knife_project failed (%s); using footprint"
                        % type(ex).__name__)
            try:
                if obj.mode != 'OBJECT':
                    with context.temp_override(area=context.area, region=region):
                        bpy.ops.object.mode_set(mode='OBJECT')
            except Exception:
                pass
            ok = False
        finally:
            if cutter.name in bpy.data.objects:
                bpy.data.objects.remove(cutter, do_unlink=True)
            try:
                context.view_layer.objects.active = obj
                obj.select_set(True)
            except Exception:
                pass
        return ok

    def _bevel_on_cut(self, targets):
        """Add a small angle-limited bevel to each cut target so the cut edge
        reads as chamfered without a second operator (v1.4 bevel-on-cut). The
        chamfer width scales to each target's size so it stays subtle on large
        objects and visible on small ones."""
        from math import radians
        for t in targets:
            if "HF_CutBevel" in t.modifiers:
                continue
            bev = t.modifiers.new("HF_CutBevel", 'BEVEL')
            bev.width = transform.adaptive_dimension(
                max(t.dimensions), fraction=0.01, min_value=0.0005, max_value=0.25)
            bev.segments = 2
            bev.limit_method = 'ANGLE'
            bev.angle_limit = radians(30.0)
            bev.harden_normals = True
            bev.use_clamp_overlap = True

    def _build_and_apply_edit(self, context, sets):
        """Edit Mode commit: project the drawn shape(s) into the active mesh.
        MAKE/JOIN/FACE add n-gon faces; CUT/SLICE/KNIFE score the loops onto the
        surface. Honours the same snap/grid/plane + in-draw pipeline."""
        obj = context.active_object
        mw_inv = obj.matrix_world.inverted_safe()
        rot = mw_inv.to_3x3()
        if self.mode in {'MAKE', 'FACE', 'JOIN'}:
            ok = False
            for corners, _vd in sets:
                ok |= geometry.edit_add_face(obj, [mw_inv @ c for c in corners])
            if not ok:
                self.report({'WARNING'}, "Invalid face")
            return
        # CUT / SLICE / KNIFE -> knife score along each loop's edge planes.
        scored = 0
        for corners, vd in sets:
            local = [mw_inv @ c for c in corners]
            scored += geometry.edit_knife_polygon(obj, local,
                                                  (rot @ vd).normalized())
        if scored == 0:
            self.report({'WARNING'}, "Knife cut scored nothing")

    def _apply_destructive(self, context, targets, cutter, solver):
        """Apply the cutter to the target(s) as an ATOMIC boolean chain: every cut
        commits, or on the first solver failure the whole chain rolls back -- never
        a half-cut target or a half-sliced pair (the crash-safety goal behind the
        Command-Pattern layer). Each cut is a base.BooleanCutCommand (the robust
        boolean path: solver fallback + cutter normal repair + diagnosis) run
        inside one MacroCommand, and the outcome is surfaced so a failed/degraded
        cut is never silent. Cleans up the cutter (and any spare slice duplicate)
        via finally even on failure. CUT/MAKE/INTERSECT support multiple targets;
        SLICE works on the first."""
        prefs = get_prefs(context)
        cleanup = prefs.cleanup_after_cut
        dissolve = prefs.cut_dissolve_ngons
        fix_shading = prefs.fix_shading_after_cut
        op = {'CUT': 'DIFFERENCE', 'MAKE': 'UNION',
              'INTERSECT': 'INTERSECT'}.get(self.mode)
        failures, fallbacks = [], []
        # Fix Shading: snapshot each target's clean normals BEFORE the cut, so the
        # transfer bound afterwards reflects the pre-cut surface onto the n-gons.
        # Map target name -> (helper, created_now): created_now is False when
        # capture_normal_source reused a helper from a prior successful cut, so a
        # rollback below leaves that still-referenced helper alone.
        normal_sources = {}
        if fix_shading:
            for t in targets:
                if t is not None and t.type == 'MESH':
                    created = not boolean.has_normal_source(t)
                    normal_sources[t.name] = (
                        boolean.capture_normal_source(context, t), created)

        # Build the chain. SLICE = DIFFERENCE on the target + INTERSECT on a
        # duplicate (kept as the carved-off piece); CUT/MAKE/INTERSECT = the same
        # op on every target. Each command snapshots its own target under a
        # distinct name so their rollbacks don't collide.
        other = None
        if self.mode == 'SLICE':
            other = boolean.duplicate_object(context, targets[0])
            cut_targets = [(targets[0], 'DIFFERENCE'), (other, 'INTERSECT')]
        else:  # CUT / MAKE / INTERSECT
            cut_targets = [(t, op) for t in targets]
        cmds = [base.BooleanCutCommand(context, tgt, cutter, bop, solver,
                                       snapshot_name="hf_cut_%d" % i)
                for i, (tgt, bop) in enumerate(cut_targets)]
        macro = command.MacroCommand(cmds, label="Boolean chain")

        try:
            try:
                macro.execute()      # atomic: a failing cut rolls the rest back
            except Exception as ex:  # noqa: BLE001 -- report, never crash the modal
                failures.append(str(ex))
            else:
                # Committed cleanly: post-process each cut target + note a drop to
                # the less-accurate FAST solver (a Manifold/EXACT auto-pick is an
                # equal-accuracy speed choice, so it stays quiet).
                for c, (tgt, _bop) in zip(cmds, cut_targets):
                    if c.solver_used == 'FAST' and solver != 'FAST':
                        fallbacks.append('FAST')
                    if cleanup:
                        geometry.cleanup_mesh(tgt)
                    if dissolve:
                        # Re-quad the n-gons the cut left (topology cleanup, opt-in).
                        geometry.dissolve_boolean_ngons(tgt)
                    # Fix Shading: bind the pre-cut normal snapshot back onto the
                    # cut target so its new n-gons shade flat, not smeared.
                    entry = normal_sources.get(tgt.name)
                    if entry is not None:
                        boolean.add_normal_transfer(tgt, entry[0])
            # A rolled-back slice leaves an inconsistent spare duplicate (its
            # target was restored); drop it (and its copied mesh) rather than
            # orphan it.
            if other is not None and failures:
                me = other.data
                if other.name in bpy.data.objects:
                    bpy.data.objects.remove(other, do_unlink=True)
                if me is not None and me.users == 0:
                    bpy.data.meshes.remove(me)
            # A failed cut leaves the targets untouched, so the pre-cut normal
            # snapshots are useless -- drop them rather than orphan hidden helpers.
            # BUT only the ones this cut created: a reused helper is still bound to
            # a prior successful cut's Data Transfer, so removing it would break
            # that earlier cut's shading.
            if failures and normal_sources:
                for src, created in normal_sources.values():
                    if not created:
                        continue
                    sme = src.data
                    if src.name in bpy.data.objects:
                        bpy.data.objects.remove(src, do_unlink=True)
                    if sme is not None and sme.users == 0:
                        bpy.data.meshes.remove(sme)
        finally:
            for c in cmds:
                c.free()             # drop every snapshot datablock
            bpy.data.objects.remove(cutter, do_unlink=True)
        self._report_boolean(failures, fallbacks)

    def _report_boolean(self, failures, fallbacks):
        """Tell the user what the boolean did: warn on failure (with the mesh
        diagnosis), note a solver fallback, otherwise stay quiet."""
        if failures:
            self.report({'WARNING'}, failures[0])
        elif fallbacks:
            self.report({'INFO'}, "Cut done (%s solver fallback)" % fallbacks[0])

    def _apply_nondestructive(self, context, targets, cutter, solver):
        """Leave a live modifier, stash the cutter in the 'Hardflow Cutters'
        collection."""
        op = {'CUT': 'DIFFERENCE', 'MAKE': 'UNION',
              'INTERSECT': 'INTERSECT'}.get(self.mode)
        if self.mode == 'SLICE':
            target = targets[0]
            other = boolean.duplicate_object(context, target)
            # Each half needs its OWN cutter, parented to that half. A single
            # shared cutter can only be parented to one half, so moving the other
            # half would leave its INTERSECT boolean pointing at a cutter that no
            # longer tracks it -- the slice would break on transform.
            cutter_other = boolean.duplicate_object(context, cutter,
                                                    name_suffix="_slice_cutter")
            boolean.add_boolean(target, cutter, 'DIFFERENCE', solver)
            boolean.add_boolean(other, cutter_other, 'INTERSECT', solver)
            boolean.stash_cutter(context, cutter, target)
            boolean.stash_cutter(context, cutter_other, other)
            cut_params.pair(cutter, cutter_other)   # edit one, both follow
            affected = [target, other]
        else:  # CUT / MAKE / INTERSECT
            for t in targets:
                boolean.add_boolean(t, cutter, op, solver)
            boolean.stash_cutter(context, cutter, targets[0])
            affected = list(targets)
        # A fresh HF_Bool appends to the BOTTOM of the stack -- below any existing
        # Bevel / Weighted Normal, which would cut the wrong (already-shaded)
        # result. Reorder into hard-surface order (booleans on top) so the live
        # preview matches a later bake.
        if get_prefs(context).sort_modifiers_after_cut:
            from .hardops import sort_modifier_stack
            for t in affected:
                sort_modifier_stack(t)

    def cancel(self, context):
        # Blender calls ot->cancel when it tears the modal handler down
        # externally (file read, window close, editor-type change, quit).
        # Without this nothing runs: the GPU draw handler stays registered
        # and fires against a dead operator on every redraw.
        self._cleanup(context)

    def _cleanup(self, context):
        try:
            if not self._stamping:   # a preset's values are its own
                self._store_session(self)   # carry the live settings over
        except Exception:  # noqa: BLE001 -- teardown must never raise
            pass
        self._clear_live_boolean(context)  # strip any temp preview mods first
        self._clear_preview()  # discards the cage on cancel; no-op after commit
        # Drop the placement journal: on commit the net change is the cutter (one
        # Blender undo step); on cancel the placements only touched the in-memory
        # point lists, which die with the operator -- so clear(), never undo_all().
        self._commands.clear()
        try:
            context.workspace.status_text_set(None)   # restore default hints
        except Exception:
            pass
        try:
            bpy.types.SpaceView3D.draw_handler_remove(self._handle, 'WINDOW')
        except (ValueError, AttributeError):
            pass
        if context.area is not None:
            context.area.tag_redraw()
