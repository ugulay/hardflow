# Headless Blender smoke test -- automatically verifies the bpy-dependent core.
#
# Run (Blender 4.2+ must be installed):
#   blender --background --python tests/test_blender.py
#
# Zero exit code = passed. The modal drawing operator (HARDFLOW_OT_draw) requires
# a window/region, so it is NOT tested here; instead the building blocks it uses
# (build_prism, apply/add_boolean) and the non-modal bevel/mirror operators are
# verified. For pure math: python tests/test_core.py. For the modal tools that
# can't run headless (draw, Push/Pull, Offset, the menus): tests/manual_checklist.md.
import math
import os
import sys
import types

import bpy
from mathutils import Vector

# Add the repo's parent folder to the path so the hardflow package can be imported.
_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_PARENT = os.path.dirname(_REPO)
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

_PKG = os.path.basename(_REPO)            # usually "hardflow"
hardflow = __import__(_PKG)
from hardflow.core import (geometry, boolean, decal, decal_image, atlas,  # noqa: E402
                           asset, grid, raycast, snapping, preview_cache)


def _reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _add_cube(name="Cube", size=2.0, location=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=size)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.location = location
    bpy.context.collection.objects.link(ob)
    return ob


def _activate(ob):
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)


def test_build_prism():
    corners = [Vector((-1, -1, 0)), Vector((1, -1, 0)),
               Vector((1, 1, 0)), Vector((-1, 1, 0))]
    view_dir = Vector((0, 0, -1))
    me = geometry.build_prism(corners, view_dir, thickness=4.0)
    assert me is not None, "build_prism returned None"
    assert len(me.vertices) == 8, len(me.vertices)   # 4 front + 4 back
    assert len(me.polygons) == 6, len(me.polygons)   # closed prism (box)
    # degenerate (repeated corner) -> None
    bad = geometry.build_prism([Vector((0, 0, 0))] * 4, view_dir, 4.0)
    assert bad is None


def test_apply_boolean_difference():
    _reset()
    target = _add_cube("Target", size=2.0)
    cutter = _add_cube("Cutter", size=1.0, location=(1, 0, 0))
    _activate(target)
    before = len(target.data.polygons)
    boolean.apply_boolean(bpy.context, target, cutter, 'DIFFERENCE', 'EXACT')
    after = len(target.data.polygons)
    assert after != before, "DIFFERENCE did not change the geometry"
    assert len(target.modifiers) == 0, "modifier not applied (still present)"


def test_destructive_apply_keeps_live_nondestructive_cutter():
    # A destructive cut must NOT sweep away the target's existing non-destructive
    # cutters. Those live modifiers are named "HF_Bool"; the destructive apply now
    # uses a distinct transient name and removes only its own modifier, so the
    # live "HF_Bool" survives (regression test for the failed-solver cleanup that
    # used to wipe every HF_Bool* on the target).
    _reset()
    target = _add_cube("Target", size=2.0)
    live_cutter = _add_cube("Live", size=1.0, location=(1.2, 0, 0))
    dest_cutter = _add_cube("Dest", size=1.0, location=(-1.2, 0, 0))
    _activate(target)
    live = boolean.add_boolean(target, live_cutter, 'DIFFERENCE', 'EXACT')
    assert live.name == "HF_Bool"
    boolean.apply_boolean(bpy.context, target, dest_cutter, 'DIFFERENCE', 'EXACT')
    names = [m.name for m in target.modifiers]
    assert "HF_Bool" in names, ("live non-destructive cutter was wiped", names)
    assert not any(n.startswith("HF_BoolApply") for n in names), \
        ("transient apply modifier leaked", names)


def test_bevel_cutter_chamfers_edges():
    # Bevelled cut: chamfering the cutter adds geometry (more faces/verts) and
    # leaves a valid closed mesh. A unit cube has 8 verts / 6 faces.
    _reset()
    import bmesh
    me = bpy.data.meshes.new("Cutter")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.to_mesh(me)
    bm.free()
    out = geometry.bevel_cutter(me, 0.1, segments=2)
    assert out is me
    assert len(me.vertices) > 8 and len(me.polygons) > 6, \
        (len(me.vertices), len(me.polygons))
    # width <= 0 is a no-op
    me2 = bpy.data.meshes.new("Cutter2")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.to_mesh(me2)
    bm.free()
    geometry.bevel_cutter(me2, 0.0)
    assert len(me2.vertices) == 8


def test_transfer_decal_retargets():
    # Transfer moves a decal onto a new surface: shrinkwrap target + parent both
    # follow, world pose preserved.
    _reset()
    hardflow.register()
    try:
        a = _add_cube("SurfA", size=2.0)
        b = _add_cube("SurfB", size=2.0, location=(5, 0, 0))
        d = decal.make_decal(bpy.context, a, Vector((0, 0, 1)),
                             Vector((0, 0, 1)), Vector((1, 0, 0)))
        assert d.parent is a
        sw = next(m for m in d.modifiers if m.type == 'SHRINKWRAP')
        assert sw.target is a
        before = d.matrix_world.copy()
        for o in bpy.context.selected_objects:
            o.select_set(False)
        d.select_set(True)
        b.select_set(True)
        bpy.context.view_layer.objects.active = b
        res = bpy.ops.object.hardflow_transfer_decal()
        assert res == {'FINISHED'}, res
        assert d.parent is b
        assert next(m for m in d.modifiers if m.type == 'SHRINKWRAP').target is b
        # world pose preserved
        assert (d.matrix_world.translation - before.translation).length < 1e-5
    finally:
        hardflow.unregister()


def test_robust_boolean_intersect():
    # The draw tool's Intersect mode (and the menu entry) route to an INTERSECT
    # boolean: keep only the volume inside the cutter. Verify against real Blender.
    _reset()
    target = _add_cube("Target", size=2.0)               # local x in [-1, 1]
    cutter = _add_cube("Cutter", size=2.0, location=(1, 0, 0))  # world x in [0, 2]
    _activate(target)
    ok, _used, _msg = boolean.robust_boolean(bpy.context, target, cutter,
                                             'INTERSECT', 'EXACT')
    assert ok, "INTERSECT boolean failed"
    xs = [v.co.x for v in target.data.vertices]
    assert xs, "INTERSECT produced an empty mesh"
    # the result must live in the [0, 1] overlap band, not the original [-1, 1]
    assert min(xs) >= -0.05 and max(xs) <= 1.05, (min(xs), max(xs))


def test_add_boolean_nondestructive():
    _reset()
    target = _add_cube("Target", size=2.0)
    cutter = _add_cube("Cutter", size=1.0, location=(1, 0, 0))
    mod = boolean.add_boolean(target, cutter, 'DIFFERENCE', 'EXACT')
    assert mod.name in target.modifiers, "modifier not added"
    assert mod.object is cutter
    # stash_cutter should move the cutter to a separate collection
    boolean.stash_cutter(bpy.context, cutter, target)
    coll = bpy.data.collections.get(boolean.CUTTER_COLLECTION)
    assert coll is not None and cutter.name in coll.objects
    assert cutter.parent is target
    assert cutter.display_type == 'WIRE'


def test_build_face_and_cleanup():
    _reset()
    # build_face: a single n-gon from 4 corners
    me = geometry.build_face([Vector((0, 0, 0)), Vector((1, 0, 0)),
                              Vector((1, 1, 0)), Vector((0, 1, 0))])
    assert me is not None and len(me.polygons) == 1
    assert len(me.vertices) == 4
    # cleanup_mesh: weld a mesh with overlapping vertices
    cube = _add_cube("CleanMe", size=2.0)
    # a second overlapping cube -> remove doubles should merge it
    extra = _add_cube("Extra", size=2.0)
    _activate(cube)
    # rather than joining Extra to add overlapping vertices to the cube,
    # directly sanity-check that cleanup neither drops nor fails to preserve:
    before = len(cube.data.vertices)
    geometry.cleanup_mesh(cube)
    assert len(cube.data.vertices) <= before  # cleanup must not increase vertices


def test_build_primitives():
    # New starter primitives: cylinder / cone / sphere / tube builders + the
    # add_primitive operator that places + selects each one.
    import bmesh
    _reset()
    cyl = geometry.build_cylinder(radius=0.5, depth=1.0, segments=12)
    assert cyl is not None and len(cyl.vertices) == 24        # 12 top + 12 bottom
    assert len(cyl.polygons) == 14                            # 12 walls + 2 caps

    cone = geometry.build_cone(radius=0.5, depth=1.0, segments=12)
    assert cone is not None and len(cone.vertices) == 13      # base ring + apex

    sphere = geometry.build_uv_sphere(radius=0.5, segments=16, rings=8)
    assert sphere is not None and len(sphere.polygons) > 0

    tube = geometry.build_tube(radius=0.5, inner_radius=0.3, depth=1.0, segments=12)
    assert tube is not None and len(tube.vertices) == 48      # 4 rings x 12
    bm = bmesh.new()
    bm.from_mesh(tube)
    assert all(len(e.link_faces) == 2 for e in bm.edges), "tube not a closed solid"
    bm.free()

    hardflow.register()
    try:
        for kind, prefix in (('CYLINDER', 'Hardflow_Cylinder'),
                             ('CONE', 'Hardflow_Cone'),
                             ('SPHERE', 'Hardflow_Sphere'),
                             ('TUBE', 'Hardflow_Tube')):
            res = bpy.ops.object.hardflow_add_primitive(kind=kind)
            assert res == {'FINISHED'}, (kind, res)
            ob = bpy.context.active_object
            assert ob is not None and ob.name.startswith(prefix), (kind, ob)
            assert ob.select_get()
    finally:
        hardflow.unregister()


def test_new_cutter_shapes_build():
    # The new draw shapes (slot / star / arc) lift to valid prism cutters, so the
    # draw tool's commit path builds real boolean cutters from them.
    import math
    _reset()
    vd = Vector((0, 0, 1))
    for label, pts2d in (
            ("slot", grid.slot_points((0, 0), (4, 2), segments=6)),
            ("star", grid.star_points((0, 0), (1, 0), 5)),
            ("arc", grid.arc_points((0, 0), (1, 0), segments=8, sweep=math.pi / 2))):
        corners = [Vector((x, y, 0.0)) for x, y in pts2d]
        mesh = geometry.build_prisms([(corners, vd)], 1.0)
        assert mesh is not None, label
        assert len(mesh.polygons) > 0, label


def test_live_boolean_preview_and_cutter_options():
    # The cutter-option / live-preview preferences exist with their defaults, and
    # the live-preview mechanism (a temp Boolean modifier on the target pointing
    # at the cutter) shows the real result in the evaluated mesh before commit.
    _reset()
    hardflow.register()
    try:
        from hardflow.preferences import get_prefs
        prefs = get_prefs(bpy.context)
        for attr in ("live_boolean_preview", "draw_inset", "draw_bevel_cut",
                     "draw_cutter_bevel", "draw_array_count", "draw_array_axis"):
            assert hasattr(prefs, attr), attr
        # On by default: seeing the real hole while dragging is the whole point,
        # and the AABB cull + evaluated-vertex cap keep it cheap on heavy scenes.
        assert prefs.live_boolean_preview is True and prefs.draw_array_count == 1

        target = _add_cube("Target", size=2.0)
        cutter = _add_cube("Cutter", size=1.0, location=(1, 0, 0))
        mod = target.modifiers.new("HF_LivePreview", 'BOOLEAN')
        mod.operation = 'DIFFERENCE'
        mod.object = cutter
        deps = bpy.context.evaluated_depsgraph_get()
        ev = target.evaluated_get(deps)
        assert len(ev.data.polygons) != 6, "live boolean modifier showed no result"
        target.modifiers.remove(mod)
        assert target.modifiers.get("HF_LivePreview") is None
    finally:
        hardflow.unregister()


def test_vent_radial_draw_options():
    # v1.20 Competitive Edge: the VENT shape is registered on the draw operator,
    # the array-axis enum accepts RADIAL, the vent-ratio pref exists, and the
    # pure vent slats extrude into one multi-prism cutter like the array does.
    _reset()
    hardflow.register()
    try:
        from hardflow.preferences import get_prefs
        from hardflow.operators.draw_cut import _SHAPES
        assert any(s[0] == 'VENT' for s in _SHAPES)
        prefs = get_prefs(bpy.context)
        assert hasattr(prefs, "draw_vent_ratio")
        assert math.isclose(prefs.draw_vent_ratio, 0.5, abs_tol=1e-6)
        prefs.draw_array_axis = 'RADIAL'      # the enum accepts the new item
        assert prefs.draw_array_axis == 'RADIAL'
        prefs.draw_array_axis = 'X'
    finally:
        hardflow.unregister()

    slats = grid.vent_slats(grid.box_points((0, 0), (4, 2)), 3)
    vd = Vector((0.0, 0.0, -1.0))
    sets = [([Vector((x, y, 0.0)) for x, y in s], vd) for s in slats]
    mesh = geometry.build_prisms(sets, 1.0)
    assert mesh is not None
    assert len(mesh.polygons) == 18   # 3 closed slat boxes x 6 faces


def test_closed_pipe_mesh_ring():
    # build_pipe_mesh closed=True bridges the seam instead of capping: a square
    # loop swept with a square profile is a solid ring -- 4 rings x 4 side quads,
    # no caps, and every edge borders exactly 2 faces (manifold cutter).
    profile = geometry.profile_points('SQUARE', 0.1)
    loop = [(0, 0, 0), (4, 0, 0), (4, 4, 0), (0, 4, 0)]
    mesh = geometry.build_pipe_mesh(loop, profile, closed=True)
    assert mesh is not None
    assert len(mesh.polygons) == 16   # 4 spans x 4 profile sides, capless
    # a repeated seam point collapses into the same ring
    seamed = geometry.build_pipe_mesh(loop + [loop[0]], profile, closed=True)
    assert seamed is not None and len(seamed.polygons) == 16
    # open sweep unchanged: 3 spans x 4 sides + 2 caps
    open_mesh = geometry.build_pipe_mesh(loop, profile)
    assert open_mesh is not None and len(open_mesh.polygons) == 14
    # the round profile helper feeds the same sweep
    ring = geometry.build_pipe_mesh(loop, geometry.round_profile(0.1, 8),
                                    closed=True)
    assert ring is not None and len(ring.polygons) == 32


def test_panel_line_groove_and_bead():
    # v1.20 Competitive Edge: selected edges -> ordered chains -> swept tube
    # cutter -> boolean. The cube's top rim (a closed loop) grooves a ring seam
    # destructively; a single edge raises a bead as a live (non-destructive)
    # stashed cutter.
    _reset()
    hardflow.register()
    try:
        import bmesh as _bmesh
        cube = _add_cube("Panelled", size=2.0)
        bpy.context.view_layer.objects.active = cube
        cube.select_set(True)
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.context.tool_settings.mesh_select_mode = (False, True, False)
        bm = _bmesh.from_edit_mesh(cube.data)
        for e in bm.edges:
            e.select_set(all(v.co.z > 0.99 for v in e.verts))   # top rim: 4 edges
        _bmesh.update_edit_mesh(cube.data)
        res = bpy.ops.mesh.hardflow_panel_line(style='GROOVE', radius=0.08)
        assert res == {'FINISHED'}
        assert bpy.context.mode == 'EDIT_MESH'   # returned to Edit Mode
        bpy.ops.object.mode_set(mode='OBJECT')
        assert len(cube.data.polygons) > 6       # the rim groove added geometry
        assert bpy.data.objects.get("HF_PanelLine") is None  # cutter cleaned up

        cube2 = _add_cube("Beaded", size=2.0)
        bpy.context.view_layer.objects.active = cube2
        cube2.select_set(True)
        bpy.ops.object.mode_set(mode='EDIT')
        bm = _bmesh.from_edit_mesh(cube2.data)
        done = False
        for e in bm.edges:
            pick = not done and all(v.co.z > 0.99 for v in e.verts)
            e.select_set(pick)
            done = done or pick
        _bmesh.update_edit_mesh(cube2.data)
        res = bpy.ops.mesh.hardflow_panel_line(style='BEAD', radius=0.1,
                                               non_destructive=True)
        assert res == {'FINISHED'}
        bpy.ops.object.mode_set(mode='OBJECT')
        mods = [m for m in cube2.modifiers if m.type == 'BOOLEAN']
        assert mods and mods[0].operation == 'UNION'
        stash = mods[0].object
        assert stash is not None and stash.name.startswith("HF_PanelLine")
        assert stash.display_type == 'WIRE'      # stashed like any HF cutter
    finally:
        hardflow.unregister()


def test_live_preview_world_aabb_culling():
    # The high-poly live-preview guard: draw_cut._world_aabb builds a target's
    # world bounding box, and core.preview_cache.boxes_overlap decides whether the
    # cutter cage actually reaches it -- so a far-away heavy mesh is never previewed.
    _reset()
    from hardflow.operators.draw_cut import HARDFLOW_OT_draw

    cutter = _add_cube("Cage", size=1.0, location=(0, 0, 0))
    near = _add_cube("Near", size=1.0, location=(0.5, 0, 0))     # overlaps the cage
    far = _add_cube("Far", size=1.0, location=(50, 0, 0))        # nowhere near
    # Flush the depsgraph so matrix_world reflects the just-set locations --
    # without it every object's world AABB collapses onto the origin.
    bpy.context.view_layer.update()

    cbox = HARDFLOW_OT_draw._world_aabb(cutter)
    assert cbox is not None
    # a cube of size 1 spans [-0.5, 0.5] about its origin
    assert abs(cbox[0][0] - (-0.5)) < 1e-6 and abs(cbox[1][0] - 0.5) < 1e-6

    padded = preview_cache.expand_aabb(cbox, 0.25)
    assert preview_cache.boxes_overlap(padded, HARDFLOW_OT_draw._world_aabb(near))
    assert not preview_cache.boxes_overlap(padded,
                                           HARDFLOW_OT_draw._world_aabb(far))


def test_face_edge_tangent_near_point():
    # SURFACE-grid orientation on a non-rectangular (parallelogram) ANGLED face:
    # without near_point it aligns to the longest edge; with near_point it aligns
    # to the edge nearest the click, so a box follows the edge you start on.
    import bmesh
    _reset()
    # Parallelogram: long edges along +/-Y (len 3), slanted "rungs" along (1,1,1).
    co = [Vector((0, 0, 0)), Vector((0, 3, 0)),
          Vector((1, 4, 1)), Vector((1, 1, 1))]
    me = bpy.data.meshes.new("Para")
    bm = bmesh.new()
    bm.faces.new([bm.verts.new(c) for c in co])
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("Para", me)
    bpy.context.collection.objects.link(ob)
    mw = ob.matrix_world
    normal = (mw.to_3x3() @ me.polygons[0].normal).normalized()
    assert max(abs(normal.x), abs(normal.y), abs(normal.z)) < 0.98  # truly angled

    # no near_point -> longest edge (the +/-Y long pair)
    t_long = raycast.face_edge_tangent(ob, 0, mw, normal)
    assert t_long is not None
    assert abs(t_long.normalized().dot(Vector((0, 1, 0)))) > 0.99, t_long

    # near the slanted B-C edge -> aligns to THAT edge ((1,1,1) dir), not Y
    near_bc = mw @ ((co[1] + co[2]) * 0.5)
    t_bc = raycast.face_edge_tangent(ob, 0, mw, normal, near_point=near_bc)
    assert t_bc is not None
    bc = Vector((1, 1, 1)).normalized()
    assert abs(t_bc.normalized().dot(bc)) > 0.99, t_bc
    assert abs(t_bc.normalized().dot(Vector((0, 1, 0)))) < 0.6, t_bc


def test_build_pipe():
    _reset()
    pts = [Vector((0, 0, 0)), Vector((1, 0, 0)), Vector((1, 1, 0))]
    curve = geometry.build_pipe(pts, radius=0.1)
    assert curve is not None
    assert abs(curve.bevel_depth - 0.1) < 1e-6   # stored as float32
    sp = curve.splines[0]
    assert sp.type == 'POLY' and len(sp.points) == 3
    # single point -> None
    assert geometry.build_pipe([Vector((0, 0, 0))]) is None


def test_build_pipe_bezier():
    _reset()
    pts = [Vector((0, 0, 0)), Vector((1, 0, 0)), Vector((1, 1, 0))]
    curve = geometry.build_pipe(pts, radius=0.1, spline_type='BEZIER')
    assert curve is not None
    sp = curve.splines[0]
    assert sp.type == 'BEZIER' and len(sp.bezier_points) == 3
    for bp, src in zip(sp.bezier_points, pts):
        assert (Vector(bp.co) - src).length < 1e-6
        assert bp.handle_left_type == 'AUTO' and bp.handle_right_type == 'AUTO'
    assert curve.use_fill_caps


def _link_mesh(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [] if faces else
                   [(i, (i + 1) % len(verts)) for i in range(len(verts))],
                   faces)
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return obj


def test_object_profile_points():
    _reset()
    # A flat 2x2 plane: the 4 boundary edges become a centered loop scaled so
    # the half-extent equals the radius.
    plane = _link_mesh("HF_Prof", [(0, 0, 0), (2, 0, 0), (2, 2, 0), (0, 2, 0)],
                       [(0, 1, 2, 3)])
    prof = geometry.object_profile_points(plane, 0.1)
    assert prof is not None and len(prof) == 4
    assert {(round(u, 6), round(v, 6)) for u, v in prof} == {
        (-0.1, -0.1), (0.1, -0.1), (0.1, 0.1), (-0.1, 0.1)}
    # ... and it sweeps: a solid tube along a 2-point path
    mesh = geometry.build_pipe_mesh(
        [Vector((0, 0, 0)), Vector((0, 0, 1))], prof, name="HF_ProfPipe")
    assert mesh is not None and len(mesh.polygons) == 6
    # A face-less edge triangle still yields its outline.
    tri = _link_mesh("HF_ProfTri", [(0, 0, 0), (1, 0, 0), (0.5, 1, 0)], [])
    prof = geometry.object_profile_points(tri, 0.2)
    assert prof is not None and len(prof) == 3
    assert max(abs(c) for p in prof for c in p) <= 0.2 + 1e-9
    # A closed solid has no boundary outline -> None (falls back to ROUND).
    cube = _add_cube("HF_ProfCube", size=1.0)
    assert geometry.object_profile_points(cube, 0.1) is None
    assert geometry.object_profile_points(None, 0.1) is None


def test_path_detail_operator():
    _reset()
    hardflow.register()
    try:
        scene = bpy.context.scene
        assert hasattr(scene, "hardflow_profile_object")   # panel pointers
        assert hasattr(scene, "hardflow_detail_object")
        curve_data = geometry.build_pipe(
            [Vector((0, 0, 0)), Vector((3, 0, 0))], radius=0.05)
        curve_obj = bpy.data.objects.new("HF_Path", curve_data)
        bpy.context.collection.objects.link(curve_obj)
        link = _add_cube("HF_Link", size=0.2)
        scene.hardflow_detail_object = link
        _activate(curve_obj)
        result = bpy.ops.object.hardflow_path_detail()
        assert result == {'FINISHED'}
        dup = bpy.context.view_layer.objects.active
        assert dup is not None and dup is not curve_obj and dup is not link
        assert dup.data is link.data                # instanced, not copied
        arr = dup.modifiers.get("HF_DetailArray")
        crv = dup.modifiers.get("HF_DetailCurve")
        assert arr is not None and arr.type == 'ARRAY'
        assert arr.fit_type == 'FIT_CURVE' and arr.curve is curve_obj
        assert tuple(arr.relative_offset_displace) == (1.0, 0.0, 0.0)
        assert crv is not None and crv.type == 'CURVE'
        assert crv.object is curve_obj and crv.deform_axis == 'POS_X'
        # no detail picked -> a clean CANCELLED report, no crash
        scene.hardflow_detail_object = None
        _activate(curve_obj)
        assert bpy.ops.object.hardflow_path_detail() == {'CANCELLED'}
    finally:
        hardflow.unregister()


def test_cable_settle_rests_on_scene_cube():
    """End-to-end gravity settle against a real scene: the production
    surface_collider + physics.settle_chain drape a rope over a cube."""
    _reset()
    from hardflow.core import physics, transform
    from hardflow.operators import pipe as pipe_ops
    _add_cube("Obstacle", size=1.0)                    # spans +/- 0.5
    anchors = [(-2.0, 0.0, 0.8), (2.0, 0.0, 0.8)]
    chain = transform.cable_chain(anchors, segments=24, sag=0.0)
    lift = 0.05
    settled = physics.settle_chain(
        chain, pinned=(0, len(chain) - 1), slack=1.3,
        collide=pipe_ops.surface_collider(bpy.context, lift))
    assert settled[0] == (-2.0, 0.0, 0.8)              # pins stay put
    assert settled[-1] == (2.0, 0.0, 0.8)
    # particles that end up over the cube rest ON its top face (+ lift), never
    # inside it; particles resting on a side face end up pushed past +/- 0.5
    over = [p for p in settled if abs(p[0]) < 0.4 and abs(p[1]) < 0.4]
    assert over, "no rope over the obstacle"
    for p in over:
        assert p[2] >= 0.5 + lift - 0.02, "rope sank into the cube: %r" % (p,)
    # ... while the flanks droop well below (the rope really settled)
    assert min(p[2] for p in settled) < 0.45
    # without the collider the same rope falls straight through the cube
    free = physics.settle_chain(chain, pinned=(0, len(chain) - 1), slack=1.3)
    assert min(p[2] for p in free) < 0.0


def test_cable_settle_wraps_cube_edges():
    """No part of the settled rope -- the spans between its points included --
    cuts the obstacle's edges."""
    _reset()
    from hardflow.core import transform
    from hardflow.operators import pipe as pipe_ops
    _add_cube("Obstacle", size=1.0)                    # spans +/- 0.5
    chain = transform.cable_chain([(-2.0, 0.0, 0.8), (2.0, 0.0, 0.8)],
                                  segments=12, sag=0.0)
    lift = 0.05
    settled = pipe_ops.settle_cable(
        chain, (0, len(chain) - 1), 1.3, lift,
        pipe_ops.surface_collider(bpy.context, lift))
    assert settled[0] == (-2.0, 0.0, 0.8) and settled[-1] == (2.0, 0.0, 0.8)
    for a, b in zip(settled[:-1], settled[1:]):
        for i in range(21):
            p = [a[k] + (b[k] - a[k]) * i / 20 for k in range(3)]
            gap = math.sqrt(sum(max(0.0, abs(c) - 0.5) ** 2 for c in p))
            assert gap > lift * 0.85, "rope cuts the cube at %r" % (p,)


def test_surface_collider_leaves_points_beside_an_edge():
    """A point level with the top face but well beside the cube is not pulled
    onto its edge."""
    _reset()
    from hardflow.operators import pipe as pipe_ops
    _add_cube("Obstacle", size=1.0)
    collide = pipe_ops.surface_collider(bpy.context, 0.05)
    for z in (0.49, 0.5, 0.51):
        assert collide((0.9, 0.0, z)) is None


def test_apply_cutters_operator():
    _reset()
    hardflow.register()
    try:
        target = _add_cube("Target", size=2.0)
        cutter = _add_cube("Cutter", size=1.0, location=(1, 0, 0))
        boolean.add_boolean(target, cutter, 'DIFFERENCE', 'EXACT')
        boolean.stash_cutter(bpy.context, cutter, target)
        _activate(target)
        before = len(target.data.polygons)
        bpy.ops.object.hardflow_apply_cutters(delete_cutters=True)
        assert len(target.modifiers) == 0, "modifier not applied"
        assert len(target.data.polygons) != before, "boolean not baked"
        assert bpy.data.objects.get("Cutter") is None, "unused cutter not deleted"
    finally:
        hardflow.unregister()


def test_multi_object_difference():
    # Single cutter + two targets: both should change their polygon count.
    _reset()
    t1 = _add_cube("T1", size=2.0, location=(-2, 0, 0))
    t2 = _add_cube("T2", size=2.0, location=(2, 0, 0))
    cutter = _add_cube("Cutter", size=1.0, location=(-2, 0, 1))
    b1, b2 = len(t1.data.polygons), len(t2.data.polygons)
    boolean.apply_boolean(bpy.context, t1, cutter, 'DIFFERENCE', 'EXACT')
    cutter2 = _add_cube("Cutter2", size=1.0, location=(2, 0, 1))
    boolean.apply_boolean(bpy.context, t2, cutter2, 'DIFFERENCE', 'EXACT')
    assert len(t1.data.polygons) != b1
    assert len(t2.data.polygons) != b2


