"""Record the README's tool demos (docs/gifs/*.gif) from the running add-on.

The clips are real: Blender opens a window, the script feeds the tools simulated
mouse and key events, and every frame is a screenshot of the 3D viewport with the
tool's own HUD. Two steps, because Blender's Python has no Pillow:

    set BLENDER_USER_RESOURCES=<an empty folder>      (keeps your settings out)
    blender --factory-startup --enable-event-simulate --no-window-focus
            --window-geometry 80 80 1180 760
            --python docs/record_demos.py -- <clip> <frames folder>
    python docs/record_demos.py <clip> <frames folder>    (needs Pillow)

`<clip>` is a key of CLIPS. Don't touch the window while it records.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

try:
    import bpy
except ImportError:
    bpy = None

MM = 0.001


# --- inside Blender -----------------------------------------------------------

class Recorder:
    """Runs a clip (a generator): each `yield` lets Blender handle the events sent
    so far, then takes one frame."""

    def __init__(self, name, out):
        self.name, self.out = name, out
        self.frames = []
        self.mouse = (600, 400)
        self.down = False
        self.caption = ""
        self.win = bpy.context.window_manager.windows[0]
        self.wait = 0

    # view

    @property
    def area(self):
        return next(a for a in self.win.screen.areas if a.type == 'VIEW_3D')

    @property
    def region(self):
        return next(r for r in self.area.regions if r.type == 'WINDOW')

    @property
    def rv3d(self):
        return self.area.spaces.active.region_3d

    def ctx(self):
        return bpy.context.temp_override(window=self.win, area=self.area,
                                         region=self.region)

    def at(self, x, y, z):
        """Window pixel of a world point given in millimetres."""
        from bpy_extras.view3d_utils import location_3d_to_region_2d
        from mathutils import Vector
        p = location_3d_to_region_2d(self.region, self.rv3d,
                                     Vector((x, y, z)) * MM)
        return int(self.region.x + p.x), int(self.region.y + p.y)

    # events

    def _send(self, kind, value, **mods):
        self.win.event_simulate(type=kind, value=value, x=self.mouse[0],
                                y=self.mouse[1], **mods)

    def move(self, to, steps=10):
        sx, sy = self.mouse
        for i in range(1, steps + 1):
            t = i / steps
            t = t * t * (3 - 2 * t)
            self.mouse = (int(sx + (to[0] - sx) * t), int(sy + (to[1] - sy) * t))
            self._send('MOUSEMOVE', 'NOTHING')
            yield 70

    def press(self):
        self.down = True
        self._send('LEFTMOUSE', 'PRESS')
        yield 90

    def release(self):
        self.down = False
        self._send('LEFTMOUSE', 'RELEASE')
        yield 90

    def click(self):
        yield from self.press()
        yield from self.release()

    def drag(self, a, b, steps=12):
        yield from self.move(a)
        yield from self.press()
        yield from self.move(b, steps)
        yield from self.release()

    def key(self, kind, char="", hold=220, **mods):
        kw = dict(mods, unicode=char) if char else mods
        self._send(kind, 'PRESS', **kw)
        self._send(kind, 'RELEASE', **mods)
        yield hold

    def wheel(self, up=True, n=3, **mods):
        for _ in range(n):
            self._send('WHEELUPMOUSE' if up else 'WHEELDOWNMOUSE', 'PRESS', **mods)
            yield 110

    def say(self, text, hold=0):
        self.caption = text
        if hold:
            yield hold

    def run(self, op, **kw):
        area, name = op.split(".")
        with self.ctx():
            getattr(getattr(bpy.ops, area), name)('INVOKE_DEFAULT', **kw)
        self._send('MOUSEMOVE', 'NOTHING')
        yield 200

    def select(self, obj):
        for o in bpy.context.view_layer.objects:
            o.select_set(o == obj)
        bpy.context.view_layer.objects.active = obj

    # loop

    def start(self, steps):
        self.steps, self.pending = steps, None
        bpy.app.timers.register(self._tick, first_interval=1.0)

    def _tick(self):
        try:
            if self.pending is not None:
                self._shot(self.pending)
                self.pending = None
                return 0.001
            self.pending = next(self.steps)
            self.area.tag_redraw()
            return 0.05
        except StopIteration:
            with open(os.path.join(self.out, "clip.json"), "w") as fh:
                json.dump(self.frames, fh)
            print("RECORDED", self.name, len(self.frames))
        except Exception:
            import traceback
            traceback.print_exc()
            print("FAILED", self.name)
        sys.stdout.flush()
        bpy.ops.wm.quit_blender()
        return None

    def _shot(self, hold):
        a = self.area
        path = os.path.join(self.out, "%04d.png" % len(self.frames))
        with self.ctx():
            bpy.ops.screen.screenshot_area(filepath=path, check_existing=False)
        self.frames.append({
            "file": os.path.basename(path), "ms": hold, "down": self.down,
            "mouse": (self.mouse[0] - a.x, a.height - (self.mouse[1] - a.y)),
            "text": self.caption})


def _box(name, size, at=(0, 0, 0), bevel=0.0):
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        for k in range(3):
            v.co[k] = (v.co[k] * size[k] + at[k]) * MM
    if bevel:
        bmesh.ops.bevel(bm, geom=[e for e in bm.edges if abs(
            e.verts[0].co.z - e.verts[1].co.z) > 1e-6], offset=bevel * MM,
            segments=6, affect='EDGES', profile=0.5)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _setup(rec, sidebar=False, distance=0.22, target=(0, 0, 0), pitch=48, yaw=28):
    from mathutils import Euler, Vector
    context = bpy.context
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    units = context.scene.unit_settings
    units.length_unit = 'MILLIMETERS'
    prefs = context.preferences.addons["hardflow"].preferences
    prefs.grid_world = 0.002
    prefs.default_plane = 'SURFACE'
    prefs.show_quickstart = False
    # the add-on's lengths are for metre-sized models; this part is 120 mm
    prefs.pipe_radius = 0.002
    prefs.cable_radius = 0.0015
    space = rec.area.spaces.active
    space.show_region_toolbar = False
    space.show_region_ui = sidebar
    space.show_region_hud = False
    space.show_gizmo = False
    space.clip_start, space.clip_end = 0.01, 10.0
    space.overlay.show_floor = False
    space.overlay.show_axis_x = space.overlay.show_axis_y = False
    space.overlay.show_cursor = False
    space.overlay.show_text = False
    space.overlay.show_object_origins = False
    space.overlay.show_stats = False
    sh = space.shading
    sh.type = 'SOLID'
    sh.light = 'STUDIO'
    sh.color_type = 'SINGLE'
    sh.single_color = (0.60, 0.63, 0.68)
    sh.show_cavity = True
    sh.cavity_type = 'BOTH'
    r = rec.rv3d
    r.view_perspective = 'PERSP'
    r.view_rotation = Euler((math.radians(pitch), 0, math.radians(yaw))
                            ).to_quaternion()
    r.view_location = Vector(target) * MM
    r.view_distance = distance
    return prefs


def _plate():
    return _box("Panel", (120, 80, 14), bevel=8)


def clip_draw_cut(rec):
    _setup(rec)
    rec.select(_plate())
    yield from rec.say("Draw on the model", 500)
    yield from rec.move(rec.at(-42, 22, 7), 6)
    yield from rec.say("Ctrl+Shift+D: draw")
    yield from rec.key('D', ctrl=True, shift=True, hold=500)
    yield from rec.say("Drag the shape")
    yield from rec.drag(rec.at(-42, 22, 7), rec.at(-4, -14, 7))
    yield from rec.say("Move for the depth, click")
    x, y = rec.mouse
    yield from rec.move((x + 3, y - 30), 14)
    yield 400
    yield from rec.click()
    yield 700
    yield from rec.say("W: circle")
    yield from rec.key('D', ctrl=True, shift=True)
    yield from rec.key('W', hold=400)
    yield from rec.drag(rec.at(34, 4, 7), rec.at(48, 4, 7))
    yield from rec.say("Click at once: all the way through")
    yield 600
    yield from rec.click()
    yield 1600


def clip_presets(rec):
    prefs = _setup(rec, sidebar=True, distance=0.26, target=(8, 0, 0))
    prefs.non_destructive = True
    ob = _plate()
    rec.select(ob)
    yield 1                      # the sidebar has tabs only once it is drawn
    ui = next(r for r in rec.area.regions if r.type == 'UI')
    ui.active_panel_category = "Hardflow"
    yield from rec.say("Place a ready-made cut", 700)
    yield from rec.run("mesh.hardflow_draw", preset='POCKET_40', mode='CUT')
    yield from rec.move(rec.at(-22, 10, 7), 14)
    yield 300
    yield from rec.click()
    yield 500
    rec.select(ob)
    yield from rec.say("M6 hole")
    yield from rec.run("mesh.hardflow_draw", preset='M6', mode='CUT')
    yield from rec.move(rec.at(40, -20, 7), 10)
    yield from rec.click()
    yield 400
    rec.select(ob)
    yield from rec.say("Live cuts stay editable")
    cut = next(m.object for m in ob.modifiers if m.type == 'BOOLEAN')
    for m in ob.modifiers:       # the cutters' wires would cover the holes
        m.object.hide_set(True)
    p = cut.hardflow_cut
    p.expanded = True
    yield 900
    for i in range(1, 13):
        p.width = (40 + i * 1.5) * MM
        yield 80
    for i in range(1, 13):
        p.corner_radius = (3 + i * 0.5) * MM
        yield 80
    yield 1500


def clip_vent_radial(rec):
    _setup(rec)
    rec.select(_plate())
    yield from rec.say("I: vent", 400)
    yield from rec.key('D', ctrl=True, shift=True)
    yield from rec.key('I', hold=400)
    yield from rec.drag(rec.at(-50, 26, 7), rec.at(-12, -26, 7))
    yield 400
    yield from rec.click()
    yield 800
    yield from rec.say("H: centre")
    yield from rec.move(rec.at(26, 0, 7), 8)
    yield from rec.key('D', ctrl=True, shift=True)
    yield from rec.key('W')
    yield from rec.key('H', hold=500)
    yield from rec.say("D, A: radial copies")
    yield from rec.move(rec.at(44, 0, 7), 8)
    for _ in range(3):
        yield from rec.key('D')
    for _ in range(5):
        yield from rec.key('A')
    yield from rec.drag(rec.at(44, 0, 7), rec.at(48, 0, 7), 8)
    yield 400
    yield from rec.click()
    yield 1700


def clip_push_pull(rec):
    _setup(rec, distance=0.20, target=(0, 0, 4))
    base = _box("Block", (70, 60, 26))
    rec.select(base)
    yield from rec.say("Offset a face", 500)
    yield from rec.move(rec.at(0, 0, 13), 4)
    yield from rec.run("mesh.hardflow_offset")
    yield from rec.move(rec.at(0, -27, 13), 8)
    yield from rec.click()
    yield from rec.move(rec.at(0, -17, 13), 12)
    yield 300
    yield from rec.say("E: push the inner face in")
    yield from rec.key('E')
    x, y = rec.at(0, 0, 13)
    yield from rec.move((x, y), 6)
    yield from rec.move((x, y - 45), 12)
    yield 300
    yield from rec.click()
    yield 700
    yield from rec.say("Push/Pull: drag any face")
    side = rec.at(10, -30, 0)
    yield from rec.move(side, 8)
    yield from rec.run("mesh.hardflow_push_pull")
    yield from rec.move(side, 2)
    yield from rec.click()
    yield from rec.move(rec.at(10, -52, 0), 14)
    yield from rec.say("Type an exact value: 15mm")
    for kind, char in (('ONE', '1'), ('FIVE', '5'), ('M', 'm'), ('M', 'm')):
        yield from rec.key(kind, char, hold=260)
    yield 500
    yield from rec.key('RET')
    yield 1500


def clip_edge_bevel(rec):
    _setup(rec, distance=0.21)
    rec.area.spaces.active.overlay.show_wireframes = True
    rec.select(_box("Block", (80, 60, 40)))
    yield from rec.say("Edge Bevel in Object Mode", 500)
    a = rec.at(0, -28, 20)
    yield from rec.run("mesh.hardflow_edge_bevel")
    yield from rec.move(a, 8)
    yield from rec.click()
    yield from rec.move((a[0] + 55, a[1]), 14)
    yield from rec.say("[ ]: segments")
    for _ in range(4):
        yield from rec.key('RIGHT_BRACKET', ']')
    yield 400
    yield from rec.click()
    yield 700
    yield from rec.say("Loop Cut")
    b = rec.at(0, 28, 20)
    yield from rec.run("mesh.hardflow_loop_cut")
    yield from rec.move(b, 8)
    yield from rec.click()
    yield from rec.move((b[0] + 150, b[1]), 14)
    yield 300
    yield from rec.click()
    yield 1500


def clip_cable(rec):
    prefs = _setup(rec, distance=0.30, target=(0, 0, 16), pitch=62, yaw=20)
    prefs.cable_sag = 0.02
    prefs.cable_segments = 32
    _box("Floor", (190, 90, 6), (0, 0, -3))
    _box("Left", (24, 50, 56), (-70, 0, 28))
    _box("Right", (24, 50, 56), (70, 0, 28))
    _box("Bump", (30, 50, 24), (0, 0, 12), bevel=4)
    rec.select(bpy.data.objects["Floor"])
    yield from rec.say("Click two points", 400)
    yield from rec.run("mesh.hardflow_cable")
    yield from rec.move(rec.at(-59, 0, 56), 6)
    yield from rec.click()
    yield from rec.move(rec.at(59, 0, 56), 12)
    yield from rec.click()
    yield 300
    yield from rec.say("G: hang it with gravity")
    yield from rec.key('G', hold=700)
    yield from rec.say("Shift+Wheel: slack")
    yield from rec.wheel(True, 8, shift=True)
    yield 500
    yield from rec.key('RET')
    yield 1700


def clip_decal(rec):
    prefs = _setup(rec)
    prefs.decal_size = 0.03
    rec.select(_plate())
    lib = os.path.join(ROOT, "library", "decals")
    rec.area.spaces.active.shading.type = 'MATERIAL'
    yield from rec.say("Decals follow the cursor", 500)
    for name, spots, end in (
            ("vent_round.png", [(-10, 24), (-34, 10)], 3),
            ("hazard_stripes.png", [(0, 0), (22, -14)], 4),
            ("bolt_hex.png", [(30, 8), (44, 22)], 0)):
        yield from rec.run("object.hardflow_library_place",
                           filepath=os.path.join(lib, name))
        for x, y in spots:
            yield from rec.move(rec.at(x, y, 7), 7)
        if end:
            yield from rec.say("Wheel: size")
            yield from rec.wheel(True, end)
        yield 250
        yield from rec.click()
        yield 350
    yield 1600


CLIPS = {
    "draw-cut": clip_draw_cut,
    "presets": clip_presets,
    "vent-radial": clip_vent_radial,
    "push-pull": clip_push_pull,
    "edge-bevel": clip_edge_bevel,
    "cable": clip_cable,
    "decal": clip_decal,
}


def record(name, out):
    import addon_utils
    os.makedirs(out, exist_ok=True)
    bpy.context.preferences.view.show_splash = False
    sys.path.insert(0, os.path.dirname(ROOT))
    if addon_utils.enable("hardflow", default_set=True) is None:
        raise SystemExit("could not enable the add-on")
    rec = Recorder(name, out)
    with rec.ctx():
        bpy.ops.screen.screen_full_area(use_hide_panels=False)

    def go():
        rec.start(CLIPS[name](rec))
    bpy.app.timers.register(go, first_interval=1.5)


# --- outside Blender ------------------------------------------------------------

def stitch(name, folder, width=800):
    from PIL import Image, ImageDraw, ImageFont
    with open(os.path.join(folder, "clip.json")) as fh:
        frames = json.load(fh)
    try:
        font = ImageFont.truetype("segoeui.ttf", 20)
    except OSError:
        font = ImageFont.load_default()
    images, times = [], []
    for fr in frames:
        im = Image.open(os.path.join(folder, fr["file"])).convert("RGB")
        k = width / im.width
        im = im.resize((width, round(im.height * k)), Image.LANCZOS)
        page = Image.new("RGB", (width, im.height + 38), (24, 26, 30))
        page.paste(im, (0, 0))
        d = ImageDraw.Draw(page)
        d.text((14, im.height + 5), fr["text"], font=font, fill=(255, 255, 255))
        x, y = fr["mouse"][0] * k, fr["mouse"][1] * k
        if fr["down"]:
            d.ellipse((x - 11, y - 11, x + 11, y + 11), outline=(255, 190, 60),
                      width=3)
        arrow = [(0, 0), (0, 17), (4, 13), (7, 20), (10, 19), (7, 12), (12, 12)]
        d.polygon([(x + a, y + b) for a, b in arrow], fill=(255, 255, 255),
                  outline=(0, 0, 0))
        images.append(page)
        times.append(fr["ms"])
    # One palette for the whole clip, from frames spread over it: per-frame
    # palettes flicker and stop the encoder from storing only what changed.
    picks = [images[i * (len(images) - 1) // 5] for i in range(6)]
    sheet = Image.new("RGB", (width, picks[0].height * len(picks)))
    for i, im in enumerate(picks):
        sheet.paste(im, (0, i * im.height))
    pal = sheet.quantize(colors=128, method=Image.MEDIANCUT)
    out = [im.quantize(palette=pal, dither=0) for im in images]
    os.makedirs(os.path.join(HERE, "gifs"), exist_ok=True)
    path = os.path.join(HERE, "gifs", name + ".gif")
    out[0].save(path, save_all=True, append_images=out[1:], duration=times,
                loop=0, optimize=False)
    print("%s  %d frames  %.1f s  %d KB" % (
        path, len(out), sum(times) / 1000, os.path.getsize(path) // 1024))


if __name__ == "__main__":
    if bpy is not None:
        record(*sys.argv[sys.argv.index("--") + 1:][:2])
    else:
        stitch(sys.argv[1], sys.argv[2])