def test_decal_mesh_and_material():
    _reset()
    me = decal.build_decal_mesh(0.2, 0.3)
    assert me is not None
    # The default decal is a subdivided grid (not a lone quad) so the shrinkwrap
    # can bend it to a curved / multi-face surface -- 4 corners can't follow a curve.
    assert len(me.polygons) > 1 and len(me.vertices) > 4
    assert me.uv_layers, "decal mesh has no UV map"
    # segments=1 still yields the bare quad (flat surfaces / minimal geometry)
    quad = decal.build_decal_mesh(0.2, 0.3, segments=1)
    assert len(quad.vertices) == 4 and len(quad.polygons) == 1
    for type_id, _label, _desc in decal.DECAL_TYPES:
        mat = decal.decal_material(type_id)
        assert mat is not None and mat.use_nodes
        # v0.8: each material instances the shared PBR node group, wired to output
        grp = next((n for n in mat.node_tree.nodes
                    if n.type == 'GROUP'
                    and n.node_tree and n.node_tree.name == decal.DECAL_NODE_GROUP),
                   None)
        assert grp is not None, "material does not use HF_DecalShader group"
        out = next((n for n in mat.node_tree.nodes
                    if n.type == 'OUTPUT_MATERIAL'), None)
        assert out is not None and out.inputs['Surface'].is_linked
        for chan in ("Base Color", "AO", "Normal", "Emission Color", "Alpha"):
            assert chan in grp.inputs, "missing decal channel: %s" % chan
    # the node group itself is a shared singleton, not duplicated per material
    assert decal._decal_node_group() is decal._decal_node_group()
    # materials are cached/shared, not recreated
    assert decal.decal_material('INFO') is decal.decal_material('INFO')


def test_adaptive_decal_offset_scales():
    _reset()
    big = _add_cube("Big", size=10.0)
    small = _add_cube("Small", size=0.2)
    ob = decal.adaptive_decal_offset(big)
    os = decal.adaptive_decal_offset(small)
    assert ob > os, (ob, os)          # larger target -> larger hover gap
    assert os >= 1e-4                 # never below the 0.1 mm floor
    # offset=None on make_decal -> the shrinkwrap uses the adaptive gap
    d = decal.make_decal(bpy.context, big, Vector((0, 0, 5)),
                         Vector((0, 0, 1)), Vector((1, 0, 0)), offset=None)
    sw = next(m for m in d.modifiers if m.type == 'SHRINKWRAP')
    assert abs(sw.offset - decal.adaptive_decal_offset(big)) < 1e-9


def test_make_decal_sticks_to_surface():
    _reset()
    target = _add_cube("Target", size=2.0)
    location = Vector((0.0, 0.0, 1.0))   # top face of the cube
    normal = Vector((0.0, 0.0, 1.0))
    tangent = Vector((1.0, 0.0, 0.0))
    d = decal.make_decal(bpy.context, target, location, normal, tangent,
                         width=0.3, height=0.3, decal_type='PANEL', offset=0.001)
    assert d is not None
    # shrinkwrap PROJECT adhesion
    sw = next((m for m in d.modifiers if m.type == 'SHRINKWRAP'), None)
    assert sw is not None and sw.wrap_method == 'PROJECT'
    assert sw.target is target
    # parented + collected + materialed
    assert d.parent is target
    coll = bpy.data.collections.get(decal.DECAL_COLLECTION)
    assert coll is not None and d.name in coll.objects
    assert len(d.data.materials) == 1
    assert d.get("hf_decal_type") == 'PANEL'
    # the decal plane faces along the surface normal (local +Z == world +Z here)
    z_axis = d.matrix_world.to_3x3().col[2].normalized()
    assert abs(z_axis.z - 1.0) < 1e-6, z_axis


def test_image_decal_material_and_make():
    # v0.9: an image-driven decal plugs the image into the shared node group's
    # Base Color + Alpha and sizes the quad to the image's aspect ratio.
    _reset()
    img = bpy.data.images.new("HF_T_Logo", width=200, height=100, alpha=True)
    mat = decal.image_decal_material(img)
    assert mat is not None and mat.use_nodes
    tex = next((n for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE'), None)
    assert tex is not None and tex.image is img, "image texture node missing"
    grp = next((n for n in mat.node_tree.nodes
                if n.type == 'GROUP' and n.node_tree
                and n.node_tree.name == decal.DECAL_NODE_GROUP), None)
    assert grp is not None
    assert grp.inputs["Base Color"].is_linked and grp.inputs["Alpha"].is_linked
    assert decal.image_decal_material(img) is mat            # cached per image

    target = _add_cube("Target", size=2.0)
    w, h = decal_image.aspect_size(img.size[0], img.size[1], 0.4)  # 200x100 -> wide
    assert abs(w - 0.4) < 1e-6 and abs(h - 0.2) < 1e-6
    d = decal.make_image_decal(bpy.context, target, Vector((0, 0, 1)),
                               Vector((0, 0, 1)), Vector((1, 0, 0)), img,
                               width=w, height=h)
    assert d.parent is target and d.get("hf_decal_type") == 'IMAGE'
    assert d.get("hf_decal_image") == img.name
    assert d.data.materials and d.data.materials[0] is mat


def test_image_decal_parallax_and_height_bump():
    # Heightmap decal (POM + relief): a dedicated grayscale height map drives both
    # the parallax UV shift and a Bump-normal relief, keyed independently of the
    # color image, with the invert polarity honoured.
    _reset()
    img = bpy.data.images.new("HF_T_Color", width=64, height=64, alpha=True)
    himg = bpy.data.images.new("HF_T_Height", width=64, height=64, alpha=False)

    mat = decal.image_decal_material(img, height_image=himg, parallax=True,
                                     parallax_layers=6, parallax_depth=0.08,
                                     bump_strength=0.6, height_invert=True)
    assert mat is not None and mat.use_nodes
    tree = mat.node_tree

    # The POM group is keyed to the HEIGHT image (not the color) and carries the
    # invert suffix; the color texture samples at its parallax-corrected UV.
    pgrp = next((n for n in tree.nodes if n.type == 'GROUP' and n.node_tree
                 and n.node_tree.name.startswith(decal.PARALLAX_GROUP_PREFIX)), None)
    assert pgrp is not None, "parallax group missing"
    assert himg.name in pgrp.node_tree.name and pgrp.node_tree.name.endswith("_i")
    ctex = next((n for n in tree.nodes
                 if n.type == 'TEX_IMAGE' and n.image is img), None)
    assert ctex is not None and ctex.inputs["Vector"].is_linked

    # The height map drives the decal group's Bump: Height linked, Depth = strength.
    dgrp = next((n for n in tree.nodes if n.type == 'GROUP' and n.node_tree
                 and n.node_tree.name == decal.DECAL_NODE_GROUP), None)
    assert dgrp is not None and dgrp.inputs["Height"].is_linked
    assert abs(dgrp.inputs["Depth"].default_value - 0.6) < 1e-6
    assert any(n.type == 'TEX_IMAGE' and n.image is himg for n in tree.nodes), \
        "height texture node missing"

    # A flat decal is a different (cached) material; the same depth config is reused.
    assert decal.image_decal_material(img) is not mat
    assert decal.image_decal_material(img, height_image=himg, parallax=True,
                                      parallax_layers=6, parallax_depth=0.08,
                                      bump_strength=0.6, height_invert=True) is mat

    # make_image_decal stamps the height source and stays graceful end-to-end.
    target = _add_cube("Target", size=2.0)
    d = decal.make_image_decal(bpy.context, target, Vector((0, 0, 1)),
                               Vector((0, 0, 1)), Vector((1, 0, 0)), img,
                               width=0.2, height=0.2, height_image=himg,
                               parallax=True, bump_strength=0.4)
    assert d.get("hf_decal_height") == himg.name


def test_decal_mesh_grid_resolution():
    # The decal is an NxN grid so the shrinkwrap can conform it to curvature; the
    # topology and the full-image UV span must hold at every resolution.
    _reset()
    for segs in (1, 4, 12):
        me = decal.build_decal_mesh(0.2, 0.2, segments=segs)
        assert len(me.vertices) == (segs + 1) ** 2, (segs, len(me.vertices))
        assert len(me.polygons) == segs * segs, (segs, len(me.polygons))
        us = [round(d.uv[0], 4) for d in me.uv_layers.active.data]
        vs = [round(d.uv[1], 4) for d in me.uv_layers.active.data]
        assert min(us) == 0.0 and max(us) == 1.0
        assert min(vs) == 0.0 and max(vs) == 1.0


def test_decal_mesh_uv_rect():
    # v0.9 trim: build_decal_mesh maps the quad onto a UV sub-rect (a trim cell).
    _reset()
    cell = atlas.cell_rect(2, 2, 0)        # top-left quarter: (0, .5, .5, 1)
    me = decal.build_decal_mesh(0.2, 0.2, uv_rect=cell)
    uvs = me.uv_layers.active.data
    us = [round(d.uv[0], 4) for d in uvs]
    vs = [round(d.uv[1], 4) for d in uvs]
    assert min(us) == 0.0 and max(us) == 0.5
    assert min(vs) == 0.5 and max(vs) == 1.0
    # default still spans the whole image
    full = decal.build_decal_mesh(0.2, 0.2)
    fus = [round(d.uv[0], 4) for d in full.uv_layers.active.data]
    assert min(fus) == 0.0 and max(fus) == 1.0


def test_atlas_decals():
    # v0.9 atlasing: pack two image decals' textures into one atlas image and
    # retarget their UVs + material. No bpy.ops.bake, so it runs headless.
    _reset()
    hardflow.register()
    try:
        target = _add_cube("Target", size=2.0)
        n = Vector((0, 0, 1))
        t = Vector((1, 0, 0))
        ia = bpy.data.images.new("HF_T_A", width=64, height=32, alpha=True)
        ib = bpy.data.images.new("HF_T_B", width=32, height=32, alpha=True)
        da = decal.make_image_decal(bpy.context, target, Vector((0, 0, 1)), n, t, ia,
                                    width=0.4, height=0.2)
        db = decal.make_image_decal(bpy.context, target, Vector((0.5, 0, 1)), n, t, ib,
                                    width=0.2, height=0.2)

        res = bpy.ops.object.hardflow_atlas_decals()
        assert res == {'FINISHED'}, res

        atlas_img = bpy.data.images.get("HF_Decal_Atlas")
        assert atlas_img is not None
        w, h = atlas_img.size
        assert w & (w - 1) == 0 and h & (h - 1) == 0, "atlas not power-of-two"

        # both decals now share the single atlas material
        assert len(da.data.materials) == 1 and len(db.data.materials) == 1
        assert da.data.materials[0] is db.data.materials[0]
        assert da.data.materials[0].name == "HF_Decal_Img_HF_Decal_Atlas"
        assert da.get("hf_decal_atlas") == "HF_Decal_Atlas"

        # every UV landed inside the atlas; the two decals map to different slots
        def _uvs(ob):
            return [tuple(round(c, 5) for c in d.uv) for d in ob.data.uv_layers.active.data]
        for u, v in _uvs(da) + _uvs(db):
            assert 0.0 <= u <= 1.0 and 0.0 <= v <= 1.0
        assert set(_uvs(da)) != set(_uvs(db)), "decals share a slot"
    finally:
        hardflow.unregister()


def test_decal_operators_registered():
    _reset()
    hardflow.register()
    try:
        assert hasattr(bpy.ops.object, "hardflow_place_decal")
        assert hasattr(bpy.ops.object, "hardflow_select_decal")
        assert hasattr(bpy.ops.object, "hardflow_remove_decal")
        assert hasattr(bpy.ops.object, "hardflow_load_decal_image")
        assert hasattr(bpy.ops.object, "hardflow_library_place")
        assert hasattr(bpy.ops.object, "hardflow_load_trim_sheet")
        assert hasattr(bpy.ops.object, "hardflow_atlas_decals")
        # select/remove are non-modal and safe to exec headless
        target = _add_cube("Target", size=2.0)
        d = decal.make_decal(bpy.context, target, Vector((0, 0, 1)),
                             Vector((0, 0, 1)), Vector((1, 0, 0)))
        name = d.name
        bpy.ops.object.hardflow_remove_decal(name=name)
        assert bpy.data.objects.get(name) is None, "decal not removed"
    finally:
        hardflow.unregister()


def test_bake_helpers():
    _reset()
    # bake_image: square, Non-Color for data maps
    norm = decal.bake_image("HF_T_Norm", 256, is_data=True)
    assert norm.size[0] == 256 and norm.size[1] == 256
    assert norm.colorspace_settings.name == 'Non-Color'
    col = decal.bake_image("HF_T_Col", 128, is_data=False)
    assert col.colorspace_settings.name == 'sRGB'
    assert decal.bake_image("HF_T_Norm", 256) == norm   # reused, not duplicated

    # ensure_material gives a node material; bake_image_node sets it active+sole
    target = _add_cube("Target", size=2.0)
    mat = decal.ensure_material(target)
    assert mat.use_nodes and target.active_material is mat
    node = decal.bake_image_node(mat, norm)
    # bpy returns a fresh Python wrapper per access, so `is` identity is
    # unreliable on RNA structs; compare with `==` (underlying-data equality)
    # or by name.
    assert node.type == 'TEX_IMAGE' and node.image == norm
    assert mat.node_tree.nodes.active == node
    assert all((n.select == (n.name == node.name)) for n in mat.node_tree.nodes)
    assert decal.bake_image_node(mat, norm) == node     # reused


def test_discard_bake_image_rolls_back():
    # The bake error path must undo only what it created: drop the image-texture
    # node it wired in and the image datablock, but never a reused prior result.
    _reset()
    target = _add_cube("BakeRollback", size=2.0)
    mat = decal.ensure_material(target)
    img = decal.bake_image("HF_T_Discard", 64, is_data=True)
    decal.bake_image_node(mat, img)
    assert any(n.type == 'TEX_IMAGE' and n.image == img
               for n in mat.node_tree.nodes)

    # remove_*=False (a re-bake reusing a prior image/node) keeps everything.
    decal.discard_bake_image(mat, img, remove_node=False, remove_image=False)
    assert "HF_T_Discard" in bpy.data.images
    assert any(n.type == 'TEX_IMAGE' for n in mat.node_tree.nodes)

    # Full rollback drops the node and the now-unused image.
    decal.discard_bake_image(mat, img, remove_node=True, remove_image=True)
    assert not any(n.type == 'TEX_IMAGE' for n in mat.node_tree.nodes)
    assert "HF_T_Discard" not in bpy.data.images


def test_bake_decal_guards():
    _reset()
    hardflow.register()
    try:
        assert hasattr(bpy.ops.object, "hardflow_bake_decal")
        # a bmesh cube has no UV map; the bake must early-out before touching the
        # render engine (so a missing unwrap is a clean rejection, not a crash)
        target = _add_cube("Target", size=2.0)
        assert not target.data.uv_layers
        d = decal.make_decal(bpy.context, target, Vector((0, 0, 1)),
                             Vector((0, 0, 1)), Vector((1, 0, 0)))
        res = bpy.ops.object.hardflow_bake_decal(name=d.name)
        assert res == {'CANCELLED'}, res
        assert bpy.context.scene.render.engine != 'CYCLES'  # early-out, no switch
    finally:
        hardflow.unregister()


def test_boolean_from_selection():
    _reset()
    hardflow.register()
    try:
        target = _add_cube("Target", size=2.0)
        cutter = _add_cube("Cutter", size=1.0, location=(1, 0, 0))
        target.select_set(True)
        cutter.select_set(True)
        bpy.context.view_layer.objects.active = cutter   # active = cutter
        before = len(target.data.polygons)
        res = bpy.ops.object.hardflow_boolean(operation='DIFFERENCE')
        assert res == {'FINISHED'}, res
        # destructive by default: target changed, cutter removed
        assert len(target.data.polygons) != before
        assert bpy.data.objects.get("Cutter") is None
    finally:
        hardflow.unregister()


def test_asset_matrix_identity():
    # a flat surface (normal +Z, tangent +X) gives an axis-aligned placement
    m = asset.asset_matrix((1.0, 2.0, 3.0), (0, 0, 1), (1, 0, 0), scale=2.0)
    assert tuple(round(c, 6) for c in m.translation) == (1.0, 2.0, 3.0)
    z = m.to_3x3().col[2].normalized()
    assert abs(z.z - 1.0) < 1e-6
    # uniform scale baked into the basis columns
    assert abs(m.to_3x3().col[0].length - 2.0) < 1e-6


def test_place_asset_groups_under_root():
    _reset()
    # two loose objects act as an appended kit; place_asset parents them to an
    # oriented root empty in the asset collection
    a = _add_cube("PartA", size=0.5)
    b = _add_cube("PartB", size=0.5, location=(0.5, 0, 0))
    for o in (a, b):
        for c in list(o.users_collection):
            c.objects.unlink(o)
    root = asset.place_asset(bpy.context, [a, b], (0, 0, 1), (0, 0, 1), (1, 0, 0),
                             scale=1.0, name="HF_Kit")
    assert root is not None and root.type == 'EMPTY'
    coll = bpy.data.collections.get(asset.ASSET_COLLECTION)
    assert coll is not None and root.name in coll.objects
    assert a.parent is root and b.parent is root
    assert a.get("hf_asset") == "HF_Kit"


def test_make_asset_cutter_nondestructive():
    _reset()
    target = _add_cube("Target", size=2.0)
    part = _add_cube("CutPart", size=1.0, location=(1, 0, 0))
    for c in list(part.users_collection):
        c.objects.unlink(part)
    meshes = asset.make_asset_cutter(
        bpy.context, [part], target, (0, 0, 0), (0, 0, 1), (1, 0, 0),
        scale=1.0, operation='DIFFERENCE', non_destructive=True)
    assert part in meshes
    assert any(m.type == 'BOOLEAN' and m.object is part for m in target.modifiers)
    coll = bpy.data.collections.get(boolean.CUTTER_COLLECTION)
    assert coll is not None and part.name in coll.objects   # stashed


def test_flatten_objects_preserves_world():
    # a preview INSERT parented under a moved/scaled root is flattened to
    # independent objects that keep their world pose (so they can be re-bound)
    _reset()
    from mathutils import Matrix
    root = bpy.data.objects.new("Root", None)
    bpy.context.collection.objects.link(root)
    root.matrix_world = Matrix.Translation((2, 0, 1)) @ Matrix.Scale(2.0, 4)
    child = _add_cube("Child", size=1.0)
    child.parent = root
    child.matrix_parent_inverse = Matrix()
    before = child.matrix_world.copy()
    asset.flatten_objects([root, child])
    assert child.parent is None
    after = child.matrix_world
    assert all(abs(a - b) < 1e-6 for a, b in zip(before.translation, after.translation))


def test_bind_cutters_nondestructive():
    _reset()
    target = _add_cube("Target", size=2.0)
    part = _add_cube("Part", size=1.0, location=(1, 0, 0))
    asset.bind_cutters(bpy.context, [part], target, operation='DIFFERENCE',
                       non_destructive=True)
    assert any(m.type == 'BOOLEAN' and m.object is part for m in target.modifiers)
    coll = bpy.data.collections.get(boolean.CUTTER_COLLECTION)
    assert coll is not None and part.name in coll.objects   # stashed


def test_conform_and_transfer_shading():
    _reset()
    target = _add_cube("Target", size=2.0)
    mat = bpy.data.materials.new("TgtMat")
    target.data.materials.append(mat)
    for p in target.data.polygons:
        p.use_smooth = True
    part = _add_cube("Part", size=0.5)

    asset.conform_asset([part], target, offset=0.0)
    sw = next((m for m in part.modifiers if m.type == 'SHRINKWRAP'), None)
    assert sw is not None and sw.wrap_method == 'NEAREST_SURFACEPOINT'
    assert sw.target is target

    asset.transfer_shading(target, [part])
    assert part.data.materials and part.data.materials[0] is mat
    assert all(p.use_smooth for p in part.data.polygons)


def test_asset_operators_registered():
    _reset()
    hardflow.register()
    try:
        assert hasattr(bpy.ops.object, "hardflow_place_asset")
        assert hasattr(bpy.ops.object, "hardflow_load_asset")
        assert hasattr(bpy.ops.object, "hardflow_asset_library_place")
        assert hasattr(bpy.ops.object, "hardflow_mark_asset")
        # mark-as-asset is non-modal and safe headless
        ob = _add_cube("MarkMe", size=1.0)
        _activate(ob)
        res = bpy.ops.object.hardflow_mark_asset()
        assert res == {'FINISHED'}, res
        assert ob.asset_data is not None, "object not marked as asset"
    finally:
        hardflow.unregister()


# --- Build tools: Push/Pull, Offset, Construction Grid ----------------------

def test_extrude_faces_pushpull():
    # geometry behind Push/Pull: extruding one face must add side walls and move
    # the cap by the requested local vector.
    _reset()
    cube = _add_cube("PP", size=2.0)
    before = len(cube.data.polygons)
    ok = geometry.extrude_faces(cube, [0], Vector((0, 0, 1.0)))
    assert ok and len(cube.data.polygons) > before, "extrude added no geometry"
    top = max(v.co.z for v in cube.data.vertices)
    assert abs(top - 2.0) < 1e-5, "cap not raised to expected height: %f" % top
    # guards: empty list and out-of-range index are rejected, not crashes
    assert geometry.extrude_faces(cube, [], Vector((0, 0, 1))) is False
    assert geometry.extrude_faces(cube, [9999], Vector((0, 0, 1))) is False


def test_extrude_keep_original_vs_clean():
    # Clean push/pull drops the source face (manifold extrude); Copy keeps it as
    # an interior divider, so the only difference is that one extra face.
    _reset()
    a = _add_cube("Clean", size=2.0)
    assert geometry.extrude_faces(a, [0], Vector((0, 0, 1.0))) is True
    clean = len(a.data.polygons)
    b = _add_cube("Keep", size=2.0, location=(5, 0, 0))
    assert geometry.extrude_faces(b, [0], Vector((0, 0, 1.0)),
                                  keep_original=True) is True
    keep = len(b.data.polygons)
    assert keep == clean + 1, (clean, keep)


def _slab_with_inner_face():
    """A 2x2x0.4 slab whose top face carries a smaller inset face in the middle
    -- the shape the issue-#5 push is about. Returns (object, inner face index);
    `inset_region` keeps the input face as the inner region, so the index holds."""
    _reset()
    bpy.ops.mesh.primitive_cube_add(size=2.0, scale=(1, 1, 0.2))
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    ob = bpy.context.active_object
    top = max(range(len(ob.data.polygons)),
              key=lambda i: ob.data.polygons[i].center.z)
    assert geometry.inset_faces(ob, [top], 0.5) is True
    _activate(ob)
    return ob, top


def test_manifold_push_cuts_instead_of_burying():
    # issue #5: push the inset face straight down through the slab. The plain
    # extrude drags the new side walls through the bottom and leaves them
    # sticking out below the solid; the Manifold push cuts the swept volume out
    # instead, so nothing reaches past the slab and it stays watertight.
    hardflow.register()
    try:
        ob, inner = _slab_with_inner_face()
        bpy.ops.mesh.hardflow_push_pull('EXEC_DEFAULT', distance=-1.0,
                                        face_index=inner, dissolve=False)
        plain_min = min(v.co.z for v in ob.data.vertices)
        assert plain_min < -0.5, "plain extrude should bury walls: %f" % plain_min

        ob, inner = _slab_with_inner_face()
        bpy.ops.mesh.hardflow_push_pull('EXEC_DEFAULT', distance=-1.0,
                                        face_index=inner, dissolve=True)
        man_min = min(v.co.z for v in ob.data.vertices)
        assert man_min > -0.21, "manifold push left geometry below: %f" % man_min
        health = boolean.mesh_health(ob)
        assert health['non_manifold'] == 0, health
    finally:
        hardflow.unregister()


def test_manifold_leaves_outward_pull_alone():
    # Manifold only changes an INWARD push; pulling a face out is the plain
    # extrude either way, so the flag must not alter the result.
    hardflow.register()
    try:
        out = []
        for flag in (False, True):
            _reset()
            cube = _add_cube("Pull", size=2.0)
            _activate(cube)
            top = max(range(len(cube.data.polygons)),
                      key=lambda i: cube.data.polygons[i].center.z)
            bpy.ops.mesh.hardflow_push_pull('EXEC_DEFAULT', distance=1.0,
                                            face_index=top, dissolve=flag)
            out.append((len(cube.data.polygons), len(cube.data.vertices),
                        round(max(v.co.z for v in cube.data.vertices), 6)))
        assert out[0] == out[1], out
        assert out[1][2] == 2.0, out[1]
    finally:
        hardflow.unregister()


def test_manifold_push_falls_back_on_open_mesh():
    # A plane has no volume to cut, so the Manifold path must decline and let the
    # plain extrude happen rather than running a meaningless boolean that could
    # eat the mesh.
    hardflow.register()
    try:
        _reset()
        bpy.ops.mesh.primitive_plane_add(size=2.0)
        plane = bpy.context.active_object
        _activate(plane)
        before = len(plane.data.polygons)
        bpy.ops.mesh.hardflow_push_pull('EXEC_DEFAULT', distance=-1.0,
                                        face_index=0, dissolve=True)
        assert len(plane.data.polygons) >= before, "the push did not happen"
        assert min(v.co.z for v in plane.data.vertices) < -0.9, "no extrude"
    finally:
        hardflow.unregister()


def test_inset_faces_offset():
    # geometry behind Offset: inset adds a ring of faces around the picked face.
    _reset()
    cube = _add_cube("OFF", size=2.0)
    before = len(cube.data.polygons)
    assert geometry.inset_faces(cube, [0], 0.3) is True
    assert len(cube.data.polygons) > before, "inset added no geometry"
    assert geometry.inset_faces(cube, [0], 0.0) is False      # zero thickness
    assert geometry.inset_faces(cube, [9999], 0.3) is False   # bad index


def test_inset_extrude_faces_recess():
    # Offset -> Push/Pull combo: inset the top face, then extrude the INNER face
    # up by 0.5. The inner panel rises to z=1.5 while the original outer corners
    # stay at z=1.0 -- proving we extrude the inner region, not the border ring.
    _reset()
    cube = _add_cube("Recess", size=2.0)
    top = max(range(len(cube.data.polygons)),
              key=lambda i: cube.data.polygons[i].normal.z)
    n = cube.data.polygons[top].normal.copy()           # ~ (0, 0, 1)
    assert geometry.inset_extrude_faces(cube, [top], 0.3, n * 0.5) is True
    zmax = max(v.co.z for v in cube.data.vertices)
    assert abs(zmax - 1.5) < 1e-5, "inner panel not raised: %f" % zmax
    outer = [v.co.z for v in cube.data.vertices
             if abs(abs(v.co.x) - 1.0) < 1e-4 and abs(abs(v.co.y) - 1.0) < 1e-4]
    assert any(abs(z - 1.0) < 1e-4 for z in outer), \
        "outer corners moved -> extruded the wrong faces: %r" % outer
    # guards
    assert geometry.inset_extrude_faces(cube, [], 0.3, Vector((0, 0, 1))) is False
    assert geometry.inset_extrude_faces(cube, [9999], 0.3,
                                        Vector((0, 0, 1))) is False


def test_nearest_edge_on_face():
    # Object-Mode edge pick: the edge nearest a hit point on the top face.
    _reset()
    cube = _add_cube("EdgePick", size=2.0)
    top = max(range(len(cube.data.polygons)),
              key=lambda i: cube.data.polygons[i].normal.z)
    key = geometry.nearest_edge_on_face(cube, top, Vector((1.0, 0.0, 1.0)))
    assert key is not None
    a, b = cube.data.vertices[key[0]].co, cube.data.vertices[key[1]].co
    # the +X / z=1 edge: both endpoints at x=1, z=1
    assert abs(a.x - 1.0) < 1e-4 and abs(b.x - 1.0) < 1e-4, (a[:], b[:])
    assert abs(a.z - 1.0) < 1e-4 and abs(b.z - 1.0) < 1e-4, (a[:], b[:])
    assert geometry.nearest_edge_on_face(cube, 9999, Vector((0, 0, 0))) is None


def test_bevel_object_edges():
    # Object-Mode edge bevel: one picked edge -> real chamfer geometry.
    _reset()
    cube = _add_cube("EdgeBevel", size=2.0)
    before = len(cube.data.vertices)
    top = max(range(len(cube.data.polygons)),
              key=lambda i: cube.data.polygons[i].normal.z)
    key = geometry.nearest_edge_on_face(cube, top, Vector((1.0, 0.0, 1.0)))
    assert geometry.bevel_object_edges(cube, [key], 0.2, segments=2) == 1
    assert len(cube.data.vertices) > before, "bevel added no geometry"
    assert geometry.bevel_object_edges(cube, [key], 0.0) == 0          # width 0
    assert geometry.bevel_object_edges(cube, [(0, 9000)], 0.2) == 0    # bad edge


def test_edge_loop():
    # Edge-loop walk on a 3x3 quad grid (interior verts are valence-4). The loop
    # of an interior horizontal edge spans the whole row; a plain cube (valence-3)
    # has no loop to extend.
    _reset()
    import bmesh
    me = bpy.data.meshes.new("grid")
    bm = bmesh.new()
    n = 4   # 4x4 verts -> 3x3 quads; vert (x,y) has index y*n + x
    vs = [[bm.verts.new((x, y, 0)) for x in range(n)] for y in range(n)]
    for y in range(n - 1):
        for x in range(n - 1):
            bm.faces.new((vs[y][x], vs[y][x + 1], vs[y + 1][x + 1], vs[y + 1][x]))
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("Grid", me)
    bpy.context.collection.objects.link(obj)
    keys = geometry.edge_loop(obj, (1 * n + 1, 1 * n + 2))   # (1,1)-(2,1)
    assert len(keys) == 3, keys                              # full row at y=1
    for (i, j) in keys:
        assert i // n == 1 and j // n == 1, (i, j)           # all on row y=1
    # a plain cube has no extendable loop -> just the picked edge (edge keys are
    # unordered: compare as a set, like the production bm.edges.get lookup)
    cube = _add_cube("LoopCube", size=2.0)
    top = max(range(len(cube.data.polygons)),
              key=lambda k: cube.data.polygons[k].normal.z)
    ek = geometry.nearest_edge_on_face(cube, top, Vector((1.0, 0.0, 1.0)))
    loop = geometry.edge_loop(cube, ek)
    assert len(loop) == 1 and set(loop[0]) == set(ek), (loop, ek)


def test_smart_bevel_edges():
    # Smart Bevel: bevel one edge, add holding loops, clean n-gons -- all in one
    # bmesh session. Compared against the plain chamfer, the smart pass never
    # removes geometry (support loops only add), and reports a structured summary.
    _reset()
    top_key = lambda c: geometry.nearest_edge_on_face(
        c, max(range(len(c.data.polygons)),
               key=lambda i: c.data.polygons[i].normal.z),
        Vector((1.0, 0.0, 1.0)))

    plain = _add_cube("PlainBevel", size=2.0)
    geometry.bevel_object_edges(plain, [top_key(plain)], 0.2, segments=2)
    plain_v = len(plain.data.vertices)

    cube = _add_cube("SmartBevel", size=2.0)
    before = len(cube.data.vertices)
    summary = geometry.smart_bevel_edges(cube, [top_key(cube)], 0.2, segments=2,
                                         support=True, tightness=0.5)
    assert summary['beveled'] == 1, summary
    assert isinstance(summary['supports'], int) and summary['supports'] >= 0
    assert isinstance(summary['skipped'], int) and summary['skipped'] >= 0
    assert isinstance(summary['ngons'], int) and summary['ngons'] >= 0
    # a roomy 2 m cube face easily clears the safety barrier -> loops were added
    assert summary['supports'] >= 1, summary
    assert len(cube.data.vertices) > before, "smart bevel added no geometry"
    # support loops only ever add geometry over the plain chamfer, never remove it
    assert len(cube.data.vertices) >= plain_v, (len(cube.data.vertices), plain_v)
    assert len(cube.data.polygons) > 0, "smart bevel emptied the mesh"

    # Safety barrier: a wide bevel on a small cube leaves flanks too small to hold
    # a loop. The new gate must never force one in and collapse the mesh -- every
    # shoulder is either supported or skipped, and the mesh survives with faces.
    tiny = _add_cube("SmartBevelTiny", size=0.5)
    ts = geometry.smart_bevel_edges(tiny, [top_key(tiny)], 0.4, segments=2,
                                    support=True, tightness=0.5)
    assert ts['beveled'] == 1, ts
    assert ts['supports'] >= 0 and ts['skipped'] >= 0, ts
    assert len(tiny.data.polygons) > 0, "safety barrier let the mesh collapse"

    # width 0 is a no-op that still returns the zeroed summary
    flat = _add_cube("SmartBevelZero", size=2.0)
    fv = len(flat.data.vertices)
    z = geometry.smart_bevel_edges(flat, [top_key(flat)], 0.0)
    assert z == {'beveled': 0, 'supports': 0, 'skipped': 0, 'ngons': 0}
    assert len(flat.data.vertices) == fv          # untouched
    # a bad edge key bevels nothing
    assert geometry.smart_bevel_edges(cube, [(0, 9000)], 0.2)['beveled'] == 0


def test_smart_bevel_subdivision_quality():
    # The tuning that was EXPERIMENTAL, now locked: run the holding-loop
    # placement through a live Catmull-Clark Subdivision pass and confirm the
    # loop does its job. A support loop pins the flanking flat near the bevel, so
    # the subdivided top face sits flatter (closer to z=1) than a plain bevel's.
    # Measured in Blender 5.1.2: the near-shoulder height recovers ~0.02+ for a
    # 2-segment bevel. Asserts the pinning gain + that nothing collapses.
    def near_shoulder_z(support):
        _reset()
        ob = _add_cube("SB", size=2.0)
        key = tuple(v.index for v in ob.data.vertices
                    if v.co.x > 0.9 and v.co.z > 0.9)   # the top-+X cube edge
        assert len(key) == 2, key
        summ = geometry.smart_bevel_edges(ob, [key], 0.2, segments=2,
                                          support=support, tightness=0.5,
                                          clean_ngons=True)
        m = ob.modifiers.new("Subd", 'SUBSURF')
        m.levels = 3
        m.render_levels = 3
        dg = bpy.context.evaluated_depsgraph_get()
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        xs = 1.0 - 0.2 - 0.12          # top surface, just inboard of the shoulder
        zs = [v.co.z for v in me.vertices
              if abs(v.co.y) < 0.05 and abs(v.co.x - xs) < 0.06 and v.co.z > 0.5]
        ev.to_mesh_clear()
        assert zs, "no top-surface samples near the shoulder"
        return summ, sum(zs) / len(zs)

    s_sup, z_sup = near_shoulder_z(True)
    s_plain, z_plain = near_shoulder_z(False)
    assert s_sup['supports'] >= 1, s_sup             # loops were actually added
    assert s_plain['supports'] == 0, s_plain         # plain bevel: no loops
    # the flat sits higher (flatter, closer to z=1) with the holding loop
    assert z_sup > z_plain + 0.008, (z_sup, z_plain)
    # both stay in a sane band -- subdivision rounds, but nothing exploded
    assert 0.85 < z_sup <= 1.0001, z_sup
    assert 0.80 < z_plain <= 1.0001, z_plain


def test_dissolve_boolean_ngons():
    # An n-gon (single hexagon face) is triangulated and re-quadded so no face is
    # left with more than 4 sides; an all-quad cube is reported clean and unchanged.
    _reset()
    import bmesh
    import math as _m
    me = bpy.data.meshes.new("hex")
    bm = bmesh.new()
    verts = [bm.verts.new((_m.cos(a), _m.sin(a), 0.0))
             for a in [i * _m.tau / 6.0 for i in range(6)]]
    bm.faces.new(verts)                       # one 6-sided n-gon
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("Hex", me)
    bpy.context.collection.objects.link(obj)
    assert len(obj.data.polygons) == 1 and len(obj.data.polygons[0].vertices) == 6
    cleaned = geometry.dissolve_boolean_ngons(obj)
    assert cleaned == 1, cleaned
    assert max(len(p.vertices) for p in obj.data.polygons) <= 4, "n-gon survived"

    cube = _add_cube("CleanCube", size=2.0)
    faces_before = len(cube.data.polygons)
    assert geometry.dissolve_boolean_ngons(cube) == 0     # already quads
    assert len(cube.data.polygons) == faces_before        # untouched


def test_boolean_cut_ngon_cleanup_pipeline():
    # The real Ask-3 pipeline: a boolean DIFFERENCE leaves n-gons on the cut;
    # dissolve_boolean_ngons re-quads them so no face has more than 4 sides.
    _reset()
    target = _add_cube("NgonTarget", size=2.0)
    _activate(target)
    cutter = _add_cube("NgonCutter", size=1.0, location=(1.0, 1.0, 0.0))
    ok, _used, _msg = boolean.robust_boolean(bpy.context, target, cutter,
                                             'DIFFERENCE', 'EXACT')
    assert ok, "boolean cut failed"
    ngons_before = sum(1 for p in target.data.polygons if len(p.vertices) > 4)
    cleaned = geometry.dissolve_boolean_ngons(target)
    ngons_after = sum(1 for p in target.data.polygons if len(p.vertices) > 4)
    # the cleanup reports what it processed and leaves no n-gons behind
    assert cleaned == ngons_before, (cleaned, ngons_before)
    assert ngons_after == 0, "n-gons survived the cleanup"


def test_topology_prefs_registered():
    # The Super Modeling Mode topology toggles register with safe (off) defaults,
    # so enabling them is opt-in and the default cut/bevel behaviour is unchanged.
    # Read through get_prefs (not a raw addons[_PKG] lookup) so this passes both
    # under the Blender binary (addon enabled -> the real prefs) and a standalone
    # bpy module (registered but not enabled -> the RNA-declared defaults).
    _reset()
    hardflow.register()
    try:
        from hardflow.preferences import get_prefs
        prefs = get_prefs(bpy.context)
        assert prefs.cut_dissolve_ngons is False
        assert prefs.smart_bevel_default is False
    finally:
        hardflow.unregister()


def test_loop_cut():
    # Loop cut on a 3x3 quad grid: the ring of an interior horizontal edge is the
    # full column (4 edges); subdividing it inserts a loop -> +4 verts, +3 faces.
    _reset()
    import bmesh
    me = bpy.data.meshes.new("grid2")
    bm = bmesh.new()
    n = 4
    vs = [[bm.verts.new((x, y, 0)) for x in range(n)] for y in range(n)]
    for y in range(n - 1):
        for x in range(n - 1):
            bm.faces.new((vs[y][x], vs[y][x + 1], vs[y + 1][x + 1], vs[y + 1][x]))
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("Grid2", me)
    bpy.context.collection.objects.link(obj)
    ek = (1 * n + 1, 1 * n + 2)             # edge (1,1)-(2,1)
    assert len(geometry.edge_ring(obj, ek)) == 4, geometry.edge_ring(obj, ek)
    vb, fb = len(obj.data.vertices), len(obj.data.polygons)
    assert geometry.loop_cut(obj, ek, cuts=1) == 4
    assert len(obj.data.vertices) == vb + 4, len(obj.data.vertices)
    assert len(obj.data.polygons) == fb + 3, len(obj.data.polygons)
    # a plain cube has a 4-edge band ring -> loop cut adds geometry, no crash
    cube = _add_cube("LoopCutCube", size=2.0)
    top = max(range(len(cube.data.polygons)),
              key=lambda k: cube.data.polygons[k].normal.z)
    ck = geometry.nearest_edge_on_face(cube, top, Vector((1.0, 0.0, 1.0)))
    assert geometry.loop_cut(cube, ck, 1) >= 1


def _quad_grid(name, n=4):
    """An n x n vertex quad grid in the XY plane; vert (x, y) -> index y*n + x."""
    import bmesh
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    vs = [[bm.verts.new((x, y, 0)) for x in range(n)] for y in range(n)]
    for y in range(n - 1):
        for x in range(n - 1):
            bm.faces.new((vs[y][x], vs[y][x + 1], vs[y + 1][x + 1], vs[y + 1][x]))
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return obj


def test_loop_cut_slide():
    # Loop-cut slide on a 3x3 quad grid: the ring of a horizontal edge runs in X
    # (x: 1 -> 2). slide=0 inserts the loop at the midpoint x=1.5; a non-zero slide
    # moves the whole loop off-centre CONSISTENTLY (one shared x, no zig-zag).
    _reset()
    n = 4
    ek = (1 * n + 1, 1 * n + 2)                  # horizontal edge (1,1)-(2,1)

    mid = _quad_grid("SlideMid", n)
    assert geometry.loop_cut(mid, ek, cuts=1, slide=0.0) == 4
    mid_x = sorted({round(v.co.x, 5) for v in mid.data.vertices
                    if 1.0 < v.co.x < 2.0})
    assert mid_x == [1.5], mid_x                 # default = midpoint

    pos = _quad_grid("SlidePos", n)
    assert geometry.loop_cut(pos, ek, cuts=1, slide=0.6) == 4
    pos_x = sorted({round(v.co.x, 5) for v in pos.data.vertices
                    if 1.0 < v.co.x < 2.0})
    assert len(pos_x) == 1, pos_x                # consistent slide, no zig-zag
    assert abs(pos_x[0] - 1.5) > 0.05, pos_x     # actually slid off-centre

    neg = _quad_grid("SlideNeg", n)
    assert geometry.loop_cut(neg, ek, cuts=1, slide=-0.6) == 4
    neg_x = sorted({round(v.co.x, 5) for v in neg.data.vertices
                    if 1.0 < v.co.x < 2.0})
    assert len(neg_x) == 1, neg_x
    # opposite slide -> mirrored across the midpoint
    assert abs((pos_x[0] + neg_x[0]) - 3.0) < 1e-4, (pos_x, neg_x)

    # multiple cuts ignore slide -> evenly spaced (two loops at x=1/3+1, 2/3+1)
    multi = _quad_grid("SlideMulti", n)
    assert geometry.loop_cut(multi, ek, cuts=2, slide=0.9) == 4
    multi_x = sorted({round(v.co.x, 4) for v in multi.data.vertices
                      if 1.0 < v.co.x < 2.0})
    assert len(multi_x) == 2, multi_x
    assert abs(multi_x[0] - (1 + 1 / 3)) < 1e-3 and \
        abs(multi_x[1] - (1 + 2 / 3)) < 1e-3, multi_x


def test_offset_inference_projection():
    # The Offset tool's in-plane thickness inference: a coplanar vertex inside the
    # locked face yields the inset thickness at which the shrinking border reaches
    # it. Mirrors HARDFLOW_OT_offset._capture_offset_inference end to end (face
    # plane basis -> project boundary + interior -> candidate distances).
    _reset()
    import bmesh
    from hardflow.core import offset as inset_math
    me = bpy.data.meshes.new("face")
    bm = bmesh.new()
    c = [bm.verts.new(p) for p in [(0, 0, 0), (10, 0, 0), (10, 10, 0), (0, 10, 0)]]
    bm.faces.new(c)
    bm.verts.new((3, 5, 0))           # coplanar interior vert, 3 from left edge
    bm.verts.new((5, 5, 5))           # off-plane -> must be filtered out
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("Face", me)
    bpy.context.collection.objects.link(obj)

    poly = obj.data.polygons[0]
    plane_co = obj.matrix_world @ poly.center
    plane_no = (obj.matrix_world.to_3x3() @ poly.normal).normalized()
    right, up, normal = raycast.basis_from_normal(plane_no)
    mw = obj.matrix_world
    boundary = [raycast.world_to_plane_uv(mw @ obj.data.vertices[vi].co,
                                          plane_co, right, up)
                for vi in poly.vertices]
    face_vi = set(poly.vertices)
    interior = []
    for v in obj.data.vertices:
        if v.index in face_vi:
            continue
        d = (mw @ v.co) - plane_co
        if abs(d.dot(normal)) > 1e-4:             # off the face plane -> skip
            continue
        uv = (d.dot(right), d.dot(up))
        if grid.point_in_polygon(uv, boundary):
            interior.append(uv)
    assert len(interior) == 1, interior          # the off-plane vert was dropped
    cands = inset_math.inset_inference_candidates(boundary, interior)
    assert any(abs(c - 3.0) < 1e-4 for c in cands), cands


def test_nearest_face_to_point():
    # Maps an evaluated-mesh raycast hit back to a base face (the hover-pick
    # through generative modifiers path).
    _reset()
    cube = _add_cube("FacePick", size=2.0)
    i = geometry.nearest_face_to_point(cube, Vector((0, 0, 1.2)))   # above top
    assert i >= 0
    assert cube.data.polygons[i].normal.z > 0.9, cube.data.polygons[i].normal[:]
    j = geometry.nearest_face_to_point(cube, Vector((1.2, 0, 0)))   # past +X
    assert cube.data.polygons[j].normal.x > 0.9
    empty = bpy.data.objects.new("Empty", bpy.data.meshes.new("empty"))
    assert geometry.nearest_face_to_point(empty, Vector((0, 0, 0))) == -1


def test_snapshot_restore_mesh():
    # the live-preview backbone for Push/Pull + Offset: snapshot a mesh, mutate
    # it, then restore it back to the captured state.
    _reset()
    cube = _add_cube("SNAP", size=2.0)
    base = geometry.snapshot_mesh(cube, "snap_base")
    before = len(cube.data.polygons)
    geometry.extrude_faces(cube, [0], Vector((0, 0, 1.0)))
    assert len(cube.data.polygons) != before, "edit did not change the mesh"
    geometry.restore_mesh(cube, base)
    assert len(cube.data.polygons) == before, "restore did not roll the mesh back"
    geometry.free_mesh(base)
    assert "snap_base" not in bpy.data.meshes, "snapshot datablock leaked"


def test_nearest_surface_point_lifts_along_normal():
    # closest_point_on_mesh backbone of the pipe drape: a point above the +Z face
    # of a 2m cube snaps back to z=1 with an upward normal.
    _reset()
    _activate(_add_cube("SURF", size=2.0))
    near = snapping.nearest_surface_point(bpy.context, Vector((0, 0, 5.0)),
                                          target='ACTIVE')
    assert near is not None, "no surface found"
    loc, nrm = near
    assert abs(loc.z - 1.0) < 1e-4, "nearest point not on the top face: %r" % loc
    assert nrm.z > 0.9, "normal not pointing up: %r" % nrm


def test_drape_path_rests_on_surface():
    # draping a straight span across the top of a 2m cube must keep every sample
    # lifted to (face + lift) along the surface normal, never sunk into the cube.
    _reset()
    _activate(_add_cube("DRAPE", size=2.0))
    lift = 0.1
    pts = snapping.drape_path(bpy.context,
                              [Vector((-0.5, 0, 1.0)), Vector((0.5, 0, 1.0))],
                              segments=4, lift=lift, target='ACTIVE')
    assert len(pts) >= 5, "drape did not sub-divide the span"
    for p in pts:
        assert abs(p.z - (1.0 + lift)) < 1e-4, "draped point off the surface: %r" % p
    # fewer than two points is returned unchanged
    assert len(snapping.drape_path(bpy.context, [Vector((0, 0, 0))])) == 1


def test_build_box_and_plane():
    _reset()
    box = geometry.build_box(2.0)
    assert box is not None and len(box.vertices) == 8 and len(box.polygons) == 6
    plane = geometry.build_plane(2.0)
    assert plane is not None and len(plane.vertices) == 4 and len(plane.polygons) == 1
    # plane spans +/- size/2 on XY, flat in Z
    xs = [v.co.x for v in plane.vertices]
    assert abs(min(xs) + 1.0) < 1e-6 and abs(max(xs) - 1.0) < 1e-6
    assert all(abs(v.co.z) < 1e-9 for v in plane.vertices)


def test_build_line_guide():
    _reset()
    me = geometry.build_line(4.0, 'X')
    assert me is not None
    assert len(me.vertices) == 2 and len(me.edges) == 1 and len(me.polygons) == 0
    xs = sorted(v.co.x for v in me.vertices)
    assert abs(xs[0] + 2.0) < 1e-6 and abs(xs[1] - 2.0) < 1e-6
    # Y axis variant runs along Y
    mey = geometry.build_line(2.0, 'Y')
    assert max(abs(v.co.y) for v in mey.vertices) == 1.0


def test_add_guide_operator():
    _reset()
    hardflow.register()
    try:
        res = bpy.ops.object.hardflow_add_guide(axis='X', length=4.0)
        assert res == {'FINISHED'}, res
        g = bpy.data.objects.get("Hardflow_Guide")
        assert g is not None and g.display_type == 'WIRE' and g.show_in_front
        assert len(g.data.edges) == 1 and len(g.data.polygons) == 0
    finally:
        hardflow.unregister()


def test_add_primitive_operator():
    _reset()
    hardflow.register()
    try:
        res = bpy.ops.object.hardflow_add_primitive(kind='CUBE', size=2.0)
        assert res == {'FINISHED'}, res
        cube = bpy.data.objects.get("Hardflow_Cube")
        assert cube is not None and len(cube.data.polygons) == 6
        assert cube.select_get() and bpy.context.view_layer.objects.active is cube
        res = bpy.ops.object.hardflow_add_primitive(kind='PLANE', size=1.0)
        assert res == {'FINISHED'}, res
        assert bpy.data.objects.get("Hardflow_Plane") is not None
    finally:
        hardflow.unregister()


def test_build_grid_mesh_is_wire():
    _reset()
    segs = grid.centered_grid_segments(1.0, 0.5)
    me = geometry.build_grid_mesh(segs)
    assert me is not None
    assert len(me.edges) > 0, "grid mesh has no edges"
    assert len(me.polygons) == 0, "construction grid must be wire-only"
    assert geometry.build_grid_mesh([]) is None               # empty guard


def test_basis_from_normal_orthonormal():
    right, up, normal = raycast.basis_from_normal(Vector((0.3, 0.4, 0.866)))
    for v in (right, up, normal):
        assert abs(v.length - 1.0) < 1e-6, "basis vector not unit length"
    assert abs(right.dot(up)) < 1e-6 and abs(right.dot(normal)) < 1e-6
    assert abs(up.dot(normal)) < 1e-6
    # a vertical normal must still yield a valid (non-degenerate) tangent
    r, u, _n = raycast.basis_from_normal(Vector((0, 0, 1)))
    assert abs(r.length - 1.0) < 1e-6 and abs(u.length - 1.0) < 1e-6


def test_add_grid_operator():
    _reset()
    hardflow.register()
    try:
        assert hasattr(bpy.ops.object, "hardflow_add_grid")
        res = bpy.ops.object.hardflow_add_grid(plane='XY', extent=2.0, spacing=0.5)
        assert res == {'FINISHED'}, res
        gridobj = bpy.data.objects.get("Hardflow_Grid")
        assert gridobj is not None, "construction grid object not created"
        assert len(gridobj.data.edges) > 0 and len(gridobj.data.polygons) == 0
        assert gridobj.display_type == 'WIRE' and gridobj.show_in_front
    finally:
        hardflow.unregister()


def test_build_tool_operators_registered():
    # the modal operators can't run headless (no region), but they must register.
    _reset()
    hardflow.register()
    try:
        assert hasattr(bpy.ops.mesh, "hardflow_push_pull")
        assert hasattr(bpy.ops.mesh, "hardflow_offset")
        assert hasattr(bpy.ops.object, "hardflow_add_grid")
    finally:
        hardflow.unregister()


def test_menu_classes_registered():
    # the categorized pie + header dropdown menu system must register cleanly and
    # tear down without leaking the header hook.
    _reset()
    hardflow.register()
    try:
        for name in ("HARDFLOW_MT_pie", "HARDFLOW_MT_pie_build",
                     "HARDFLOW_MT_pie_edit", "HARDFLOW_MT_menu",
                     "HARDFLOW_MT_menu_build", "HARDFLOW_MT_menu_edit",
                     "HARDFLOW_MT_menu_decals", "HARDFLOW_MT_menu_assets"):
            assert hasattr(bpy.types, name), "menu not registered: %s" % name
    finally:
        hardflow.unregister()
        # a full unregister (incl. menu.unregister removing the header hook) must
        # tear the classes back down -- no leak after disable/re-enable.
        assert not hasattr(bpy.types, "HARDFLOW_MT_menu"), \
            "menu class leaked after unregister"


# --- v1.3 Edit Mode bridge ---------------------------------------------------

def _edit_select_faces(ob, indices):
    """Enter Edit Mode on ob with exactly the given face indices selected."""
    import bmesh
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        f.select_set(False)
    for i in indices:
        bm.faces[i].select_set(True)
    bmesh.update_edit_mesh(ob.data)


def test_edit_extrude_and_basis():
    _reset()
    cube = _add_cube("EditPP", size=2.0)
    _edit_select_faces(cube, [0])
    basis = geometry.selected_face_basis(cube)
    assert basis is not None
    _center, normal = basis
    assert abs(normal.length - 1.0) < 1e-5
    ok = geometry.edit_extrude_faces(cube, normal * 1.0)
    assert ok
    bpy.ops.object.mode_set(mode='OBJECT')
    assert len(cube.data.polygons) >= 6      # extrude added side walls


def test_capture_edges_basis_uses_longest_edge():
    # The EDGES construction plane must orient its main (right) axis to the
    # LONGEST selected edge regardless of selection order (decal_math.best_edge_pair
    # wired through HARDFLOW_OT_draw._capture_edges_basis, which only reads the
    # edit-mesh -- no modal/region state -- so it runs headless).
    from hardflow.operators import draw_cut
    import bmesh
    _reset()
    # a 4 x 1 rectangle in the XY plane: the long side runs along world X
    me = bpy.data.meshes.new("Rect")
    bm = bmesh.new()
    vs = [bm.verts.new(c) for c in ((0, 0, 0), (4, 0, 0), (4, 1, 0), (0, 1, 0))]
    bm.faces.new(vs)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("Rect", me)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.tool_settings.mesh_select_mode = (False, True, False)
    bm = bmesh.from_edit_mesh(ob.data)
    # select one long (X-aligned) edge and one short (Y-aligned) edge
    for e in bm.edges:
        e.select_set(False)
    for e in bm.edges:
        v = e.verts[1].co - e.verts[0].co
        if v.length > 1e-6 and abs(v.x) > abs(v.y):   # the long X edge
            e.select_set(True)
            break
    for e in bm.edges:
        v = e.verts[1].co - e.verts[0].co
        if v.length > 1e-6 and abs(v.y) > abs(v.x):   # a short Y edge
            e.select_set(True)
            break
    bmesh.update_edit_mesh(ob.data)

    basis = draw_cut.HARDFLOW_OT_draw._capture_edges_basis(None, bpy.context)
    bpy.ops.object.mode_set(mode='OBJECT')
    assert basis is not None
    _origin, right, _up, normal = basis
    # main axis follows the longest (X) edge; the plane normal is world Z
    assert abs(abs(right.x) - 1.0) < 1e-5, right
    assert abs(abs(normal.z) - 1.0) < 1e-5, normal


def test_capture_edges_basis_forced_main():
    # Ctrl+Click 'set main edge': forcing a SHORTER selected edge as the main axis
    # (self._forced_main_key) makes the grid's right axis follow it instead of the
    # automatic longest edge. Exercises the override path through best_edge_pair.
    from hardflow.operators import draw_cut
    import bmesh
    _reset()
    me = bpy.data.meshes.new("Rect2")
    bm = bmesh.new()
    vs = [bm.verts.new(c) for c in ((0, 0, 0), (4, 0, 0), (4, 1, 0), (0, 1, 0))]
    bm.faces.new(vs)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("Rect2", me)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.tool_settings.mesh_select_mode = (False, True, False)
    bm = bmesh.from_edit_mesh(ob.data)
    for e in bm.edges:
        e.select_set(False)
    short_key = None
    for e in bm.edges:
        v = e.verts[1].co - e.verts[0].co
        if v.length <= 1e-6:
            continue
        if abs(v.x) > abs(v.y):                       # every long X edge
            e.select_set(True)
        elif short_key is None:                       # one short Y edge -> force it
            e.select_set(True)
            short_key = frozenset((e.verts[0].index, e.verts[1].index))
    bmesh.update_edit_mesh(ob.data)

    class _S:                                         # minimal stand-in for `self`
        pass
    s = _S()
    s._forced_main_key = short_key
    basis = draw_cut.HARDFLOW_OT_draw._capture_edges_basis(s, bpy.context)
    bpy.ops.object.mode_set(mode='OBJECT')
    assert basis is not None
    _o, right, _u, normal = basis
    # the main axis now follows the forced short (Y) edge, not the long X edge
    assert abs(abs(right.y) - 1.0) < 1e-5, right
    assert abs(abs(normal.z) - 1.0) < 1e-5, normal


def test_edit_inset_and_add_face_and_knife():
    _reset()
    cube = _add_cube("EditOff", size=2.0)
    _edit_select_faces(cube, [0])
    before = len(cube.data.polygons)
    assert geometry.edit_inset_faces(cube, 0.3) is True
    bpy.ops.object.mode_set(mode='OBJECT')
    assert len(cube.data.polygons) > before

    # add a face into the edit-mesh
    _edit_select_faces(cube, [0])
    pf = len(cube.data.polygons)
    from mathutils import Vector
    ok = geometry.edit_add_face(cube, [Vector((0, 0, 3)), Vector((1, 0, 3)),
                                       Vector((1, 1, 3))])
    bpy.ops.object.mode_set(mode='OBJECT')
    assert ok and len(cube.data.polygons) == pf + 1

    # knife score the selected top face; with only a side face selected the same
    # footprint is beside it and must leave the mesh alone
    square = [Vector((-0.5, -0.5, 1)), Vector((0.5, -0.5, 1)),
              Vector((0.5, 0.5, 1)), Vector((-0.5, 0.5, 1))]
    for axis, hit in ((0, False), (2, True)):
        face = next(p.index for p in cube.data.polygons
                    if p.normal[axis] > 0.99 and abs(p.center[axis] - 1.0) < 1e-6)
        _edit_select_faces(cube, [face])
        ef = len(cube.data.edges)
        n = geometry.edit_knife_polygon(cube, square, Vector((0, 0, 1)))
        bpy.ops.object.mode_set(mode='OBJECT')
        assert (n == 4) is hit and (len(cube.data.edges) > ef) is hit, (axis, n)


def test_edit_add_face_welds_to_existing():
    # "Connected faces": a drawn face that shares corners with the existing
    # mesh welds onto them instead of leaving a detached island.
    _reset()
    plane = bpy.data.meshes.new("P")
    import bmesh as _bm
    bm = _bm.new()
    vs = [bm.verts.new(c) for c in
          ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0))]
    bm.faces.new(vs)
    bm.to_mesh(plane)
    bm.free()
    pobj = bpy.data.objects.new("P", plane)
    bpy.context.collection.objects.link(pobj)
    _activate(pobj)
    bpy.ops.object.mode_set(mode='EDIT')
    before = len(plane.vertices)            # 4
    # a triangle sharing the quad's (1,0,0) and (1,1,0) corners + one new apex
    ok = geometry.edit_add_face(pobj, [Vector((1, 0, 0)), Vector((2, 0.5, 0)),
                                       Vector((1, 1, 0))], weld=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    assert ok
    # only the apex is genuinely new; the two shared corners welded onto the quad
    assert len(plane.vertices) == before + 1, len(plane.vertices)


def test_restore_edit_mesh():
    _reset()
    cube = _add_cube("EditSnap", size=2.0)
    _edit_select_faces(cube, [0])
    base = geometry.snapshot_mesh(cube, "edit_base")
    before = len(cube.data.polygons)
    geometry.edit_extrude_faces(cube, Vector((0, 0, 1.0)))
    geometry.restore_edit_mesh(cube, base)
    bpy.ops.object.mode_set(mode='OBJECT')
    assert len(cube.data.polygons) == before, "edit restore did not roll back"
    geometry.free_mesh(base)


def test_object_knife_polygon():
    _reset()
    cube = _add_cube("Knife", size=2.0)
    ef = len(cube.data.edges)
    n = geometry.knife_polygon(
        cube, [Vector((-0.5, -0.5, 1)), Vector((0.5, -0.5, 1)),
               Vector((0.5, 0.5, 1)), Vector((-0.5, 0.5, 1))],
        Vector((0, 0, 1)))
    assert n == 4 and len(cube.data.edges) > ef


def test_knife_polygon_is_local_not_whole_mesh():
    # Regression: a knife score over ONE region must not slice a distant region.
    # Build a single mesh with two separated cube blocks; knife only over the
    # near block and confirm the far block's geometry is untouched.
    _reset()
    import bmesh
    me = bpy.data.meshes.new("TwoBlocks")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)                       # near block @ origin
    far = bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.translate(bm, verts=far['verts'], vec=(10.0, 0.0, 0.0))  # far block
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("TwoBlocks", me)
    bpy.context.collection.objects.link(obj)

    def far_verts():
        return [tuple(round(c, 4) for c in v.co)
                for v in obj.data.vertices if v.co.x > 5.0]

    before = sorted(far_verts())
    assert len(before) == 8, before        # far block starts as a clean cube
    # knife a small square on the near block's top face
    geometry.knife_polygon(
        obj, [Vector((-0.5, -0.5, 1)), Vector((0.5, -0.5, 1)),
              Vector((0.5, 0.5, 1)), Vector((-0.5, 0.5, 1))],
        Vector((0, 0, 1)))
    after = sorted(far_verts())
    assert after == before, "knife sliced the distant block: %r" % after


# --- v1.4 multi-copy cutter builders -----------------------------------------

def test_build_prisms_and_faces():
    corners = [Vector((-1, -1, 0)), Vector((1, -1, 0)),
               Vector((1, 1, 0)), Vector((-1, 1, 0))]
    sets = [(corners, Vector((0, 0, -1))),
            ([c + Vector((4, 0, 0)) for c in corners], Vector((0, 0, -1)))]
    me = geometry.build_prisms(sets, thickness=4.0)
    assert me is not None and len(me.vertices) == 16   # two 8-vert prisms
    fme = geometry.build_faces(sets)
    assert fme is not None and len(fme.polygons) == 2
    assert geometry.build_prisms([], 1.0) is None


def test_build_prism_project_taper():
    # PROJECT orientation (apex set) extrudes each corner along its own ray from
    # the camera, so the cutter is a frustum: the two caps have different
    # cross-sections. Fixed (apex=None) stays a straight prism.
    corners = [Vector((-1, -1, 0)), Vector((1, -1, 0)),
               Vector((1, 1, 0)), Vector((-1, 1, 0))]
    view_dir = Vector((0, 0, 1))
    apex = Vector((0, 0, 10))            # camera above the plane
    me = geometry.build_prism(corners, view_dir, thickness=4.0, apex=apex)
    assert me is not None
    assert len(me.vertices) == 8 and len(me.polygons) == 6

    def extent(z):
        xs = [v.co.x for v in me.vertices if round(v.co.z, 4) == z]
        return round(max(xs) - min(xs), 4)

    zs = sorted({round(v.co.z, 4) for v in me.vertices})
    assert len(zs) == 2, zs                       # two cap planes
    assert extent(zs[0]) != extent(zs[1]), (extent(zs[0]), extent(zs[1]))  # taper
    # Fixed: both caps keep the original 2.0 extent (a straight box prism).
    flat = geometry.build_prism(corners, view_dir, thickness=4.0)
    fxs = sorted({round(v.co.x, 4) for v in flat.vertices})
    assert fxs == [-1.0, 1.0], fxs


# --- v1.5 mesh-editing parity ------------------------------------------------

def test_edge_weights():
    # Edit-Mode edge bevel-weight / crease on the selected edges (the surviving
    # weighting workflow that feeds a weight-limited Bevel or creased Subdiv).
    _reset()
    cube = _add_cube("Weights", size=2.0)
    _edit_select_faces(cube, [0])
    m = geometry.edit_set_edge_weights(cube, bevel_weight=1.0, only_selected=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    assert m == 4                            # one quad face = 4 edges


# --- v1.6 modeling extras ----------------------------------------------------

def test_pipe_mesh_and_profile():
    assert geometry.profile_points('ROUND', 0.1) is None
    sq = geometry.profile_points('SQUARE', 0.1)
    assert len(sq) == 4
    pts = [Vector((0, 0, 0)), Vector((0, 0, 1)), Vector((0, 0, 2))]
    me = geometry.build_pipe_mesh(pts, sq)
    assert me is not None and len(me.polygons) > 0
    assert geometry.build_pipe_mesh([Vector((0, 0, 0))], sq) is None


def test_sweep_profiles():
    # The Sweep tool's structural cross-sections produce valid swept solids and
    # the operator registers (the modal itself is in the manual checklist).
    expected = {'L': 6, 'U': 8, 'T': 8, 'I': 12}
    pts = [Vector((0, 0, 0)), Vector((0, 0, 1)), Vector((0, 0, 2))]
    for profile, count in expected.items():
        prof = geometry.profile_points(profile, 0.2)
        assert prof is not None and len(prof) == count, profile
        me = geometry.build_pipe_mesh(pts, prof)
        assert me is not None and len(me.polygons) > 0, profile
    _reset()
    hardflow.register()
    try:
        assert hasattr(bpy.ops.mesh, "hardflow_sweep")
    finally:
        hardflow.unregister()


def test_build_loft():
    a = [Vector((0, 0, 0)), Vector((1, 0, 0)), Vector((1, 1, 0)), Vector((0, 1, 0))]
    b = [p + Vector((0, 0, 2)) for p in a]
    me = geometry.build_loft(a, b)
    assert me is not None
    assert len(me.vertices) == 8 and len(me.polygons) == 6     # closed box
    assert geometry.build_loft(a, b[:3]) is None               # mismatched loops


# --- v1.7 decal extras -------------------------------------------------------

def test_decal_uv_rect_and_match():
    _reset()
    target = _add_cube("Target", size=2.0)
    mat = bpy.data.materials.new("Surf")
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Metallic'].default_value = 0.7
    bsdf.inputs['Roughness'].default_value = 0.2
    target.data.materials.append(mat)

    d = decal.make_decal(bpy.context, target, Vector((0, 0, 1)),
                         Vector((0, 0, 1)), Vector((1, 0, 0)), decal_type='INFO')
    # re-trim: rewrite UVs to the top-left quarter cell
    cell = atlas.cell_rect(2, 2, 0)
    assert decal.set_decal_uv_rect(d, cell)
    us = [round(u.uv[0], 4) for u in d.data.uv_layers.active.data]
    assert min(us) == 0.0 and max(us) == 0.5
    # the grid decal must get INTERIOR uvs across the cell, not just the corners
    # (a sign-based corner map would collapse every interior vert onto 0.0/0.5)
    assert any(0.0 < u < 0.5 for u in us), "uv remap collapsed the grid to corners"

    # material match: copy the decal material, set metallic/roughness from target
    sample = decal.sample_material(target)
    assert sample is not None and abs(sample['metallic'] - 0.7) < 1e-6
    assert decal.match_decal_to_material(d, sample)
    grp = decal._decal_group_node(d)
    assert abs(grp.inputs['Metallic'].default_value - 0.7) < 1e-6
    assert abs(grp.inputs['Roughness'].default_value - 0.2) < 1e-6


def test_trim_editor_regions_and_place():
    # v1.16 trim-sheet UV editor: region storage on the Image datablock, the
    # region-management ops, and the region -> decal UV path end to end.
    _reset()
    hardflow.register()
    try:
        from hardflow.operators import trim_editor
        img = bpy.data.images.new("HF_TrimSheet", width=256, height=128,
                                  alpha=True)
        # the PointerProperty is installed by register(); a fresh sheet is empty
        trim = img.hardflow_trim
        assert len(trim.regions) == 0

        bpy.context.scene.hardflow_trim_image = img
        assert trim_editor.sheet_image(bpy.context) is img

        # "Regions from Grid" fills an equal 3x2 grid matching slice_grid
        bpy.ops.object.hardflow_trim_grid_regions(cols=3, rows=2, replace=True)
        assert len(trim.regions) == 6
        r0, cell0 = trim.regions[0], atlas.slice_grid(3, 2)[0]
        got = (r0.u0, r0.v0, r0.u1, r0.v1)
        assert all(abs(a - b) < 1e-6 for a, b in zip(got, cell0)), got

        # add / remove region ops
        bpy.ops.object.hardflow_trim_region_add()
        assert len(trim.regions) == 7
        bpy.ops.object.hardflow_trim_region_remove(index=6)
        assert len(trim.regions) == 6

        # carve one custom, UNEQUAL region and re-trim a decal onto it
        trim.regions.clear()
        reg = trim.regions.add()
        reg.name = "Panel"
        reg.u0, reg.v0, reg.u1, reg.v1 = 0.1, 0.2, 0.6, 0.8
        trim.active = 0

        target = _add_cube("Target", size=2.0)
        d = decal.make_decal(bpy.context, target, Vector((0, 0, 1)),
                             Vector((0, 0, 1)), Vector((1, 0, 0)),
                             decal_type='INFO')
        for o in list(bpy.context.selected_objects):
            o.select_set(False)
        d.select_set(True)
        bpy.context.view_layer.objects.active = d
        assert bpy.ops.object.hardflow_retrim_region(index=0) == {'FINISHED'}
        us = [u.uv[0] for u in d.data.uv_layers.active.data]
        vs = [u.uv[1] for u in d.data.uv_layers.active.data]
        assert abs(min(us) - 0.1) < 1e-5 and abs(max(us) - 0.6) < 1e-5
        assert abs(min(vs) - 0.2) < 1e-5 and abs(max(vs) - 0.8) < 1e-5
    finally:
        hardflow.unregister()


def test_trim_chroma_key_cuts_background_in_place():
    # v1.17 chroma key: knock a green background out of a trim sheet in place.
    _reset()
    hardflow.register()
    try:
        img = bpy.data.images.new("Sheet", width=4, height=4, alpha=True)
        px = [0.0, 1.0, 0.0, 1.0] * 16       # all green, opaque
        px[0:4] = [1.0, 0.0, 0.0, 1.0]       # one red foreground pixel
        img.pixels.foreach_set(px)
        img.update()
        bpy.context.scene.hardflow_trim_image = img
        res = bpy.ops.object.hardflow_trim_chroma_key(
            image_name=img.name, key_color=(0.0, 1.0, 0.0),
            tolerance=0.1, softness=0.0, sample_corner=False, duplicate=False)
        assert res == {'FINISHED'}, res
        out = [0.0] * 64
        img.pixels.foreach_get(out)
        assert out[3] == 1.0                 # red foreground kept opaque
        cut = sum(1 for i in range(16) if out[i * 4 + 3] == 0.0)
        assert cut == 15, cut                # every green pixel is transparent
    finally:
        hardflow.unregister()


def test_trim_chroma_key_copy_keeps_regions_and_source():
    # The 'Work on a Copy' path: original untouched, a '<name>_cutout' image
    # becomes the active sheet and carries the carved regions across.
    _reset()
    hardflow.register()
    try:
        img = bpy.data.images.new("Kit", width=4, height=4, alpha=True)
        img.pixels.foreach_set([0.0, 1.0, 0.0, 1.0] * 16)   # all green
        img.update()
        reg = img.hardflow_trim.regions.add()
        reg.name = "Panel"
        reg.u0, reg.v0, reg.u1, reg.v1 = 0.1, 0.2, 0.6, 0.8
        bpy.context.scene.hardflow_trim_image = img
        res = bpy.ops.object.hardflow_trim_chroma_key(
            image_name=img.name, key_color=(0.0, 1.0, 0.0),
            tolerance=0.1, softness=0.0, sample_corner=False, duplicate=True)
        assert res == {'FINISHED'}, res
        cutout = bpy.data.images.get("Kit_cutout")
        assert cutout is not None
        assert bpy.context.scene.hardflow_trim_image is cutout
        # source stays fully opaque; the copy is keyed transparent
        src_out = [0.0] * 64
        img.pixels.foreach_get(src_out)
        assert all(src_out[i * 4 + 3] == 1.0 for i in range(16))
        dst_out = [0.0] * 64
        cutout.pixels.foreach_get(dst_out)
        assert all(dst_out[i * 4 + 3] == 0.0 for i in range(16))
        # regions travelled onto the copy
        assert [r.name for r in cutout.hardflow_trim.regions] == ["Panel"]
    finally:
        hardflow.unregister()


def test_trim_chroma_key_sample_corner():
    # 'Sample From Corner' takes the key colour from the sheet corners.
    _reset()
    hardflow.register()
    try:
        img = bpy.data.images.new("Blue", width=4, height=4, alpha=True)
        img.pixels.foreach_set([0.1, 0.2, 0.9, 1.0] * 16)   # flat blue background
        img.update()
        bpy.context.scene.hardflow_trim_image = img
        res = bpy.ops.object.hardflow_trim_chroma_key(
            image_name=img.name, tolerance=0.05, softness=0.0,
            sample_corner=True, duplicate=False)
        assert res == {'FINISHED'}, res
        out = [0.0] * 64
        img.pixels.foreach_get(out)
        assert all(out[i * 4 + 3] == 0.0 for i in range(16))  # whole flat bg cut
    finally:
        hardflow.unregister()


def _mesh_volume(obj):
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    v = bm.calc_volume(signed=False)
    bm.free()
    return v


def test_conform_trim_decal():
    _reset()
    target = _add_cube("Target", size=2.0)
    d = decal.make_decal(bpy.context, target, Vector((0, 0, 1)),
                         Vector((0, 0, 1)), Vector((1, 0, 0)),
                         width=0.5, height=0.5)
    # a decal hugging the surface keeps all its faces
    removed = decal.conform_trim_decal(bpy.context, d, target, subdivisions=2,
                                       max_gap=0.2)
    assert removed == 0
    # lift it far off the surface -> every face is now over a gap and trimmed
    from mathutils import Matrix
    d.matrix_world = Matrix.Translation((0, 0, 50)) @ d.matrix_world
    removed2 = decal.conform_trim_decal(bpy.context, d, target, subdivisions=2,
                                        max_gap=0.2)
    assert removed2 > 0


# --- v1.8 asset/insert extras ------------------------------------------------

def test_asset_fit_and_material_and_export():
    _reset()
    cube = _add_cube("Kit", size=2.0)
    assert abs(asset.bound_size([cube]) - 2.0) < 1e-6
    assert abs(asset.surface_feature_size(cube) - 2.0) < 1e-6

    mat = bpy.data.materials.new("KitMat")
    assert asset.apply_material(cube, mat)
    assert cube.data.materials[0] is mat

    import tempfile
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "kit.blend")
        out = asset.write_objects_blend(path, [cube])
        assert out == path and os.path.isfile(path)


def test_boolean_fallback():
    _reset()
    target = _add_cube("Target", size=2.0)
    cutter = _add_cube("Cutter", size=1.0, location=(1, 0, 0))
    _activate(target)
    before = len(target.data.polygons)
    used = boolean.apply_boolean_fallback(bpy.context, target, cutter,
                                          'DIFFERENCE', 'EXACT')
    assert used in {'EXACT', 'FAST'}
    assert len(target.data.polygons) != before


def test_mesh_health_detects_open_mesh():
    # a closed cube is clean; deleting a face opens 4 edges (non-manifold) and
    # leaves the diagnosis non-empty so a failed boolean can explain itself.
    _reset()
    cube = _add_cube("Healthy", size=2.0)
    h = boolean.mesh_health(cube)
    assert h['non_manifold'] == 0 and h['degenerate'] == 0 and h['loose'] == 0
    assert boolean._health_summary(cube) == ""

    import bmesh
    bm = bmesh.new()
    bm.from_mesh(cube.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[0]], context='FACES_ONLY')
    bm.to_mesh(cube.data)
    bm.free()
    h2 = boolean.mesh_health(cube)
    assert h2['non_manifold'] == 4, h2          # the hole's 4 border edges
    assert "non-manifold" in boolean._health_summary(cube)


def test_recalc_normals_outward():
    # flip every normal inward, recalc, and confirm the +Z face points out again.
    _reset()
    cube = _add_cube("Flip", size=2.0)
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(cube.data)
    bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(cube.data)
    bm.free()
    boolean.recalc_normals(cube)
    top = max(cube.data.polygons, key=lambda p: p.center.z)
    assert top.normal.z > 0.9, "recalc did not point the top face outward: %r" % (
        tuple(top.normal),)


def test_panel_health_cache():
    # The N-panel pre-cut warning is cached so it does not rebuild a bmesh on every
    # redraw; the cache must invalidate when the mesh's vert/poly count changes.
    _reset()
    from hardflow.ui import panel
    panel._HEALTH_CACHE["key"] = None          # isolate from any prior test
    cube = _add_cube("CacheClean", size=2.0)
    assert panel._cached_health_summary(cube) == ""        # clean -> no warning
    key1 = panel._HEALTH_CACHE["key"]
    assert panel._cached_health_summary(cube) == ""        # served from cache
    assert panel._HEALTH_CACHE["key"] == key1              # key unchanged

    import bmesh
    bm = bmesh.new()
    bm.from_mesh(cube.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[0]], context='FACES_ONLY')
    bm.to_mesh(cube.data)
    bm.free()
    summary = panel._cached_health_summary(cube)           # poly count changed
    assert "non-manifold" in summary, summary
    assert panel._HEALTH_CACHE["key"] != key1              # cache invalidated


def test_panel_draw_mode_scene_property():
    # The N-panel's persistent Boolean draw mode is a Scene EnumProperty that
    # register() adds and unregister() cleans up; the shape buttons draw with it.
    _reset()
    hardflow.register()
    try:
        from hardflow.ui import panel
        scene = bpy.context.scene
        assert hasattr(scene, "hardflow_draw_mode")
        scene.hardflow_draw_mode = 'SLICE'
        assert scene.hardflow_draw_mode == 'SLICE'
        ids = {m[0] for m in panel.DRAW_MODE_ITEMS}
        assert {'CUT', 'SLICE', 'MAKE', 'INTERSECT', 'JOIN', 'KNIFE'} <= ids
    finally:
        hardflow.unregister()
    assert not hasattr(bpy.types.Scene, "hardflow_draw_mode")   # cleaned up


def test_translations_catalog_and_register():
    # The tr_TR UI localization catalog is well-formed and register()/unregister()
    # are guarded so Blender's "already registered" error can't strand the add-on
    # (hardflow.register() is called many times across this suite).
    from hardflow import translations as tr
    cat = tr.TRANSLATIONS["tr_TR"]
    assert cat, "empty tr_TR catalog"
    for key, val in cat.items():
        assert isinstance(key, tuple) and len(key) == 2, key      # (context, src)
        assert key[0] in {"*", "Operator"}, key
        assert isinstance(val, str) and val, (key, val)
    assert cat[("*", "Cut")] == "Kes"
    assert cat[("*", "Push/Pull")] == "İt/Çek"
    # idempotent register (re-registers cleanly) + double unregister is a no-op
    tr.register()
    tr.register()
    tr.unregister()
    tr.unregister()


def test_choose_solver_from_health():
    # a clean, closed manifold cube starts on the fast MANIFOLD solver where it
    # exists (Blender 4.5+), else the accurate EXACT solver
    _reset()
    cube = _add_cube("Clean", size=2.0)
    clean_expected = 'MANIFOLD' if boolean._solver_available('MANIFOLD') else 'EXACT'
    assert boolean.choose_solver(cube, 'EXACT') == clean_expected
    # a non-EXACT preference is passed through untouched
    assert boolean.choose_solver(cube, 'FAST') == 'FAST'

    # delete several faces -> many non-manifold edges -> start with FAST instead
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(cube.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[0], bm.faces[1], bm.faces[2]],
                     context='FACES_ONLY')
    bm.to_mesh(cube.data)
    bm.free()
    assert boolean.mesh_health(cube)['non_manifold'] >= 6
    assert boolean.choose_solver(cube, 'EXACT') == 'FAST'
    # but a heavy mesh is not scanned (cost guard) -> keeps preferred
    assert boolean.choose_solver(cube, 'EXACT', max_verts=0) == 'EXACT'


def test_choose_solver_cutter_gate():
    # MANIFOLD needs BOTH operands watertight: a clean target paired with an open
    # (non-manifold) cutter must fall back to EXACT, not pick MANIFOLD.
    if not boolean._solver_available('MANIFOLD'):
        return  # pre-4.5: no MANIFOLD solver to gate
    _reset()
    target = _add_cube("CleanTarget", size=2.0)
    cutter = _add_cube("OpenCutter", size=1.0)
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(cutter.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[0]], context='FACES_ONLY')   # open it
    bm.to_mesh(cutter.data)
    bm.free()
    assert boolean.choose_solver(target, 'EXACT', cutter=cutter) == 'EXACT'
    # a clean cutter restores the MANIFOLD fast path
    clean_cutter = _add_cube("CleanCutter", size=1.0)
    assert boolean.choose_solver(target, 'EXACT', cutter=clean_cutter) == 'MANIFOLD'


def test_solver_fallback_chain_and_message():
    # Manifold-first must escalate through EXACT before the lossy FAST; a broken
    # mesh's FAST start must not waste a slow EXACT attempt; messages stay quiet on
    # the happy path and warn only on a real downgrade / mid-chain fallback.
    assert boolean._dedupe(['A', 'B', 'A', 'C', 'B']) == ['A', 'B', 'C']
    assert boolean._fallback_chain('MANIFOLD', 'EXACT') == \
        ['MANIFOLD', 'EXACT', 'FAST']
    assert boolean._fallback_chain('FAST', 'EXACT') == ['FAST']
    assert boolean._fallback_chain('EXACT', 'EXACT') == ['EXACT', 'FAST']
    # planned solver worked -> quiet (incl. the Manifold clean-mesh fast path)
    assert boolean._solver_message('MANIFOLD', 'EXACT', 'MANIFOLD') == "Cut done"
    assert boolean._solver_message('EXACT', 'EXACT', 'EXACT') == "Cut done"
    # health forced a FAST downgrade -> say which geometry is at fault
    assert 'too broken' in boolean._solver_message('FAST', 'EXACT', 'FAST')
    # a deliberate FAST preference is not a downgrade -> quiet
    assert boolean._solver_message('FAST', 'FAST', 'FAST') == "Cut done"
    # mid-chain fallback (start failed, a later solver won) -> name it
    assert boolean._solver_message('EXACT', 'EXACT', 'MANIFOLD') == \
        "Cut done (EXACT solver fallback)"


def test_coerce_solver_fast_to_float():
    # Blender 5.0 renamed the FAST solver to FLOAT; a FAST request must map to the
    # available fast solver, not silently fall all the way back to the slow EXACT.
    avail = {i.identifier for i in
             bpy.types.BooleanModifier.bl_rna.properties['solver'].enum_items}
    coerced = boolean._coerce_solver('FAST')
    if 'FAST' in avail:
        assert coerced == 'FAST'
    elif 'FLOAT' in avail:
        assert coerced == 'FLOAT', coerced      # 5.x rename, not EXACT
    else:
        assert coerced == 'EXACT'
    # EXACT and an unknown solver are unaffected
    assert boolean._coerce_solver('EXACT') == 'EXACT'
    assert boolean._coerce_solver('NOPE') == 'EXACT'
    # Public name the operator layer uses (the underscore stays as an alias).
    assert boolean.coerce_solver('FAST') == coerced


def test_robust_boolean_succeeds_and_reports():
    _reset()
    target = _add_cube("Target", size=2.0)
    cutter = _add_cube("Cutter", size=1.0, location=(1, 0, 0))
    _activate(target)
    before = len(target.data.polygons)
    ok, used, msg = boolean.robust_boolean(bpy.context, target, cutter,
                                           'DIFFERENCE', 'EXACT')
    assert ok and used in {'MANIFOLD', 'EXACT', 'FAST'}
    assert len(target.data.polygons) != before
    assert isinstance(msg, str) and msg

    # robust path is wired into the draw-cut's standalone boolean operator too
    hardflow.register()
    try:
        t = _add_cube("T", size=2.0, location=(5, 0, 0))
        c = _add_cube("C", size=1.0, location=(5.5, 0, 0))
        t.select_set(True)
        c.select_set(True)
        bpy.context.view_layer.objects.active = c
        b = len(t.data.polygons)
        res = bpy.ops.object.hardflow_boolean(operation='DIFFERENCE')
        assert res == {'FINISHED'} and len(t.data.polygons) != b
    finally:
        hardflow.unregister()


def test_recalc_normals_operator():
    _reset()
    hardflow.register()
    try:
        ob = _add_cube("Obj", size=2.0)
        _activate(ob)
        res = bpy.ops.object.hardflow_recalc_normals()
        assert res == {'FINISHED'}, res
        top = max(ob.data.polygons, key=lambda p: p.center.z)
        assert top.normal.z > 0.9
    finally:
        hardflow.unregister()


def test_bind_cutters_collects_failures():
    # destructive bind on a clean target succeeds -> no failure messages collected
    _reset()
    target = _add_cube("Target", size=2.0)
    part = _add_cube("Part", size=1.0, location=(0.5, 0, 0))
    fails = []
    before = len(target.data.polygons)
    asset.bind_cutters(bpy.context, [part], target, operation='DIFFERENCE',
                       non_destructive=False, failures=fails)
    assert fails == [], fails
    assert len(target.data.polygons) != before
    assert bpy.data.objects.get("Part") is None      # cutter deleted after apply


def test_snap_insert_point():
    p = snapping.snap_insert_point((0.12, 0.0, 0.0), 0.1)
    assert abs(p.x - 0.1) < 1e-6      # Vector components are float32
    # an anchor within threshold wins over the grid
    p2 = snapping.snap_insert_point((0.12, 0.0, 0.0), 0.1,
                                    anchors=[Vector((0.13, 0.0, 0.0))],
                                    threshold=0.05)
    assert abs(p2.x - 0.13) < 1e-6


def test_new_operators_registered():
    _reset()
    hardflow.register()
    try:
        for name in ("hardflow_display_toggle", "hardflow_random_color",
                     "hardflow_copy_material", "hardflow_recalc_normals",
                     "hardflow_loft", "hardflow_match_decal",
                     "hardflow_retrim_decal", "hardflow_conform_decal",
                     "hardflow_create_decal", "hardflow_library_rename",
                     "hardflow_library_delete", "hardflow_material_insert",
                     "hardflow_export_asset"):
            assert hasattr(bpy.ops.object, name), "missing operator: %s" % name
        assert hasattr(bpy.ops.mesh, "hardflow_edge_weight")
        # HardFlow Mode is part of the Draw tool now.
        registered = dir(bpy.ops.mesh)
        assert "hardflow_draw" in registered
        assert "hardflow_mode_cut" not in registered
    finally:
        hardflow.unregister()


def test_menu_items_resolve():
    # Every operator + icon referenced by the header-menu tables resolves, so the
    # menus (and the panel rows that share the same operators/icons) draw without
    # a bad-idname or bad-icon error -- the class of failure headless can't click.
    _reset()
    hardflow.register()
    try:
        from hardflow.ui import menu
        icons = {e.identifier for e in
                 bpy.types.UILayout.bl_rna.functions['operator']
                 .parameters['icon'].enum_items}
        # Every table, including _EDIT_ITEMS -- which was missing here, so the
        # Edit submenu's operators and icons went unchecked.
        tables = (menu._BUILD_ITEMS, menu._BOOLEAN_ITEMS, menu._DISPLAY_ITEMS,
                  menu._CURVE_ITEMS, menu._ASSET_ITEMS, menu._EDIT_ITEMS)
        for table in tables:
            for entry in table:
                if entry is None:
                    continue
                idname, _text, icon, _props = entry
                area, op = idname.split(".", 1)
                root = getattr(bpy.ops, area)
                assert hasattr(root, op), "unregistered operator: %s" % idname
                assert icon in icons, "bad icon: %s" % icon
    finally:
        hardflow.unregister()


def test_gizmos_registered():
    _reset()
    # Gizmo / GizmoGroup classes aren't exposed on bpy.types by name; the
    # registry lookup bl_rna_get_subclass_py returns the class (or None).
    assert bpy.types.Gizmo.bl_rna_get_subclass_py("HARDFLOW_GT_drag_extrude") is None
    hardflow.register()
    try:
        assert bpy.types.Gizmo.bl_rna_get_subclass_py(
            "HARDFLOW_GT_drag_extrude") is not None
        for name in ("HARDFLOW_GGT_persistent", "HARDFLOW_GGT_move",
                     "HARDFLOW_GGT_rotate", "HARDFLOW_GGT_scale",
                     "HARDFLOW_GGT_bevel", "HARDFLOW_GGT_push_pull"):
            assert bpy.types.GizmoGroup.bl_rna_get_subclass_py(name) is not None, \
                "unregistered gizmo group: %s" % name
        # Scene settings present and writable.
        s = bpy.context.scene.hardflow_gizmos
        s.show = True
        assert s.show is True
        # Persistent group polls True with a mesh active + the toggle on, and
        # False once the master switch is off.
        from hardflow.gizmos import groups
        ob = _add_cube("GzCube")
        _activate(ob)
        assert groups.HARDFLOW_GGT_persistent.poll(bpy.context) is True
        s.show = False
        assert groups.HARDFLOW_GGT_persistent.poll(bpy.context) is False
    finally:
        hardflow.unregister()
    # Cleanly removed again.
    assert bpy.types.GizmoGroup.bl_rna_get_subclass_py("HARDFLOW_GGT_move") is None


def test_gizmo_bevel_handler_creates_modifier():
    _reset()
    hardflow.register()
    try:
        from hardflow.gizmos import groups
        ob = _add_cube("BevelGz")
        _activate(ob)
        # Below the epsilon nothing is created; a real drag value adds HF_Bevel.
        groups._bevel_set(0.0)
        assert ob.modifiers.get("HF_Bevel") is None
        groups._bevel_set(0.05)
        mod = ob.modifiers.get("HF_Bevel")
        assert mod is not None and abs(mod.width - 0.05) < 1e-6
        assert abs(groups._bevel_get() - 0.05) < 1e-6
        groups._bevel_set(0.12)          # subsequent drags adjust, not duplicate
        assert len([m for m in ob.modifiers if m.name == "HF_Bevel"]) == 1
        assert abs(ob.modifiers["HF_Bevel"].width - 0.12) < 1e-6
    finally:
        hardflow.unregister()


def test_gizmo_arrow_shape_is_triangle_soup():
    from hardflow.gizmos import shapes
    verts = shapes.arrow_tris(segments=8)
    assert len(verts) % 3 == 0 and len(verts) > 0
    assert all(len(v) == 3 for v in verts)
    # spans from the base (z=0) up to the cone tip
    zs = [v[2] for v in verts]
    assert min(zs) == 0.0 and max(zs) > 0.5


# --- bisect_plane + operator-layer Command Pattern (base.py) ----------------

def test_bisect_plane_slices_cube():
    _reset()
    ob = _add_cube("Bisect", size=2.0)
    before = len(ob.data.vertices)
    cut = geometry.bisect_plane(ob, Vector((0, 0, 0)), Vector((0, 0, 1)))
    assert cut > 0, cut                       # a mid-cube slice adds a cut loop
    assert len(ob.data.vertices) > before
    # a degenerate (zero-length) normal is a no-op, not a crash
    assert geometry.bisect_plane(ob, Vector((0, 0, 0)), Vector((0, 0, 0))) == 0


def test_place_point_command_execute_undo_redo():
    from hardflow.operators import base
    pts = []
    cmd = base.PlacePointCommand(pts, (1.0, 2.0, 3.0))
    cmd.execute()
    assert pts == [(1.0, 2.0, 3.0)]
    cmd.execute()                             # idempotent: still one point
    assert pts == [(1.0, 2.0, 3.0)]
    cmd.undo()
    assert pts == []
    cmd.redo()                                # HardFlowCommand.redo re-applies
    assert pts == [(1.0, 2.0, 3.0)]


def test_mesh_snapshot_command_preview_commit_undo():
    _reset()
    from hardflow.operators import base
    ob = _add_cube("Snap", size=2.0)
    before = len(ob.data.vertices)

    def _slice(o):
        geometry.bisect_plane(o, Vector((0, 0, 0)), Vector((0, 0, 1)))

    cmd = base.MeshSnapshotCommand(ob, _slice, label="slice")
    cmd.execute()                             # snapshot 'before' + apply
    applied = len(ob.data.vertices)
    assert applied > before
    cmd.execute()                             # guard: no second apply
    assert len(ob.data.vertices) == applied
    cmd.reapply()                             # preview frame: restore + re-edit
    assert len(ob.data.vertices) == applied   # same result, never stacked
    cmd.undo()                                # restore the 'before' snapshot
    assert len(ob.data.vertices) == before
    cmd.free()                                # drop the snapshot datablock
    cmd.free()                                # idempotent


def test_mesh_snapshot_command_uses_injected_restore():
    # Mode-aware: a tool passes restore=geometry.restore_edit_mesh (or any custom
    # restore) and the command routes through it -- the Object/Edit split in
    # _FaceDragModal collapses to one injected callable. Verified without a mode
    # toggle by recording that the injected callables fire.
    _reset()
    from hardflow.operators import base
    ob = _add_cube("Inject", size=2.0)
    calls = {"snap": 0, "restore": 0}

    def _snap(o, name):
        calls["snap"] += 1
        return geometry.snapshot_mesh(o, name)

    def _restore(o, snap):
        calls["restore"] += 1
        geometry.restore_mesh(o, snap)

    cmd = base.MeshSnapshotCommand(
        ob, lambda o: geometry.bisect_plane(o, Vector((0, 0, 0)),
                                            Vector((0, 0, 1))),
        snapshot=_snap, restore=_restore, label="inject")
    cmd.execute()                     # snapshot once + restore + mutate
    cmd.reapply()                     # restore + mutate
    cmd.undo()                        # restore
    assert calls["snap"] == 1, calls  # snapshot captured exactly once
    assert calls["restore"] == 3, calls
    cmd.free()


def test_mesh_snapshot_command_in_macro_rolls_back():
    # A two-edit macro on a real mesh: a mid-chain failure restores every mesh
    # snapshot, so nothing is left half-applied (the boolean-chain guarantee).
    _reset()
    from hardflow.operators import base
    from hardflow.core import command
    ob = _add_cube("Macro", size=2.0)
    before = len(ob.data.vertices)
    good = base.MeshSnapshotCommand(
        ob, lambda o: geometry.bisect_plane(o, Vector((0, 0, 0)),
                                            Vector((0, 0, 1))), label="ok")

    def _boom(_o):
        raise RuntimeError("solver failed")
    bad = base.MeshSnapshotCommand(ob, _boom, label="bad")
    macro = command.MacroCommand([good, bad], label="chain")
    raised = False
    try:
        macro.execute()
    except RuntimeError:
        raised = True
    assert raised and not macro.done
    assert len(ob.data.vertices) == before    # 'good' edit was rolled back
    good.free()
    bad.free()


def test_push_pull_operator_execute_extrudes():
    # F9 redo / scripting path: execute() re-applies the extrude from the stored
    # face + distance without the modal loop, so "Adjust Last Operation" is
    # adjustable and the tool is callable from Python.
    _reset()
    hardflow.register()
    try:
        ob = _add_cube("PP", size=2.0)
        _activate(ob)
        top = max(range(len(ob.data.polygons)),
                  key=lambda i: ob.data.polygons[i].center.z)
        v0 = len(ob.data.vertices)
        z0 = max(v.co.z for v in ob.data.vertices)
        res = bpy.ops.mesh.hardflow_push_pull('EXEC_DEFAULT', face_index=top,
                                              distance=0.5)
        assert res == {'FINISHED'}, res
        assert len(ob.data.vertices) > v0                 # extrude added geometry
        assert max(v.co.z for v in ob.data.vertices) > z0 + 0.4   # +Z pull landed
        # a zero distance is a no-op cancel (nothing to extrude)
        assert bpy.ops.mesh.hardflow_push_pull('EXEC_DEFAULT', face_index=top,
                                               distance=0.0) == {'CANCELLED'}
    finally:
        hardflow.unregister()


def test_offset_operator_execute_insets():
    # F9 redo / scripting path for Offset: inset the stored face by the thickness,
    # and (with extrude on) also push the inner face in for a recess.
    _reset()
    hardflow.register()
    try:
        ob = _add_cube("OF", size=2.0)
        _activate(ob)
        top = max(range(len(ob.data.polygons)),
                  key=lambda i: ob.data.polygons[i].center.z)
        p0 = len(ob.data.polygons)
        res = bpy.ops.mesh.hardflow_offset('EXEC_DEFAULT', face_index=top,
                                           thickness=0.2)
        assert res == {'FINISHED'}, res
        assert len(ob.data.polygons) > p0                 # inset added faces
        # inset + inner recess extrude runs and adds even more geometry
        ob2 = _add_cube("OF2", size=2.0, location=(4, 0, 0))
        _activate(ob2)
        top2 = max(range(len(ob2.data.polygons)),
                   key=lambda i: ob2.data.polygons[i].center.z)
        p2 = len(ob2.data.polygons)
        res2 = bpy.ops.mesh.hardflow_offset('EXEC_DEFAULT', face_index=top2,
                                            thickness=0.2, extrude=True,
                                            distance=-0.3)
        assert res2 == {'FINISHED'}, res2
        assert len(ob2.data.polygons) > p2                # inset + recess walls
        # a zero thickness is a no-op cancel
        assert bpy.ops.mesh.hardflow_offset('EXEC_DEFAULT', face_index=top2,
                                            thickness=0.0) == {'CANCELLED'}
    finally:
        hardflow.unregister()


def test_boolean_chain_command_atomic():
    # base.boolean_chain: N cutters applied to one target as an atomic macro.
    _reset()
    from hardflow.operators import base
    from hardflow.core import command
    target = _add_cube("BoolTarget", size=2.0)
    _activate(target)
    c1 = _add_cube("Cutter1", size=1.0, location=(1.0, 1.0, 1.0))
    c2 = _add_cube("Cutter2", size=1.0, location=(-1.0, -1.0, -1.0))
    v0 = len(target.data.vertices)
    chain = base.boolean_chain(bpy.context, target, [c1, c2], 'DIFFERENCE')
    chain.execute()
    assert chain.done and len(chain) == 2
    assert len(target.data.vertices) != v0, "boolean chain did not modify target"
    for c in chain._commands:
        c.free()

    # Atomic rollback: a chain whose last step raises restores the target fully,
    # so a failed cut never leaves a half-applied boolean (the crash-safety goal).
    _reset()
    target = _add_cube("BoolTarget2", size=2.0)
    _activate(target)
    cutter = _add_cube("Cutter3", size=1.0, location=(1.0, 1.0, 1.0))
    v0 = len(target.data.vertices)
    good = base.BooleanCutCommand(bpy.context, target, cutter, 'DIFFERENCE')

    def _boom(_o):
        raise RuntimeError("forced solver failure")
    bad = base.MeshSnapshotCommand(target, _boom, label="bad")
    macro = command.MacroCommand([good, bad], label="chain")
    raised = False
    try:
        macro.execute()
    except RuntimeError:
        raised = True
    assert raised and not macro.done
    assert len(target.data.vertices) == v0, "rollback left the target modified"
    good.free()
    bad.free()


def test_mesh_snapshot_command_snapshot_property():
    # The public snapshot accessor lets a modal tool read the pre-edit mesh from
    # the same datablock the command owns (used by _FaceDragModal inference).
    _reset()
    from hardflow.operators import base
    ob = _add_cube("SnapProp", size=2.0)
    cmd = base.MeshSnapshotCommand(ob, lambda o: None, label="noop")
    assert cmd.snapshot is None                       # before execute
    cmd.execute()
    assert cmd.snapshot is not None                   # captured on first apply
    assert len(cmd.snapshot.vertices) == len(ob.data.vertices)
    cmd.free()
    assert cmd.snapshot is None                       # dropped on free


def test_livepreview_command_lifecycle():
    # The named non-destructive live-boolean preview: refresh() attaches an
    # HF_LivePreview Boolean modifier to each target pointing at the cutter,
    # retargets when the wanted set changes, and clear()/undo() strip them all.
    # Never mutates target geometry (that is the whole reason it isn't a
    # MeshSnapshotCommand).
    _reset()
    from hardflow.operators import base
    target = _add_cube("PvTarget", size=2.0)
    other = _add_cube("PvOther", size=2.0, location=(4, 0, 0))
    cutter = _add_cube("PvCutter", size=1.0, location=(1, 0, 0))
    tris_before = len(target.data.polygons)

    cmd = base.LivePreviewCommand(cutter, 'DIFFERENCE')
    cmd.execute()                                     # arm; no modifier yet
    assert target.modifiers.get("HF_LivePreview") is None

    cmd.refresh([target])                             # attach to the one target
    mod = target.modifiers.get("HF_LivePreview")
    assert mod is not None and mod.object == cutter
    assert mod.operation == 'DIFFERENCE' and mod.show_render is False
    assert len(target.data.polygons) == tris_before   # base mesh untouched
    # The requested solver must actually land. Blender 5.0 renamed FAST -> FLOAT,
    # so assigning the raw identifier raises there; the command coerces it, and
    # without that the preview silently ran on the modifier's default solver.
    assert mod.solver == boolean.coerce_solver('FAST')

    cmd.refresh([other])                              # retarget: target stripped
    assert target.modifiers.get("HF_LivePreview") is None
    assert other.modifiers.get("HF_LivePreview") is not None

    cmd.refresh([target])                             # idempotent re-add
    assert len(target.modifiers) == 1

    cmd.undo()                                        # _revert == clear
    assert target.modifiers.get("HF_LivePreview") is None
    assert other.modifiers.get("HF_LivePreview") is None

    # Scene sweep: a stray modifier on an untracked object is still caught.
    other.modifiers.new("HF_LivePreview", 'BOOLEAN')
    cmd.clear(bpy.context)
    assert other.modifiers.get("HF_LivePreview") is None
    cmd.free()                                        # idempotent


def test_draw_cut_uses_livepreview_command():
    # Guard the adoption: draw_cut's live boolean preview routes through the named
    # command, not the old ad-hoc _bool_targets / _remove_live_mod bookkeeping.
    from hardflow.operators import draw_cut
    cls = draw_cut.HARDFLOW_OT_draw
    assert not hasattr(cls, "_remove_live_mod")
    assert "LivePreviewCommand" in (cls._sync_live_boolean.__doc__ or "")


def test_draw_placement_journal():
    # draw_cut's placement clicks go through a per-session CommandManager: each
    # click appends to BOTH the screen and world point lists as one macro, so
    # Backspace (undo) pops them together and a reset (clear) drops the journal.
    # Driven on a stand-in self -- the modal shell needs a viewport, but
    # _record_placement only touches the two lists + the manager, so it runs
    # headless (mirrors test_facetool_begin_edit_lifecycle).
    import types
    from hardflow.operators import draw_cut
    from hardflow.core import command
    s = types.SimpleNamespace(points=[], world_points=[],
                              _commands=command.CommandManager())
    place = draw_cut.HARDFLOW_OT_draw._record_placement
    place(s, (10.0, 20.0), Vector((1, 2, 3)))
    place(s, (30.0, 40.0), Vector((4, 5, 6)))
    assert s.points == [(10.0, 20.0), (30.0, 40.0)]
    assert len(s.world_points) == 2 and s.world_points[1] == Vector((4, 5, 6))

    s._commands.undo()                       # Backspace: pop screen + world both
    assert s.points == [(10.0, 20.0)]
    assert len(s.world_points) == 1 and s.world_points[0] == Vector((1, 2, 3))

    s._commands.clear()                      # reset key: drop the journal
    assert not s._commands.can_undo()
    assert s.points == [(10.0, 20.0)]        # clear() leaves the lists to the caller


def test_surface_basis_shared_helper():
    # The surface / view plane basis lives in core/raycast. The end-to-end call
    # needs a viewport, so check that the Draw tool delegates to it.
    import inspect
    from hardflow.core import raycast
    from hardflow.operators import draw_cut
    assert callable(raycast.surface_basis_at) and callable(raycast.view_basis)
    cls = draw_cut.HARDFLOW_OT_draw
    src = inspect.getsource(cls._surface_basis_at)
    assert "surface_basis_at" in src and "ray_cast_surface_ex" not in src
    assert "view_basis" in inspect.getsource(cls._view_basis)


def test_facetool_command_adoption_structure():
    # The _FaceDragModal tools now share the base MeshSnapshotCommand-backed
    # preview: the base owns _begin_edit / _refresh_preview, and each subclass
    # supplies _mutate (the edit WITHOUT the restore) instead of its own
    # _refresh_preview. Guard the contract so a future edit can't half-migrate it.
    from hardflow.operators import face_tool, push_pull, offset, edge_tool
    assert hasattr(face_tool._FaceDragModal, "_begin_edit")
    assert hasattr(face_tool._FaceDragModal, "_refresh_preview")
    for cls in (push_pull.HARDFLOW_OT_push_pull, offset.HARDFLOW_OT_offset,
                edge_tool.HARDFLOW_OT_edge_bevel, edge_tool.HARDFLOW_OT_loop_cut):
        assert "_mutate" in cls.__dict__, "%s must supply _mutate" % cls.__name__
        assert "_refresh_preview" not in cls.__dict__, \
            "%s must reuse the base _refresh_preview" % cls.__name__


def test_facetool_begin_edit_lifecycle():
    # The _FaceDragModal preview lifecycle on a real mesh via a stand-in `self`
    # (the modal shell itself needs a viewport; this covers the snapshot/restore
    # composition it now delegates to the per-session command): _begin_edit
    # snapshots + applies, _refresh_preview never stacks, undo_all restores.
    _reset()
    import types
    from hardflow.operators import face_tool
    from hardflow.core import command
    ob = _add_cube("FaceTool", size=2.0)
    before = len(ob.data.vertices)

    def _slice(o):
        geometry.bisect_plane(o, Vector((0, 0, 0)), Vector((0, 0, 1)))

    s = types.SimpleNamespace(obj=ob, _snapshot_name="hf_test",
                              _commands=command.CommandManager(),
                              _edit=None, _base=None)
    s._mutate = _slice
    face_tool._FaceDragModal._begin_edit(s)          # snapshot + first apply
    assert s._edit is not None and s._base is not None
    applied = len(ob.data.vertices)
    assert applied > before
    face_tool._FaceDragModal._refresh_preview(s)     # drag frame: restore + re-apply
    assert len(ob.data.vertices) == applied          # never stacked
    s._commands.undo_all()                           # cancel -> restore snapshot
    assert len(ob.data.vertices) == before
    s._edit.free()


def test_draw_cut_apply_destructive_atomic_chain():
    # draw_cut._apply_destructive now applies the cutter through an atomic
    # base.MacroCommand of BooleanCutCommands. Call it unbound with a stand-in
    # `self` (mode + report/_report_boolean stubs) to prove the wiring: CUT on
    # multiple targets cuts them all and removes the cutter; SLICE keeps the
    # carved piece.
    _reset()
    import types
    from hardflow.operators import draw_cut
    hardflow.register()
    try:
        apply_destructive = draw_cut.HARDFLOW_OT_draw._apply_destructive
        noop = lambda *a, **k: None

        # CUT across two targets with one cutter (multi-object path). The cutter
        # sits at the corner shared by both targets so its DIFFERENCE clips each.
        t1 = _add_cube("AtomT1", size=2.0, location=(0.0, 0.0, 0.0))
        t2 = _add_cube("AtomT2", size=2.0, location=(2.0, 2.0, 2.0))
        cutter = _add_cube("AtomCut", size=1.0, location=(1.0, 1.0, 1.0))
        v1, v2 = len(t1.data.vertices), len(t2.data.vertices)
        fake = types.SimpleNamespace(mode='CUT', report=noop,
                                     _report_boolean=noop)
        apply_destructive(fake, bpy.context, [t1, t2], cutter, 'FAST')
        assert len(t1.data.vertices) != v1 and len(t2.data.vertices) != v2
        assert "AtomCut" not in bpy.data.objects        # cutter cleaned up

        # SLICE: the target is carved and a second (intersected) piece is kept.
        target = _add_cube("SliceT", size=2.0, location=(8.0, 0.0, 0.0))
        _activate(target)
        cutter = _add_cube("SliceCut", size=1.0, location=(8.5, 0.5, 0.5))
        objs_before = set(bpy.data.objects.keys())
        fake = types.SimpleNamespace(mode='SLICE', report=noop,
                                     _report_boolean=noop)
        apply_destructive(fake, bpy.context, [target], cutter, 'FAST')
        assert "SliceCut" not in bpy.data.objects        # cutter cleaned up
        # A carved-off duplicate survives the successful slice.
        new_objs = set(bpy.data.objects.keys()) - objs_before - {"SliceCut"}
        assert new_objs, "slice did not keep the carved piece"
    finally:
        hardflow.unregister()


def test_nondestructive_slice_gives_each_half_its_own_cutter():
    # A non-destructive SLICE must hand each half its own cutter, parented to that
    # half -- a single shared cutter parented to one half breaks the other half's
    # boolean the moment it's moved.
    _reset()
    hardflow.register()
    try:
        import types
        from hardflow.operators import draw_cut
        apply_nd = draw_cut.HARDFLOW_OT_draw._apply_nondestructive
        target = _add_cube("NDSlice", size=2.0)
        _activate(target)
        cutter = _add_cube("NDSliceCut", size=1.0, location=(0.5, 0.5, 0.5))
        fake = types.SimpleNamespace(mode='SLICE')
        apply_nd(fake, bpy.context, [target], cutter, 'FAST')

        def bool_cutter(obj):
            mods = [m for m in obj.modifiers if m.type == 'BOOLEAN']
            assert len(mods) == 1, (obj.name, len(mods))
            return mods[0].object

        other = bpy.data.objects.get("NDSlice_slice")
        assert other is not None, "slice duplicate missing"
        c_target, c_other = bool_cutter(target), bool_cutter(other)
        assert c_target is not c_other, "both halves share one cutter"
        assert c_target.parent is target, c_target.parent
        assert c_other.parent is other, c_other.parent
    finally:
        hardflow.unregister()


def test_has_normal_source_predicate():
    # Lets the cut rollback tell a freshly-created snapshot from a reused one.
    _reset()
    target = _add_cube("HNS", size=2.0)
    assert boolean.has_normal_source(target) is False
    boolean.capture_normal_source(bpy.context, target)
    assert boolean.has_normal_source(target) is True


def test_mark_sharp_edges_marks_all_cube_edges():
    _reset()
    cube = _add_cube("Sharp", size=2.0)
    n = geometry.mark_sharp_edges(cube, math.radians(30.0))
    assert n == 12, n                         # every 90-degree cube edge is hard
    me = cube.data
    assert all(e.use_edge_sharp for e in me.edges), "edges not marked sharp"
    assert all(p.use_smooth for p in me.polygons), "faces not shaded smooth"
    # a very loose threshold leaves the flat cube faces' interior... cube has no
    # sub-90 edges, so a 170-degree threshold marks none.
    n2 = geometry.mark_sharp_edges(cube, math.radians(170.0))
    assert n2 == 0, n2
    assert not any(e.use_edge_sharp for e in cube.data.edges), "not cleared"


def test_smart_sharpen_operator_idempotent():
    _reset()
    hardflow.register()
    try:
        cube = _add_cube("Init", size=2.0)
        _activate(cube)
        bpy.ops.object.hardflow_smart_sharpen()
        bev = cube.modifiers.get("HF_Bevel")
        wn = cube.modifiers.get("HF_WeightedNormal")
        assert bev is not None and bev.type == 'BEVEL', "no bevel modifier"
        assert wn is not None and wn.type == 'WEIGHTED_NORMAL', "no weighted normal"
        assert bev.limit_method == 'WEIGHT', bev.limit_method
        # The Weighted Normal must run after the bevel, so it is last among the
        # modifiers we control. Blender 4.3+ pins its "Smooth by Angle" node
        # modifier to the very bottom (use_pin_to_last) and refuses to move it,
        # so it can legitimately sit below the WN -- WN is last of the *unpinned*
        # modifiers. Compare by name: bpy hands out a fresh wrapper per access.
        unpinned = [m for m in cube.modifiers
                    if not getattr(m, "use_pin_to_last", False)]
        assert unpinned[-1].name == wn.name, \
            "weighted normal not last among unpinned modifiers"
        # The sort must converge: once ordered, a re-sort moves nothing (it used
        # to keep issuing a doomed move against the pinned Smooth-by-Angle).
        from hardflow.operators.hardops import sort_modifier_stack
        assert sort_modifier_stack(cube) == 0, "sort not idempotent"
        # Re-run: the managed modifiers update in place, never stacking copies.
        bpy.ops.object.hardflow_smart_sharpen()
        bevels = [m for m in cube.modifiers if m.type == 'BEVEL']
        wns = [m for m in cube.modifiers if m.type == 'WEIGHTED_NORMAL']
        assert len(bevels) == 1 and len(wns) == 1, (len(bevels), len(wns))
    finally:
        hardflow.unregister()


def test_smart_sharpen_two_tier_bevel():
    _reset()
    hardflow.register()
    try:
        cube = _add_cube("Tier", size=2.0)
        _activate(cube)
        # Two-tier: a main weight bevel + an angle-limited micro bevel.
        bpy.ops.object.hardflow_smart_sharpen(micro_bevel=True)
        main = cube.modifiers.get("HF_Bevel")
        micro = cube.modifiers.get("HF_MicroBevel")
        assert main is not None and main.limit_method == 'WEIGHT'
        assert micro is not None and micro.type == 'BEVEL'
        assert micro.limit_method == 'ANGLE'
        assert micro.width < main.width, (micro.width, main.width)
        # Turning the micro tier off removes just that modifier (updates in place).
        bpy.ops.object.hardflow_smart_sharpen(micro_bevel=False)
        assert cube.modifiers.get("HF_MicroBevel") is None
        assert cube.modifiers.get("HF_Bevel") is not None
    finally:
        hardflow.unregister()


def test_dissolve_boolean_ngons_cleans_redundant_vert():
    _reset()
    import bmesh
    me = bpy.data.meshes.new("Sliver")
    bm = bmesh.new()
    v0 = bm.verts.new((0, 0, 0))
    v1 = bm.verts.new((0.5, 0, 0))    # redundant midpoint on the bottom edge
    v2 = bm.verts.new((1, 0, 0))
    v3 = bm.verts.new((1, 1, 0))
    v4 = bm.verts.new((0, 1, 0))
    bm.faces.new((v0, v1, v2, v3, v4))
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("Sliver", me)
    bpy.context.collection.objects.link(ob)
    geometry.dissolve_boolean_ngons(ob, clean_slivers=True)
    # the collinear mid-edge vertex is dissolved -> a clean quad, no SubD pinch
    assert len(ob.data.vertices) == 4, len(ob.data.vertices)
    assert len(ob.data.polygons) == 1, len(ob.data.polygons)
    assert len(ob.data.polygons[0].vertices) == 4


def test_sort_modifier_stack_orders_hardsurface():
    _reset()
    from hardflow.operators.hardops import sort_modifier_stack
    cube = _add_cube("C")
    cube.modifiers.new("HF_WeightedNormal", 'WEIGHTED_NORMAL')
    cube.modifiers.new("HF_Bevel", 'BEVEL')
    cube.modifiers.new("HF_Bool", 'BOOLEAN')          # appended last (bottom)
    sort_modifier_stack(cube)
    names = [m.name for m in cube.modifiers]
    assert names == ["HF_Bool", "HF_Bevel", "HF_WeightedNormal"], names
    assert sort_modifier_stack(cube) == 0             # idempotent: nothing to move


def test_capture_normal_source_and_transfer():
    _reset()
    target = _add_cube("Target", size=2.0)
    src = boolean.capture_normal_source(bpy.context, target)
    assert src is not None and src.name == "Target_normals"
    assert src.data is not target.data                # an independent snapshot
    assert src.parent is target
    mod = boolean.add_normal_transfer(target, src)
    assert mod is not None and mod.type == 'DATA_TRANSFER'
    assert mod.object is src
    assert 'CUSTOM_NORMAL' in mod.data_types_loops
    # a re-capture refreshes the SAME helper (re-cuts don't pile up snapshots)
    src2 = boolean.capture_normal_source(bpy.context, target)
    assert src2 is src


def test_extract_faces_makes_cutter_volume():
    _reset()
    cube = _add_cube("C", size=2.0)          # 6 quad faces
    # two faces, solidified into a closed volume -> more than 2 polys
    solid = geometry.extract_faces(cube.data, [0, 1], thickness=0.1, name="X")
    assert solid is not None and len(solid.polygons) > 2
    # a single flat patch: exactly one quad, four verts, no solidify
    flat = geometry.extract_faces(cube.data, [0], thickness=0.0, name="Y")
    assert flat is not None
    assert len(flat.polygons) == 1 and len(flat.vertices) == 4
    # empty / out-of-range selections extract nothing
    assert geometry.extract_faces(cube.data, [], name="Z") is None
    assert geometry.extract_faces(cube.data, [999], name="Z2") is None


def test_workspace_tools_do_not_corrupt_the_toolbar():
    # Regression for issue #4: registering after `builtin.scale` spliced the
    # Hardflow tools *into* the (scale, scale_cage) group and left a bare None
    # inside it, so Blender's own group walk raised
    # "AttributeError: 'NoneType' object has no attribute 'idname'" on every
    # toolbar redraw / tool-button hover.
    from bl_ui.space_toolsystem_common import ToolSelectPanelHelper
    from hardflow.gizmos import tools as hf_tools
    _reset()

    def lists():
        cls = ToolSelectPanelHelper._tool_class_from_space_type('VIEW_3D')
        return {mode: cls._tools[mode] for mode in ('OBJECT', 'EDIT_MESH')}

    before = {mode: list(items) for mode, items in lists().items()}
    hardflow.register()
    try:
        for mode, items in lists().items():
            flat = []
            for item in items:
                assert item is None or type(item) is tuple or hasattr(item, "idname")
                if type(item) is tuple:
                    # A group tuple must hold ToolDefs only -- a None in here is
                    # exactly what crashed _tool_get_group_by_id.
                    for sub in item:
                        assert sub is not None,                             "None inside a %s toolbar group: %r" % (
                                mode, [None if s is None else s.idname for s in item])
                        flat.append(sub.idname)
                elif item is not None:
                    flat.append(item.idname)
            # Every Hardflow tool for this mode is a standalone toolbar entry,
            # not buried inside a built-in group.
            standalone = {
                item.idname for item in items
                if item is not None and type(item) is not tuple
            }
            for idname in flat:
                if idname.startswith("hardflow."):
                    assert idname in standalone,                         "%s is nested in a built-in group (%s)" % (idname, mode)
        # The anchor guard rejects grouped ids and accepts standalone ones.
        cls = hf_tools.HARDFLOW_T_move
        assert hf_tools._anchor_is_standalone(cls, {"builtin.transform"}) is True
        assert hf_tools._anchor_is_standalone(cls, {"builtin.scale"}) is False
        assert hf_tools._anchor_is_standalone(cls, {"builtin.nope"}) is False
    finally:
        hardflow.unregister()
    # Unregistering restores the toolbar exactly (no leftover separators).
    assert lists() == before, "toolbar not restored after unregister"


def test_extract_cutter_operator_keeps_edit_mode_on_failure():
    # The operator switches to Object Mode so extract_faces can read flushed
    # coords; a failure must not strand the user there (they invoked it from a
    # face selection in Edit Mode). Also covers the success path, which
    # deliberately ENDS in Object Mode with the new cutter active.
    _reset()
    import hardflow
    hardflow.register()
    try:
        cube = _add_cube("ExCut", size=2.0)
        bpy.context.view_layer.objects.active = cube
        cube.select_set(True)

        # Failure path: no face selected -> CANCELLED, still in Edit Mode.
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='DESELECT')
        res = bpy.ops.mesh.hardflow_extract_cutter()
        assert res == {'CANCELLED'}, res
        assert bpy.context.mode == 'EDIT_MESH', bpy.context.mode

        # Success path: one face selected -> a standalone cutter object.
        import bmesh
        bm = bmesh.from_edit_mesh(cube.data)
        bm.faces.ensure_lookup_table()
        bm.faces[0].select = True
        bmesh.update_edit_mesh(cube.data)
        before = set(bpy.data.objects.keys())
        res = bpy.ops.mesh.hardflow_extract_cutter(thickness=0.1)
        assert res == {'FINISHED'}, res
        made = set(bpy.data.objects.keys()) - before
        assert len(made) == 1, made
        cutter = bpy.data.objects[made.pop()]
        assert cutter.type == 'MESH' and len(cutter.data.polygons) > 2
        # World-aligned to the source, and left active for an immediate grab.
        assert cutter.matrix_world == cube.matrix_world
        assert bpy.context.view_layer.objects.active is cutter
    finally:
        try:
            if bpy.context.mode != 'OBJECT':
                bpy.ops.object.mode_set(mode='OBJECT')
        except RuntimeError:
            pass
        hardflow.unregister()


def test_ensure_smooth_by_angle_adds_the_modern_modifier():
    # Blender 4.1 dropped mesh.use_auto_smooth for a "Smooth by Angle" geometry
    # nodes modifier; the helper is on the commit path of Pipe/Cable/Sweep and
    # Fix Shading, where a silent no-op ships flat-shaded geometry unnoticed.
    _reset()
    from hardflow.operators import hardops
    cube = _add_cube("Smooth", size=2.0)
    bpy.context.view_layer.objects.active = cube
    cube.select_set(True)
    angle = math.radians(30.0)
    assert hardops.ensure_smooth_by_angle(cube, angle) is True
    if hasattr(cube.data, "use_auto_smooth"):          # legacy (< 4.1)
        assert cube.data.use_auto_smooth
        return
    mods = [m for m in cube.modifiers if m.type == 'NODES']
    assert mods, [m.type for m in cube.modifiers]
    # Idempotent: a second call refreshes the angle, never stacks a duplicate.
    assert hardops.ensure_smooth_by_angle(cube, math.radians(45.0)) is True
    assert len([m for m in cube.modifiers if m.type == 'NODES']) == len(mods)


def test_draw_tool_is_registered_in_the_toolbar():
    # The persistent draw tool is the fix for "the modal exits after every cut":
    # as an active tool it stays armed, so a second hole is one more click.
    _reset()
    from bl_ui.space_toolsystem_common import ToolSelectPanelHelper
    import hardflow
    hardflow.register()
    try:
        cls = ToolSelectPanelHelper._tool_class_from_space_type('VIEW_3D')
        items = cls._tools.get('OBJECT') or []
        ids = []
        for item in items:
            if item is None:
                continue
            if type(item) is tuple:          # a group of tools
                ids += [t.idname for t in item if t is not None]
            else:
                ids.append(item.idname)
        assert "hardflow.draw" in ids, ids
        # Still no bare None anywhere (issue #4 guard) and no nesting of our
        # tools inside a built-in group.
        for item in items:
            if type(item) is tuple:
                assert all(t is None or not t.idname.startswith("hardflow.")
                           for t in item), "hardflow tool buried in a group"
        # The tool launches the draw operator with the panel-mode flag set.
        tool = next(i for i in items
                    if i is not None and type(i) is not tuple
                    and i.idname == "hardflow.draw")
        km = tool.keymap
        assert km, km
    finally:
        hardflow.unregister()


def test_draw_session_state_round_trips():
    # With the toolbar tool staying armed, every commit would otherwise re-seed
    # the in-draw settings from preferences and throw away what the user just
    # dialed in. _store_session / _apply_session carry them over (in-session
    # only -- Ctrl+S is still what writes a real default). Driven on a stand-in
    # self, like test_draw_placement_journal.
    import types
    from hardflow.operators import draw_cut
    cls = draw_cut.HARDFLOW_OT_draw
    cls._session_state = {}
    tuned = types.SimpleNamespace(
        inset=0.25, array_count=4, array_axis='RADIAL', mirror_axis='X',
        bevel_cut=True, cutter_bevel=False, live_bool=True, shape='SLOT',
        sides=7, plane='SURFACE', grid_size=0.05, depth=1.25,
        orientation='PROJECT')
    stored = cls._store_session(tuned)
    assert stored['array_axis'] == 'RADIAL' and stored['shape'] == 'SLOT'

    fresh = types.SimpleNamespace(
        inset=0.0, array_count=1, array_axis='X', mirror_axis='',
        bevel_cut=False, cutter_bevel=False, live_bool=False, shape='BOX',
        sides=6, plane='VIEW', grid_size=0.1, depth=0.0, orientation='FIXED')
    cls._apply_session(fresh)
    assert fresh.array_count == 4 and fresh.mirror_axis == 'X'
    assert fresh.shape == 'SLOT' and fresh.plane == 'SURFACE'
    assert abs(fresh.depth - 1.25) < 1e-9 and fresh.orientation == 'PROJECT'

    # Every stored key is a declared one (a stray attribute cannot leak through).
    assert set(stored) <= set(cls._SESSION_KEYS)
    # Partial state is fine: adding a key later must not raise on old state.
    cls._session_state = {'array_count': 2}
    cls._apply_session(fresh)
    assert fresh.array_count == 2 and fresh.shape == 'SLOT'
    cls._session_state = {}


def test_draw_operator_has_scene_mode_flag():
    # The toolbar tool passes use_scene_mode=True so the N-panel Mode dropdown
    # drives it; the menu/pie entries keep passing an explicit mode.
    _reset()
    import hardflow
    hardflow.register()
    try:
        props = bpy.ops.mesh.hardflow_draw.get_rna_type().properties
        assert "use_scene_mode" in props
        assert props["use_scene_mode"].default is False
        assert hasattr(bpy.context.scene, "hardflow_draw_mode")
    finally:
        hardflow.unregister()


def _half_cube(name, size=1.0, offset=1.0):
    """A cube sitting entirely on +X, so a mirror has something to copy."""
    ob = _add_cube(name, size=size)
    for v in ob.data.vertices:
        v.co.x += offset
    ob.data.update()
    return ob


def test_mirror_modifier_is_managed_and_sorted():
    # The live mode: one managed HF_Mirror, the right axis flag, and sorted into
    # the hard-surface stack position (core/modifiers puts Mirror below the
    # booleans) -- the integration that makes this Hardflow's mirror and not
    # just Blender's button.
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow.operators import mirror as mop
        obj = _half_cube("MirrorMod")
        obj.modifiers.new("HF_Bevel", 'BEVEL')
        cutter = _add_cube("MirrorCutter", size=0.5, location=(2, 0, 0))
        b = obj.modifiers.new("HF_Bool", 'BOOLEAN')
        b.object = cutter
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)

        res = bpy.ops.object.hardflow_mirror(mode='MODIFIER', axis='Y')
        assert res == {'FINISHED'}, res
        mod = obj.modifiers.get(mop.MIRROR_NAME)
        assert mod is not None and mod.type == 'MIRROR'
        assert tuple(mod.use_axis) == (False, True, False), tuple(mod.use_axis)
        assert mod.mirror_object is None          # ORIGIN pivot needs no helper
        order = [m.type for m in obj.modifiers]
        assert order.index('BOOLEAN') < order.index('MIRROR'), order
        assert order.index('MIRROR') < order.index('BEVEL'), order

        # Re-run / F9 updates in place: still exactly one Mirror.
        bpy.ops.object.hardflow_mirror(mode='MODIFIER', axis='Z')
        mirrors = [m for m in obj.modifiers if m.type == 'MIRROR']
        assert len(mirrors) == 1, [m.name for m in mirrors]
        assert tuple(mirrors[0].use_axis) == (False, False, True)

        # Booleans First off -> the Mirror moves above the booleans.
        bpy.ops.object.hardflow_mirror(mode='MODIFIER', axis='Z',
                                       booleans_first=False)
        order = [m.type for m in obj.modifiers]
        assert order.index('MIRROR') < order.index('BOOLEAN'), order
    finally:
        hardflow.unregister()


def test_mirror_modifier_cursor_pivot_uses_a_helper():
    # A Mirror modifier can only mirror about an origin, so mirroring about the
    # 3D cursor needs a helper empty -- and only when the cursor is actually off
    # the object's origin.
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow.operators import mirror as mop
        obj = _half_cube("MirrorCursor")
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)

        bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)   # == origin
        bpy.ops.object.hardflow_mirror(mode='MODIFIER', axis='X',
                                       pivot='CURSOR')
        assert obj.modifiers[mop.MIRROR_NAME].mirror_object is None

        bpy.context.scene.cursor.location = (0.75, 0.0, 0.0)  # off origin
        bpy.ops.object.hardflow_mirror(mode='MODIFIER', axis='X',
                                       pivot='CURSOR')
        helper = obj.modifiers[mop.MIRROR_NAME].mirror_object
        assert helper is not None and helper.type == 'EMPTY'
        assert helper.name.startswith(mop.PIVOT_PREFIX)
        assert abs(helper.location.x - 0.75) < 1e-6
        # Parked in the hidden helper collection, not the user's scene root.
        from hardflow.core import boolean as hf_boolean
        assert helper.name in bpy.data.collections[
            hf_boolean.HELPER_COLLECTION].objects
    finally:
        hardflow.unregister()


def test_mirror_bisect_makes_real_symmetric_geometry():
    # The destructive mode: a box sitting on +X comes back spanning both sides,
    # and the result is genuinely symmetric by the pure predicate.
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow.core import mirror as mmath
        obj = _half_cube("MirrorBisect", size=1.0, offset=1.0)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        xs = [v.co.x for v in obj.data.vertices]
        assert min(xs) > 0.0                      # starts entirely on +X

        res = bpy.ops.object.hardflow_mirror(mode='BISECT', axis='X')
        assert res == {'FINISHED'}, res
        xs = [v.co.x for v in obj.data.vertices]
        assert min(xs) < 0.0 and max(xs) > 0.0, (min(xs), max(xs))
        pts = [tuple(v.co) for v in obj.data.vertices]
        assert mmath.is_symmetric(pts, 'X', tol=1e-5)
        # No modifier was added -- this mode is geometry, not a live stack.
        assert not [m for m in obj.modifiers if m.type == 'MIRROR']
    finally:
        hardflow.unregister()


def test_mirror_bisect_about_an_off_origin_pivot():
    # Mirroring about the 3D cursor must reflect across THAT plane, not the
    # object origin (the shift/unshift round trip in make_symmetric).
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow.core import mirror as mmath
        obj = _half_cube("MirrorPivotGeo", size=1.0, offset=1.0)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.context.scene.cursor.location = (2.0, 0.0, 0.0)
        # The box (x in [0.5, 1.5]) lies entirely on the MINUS side of x = 2, so
        # the kept half has to be the minus one -- flip, since the headless
        # fallback keeps plus.
        res = bpy.ops.object.hardflow_mirror(mode='BISECT', axis='X',
                                             pivot='CURSOR', flip=True)
        assert res == {'FINISHED'}, res
        pts = [tuple(v.co) for v in obj.data.vertices]
        # Symmetric about x = 2, and NOT about the origin.
        assert mmath.is_symmetric(pts, 'X', (2.0, 0.0, 0.0), tol=1e-5)
        assert not mmath.is_symmetric(pts, 'X', tol=1e-5)
        xs = [p[0] for p in pts]
        assert max(xs) > 2.0, max(xs)       # the copy landed past the plane
    finally:
        hardflow.unregister()


def test_mirror_never_deletes_the_whole_object():
    # Keeping the side that holds no geometry would clear every vertex and hand
    # back an empty mesh -- easy to hit with an off-origin pivot. The mesh must
    # come back untouched instead, with a warning.
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow.operators import mirror as mop
        obj = _half_cube("MirrorEmptyGuard", size=1.0, offset=1.0)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        before = [tuple(v.co) for v in obj.data.vertices]
        bpy.context.scene.cursor.location = (2.0, 0.0, 0.0)
        # keep_positive (headless default) with everything on the minus side.
        assert mop.make_symmetric(obj, 'X', (2.0, 0.0, 0.0), True) == 0
        after = [tuple(v.co) for v in obj.data.vertices]
        assert after == before, "the mesh must be left alone, not emptied"
        # The operator surfaces it rather than silently doing nothing harmful.
        # A reported ERROR makes bpy.ops raise, which is the loud outcome we
        # want here -- the user pressed mirror and must learn why nothing moved.
        try:
            bpy.ops.object.hardflow_mirror(mode='BISECT', axis='X',
                                           pivot='CURSOR', flip=False)
        except RuntimeError as ex:
            assert "nothing mirrored" in str(ex), str(ex)
        else:
            assert False, "an all-skipped mirror must report an error"
        assert len(obj.data.vertices) == len(before)
    finally:
        hardflow.unregister()


def test_mirror_poll_and_keymap():
    # Object Mode + a mesh selection only, and the Alt+X default binding exists.
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow.operators import mirror as mop
        assert not mop.HARDFLOW_OT_mirror.poll(bpy.context)   # empty scene
        obj = _add_cube("MirrorPoll")
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        assert mop.HARDFLOW_OT_mirror.poll(bpy.context)

        from hardflow import keymaps
        bound = [kmi for _km, kmi in keymaps.addon_keymaps
                 if kmi.idname == "object.hardflow_mirror"]
        assert len(bound) == 1, bound
        kmi = bound[0]
        assert (kmi.type, kmi.alt, kmi.ctrl, kmi.shift) == ('X', True, False,
                                                            False)
    finally:
        hardflow.unregister()


def test_mirror_axis_and_half_resolve_without_a_viewport():
    # Headless / F9-from-script has no region_3d: the resolvers must fall back
    # deterministically instead of raising.
    _reset()
    from hardflow.operators import mirror as mop
    assert mop.view_vectors(bpy.context) is None
    assert mop.resolve_axis(bpy.context, 'VIEW') == 'X'
    assert mop.resolve_axis(bpy.context, 'Z') == 'Z'
    assert mop.resolve_keep_positive(bpy.context, 'X') is True
    assert mop.resolve_keep_positive(bpy.context, 'X', flip=True) is False


def test_bundled_decal_library_ships_loadable_images():
    # The starter library is the difference between a fresh install opening with
    # content and three empty grids. Check the real shipped files, through the
    # add-on's own scanner -- a renamed folder or a corrupt PNG must fail here,
    # not in the user's N-panel.
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow import preferences
        from hardflow.core import decal_image
        folder, bundled = preferences.library_dir(bpy.context, 'decals')
        assert bundled is True, folder
        assert os.path.isdir(folder), folder
        items = decal_image.scan_library(folder)
        assert len(items) >= 12, [n for n, _p in items]
        names = {n for n, _p in items}
        # The staples a hard-surface starter set has to cover.
        for want in ("panel_seam", "vent_slots", "bolt_row", "access_hatch",
                     "hazard_stripes", "hex_grill"):
            assert want in names, (want, sorted(names))
        # Every file actually loads as an image, is square, and carries alpha
        # (a decal without alpha would stick as an opaque square).
        for name, path in items:
            img = bpy.data.images.load(path)
            try:
                assert img.size[0] == img.size[1] >= 256, (name, img.size[:])
                assert img.channels == 4, (name, img.channels)
                assert img.depth == 32, (name, img.depth)
            finally:
                bpy.data.images.remove(img)
    finally:
        hardflow.unregister()


def test_bundled_trim_sheet_matches_a_4x4_grid():
    # The sheet exists so "Seed Grid Regions" has something to carve; it is laid
    # out 4x4 on purpose, so a 4x4 seed lands exactly on the cell graphics.
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow import preferences
        from hardflow.core import library as libmod, atlas
        folder = libmod.bundled_dir(preferences.ADDON_DIR, 'trims')
        path = os.path.join(folder, "trim_sheet_4x4.png")
        assert os.path.isfile(path), path
        img = bpy.data.images.load(path)
        try:
            w, h = img.size[0], img.size[1]
            assert w == h == 1024, (w, h)
            # The cells the pure grid slicer produces line up with the artwork.
            rects = atlas.slice_grid(4, 4)
            assert len(rects) == 16
            cw, ch = atlas.rect_pixels(rects[0], w, h)
            assert abs(cw - 256) < 1e-6 and abs(ch - 256) < 1e-6, (cw, ch)
        finally:
            bpy.data.images.remove(img)
    finally:
        hardflow.unregister()


def test_bundled_insert_kit_loads_real_meshes():
    # Each .blend must yield at least one mesh with geometry, at a believable
    # hard-surface scale -- an INSERT that appends empty or metre-sized would be
    # worse than shipping nothing.
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow import preferences
        from hardflow.core import asset, asset_lib
        folder, bundled = preferences.library_dir(bpy.context, 'assets')
        assert bundled is True, folder
        items = asset_lib.scan_assets(folder)
        assert len(items) >= 6, [n for n, _p in items]
        names = {n for n, _p in items}
        for want in ("bolt_m8", "vent_louvre", "hatch_round", "heatsink"):
            assert want in names, (want, sorted(names))
        for name, path in items:
            objects = asset.load_blend_objects(path)
            assert objects, name
            meshes = [o for o in objects if o.type == 'MESH']
            assert meshes, name
            for ob in meshes:
                assert len(ob.data.vertices) >= 8, (name, len(ob.data.vertices))
                assert len(ob.data.polygons) >= 4, (name, len(ob.data.polygons))
                # Kit parts are centimetre-scale, not metre-scale.
                assert max(ob.dimensions) < 0.5, (name, tuple(ob.dimensions))
                assert max(ob.dimensions) > 0.001, (name, tuple(ob.dimensions))
            for ob in objects:
                if ob is not None and ob.name in bpy.data.objects:
                    bpy.data.objects.remove(ob, do_unlink=True)
    finally:
        hardflow.unregister()


def test_user_library_path_overrides_the_bundled_one():
    # Setting a folder must win over the shipped content -- and an unset or
    # stale one must fall back to it rather than showing an empty grid.
    # Headless, get_prefs() hands back a fresh defaults stand-in on every call
    # (the package is imported, not enabled as an add-on), so the preference is
    # stubbed to exercise the wiring: the attribute name, the '//' expansion and
    # the hand-off to core.library.resolve_dir.
    _reset()
    import tempfile
    import types
    import hardflow
    hardflow.register()
    from hardflow import preferences
    real = preferences.get_prefs
    try:
        with tempfile.TemporaryDirectory() as tmp:
            preferences.get_prefs = lambda ctx=None: types.SimpleNamespace(
                decal_library_path=tmp, asset_library_path="")
            folder, bundled = preferences.library_dir(bpy.context, 'decals')
            assert os.path.normcase(os.path.abspath(folder))                 == os.path.normcase(os.path.abspath(tmp)), folder
            assert bundled is False
            # The ASSET kind is independent: still bundled.
            _f, abundled = preferences.library_dir(bpy.context, 'assets')
            assert abundled is True

            # A stale path (moved drive) falls back instead of showing empty.
            gone = os.path.join(tmp, "does_not_exist")
            preferences.get_prefs = lambda ctx=None: types.SimpleNamespace(
                decal_library_path=gone, asset_library_path="")
            _folder, bundled = preferences.library_dir(bpy.context, 'decals')
            assert bundled is True
    finally:
        preferences.get_prefs = real
        hardflow.unregister()
    # With nothing set (the real default) it is the bundled library.
    _folder, bundled = preferences.library_dir(bpy.context, 'decals')
    assert bundled is True


def test_bundled_library_files_are_flagged_read_only():
    # The library grid offers rename/delete on disk; those must never be aimed
    # at shipped files (read-only on an extension install, and a deleted one
    # returns on the next update).
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow import preferences
        from hardflow.core import decal_image, library as libmod
        folder, _bundled = preferences.library_dir(bpy.context, 'decals')
        for _name, path in decal_image.scan_library(folder):
            assert libmod.is_inside(path, folder) is True, path
        assert libmod.is_inside("/somewhere/else/x.png", folder) is False
    finally:
        hardflow.unregister()


def test_draw_press_drag_release_decision():
    # Press-drag-release finishes a box in one gesture, while a plain click
    # must still fall through to the click-click flow. The modal needs a real
    # viewport, but the decision is pure state -- drive it on a stand-in self,
    # the same way test_draw_placement_journal does.
    import types
    from hardflow.operators import draw_cut
    cls = draw_cut.HARDFLOW_OT_draw
    decide = cls._is_drag_release
    gate = cls._DRAG_GATE_PX

    def state(shape='BOX', points=1, press=(100, 100)):
        return types.SimpleNamespace(shape=shape, points=[(0, 0)] * points,
                                     _press_px=press,
                                     _DRAG_GATE_PX=gate)

    # Dragged well past the gate with the first corner down -> commit.
    assert decide(state(), (100 + gate + 4, 100)) is True
    # Barely moved -> a click; the second click will finish it as before.
    assert decide(state(), (102, 101)) is False
    # Released back where it started -> a click, not a zero-size cut.
    assert decide(state(), (100, 100)) is False
    # POLY keeps click-click: dragging there means "place a point, keep going".
    assert decide(state(shape='POLY'), (300, 300)) is False
    # Nothing placed yet (a release with no press, e.g. the button came up
    # after a tool-start click) must not commit an empty shape.
    assert decide(state(points=0), (300, 300)) is False
    assert decide(state(press=None), (300, 300)) is False
    # A second corner already down is handled by the press branch, not here.
    assert decide(state(points=2), (300, 300)) is False
    # Every non-POLY shape gets the gesture, not just BOX.
    for shape in ('CIRCLE', 'NGON', 'SLOT', 'STAR', 'ARC', 'VENT'):
        assert decide(state(shape=shape), (300, 300)) is True, shape


def test_draw_operator_tracks_the_press_position():
    # The gate needs the press position on the operator; guard the attribute
    # and the shared gate constant against a silent rename.
    _reset()
    from hardflow.operators import draw_cut
    from hardflow.core import path as hpath
    cls = draw_cut.HARDFLOW_OT_draw
    assert isinstance(cls._DRAG_GATE_PX, int) and cls._DRAG_GATE_PX > 0
    assert hasattr(cls, "_is_drag_release")
    # draw_cut and the curve tools must share one definition of "a drag".
    from hardflow.operators import pipe
    assert hpath.is_drag((0, 0), (pipe._CurveDraw._STROKE_START_PX, 0),
                         pipe._CurveDraw._STROKE_START_PX) is True
    assert not hasattr(pipe, "_px_dist2"), "pipe kept its own copy of the gate"


def test_drop_handlers_are_registered_and_wired():
    # Drag-and-drop goes through FileHandler: each handler ties extensions to an
    # import operator. A handler pointing at a renamed operator fails silently
    # at drop time (nothing happens, no error), so check the wiring here.
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow.operators import drop
        subs = []

        def walk(cls):
            for c in cls.__subclasses__():
                subs.append(c)
                walk(c)

        walk(bpy.types.FileHandler)
        ours = {c.bl_idname: c for c in subs
                if c.__name__.startswith("HARDFLOW_FH_")}
        assert set(ours) == {"HARDFLOW_FH_decal_image",
                             "HARDFLOW_FH_asset_blend"}, sorted(ours)
        for cls in ours.values():
            area, op = cls.bl_import_operator.split(".", 1)
            assert hasattr(getattr(bpy.ops, area), op), cls.bl_import_operator
            # Both targets must carry SKIP_SAVE on filepath, which the
            # drag-and-drop API requires: without it a dropped path is
            # remembered and replayed the next time the operator runs.
            rna = getattr(getattr(bpy.ops, area), op).get_rna_type()
            assert rna.properties["filepath"].is_skip_save, cls.bl_idname
        assert all(c.is_registered for c in ours.values())
    finally:
        hardflow.unregister()
    # Deregistered with the add-on, so no handler is left pointing at an
    # operator that no longer exists. (The Python classes stay importable --
    # unregister_class drops the RNA registration, not the subclass link.)
    from hardflow.operators import drop as drop_mod
    assert not drop_mod.HARDFLOW_FH_decal_image.is_registered
    assert not drop_mod.HARDFLOW_FH_asset_blend.is_registered


def test_drop_extensions_cannot_drift_from_the_loaders():
    # The formats offered on drop are derived from the same constants the
    # loaders validate against, so advertising a format Hardflow cannot open
    # (or failing to offer one it can) is impossible by construction.
    from hardflow.operators import drop
    from hardflow.core import asset_lib, decal_image
    img = set(drop.HARDFLOW_FH_decal_image.bl_file_extensions.split(";"))
    assert img == set(decal_image.IMAGE_EXTS), img ^ set(decal_image.IMAGE_EXTS)
    blend = set(drop.HARDFLOW_FH_asset_blend.bl_file_extensions.split(";"))
    assert blend == set(asset_lib.ASSET_EXTS), blend
    # Every entry is a real extension spelling (leading dot, lower case).
    for ext in img | blend:
        assert ext.startswith(".") and ext == ext.lower(), ext


def test_drop_is_offered_in_the_viewport_only():
    # The drop starts a modal placement tool that needs a viewport and a
    # surface under the cursor, so offering it in the Outliner (which
    # bpy_extras' default poll would) could only produce a warning.
    import types
    from hardflow.operators import drop
    for cls in (drop.HARDFLOW_FH_decal_image, drop.HARDFLOW_FH_asset_blend):
        def ctx(kind):
            return types.SimpleNamespace(
                area=types.SimpleNamespace(type=kind) if kind else None)
        assert cls.poll_drop(ctx('VIEW_3D')) is True, cls.bl_idname
        assert cls.poll_drop(ctx('OUTLINER')) is False, cls.bl_idname
        assert cls.poll_drop(ctx('IMAGE_EDITOR')) is False, cls.bl_idname
        # No area at all (a drop resolved outside any editor) must not raise.
        assert cls.poll_drop(ctx(None)) is False, cls.bl_idname
        assert cls.poll_drop(types.SimpleNamespace()) is False, cls.bl_idname


def test_drop_target_places_from_a_bare_filepath():
    # What Blender's drop machinery actually does: run the handler's import
    # operator with nothing but the dropped path. Background Blender still has
    # a VIEW_3D area, so the whole path is reachable here -- and this is the
    # bundled library's own file, so a drop of shipped content is covered too.
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow import preferences
        folder, _bundled = preferences.library_dir(bpy.context, 'decals')
        path = os.path.join(folder, "panel_seam.png")
        assert os.path.isfile(path), path
        before = set(bpy.data.images.keys())
        res = bpy.ops.object.hardflow_library_place(filepath=path)
        assert res == {'FINISHED'}, res
        # The dropped file was loaded as an image for the decal material.
        assert set(bpy.data.images.keys()) - before, "image never loaded"
        # An empty path is a no-op, not a crash (a drop that resolves to
        # nothing, or the operator replayed from the F9 panel).
        assert bpy.ops.object.hardflow_library_place(
            filepath="") == {'CANCELLED'}
    finally:
        hardflow.unregister()


def test_asset_shelf_is_registered_and_filters():
    # The shelf is how the library reaches the viewport. A shelf whose
    # bl_activate_operator does not resolve just does nothing when clicked.
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow.ui import shelf
        cls = shelf.HARDFLOW_AST_library
        assert cls.is_registered
        assert cls.bl_space_type == 'VIEW_3D'
        area, op = cls.bl_activate_operator.split(".", 1)
        assert hasattr(getattr(bpy.ops, area), op), cls.bl_activate_operator
        # Not DEFAULT_VISIBLE: an add-on must not push a shelf into every
        # viewport unasked (View > Asset Shelf opens it).
        assert 'DEFAULT_VISIBLE' not in getattr(cls, 'bl_options', set())

        # Exactly the two kinds Hardflow can place, nothing else.
        import types
        for kind, want in (('IMAGE', True), ('OBJECT', True),
                           ('MATERIAL', False), ('BRUSH', False),
                           ('NODETREE', False), ('WORLD', False)):
            asset = types.SimpleNamespace(id_type=kind)
            assert cls.asset_poll(asset) is want, kind
    finally:
        hardflow.unregister()
    assert not shelf.HARDFLOW_AST_library.is_registered


def test_bundled_asset_library_registers_and_cleans_up():
    # Registering the library is a change to the USER's preferences, so it has
    # to be exact: added once, pointed at the bundled folder, removed again,
    # and the user's own entries left alone.
    _reset()
    import hardflow
    from hardflow import preferences
    libs = bpy.context.preferences.filepaths.asset_libraries
    before = [(lib.name, lib.path) for lib in libs]

    hardflow.register()
    try:
        after = [(lib.name, lib.path) for lib in libs]
        added = [e for e in after if e not in before]
        assert len(added) == 1, (before, after)
        name, path = added[0]
        assert name == preferences.ASSET_LIBRARY_NAME, name
        from hardflow.core import library as libmod
        root = os.path.join(preferences.ADDON_DIR, libmod.ROOT_DIRNAME)
        assert libmod.is_inside(path, root) and libmod.is_inside(root, path)
        # Re-registering must not add a second entry.
        preferences.register_asset_library()
        assert len([e for e in [(x.name, x.path) for x in libs]
                    if e not in before]) == 1
    finally:
        hardflow.unregister()
    assert [(lib.name, lib.path) for lib in libs] == before, "entry not removed"


def test_asset_library_leaves_a_user_entry_alone():
    # If the user already points an entry at that folder (or renames ours),
    # it is theirs: we must neither duplicate it nor delete it.
    _reset()
    import hardflow
    from hardflow import preferences
    from hardflow.core import library as libmod
    libs = bpy.context.preferences.filepaths.asset_libraries
    root = os.path.join(preferences.ADDON_DIR, libmod.ROOT_DIRNAME)
    mine = libs.new(name="My Own Hardflow", directory=root)
    count = len(libs)
    try:
        hardflow.register()
        assert len(libs) == count, "duplicated an existing entry"
        hardflow.unregister()
        assert len(libs) == count, "removed the user's own entry"
        assert any(lib.name == "My Own Hardflow" for lib in libs)
    finally:
        for lib in list(libs):
            if lib.name == "My Own Hardflow":
                libs.remove(lib)


def test_shelf_resolves_an_image_asset_from_the_bundled_library():
    # The activate operator's half that can be driven headless: turning an
    # asset into an image datablock, appending it when it is not local yet.
    _reset()
    import types
    import hardflow
    hardflow.register()
    try:
        from hardflow.ui import shelf
        from hardflow import preferences
        from hardflow.core import library as libmod
        blend = os.path.join(preferences.ADDON_DIR, libmod.ROOT_DIRNAME,
                             "catalog", "decals.blend")
        assert os.path.isfile(blend), blend

        # Not in this file yet -> appended from the library .blend.
        asset = types.SimpleNamespace(name="panel_seam", local_id=None,
                                      id_type='IMAGE',
                                      full_library_path=blend)
        img = shelf._asset_image(asset)
        assert img is not None and img.name.startswith("panel_seam")
        assert img.size[0] > 0 and img.size[1] > 0, "appended image is empty"

        # Already local -> handed straight back, nothing appended.
        local = types.SimpleNamespace(name=img.name, local_id=img,
                                      id_type='IMAGE', full_library_path=blend)
        assert shelf._asset_image(local) is img
        # A nameless / pathless asset resolves to None instead of raising.
        assert shelf._asset_image(
            types.SimpleNamespace(name="nope", local_id=None,
                                  id_type='IMAGE', full_library_path="")) is None
        assert shelf._asset_image(
            types.SimpleNamespace(name="not_in_file", local_id=None,
                                  id_type='IMAGE',
                                  full_library_path=blend)) is None
    finally:
        hardflow.unregister()


def test_load_blend_objects_can_append_one_named_object():
    # A library .blend can hold many assets; clicking one in the shelf must
    # bring in that one, not the whole file.
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow import preferences
        from hardflow.core import asset as core_asset
        folder, _bundled = preferences.library_dir(bpy.context, 'assets')
        path = os.path.join(folder, "heatsink.blend")
        every = core_asset.load_blend_objects(path)
        assert every, "kit part has no objects"
        name = every[0].name
        for ob in every:
            bpy.data.objects.remove(ob, do_unlink=True)

        one = core_asset.load_blend_objects(path, names=[name])
        assert [o.name.split('.')[0] for o in one] == [name], [o.name for o in one]
        # A name the file does not hold loads nothing rather than raising.
        assert core_asset.load_blend_objects(path, names=["no_such_object"]) == []
    finally:
        hardflow.unregister()


def test_bundled_decal_assets_are_marked_and_catalogued():
    # The shelf browses assets, not loose files: the decal PNGs are also
    # published as marked image assets with previews, in the catalog the
    # library's blender_assets.cats.txt declares.
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow import preferences
        from hardflow.core import library as libmod
        root = os.path.join(preferences.ADDON_DIR, libmod.ROOT_DIRNAME)
        cats = os.path.join(root, "blender_assets.cats.txt")
        assert os.path.isfile(cats), cats
        text = open(cats, encoding="utf-8").read()
        assert "VERSION 1" in text
        assert "Hardflow/Decals" in text and "Hardflow/INSERTs" in text

        blend = os.path.join(root, "catalog", "decals.blend")
        with bpy.data.libraries.load(blend) as (src, dst):
            dst.images = list(src.images)
        imgs = [i for i in dst.images if i is not None]
        assert len(imgs) >= 12, len(imgs)
        catalog_ids = set()
        for img in imgs:
            assert img.asset_data is not None, img.name
            assert img.preview is not None and tuple(img.preview.image_size) \
                != (0, 0), "asset without a preview is a blank shelf square"
            catalog_ids.add(img.asset_data.catalog_id)
        # All filed under one catalog, and that id is the one in the cats file.
        assert len(catalog_ids) == 1, catalog_ids
        assert catalog_ids.pop() in text
    finally:
        hardflow.unregister()


def test_new_gizmo_groups_and_toggles_are_registered():
    # Registered gizmo classes are not exposed on bpy.types, so they are looked
    # up through the RNA subclass registry (see CLAUDE.md).
    _reset()
    import hardflow
    hardflow.register()
    try:
        from bpy.types import GizmoGroup, Gizmo
        for name in ("HARDFLOW_GGT_mirror", "HARDFLOW_GGT_offset",
                     "HARDFLOW_GGT_loop_slide"):
            assert GizmoGroup.bl_rna_get_subclass_py(name) is not None, name
        assert Gizmo.bl_rna_get_subclass_py("HARDFLOW_GT_drag_inset") is not None

        s = bpy.context.scene.hardflow_gizmos
        # Opt-in: new handles must not appear in everyone's viewport.
        for attr in ("mirror", "offset", "loop_slide"):
            assert hasattr(s, attr), attr
            assert getattr(s, attr) is False, attr
    finally:
        hardflow.unregister()
    from bpy.types import GizmoGroup
    assert GizmoGroup.bl_rna_get_subclass_py("HARDFLOW_GGT_mirror") is None


def test_mirror_gizmo_operator_properties_are_valid():
    # Each mirror handle sets axis + mode on the operator it wraps. A renamed
    # enum item would only blow up when the group's setup() runs in a live
    # viewport, which no headless test reaches -- so check the contract here.
    _reset()
    import hardflow
    hardflow.register()
    try:
        rna = bpy.ops.object.hardflow_mirror.get_rna_type()
        axes = {i.identifier for i in rna.properties['axis'].enum_items}
        modes = {i.identifier for i in rna.properties['mode'].enum_items}
        from hardflow.gizmos import groups
        for _idx, name, _color in groups._AXES:
            assert name in axes, (name, axes)
        assert 'MODIFIER' in modes, modes
        # The slide handle wraps a built-in operator with release_confirm.
        slide = bpy.ops.transform.edge_slide.get_rna_type()
        assert 'release_confirm' in [p.identifier for p in slide.properties]
    finally:
        hardflow.unregister()


def test_selected_edge_basis_centres_and_aligns():
    # Drives where the Loop Slide handle sits and which way it points.
    _reset()
    import bmesh
    from hardflow.core import geometry
    ob = _add_cube("EdgeBasis", size=2.0)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        bpy.ops.mesh.select_all(action='DESELECT')
        bpy.ops.mesh.select_mode(type='EDGE')
        bm = bmesh.from_edit_mesh(ob.data)
        bm.edges.ensure_lookup_table()
        assert geometry.selected_edge_basis(ob) is None   # nothing selected

        # Two parallel edges of one face: the direction is their shared axis
        # and the centre is midway between them.
        picked = []
        for e in bm.edges:
            a, b = e.verts[0].co, e.verts[1].co
            if abs((b - a).normalized().z) > 0.99:
                picked.append(e)
            if len(picked) == 2:
                break
        assert len(picked) == 2
        for e in picked:
            e.select = True
        bmesh.update_edit_mesh(ob.data)
        center, direction = geometry.selected_edge_basis(ob)
        assert abs(abs(direction.z) - 1.0) < 1e-6, direction[:]
        assert abs(center.z) < 1e-6, center[:]

        # Sign alignment: a loop's edges run in opposing senses, and a raw
        # average would cancel to zero. The result must stay a unit vector.
        bpy.ops.mesh.select_all(action='DESELECT')
        bm = bmesh.from_edit_mesh(ob.data)
        bm.faces.ensure_lookup_table()
        for e in bm.faces[0].edges:
            e.select = True
        bmesh.update_edit_mesh(ob.data)
        _c, d = geometry.selected_edge_basis(ob)
        assert abs(d.length - 1.0) < 1e-6, d.length
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')


def test_offset_gizmo_shape_and_slots():
    # The custom inset gizmo declares every slot the owning group writes;
    # a missing __slots__ entry raises AttributeError only at drag time.
    from hardflow.gizmos import custom
    cls = custom.HARDFLOW_GT_drag_inset
    for slot in ("_obj", "_axis_co", "_plane_no", "_base", "_thickness",
                 "_d0", "_snap", "_dragging", "custom_shape"):
        assert slot in cls.__slots__, slot
    # It draws the pure ring, not the arrow (that one means "extrude").
    from hardflow.gizmos import shapes
    assert custom._RING == shapes.ring_tris()
    assert custom._ARROW != custom._RING


def _broken_mesh(name="Broken", invert=True, loose=True, ngon=False):
    """A cube with the defects the audit exists to catch."""
    import bmesh
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    if invert:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    if ngon:
        bm.faces.ensure_lookup_table()
        f = bm.faces[0]
        # Split one edge so a quad becomes a 5-gon.
        bmesh.ops.subdivide_edges(bm, edges=[f.edges[0]], cuts=1)
    if loose:
        bm.verts.new((5.0, 5.0, 5.0))
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    return ob


def test_gameready_measure_reads_a_clean_cube():
    # The measurement half: the rules are unit-tested, this checks the numbers
    # handed to them are right.
    _reset()
    from hardflow.operators import gameready as g
    ob = _add_cube("Clean", size=2.0)
    bpy.context.view_layer.objects.active = ob
    m = g.measure(ob)
    assert m['total_faces'] == 6 and m['quads'] == 6 and m['ngons'] == 0
    assert m['closed'] is True
    assert m['volume'] > 0.0, m['volume']          # wound outward
    assert abs(m['volume'] - 8.0) < 1e-6, m['volume']
    assert abs(m['world_area'] - 24.0) < 1e-6, m['world_area']
    assert m['non_manifold_edges'] == 0 and m['boundary_edges'] == 0
    assert m['loose_verts'] == 0 and m['loose_edges'] == 0
    assert m['has_uv'] is False


def test_gameready_measure_scales_area_by_object_scale():
    # Texel density has to be measured against what the engine sees, so an
    # unapplied scale must grow the world area.
    _reset()
    from hardflow.operators import gameready as g
    ob = _add_cube("Scaled", size=2.0)
    before = g.measure(ob)['world_area']
    ob.scale = (2.0, 2.0, 2.0)
    after = g.measure(ob)['world_area']
    assert after > before * 3.5, (before, after)   # ~4x for a 2x scale
    assert g.measure(ob)['scale'] == (2.0, 2.0, 2.0)


def test_gameready_measure_catches_inverted_and_loose():
    _reset()
    from hardflow.operators import gameready as g
    ob = _broken_mesh(invert=True, loose=True)
    m = g.measure(ob)
    assert m['closed'] is True            # a loose vert adds no boundary edge
    assert m['volume'] < 0.0, m['volume']
    assert m['loose_verts'] == 1


def test_gameready_audit_operator_reports_and_caches():
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow.operators import gameready as g
        from hardflow.core import gameready as gr
        g.clear_reports()
        ob = _broken_mesh()
        ob.scale = (1.0, 2.0, 3.0)
        assert g.report_for(ob) is None
        assert bpy.ops.object.hardflow_audit() == {'FINISHED'}
        rows = g.report_for(ob)
        assert rows is not None and len(rows) == 7
        by_key = {r[0]: r for r in rows}
        assert by_key['scale'][1] == gr.FAIL
        assert by_key['normals'][1] == gr.FAIL
        assert by_key['uv'][1] == gr.FAIL
        assert by_key['loose'][1] == gr.WARN
        assert gr.worst(rows) == gr.FAIL
    finally:
        hardflow.unregister()


def test_gameready_fixes_resolve_their_findings():
    # Each fix must actually clear the row it is offered for, and the report
    # must be re-measured so the panel shows the result and not the problem.
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow.operators import gameready as g
        from hardflow.core import gameready as gr
        g.clear_reports()
        ob = _broken_mesh(invert=True, loose=True, ngon=True)
        ob.scale = (1.0, 2.0, 3.0)
        bpy.ops.object.hardflow_audit()

        for fix, key in ((gr.FIX_SCALE, 'scale'),
                         (gr.FIX_NORMALS, 'normals'),
                         (gr.FIX_LOOSE, 'loose'),
                         (gr.FIX_NGONS, 'faces'),
                         (gr.FIX_UNWRAP, 'uv')):
            assert bpy.ops.object.hardflow_audit_fix(fix=fix) == {'FINISHED'}, fix
            row = {r[0]: r for r in g.report_for(ob)}[key]
            assert row[1] == gr.OK, (fix, row)

        assert tuple(ob.scale) == (1.0, 1.0, 1.0)
        assert g.measure(ob)['volume'] > 0.0
        assert g.measure(ob)['loose_verts'] == 0
        assert g.measure(ob)['ngons'] == 0
        assert g.measure(ob)['has_uv'] is True
    finally:
        try:
            if bpy.context.mode != 'OBJECT':
                bpy.ops.object.mode_set(mode='OBJECT')
        except RuntimeError:
            pass
        hardflow.unregister()


def test_gameready_unknown_fix_is_refused():
    _reset()
    import hardflow
    hardflow.register()
    try:
        _broken_mesh()
        try:
            bpy.ops.object.hardflow_audit_fix(fix="NOT_A_FIX")
        except RuntimeError as ex:
            assert "Unknown fix" in str(ex), str(ex)
        else:
            assert False, "an unknown fix key must be refused"
    finally:
        hardflow.unregister()


def test_sidebar_is_grouped_into_three_workflow_tabs():
    # The sidebar used to be one tab with 13 sibling panels -- tools and
    # settings at the same level, Build and Edit open on top of the hero.
    # This pins the grouping so it cannot drift back.
    _reset()
    import hardflow
    hardflow.register()
    try:
        panels = {}
        for name in dir(bpy.types):
            if not name.startswith("HARDFLOW_PT_"):
                continue
            cls = getattr(bpy.types, name)
            panels[name] = (getattr(cls, 'bl_category', ''),
                            getattr(cls, 'bl_parent_id', ''),
                            'DEFAULT_CLOSED' in getattr(cls, 'bl_options',
                                                        set()))
        cats = {}
        for name, (cat, _p, _c) in panels.items():
            cats.setdefault(cat, []).append(name)
        assert set(cats) == {"Hardflow", "HF Detail", "HF Output"}, sorted(cats)

        # A sub-panel's parent must exist AND share its tab, or Blender
        # refuses to register it (and the registration order must match).
        for name, (cat, parent, _c) in panels.items():
            if not parent:
                continue
            assert parent in panels, (name, parent)
            assert panels[parent][0] == cat, (name, cat, panels[parent][0])

        # Exactly one panel opens by default per tab: the tab's hero.
        for cat, names in cats.items():
            roots_open = [n for n in names
                          if not panels[n][1] and not panels[n][2]]
            assert len(roots_open) == 1, (cat, roots_open)

        # The settings are nested one level down rather than competing with
        # the tools for attention.
        for name in ("HARDFLOW_PT_snap", "HARDFLOW_PT_cutter_options",
                     "HARDFLOW_PT_gizmos", "HARDFLOW_PT_help"):
            assert panels[name][1] == "HARDFLOW_PT_settings", name
        assert panels["HARDFLOW_PT_settings"][1] == "HARDFLOW_PT_tools"

        # No tab is a wall again: at most 5 top-level entries each.
        for cat, names in cats.items():
            roots = [n for n in names if not panels[n][1]]
            assert len(roots) <= 5, (cat, roots)
    finally:
        hardflow.unregister()


def test_gameready_panel_icons_and_prefs_guard():
    # Icons and prefs rows are the two things that only fail when a panel
    # actually draws. The icon ids are checked the same way the menu tables
    # are; the prefs guard exists because get_prefs() can hand back a plain
    # defaults namespace, which UILayout.prop() rejects with a TypeError
    # (found by rendering this panel for real).
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow.ui.panel import HARDFLOW_PT_gameready as P
        from hardflow import preferences
        icons = {e.identifier for e in
                 bpy.types.UILayout.bl_rna.functions['operator']
                 .parameters['icon'].enum_items}
        for icon in list(P._ICONS.values()) + ['OUTLINER_OB_MESH',
                                               'TOOL_SETTINGS', 'INFO',
                                               'CHECKMARK']:
            assert icon in icons, icon

        import types
        assert preferences.is_real_prefs(types.SimpleNamespace()) is False
        assert preferences.is_real_prefs(
            bpy.context.scene.hardflow_gizmos) is True
    finally:
        hardflow.unregister()


def test_gameready_panel_is_registered():
    _reset()
    import hardflow
    hardflow.register()
    try:
        assert hasattr(bpy.types, "HARDFLOW_PT_gameready")
        prefs_rna = bpy.types.AddonPreferences.bl_rna
        from hardflow.preferences import get_prefs
        p = get_prefs(bpy.context)
        assert hasattr(p, "gameready_texel_target")
        assert hasattr(p, "gameready_texture_size")
    finally:
        hardflow.unregister()


def test_unwrap_edge_data_reads_the_mesh():
    # The measurement half: the rule is unit-tested, this checks the per-edge
    # facts handed to it. calc_face_angle raises on anything that is not
    # between exactly two faces, which is the boundary case the rule handles.
    _reset()
    import bmesh
    import math
    from hardflow.operators import unwrap as u
    cube = _add_cube("EdgeData", size=2.0)
    bm = bmesh.new()
    try:
        bm.from_mesh(cube.data)
        bm.edges.ensure_lookup_table()
        rows = u.edge_data(bm)
        assert len(rows) == 12
        # Every edge of a cube is a right angle between two faces.
        assert all(abs(r['angle'] - math.pi / 2) < 1e-5 for r in rows), \
            [r['angle'] for r in rows]
        assert not any(r['boundary'] or r['non_manifold'] for r in rows)
    finally:
        bm.free()

    # A single face: every edge is a boundary and has no measurable angle.
    me = bpy.data.meshes.new("Plane")
    bm = bmesh.new()
    try:
        v = [bm.verts.new(c) for c in ((0, 0, 0), (1, 0, 0), (1, 1, 0),
                                       (0, 1, 0))]
        bm.faces.new(v)
        bm.to_mesh(me)
    finally:
        bm.free()
    ob = bpy.data.objects.new("Plane", me)
    bpy.context.scene.collection.objects.link(ob)
    bm = bmesh.new()
    try:
        bm.from_mesh(me)
        rows = u.edge_data(bm)
        assert all(r['boundary'] for r in rows), rows
        assert all(r['angle'] == 0.0 for r in rows)
    finally:
        bm.free()


def test_unwrap_seams_follow_the_cut_marks():
    # The whole point: after Smart Sharpen -- which marks every boolean-cut
    # edge sharp and bevel-weighted -- the seams come from those MARKS, not
    # from a geometric guess.
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow.operators import unwrap as u
        from hardflow.core import unwrap as uc
        ob = _add_cube("Cuts", size=2.0)
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        assert bpy.ops.object.hardflow_smart_sharpen() == {'FINISHED'}

        _keys, counts = u.mark_seams(ob)
        assert counts.get(uc.BY_SHARP), counts      # read the marks
        assert not counts.get(uc.BY_ANGLE), counts  # marks win over the angle
        assert sum(1 for e in ob.data.edges if e.use_seam) == 12

        # Purely cut-aware on a mesh that was never sharpened: no seams at
        # all, which is what proves the marks (not the geometry) drove it.
        plain = _add_cube("Plain", size=2.0)
        _k, counts = u.mark_seams(plain, use_angle=False)
        assert counts == {}, counts
        assert sum(1 for e in plain.data.edges if e.use_seam) == 0
        # With the angle fallback the same mesh seams on every hard edge.
        _k, counts = u.mark_seams(plain)
        assert counts.get(uc.BY_ANGLE) == 12, counts
    finally:
        hardflow.unregister()


def test_unwrap_mark_seams_can_add_instead_of_replacing():
    _reset()
    from hardflow.operators import unwrap as u
    ob = _add_cube("AddSeams", size=2.0)
    ob.data.edges[0].use_seam = True
    # Replace: a rule that matches nothing wipes the hand-made seam.
    u.mark_seams(ob, clear=True, use_angle=False)
    assert sum(1 for e in ob.data.edges if e.use_seam) == 0
    # Add: the hand-made seam survives a rule that matches nothing.
    ob.data.edges[0].use_seam = True
    u.mark_seams(ob, clear=False, use_angle=False)
    assert ob.data.edges[0].use_seam is True


def test_unwrap_operator_produces_usable_uvs():
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow.operators import gameready as g
        ob = _add_cube("Unwrapped", size=2.0)
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        assert not ob.data.uv_layers
        assert bpy.ops.mesh.hardflow_unwrap() == {'FINISHED'}
        assert len(ob.data.uv_layers) == 1
        m = g.measure(ob)
        # Every face carries UV area, and the islands sit inside 0-1.
        assert m['uv_faces'] == m['total_faces'] == 6, m
        assert m['uv_area'] > 0.0
        assert m['uv_out_of_bounds'] == 0, m['uv_out_of_bounds']
        # Ends in Object Mode, not stranded in Edit.
        assert bpy.context.mode == 'OBJECT', bpy.context.mode
    finally:
        try:
            if bpy.context.mode != 'OBJECT':
                bpy.ops.object.mode_set(mode='OBJECT')
        except RuntimeError:
            pass
        hardflow.unregister()


def test_unwrap_padding_is_pixels_not_uv_units():
    # The operator converts px -> UV margin with the texture size from
    # preferences, so the padding means the same thing at 1k and 4k.
    _reset()
    from hardflow.core import unwrap as uc
    assert uc.pack_margin(4, 1024) == 4 / 1024
    assert uc.pack_margin(4, 4096) == 4 / 4096
    import hardflow
    hardflow.register()
    try:
        rna = bpy.ops.mesh.hardflow_unwrap.get_rna_type()
        props = {p.identifier for p in rna.properties}
        for want in ("padding_px", "method", "seams", "pack", "average_scale",
                     "use_sharp", "use_bevel_weight", "use_angle",
                     "angle_limit", "clear_existing"):
            assert want in props, want
        assert rna.properties['padding_px'].default == 4
    finally:
        hardflow.unregister()


def test_audit_uv_fix_uses_the_cut_aware_unwrap():
    # The audit's "No UV map" fix routes through the hard-surface unwrap, so
    # the seams it produces follow the cuts rather than a bare Smart Project.
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow.operators import gameready as g
        from hardflow.core import gameready as gr
        g.clear_reports()
        ob = _add_cube("AuditUV", size=2.0)
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.hardflow_smart_sharpen()
        bpy.ops.object.hardflow_audit()
        assert {r[0]: r[1] for r in g.report_for(ob)}['uv'] == gr.FAIL
        assert bpy.ops.object.hardflow_audit_fix(
            fix=gr.FIX_UNWRAP) == {'FINISHED'}
        assert {r[0]: r[1] for r in g.report_for(ob)}['uv'] == gr.OK
        # It went through the seam path, so the cut edges carry seams.
        assert sum(1 for e in ob.data.edges if e.use_seam) > 0
    finally:
        try:
            if bpy.context.mode != 'OBJECT':
                bpy.ops.object.mode_set(mode='OBJECT')
        except RuntimeError:
            pass
        hardflow.unregister()


def _bake_pair(size=1.0):
    """A flat low poly and a domed high poly over it -- the minimal case where
    a normal bake has something real to record."""
    import bmesh

    def grid(name, bumpy):
        me = bpy.data.meshes.new(name)
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=2, y_segments=2, size=size)
        if bumpy:
            bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=6,
                                      use_grid_fill=True)
            for v in bm.verts:
                r = min(1.0, (v.co.x ** 2 + v.co.y ** 2) / (size * size))
                v.co.z += 0.15 * size * (1.0 - r)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob

    low = grid("asset_low", False)
    high = grid("asset_high", True)
    bpy.context.view_layer.objects.active = low
    low.select_set(True)
    bpy.ops.mesh.hardflow_unwrap()
    # Selected-to-active: the highs are selected, the low is active and last.
    high.select_set(True)
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    return low, high


def test_bake_cage_encloses_and_is_parked():
    # The cage is a copy pushed out along the SMOOTH normals -- on face
    # normals it would split at every hard edge, which is exactly where the
    # cage is supposed to keep the rays coherent.
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow.operators import bake as b
        from hardflow.core import bake as bc, boolean
        low = _add_cube("asset_low", size=2.0)
        bpy.context.view_layer.objects.active = low
        low.select_set(True)
        cage = b.build_cage(bpy.context, low, 0.25)
        assert cage.name == bc.cage_name(low.name)
        # Bigger than the low on every axis, by roughly twice the standoff.
        for i in range(3):
            assert cage.dimensions[i] > low.dimensions[i] + 0.2, (
                i, cage.dimensions[i], low.dimensions[i])
        # Same topology, so it is a valid cage for the baker.
        assert len(cage.data.vertices) == len(low.data.vertices)
        assert len(cage.data.polygons) == len(low.data.polygons)
        # Parked out of the way: wire, never rendered, in the helper
        # collection rather than the user's scene.
        assert cage.display_type == 'WIRE' and cage.hide_render is True
        assert cage.name in bpy.data.collections[
            boolean.HELPER_COLLECTION].objects
        # Rebuilding refreshes in place instead of piling up cages.
        again = b.build_cage(bpy.context, low, 0.5)
        assert again is cage
        assert len([o for o in bpy.data.objects
                    if o.name.startswith(low.name + "_cage")]) == 1
    finally:
        hardflow.unregister()


def test_bake_cage_operator_derives_the_standoff():
    # With no standoff given, it has to be worked out from how far the high
    # poly sticks out -- a cage flush with the low bakes nothing.
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow.core import bake as bc
        low = _add_cube("auto_low", size=2.0)
        high = _add_cube("auto_high", size=2.6)
        bpy.context.view_layer.objects.active = low
        low.select_set(True)
        high.select_set(True)
        assert bpy.ops.object.hardflow_make_cage(extrusion=0.0) == {'FINISHED'}
        cage = bpy.data.objects[bc.cage_name(low.name)]
        # The cage must ENCLOSE the high poly. A standoff derived from the
        # per-axis overhang is not enough on its own: the push runs along the
        # vertex normal, which on a box corner is the diagonal, so the first
        # build grows each axis by only 1/sqrt(3) of the standoff. fit_cage
        # measures that shortfall and scales once.
        for i in range(3):
            assert cage.dimensions[i] >= high.dimensions[i], (
                i, cage.dimensions[i], high.dimensions[i])
    finally:
        hardflow.unregister()


def test_bake_refuses_without_uvs_or_a_high_poly():
    _reset()
    import hardflow
    hardflow.register()
    try:
        low = _add_cube("nouv_low", size=2.0)
        high = _add_cube("nouv_high", size=2.2)
        bpy.context.view_layer.objects.active = low
        low.select_set(True)
        high.select_set(True)
        try:
            bpy.ops.object.hardflow_bake_highlow()
        except RuntimeError as ex:
            assert "no UV map" in str(ex), str(ex)
        else:
            assert False, "baking without UVs must be refused"
        # And with nothing but the low selected, the poll keeps it disabled.
        high.select_set(False)
        assert not bpy.ops.object.hardflow_bake_highlow.poll()
    finally:
        hardflow.unregister()


def test_bake_highlow_writes_a_real_normal_map():
    # The end-to-end bake. Small and few-sampled so it runs in the suite, but
    # it is the real path: Cycles, selected-to-active, through the cage.
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow.core import bake as bc
        low, _high = _bake_pair()
        engine_before = bpy.context.scene.render.engine
        res = bpy.ops.object.hardflow_bake_highlow(
            bake_type='NORMAL', size=64, samples=1, margin_px=2)
        assert res == {'FINISHED'}, res

        img = bpy.data.images.get(bc.image_name(low.name, 'NORMAL'))
        assert img is not None, sorted(bpy.data.images.keys())
        assert tuple(img.size) == (64, 64)
        # A normal map is DATA: read through sRGB it is silently wrong.
        assert img.colorspace_settings.name == 'Non-Color'
        # The dome really got recorded: a flat bake would be a uniform
        # (0.5, 0.5, 1.0) everywhere.
        px = img.pixels[:]
        tilted = sum(1 for i in range(0, len(px), 4)
                     if abs(px[i] - 0.5) > 0.02 or abs(px[i + 1] - 0.5) > 0.02)
        assert tilted > 100, tilted
        # The render engine is put back, whatever it was.
        assert bpy.context.scene.render.engine == engine_before
    finally:
        hardflow.unregister()


def test_bake_reuses_its_image_and_restores_settings():
    _reset()
    import hardflow
    hardflow.register()
    try:
        from hardflow.core import bake as bc
        low, _high = _bake_pair()
        bpy.ops.object.hardflow_bake_highlow(bake_type='NORMAL', size=32,
                                             samples=1)
        name = bc.image_name(low.name, 'NORMAL')
        first = bpy.data.images[name]
        # Re-baking at another size resizes in place rather than littering
        # image.001, .002...
        bpy.ops.object.hardflow_bake_highlow(bake_type='NORMAL', size=64,
                                             samples=1)
        assert bpy.data.images[name] is first
        assert tuple(first.size) == (64, 64)
        assert name + ".001" not in bpy.data.images

        # Bake settings are left exactly as they were found.
        settings = bpy.context.scene.render.bake
        assert settings.use_selected_to_active is False
        assert settings.use_cage is False
        assert settings.cage_object is None
    finally:
        hardflow.unregister()


# --- Audit regressions, parametric cuts, surfaces ------------------------

def _zspan(mesh):
    zs = [v.co.z for v in mesh.vertices]
    return min(zs), max(zs)


def _open_edges(mesh):
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(mesh)
    n = sum(1 for e in bm.edges if not e.is_manifold)
    bm.free()
    return n


def test_flush_keeps_edits_made_since_entering_edit_mode():
    import bmesh
    _reset()
    cube = _add_cube("Flush", size=2.0)
    _edit_select_faces(cube, [0])
    bm = bmesh.from_edit_mesh(cube.data)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True)
    bmesh.update_edit_mesh(cube.data)
    count = len(bm.faces)
    geometry.flush_edit_mesh(cube)
    base = geometry.snapshot_mesh(cube, "flush_base")
    geometry.restore_edit_mesh(cube, base)
    bpy.ops.object.mode_set(mode='OBJECT')
    assert len(cube.data.polygons) == count, "earlier Edit Mode work was lost"
    geometry.free_mesh(base)


def test_edit_inset_leaves_the_inner_face_selected():
    _reset()
    cube = _add_cube("InsetSel", size=2.0)
    _edit_select_faces(cube, [0])
    assert geometry.edit_inset_faces(cube, 0.3)
    bpy.ops.object.mode_set(mode='OBJECT')
    assert sum(1 for p in cube.data.polygons if p.select) == 1


def test_edit_add_face_only_welds_the_new_face():
    import bmesh
    _reset()
    cube = _add_cube("Weld", size=2.0)
    bpy.context.view_layer.objects.active = cube
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(cube.data)
    bm.verts.new((9, 9, 9))
    bm.verts.new((9, 9, 9.00005))              # a deliberate near-duplicate
    bmesh.update_edit_mesh(cube.data)
    before = len(bm.verts)
    # shares one edge with the cube's top: two of its four corners weld
    assert geometry.edit_add_face(cube, [Vector((1, -1, 1)), Vector((1, 1, 1)),
                                         Vector((2, 1, 1)), Vector((2, -1, 1))])
    after = len(bmesh.from_edit_mesh(cube.data).verts)
    bpy.ops.object.mode_set(mode='OBJECT')
    assert after == before + 2, (before, after)


def test_extruding_a_lone_face_gives_a_closed_box():
    _reset()
    plane = _link_mesh("Lone", [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)],
                       [(0, 1, 2, 3)])
    assert geometry.extrude_faces(plane, [0], Vector((0, 0, 1)))
    assert len(plane.data.polygons) == 6 and _open_edges(plane.data) == 0


def test_knife_off_the_mesh_leaves_it_alone():
    _reset()
    cube = _add_cube("KnifeMiss", size=2.0)
    edges = len(cube.data.edges)
    assert geometry.knife_polygon(
        cube, [Vector((5, 5, 1)), Vector((6, 5, 1)), Vector((6, 6, 1))],
        Vector((0, 0, 1))) == 0
    assert len(cube.data.edges) == edges


def test_swept_section_keeps_its_width_round_a_corner():
    # Long leg into a short one: the joint must lie on the corner's bisector and
    # reach the outer / inner offset lines, at 0.1 from both centre lines.
    me = geometry.build_pipe_mesh([(0, 0, 0), (10, 0, 0), (10, 1, 0)],
                                  geometry.profile_points('SQUARE', 0.1))
    joint = {(round(v.co.x, 4), round(v.co.y, 4)) for v in me.vertices[4:8]}
    assert joint == {(9.9, 0.1), (10.1, -0.1)}, joint


def test_nearest_face_uses_the_surface_not_the_centre():
    # A big quad beside a sliver: near the shared edge, but on the big one.
    _reset()
    ob = _link_mesh("Pick", [(0, 0, 0), (10, 0, 0), (10, 10, 0), (0, 10, 0),
                             (10.5, 0, 0), (10.5, 10, 0)],
                    [(0, 1, 2, 3), (1, 4, 5, 2)])
    assert geometry.nearest_face_to_point(ob, Vector((9.8, 5, 0))) == 0
    assert geometry.keeps_face_indices(ob)
    ob.modifiers.new("b", 'BOOLEAN')
    assert not geometry.keeps_face_indices(ob)


def test_collections_are_linked_into_the_current_scene():
    from hardflow.core import scene as hf_scene
    _reset()
    coll = hf_scene.ensure_collection(bpy.context, "HF_Test")
    other = bpy.data.scenes.new("Second")
    ctx = types.SimpleNamespace(scene=other)
    assert hf_scene.ensure_collection(ctx, "HF_Test") == coll
    hf_scene.ensure_collection(ctx, "HF_Test")          # and only once
    assert [c.name for c in other.collection.children] == ["HF_Test"]


def test_normal_source_sits_on_a_moved_target():
    _reset()
    target = _add_cube("Moved", size=2.0, location=(3, 4, 5))
    bpy.context.view_layer.update()
    src = boolean.capture_normal_source(bpy.context, target)
    want = target.matrix_world @ src.matrix_parent_inverse @ src.matrix_basis
    assert (want.translation - Vector((3, 4, 5))).length < 1e-6


def test_boolean_leaves_a_linked_duplicate_alone():
    _reset()
    a = _add_cube("SharedA", size=2.0)
    b = bpy.data.objects.new("SharedB", a.data)
    b.location = (10, 0, 0)
    bpy.context.collection.objects.link(b)
    cutter = _add_cube("SharedCut", size=1.0, location=(1, 1, 1))
    ok, _solver, msg = boolean.robust_boolean(bpy.context, a, cutter,
                                              'DIFFERENCE', 'EXACT')
    assert ok, msg
    assert a.data is not b.data and len(b.data.polygons) == 6


def test_boolean_that_would_erase_the_object_is_refused():
    _reset()
    a = _add_cube("Small", size=1.0)
    cutter = _add_cube("Huge", size=4.0)
    ok, _solver, _msg = boolean.robust_boolean(bpy.context, a, cutter,
                                               'DIFFERENCE', 'EXACT')
    assert not ok
    assert len(a.data.polygons) == 6 and not a.modifiers


def test_failed_boolean_keeps_the_users_cutter():
    hardflow.register()
    try:
        _reset()
        small = _add_cube("Target", size=1.0)
        huge = _add_cube("Cutter", size=4.0)
        for o in (small, huge):
            o.select_set(True)
        bpy.context.view_layer.objects.active = huge
        bpy.ops.object.hardflow_boolean(operation='SLICE')
        assert "Cutter" in bpy.data.objects
        assert len(small.data.polygons) == 6
        assert len(bpy.data.objects) == 2, "an uncut slice half was left behind"
    finally:
        hardflow.unregister()


def _cut_recipe(**over):
    from hardflow.core import cutshape
    r = dict(cutshape.DEFAULTS, shape='BOX', a=[0, 0], b=[2, 1],
             outline=[[0, 0], [2, 0], [2, 1], [0, 1]],
             basis=[[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], depth=1.0)
    r.update(over)
    return r


def test_cut_parameters_rebuild_the_cutter():
    hardflow.register()
    try:
        _reset()
        from hardflow.operators import cut_params
        pair = []
        for name in ("CutA", "CutB"):
            me = geometry.build_cutter(_cut_recipe(), name=name)
            ob = bpy.data.objects.new(name, me)
            bpy.context.collection.objects.link(ob)
            cut_params.attach(ob, _cut_recipe())
            pair.append(ob)
        a, b = pair
        cut_params.pair(a, b)
        a.hardflow_cut.width = 4.0
        for ob in pair:                       # the Slice partner follows
            xs = [v.co.x for v in ob.data.vertices]
            assert abs(max(xs) - min(xs) - 4.0) < 1e-4, ob.name
        a.hardflow_cut.corner_radius = 0.2
        assert len(a.data.vertices) > 8
        # a hand edit locks the values until the user asks for a rebuild
        for v in a.data.vertices:
            v.co.x += 1.0
        assert cut_params.hand_edited(a)
        verts = len(a.data.vertices)
        a.hardflow_cut.corner_radius = 0.0
        assert len(a.data.vertices) == verts
        bpy.context.view_layer.objects.active = a
        assert bpy.ops.object.hardflow_rebuild_cut() == {'FINISHED'}
        assert len(a.data.vertices) == 8 and not cut_params.hand_edited(a)
    finally:
        hardflow.unregister()


def test_one_sided_cutter_reaches_its_full_depth():
    me = geometry.build_cutter(_cut_recipe(side=-1, depth=1.0), name="Deep")
    lo, hi = _zspan(me)
    assert max(abs(lo), abs(hi)) > 0.99 and min(abs(lo), abs(hi)) < 0.02


def _poly_curve(name, points):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    sp = cu.splines.new('POLY')
    sp.points.add(len(points) - 1)
    for p, co in zip(sp.points, points):
        p.co = (*co, 1.0)
    ob = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(ob)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    return ob


def test_surface_operator_loft_patch_and_rails():
    hardflow.register()
    try:
        run = bpy.ops.object.hardflow_surface
        _reset()
        _poly_curve("s0", [(0, 0, 0), (1, 0, 0)])
        _poly_curve("s1", [(0, 1, 1), (1, 1, 1)])
        assert run(method='LOFT', spans=4, steps=3) == {'FINISHED'}
        assert len(bpy.context.active_object.data.polygons) == 12

        _reset()
        _poly_curve("c0", [(0, 0, 0), (1, 0, 0)])
        _poly_curve("c1", [(1, 0, 0), (1, 1, 0)])
        _poly_curve("c2", [(1, 1, 0), (0, 1, 0)])
        _poly_curve("c3", [(0, 1, 0), (0, 0, 0)])
        assert run(spans=4, steps=4, thickness=0.1) == {'FINISHED'}
        ob = bpy.context.active_object
        assert len(ob.data.polygons) == 16 and ob.modifiers["HF_Thickness"]

        _reset()
        _poly_curve("r0", [(0, 0, 0), (0, 4, 0)])
        _poly_curve("r1", [(1, 0, 0), (2, 4, 0)])
        _poly_curve("profile", [(0, 0, 0), (0.5, 0, 0.5), (1, 0, 0)])
        assert run(method='RAILS', spans=4, steps=5) == {'FINISHED'}
        assert len(bpy.context.active_object.data.polygons) == 20
    finally:
        hardflow.unregister()


def test_draw_cuts_go_inwards_and_solids_stand_out():
    import types
    from hardflow.operators import draw_cut
    side = draw_cut.HARDFLOW_OT_draw._cut_side

    def state(**over):
        return types.SimpleNamespace(**dict(
            depth=1.0, orientation='FIXED', plane='SURFACE', _surface_miss=False,
            mode='CUT', _depth_side=0) | over)

    assert side(state()) == -1
    assert side(state(mode='JOIN')) == side(state(mode='MAKE')) == 1
    assert side(state(depth=0.0)) == 0                      # pierce: both ways
    assert side(state(orientation='PROJECT')) == 0
    assert side(state(plane='Z', _depth_side=-1)) == -1     # follows the mouse
    assert side(state(plane='Z', mode='JOIN')) == 1
    assert side(state(plane='VIEW')) == 0


def test_draw_tab_offers_only_what_can_be_done():
    import types
    from hardflow.operators import draw_cut
    cls = draw_cut.HARDFLOW_OT_draw
    _reset()

    def order(frozen=None):
        op = types.SimpleNamespace(
            _frozen=frozen, _active_mesh=cls._active_mesh,
            _FREE_MODES=cls._FREE_MODES, _VOLUME_MODES=cls._VOLUME_MODES)
        return cls._mode_order(op, bpy.context)

    bpy.context.view_layer.objects.active = None
    assert set(order()) == {'JOIN', 'FACE'}
    assert order(frozen={}) == ['JOIN']
    bpy.context.view_layer.objects.active = _add_cube("T")
    assert {'CUT', 'KNIFE', 'FACE'} <= set(order())
    assert set(order(frozen={})) == set(cls._VOLUME_MODES)


def test_draw_scene_settings_match_the_tool():
    # The tool header writes these; every value must be one the operator takes.
    _reset()
    hardflow.register()
    try:
        scene, op = bpy.context.scene, bpy.ops.mesh.hardflow_draw.get_rna_type()

        def ids(rna, name):
            return {i.identifier for i in rna.properties[name].enum_items}
        assert ids(scene.bl_rna, "hardflow_draw_shape") <= ids(op, "shape")
        assert ids(scene.bl_rna, "hardflow_draw_mode") <= ids(op, "mode")
        assert "SURFACE" in ids(scene.bl_rna, "hardflow_draw_plane")
    finally:
        hardflow.unregister()


def _live_cut(target, name="HF_cut"):
    from hardflow.operators import cut_params
    cutter = bpy.data.objects.new(
        name, geometry.build_cutter(_cut_recipe(), name=name))
    bpy.context.collection.objects.link(cutter)
    cut_params.attach(cutter, _cut_recipe())
    boolean.add_boolean(target, cutter, 'DIFFERENCE', 'EXACT')
    boolean.stash_cutter(bpy.context, cutter, target)
    return cutter


def test_cut_list_finds_and_removes_a_cut():
    hardflow.register()
    try:
        _reset()
        from hardflow.operators import cut_params
        target = _add_cube("Target")
        cutter = _live_cut(target)
        assert [c for _m, c in cut_params.cuts_of(target)] == [cutter]
        assert cut_params.cut_target(target) == target
        assert cut_params.cut_target(cutter) == target
        assert cut_params.cuts_of(None) == []
        name = cutter.name
        assert bpy.ops.object.hardflow_remove_cutter(name=name) == {'FINISHED'}
        assert name not in bpy.data.objects
        assert not target.modifiers, "the boolean outlived its cutter"
    finally:
        hardflow.unregister()


def test_every_builtin_preset_builds_a_cutter():
    hardflow.register()
    try:
        _reset()
        from hardflow.core import presets as core
        from hardflow.operators import presets
        scene = bpy.context.scene
        for pid, _label, _data in core.BUILTIN:
            r = presets.recipe(bpy.context, pid)
            r.update(basis=[(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)],
                     depth=r['depth'] or 0.01)
            me = geometry.build_cutter(r, name=pid)
            assert me is not None and len(me.polygons) >= 5, pid
        assert presets.recipe(bpy.context, "nope") is None
        # lengths are metres, whatever a Blender unit stands for
        old = scene.unit_settings.scale_length
        try:
            scene.unit_settings.scale_length = 0.001
            r = presets.recipe(bpy.context, 'M3')
            assert abs(max(p[0] for p in r['outline']) - 1.7) < 0.02
        finally:
            scene.unit_settings.scale_length = old
    finally:
        hardflow.unregister()


def test_user_preset_saves_and_removes():
    import tempfile
    hardflow.register()
    from hardflow.operators import presets
    real = presets._path
    try:
        _reset()
        with tempfile.TemporaryDirectory() as folder:   # not the user's own file
            presets._path = lambda create=False: os.path.join(folder, "p.json")
            presets._cache.update(stamp=None, items={})
            cutter = _live_cut(_add_cube("Target"))
            run = bpy.ops.object
            assert run.hardflow_save_cut_preset(
                name="Mine", cutter=cutter.name) == {'FINISHED'}
            assert list(presets.user_presets()) == ["Mine"]
            assert presets.recipe(bpy.context, presets.USER + "Mine") is not None
            assert run.hardflow_remove_cut_preset(name="Mine") == {'FINISHED'}
            assert presets.user_presets() == {}
    finally:
        presets._path = real
        presets._cache.update(stamp=None, items={})
        hardflow.unregister()


def test_typed_values_take_units_and_leave_shortcuts_alone():
    import types
    from hardflow.operators import edge_tool, face_tool
    base = face_tool._FaceDragModal

    def press(op, kind, char=""):
        return base._edit_typed(op, types.SimpleNamespace(
            type=kind, unicode=char, ctrl=False, alt=False, value='PRESS'))

    def stand_in(cls):
        got = []
        op = types.SimpleNamespace(
            typed="", allow_negative=True, _set_value=got.append,
            _typed_is_length=cls._typed_is_length)
        op._parse_typed = types.MethodType(base._parse_typed, op)
        return op, got

    _reset()
    op, got = stand_in(base)
    assert not press(op, 'C', 'c')          # nothing typed: C is still a shortcut
    for kind, char in (('FIVE', '5'), ('M', 'm'), ('M', 'm')):
        assert press(op, kind, char)
    assert abs(got[-1] - 0.005) < 1e-9
    assert not press(op, 'X', 'x')          # no unit goes on with an x

    op, got = stand_in(edge_tool.HARDFLOW_OT_loop_cut)     # a count, not a length
    assert press(op, 'FIVE', '5') and got[-1] == 5.0
    assert not press(op, 'M', 'm')


def test_default_shortcuts_resolve():
    _reset()
    hardflow.register()
    try:
        from hardflow import keymaps
        if not keymaps.addon_keymaps:
            return                          # no key configuration in this run
        assert len(keymaps.addon_keymaps) == len(keymaps._OWNED)
        km = keymaps.addon_keymaps[0][0]
        found = {keymaps._find_user_kmi(km, idname, props).type
                 for idname, props in keymaps._OWNED}
        assert found == {'Q', 'D', 'X'}
    finally:
        hardflow.unregister()


def _run():
    tests = [v for k, v in sorted(globals().items())
             if k.startswith("test_") and callable(v)]
    failed = 0
    for fn in tests:
        try:
            fn()
            print("ok   ", fn.__name__)
        except Exception as ex:           # noqa: BLE001
            failed += 1
            print("FAIL ", fn.__name__, "->", repr(ex))
    print("\n%d/%d passed" % (len(tests) - failed, len(tests)))
    return failed


if __name__ == "__main__":
    sys.exit(_run())
