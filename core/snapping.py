# Unified 3D snapping shared by every draw tool (ADD, Pipe, Cable/Rope).
#
# A single priority chain -- vertex/edge -> surface/face -> grid -> free -- so
# all tools stick/align the same way. This module is the "logic" layer: it may
# use bpy data + mathutils (core/raycast.py already does), but NOT bpy.ops /
# gpu / blf. The actual nearest-point picking is delegated to the pure 2D helpers
# in core/snap.py and the projection helpers in core/raycast.py, so the math stays
# testable.
from mathutils import Vector

from . import raycast, snap, grid


# On dense scenes, projecting every vertex on each mouse move is expensive; above
# this total vertex count geometry snap turns itself off.
GEO_MAX_VERTS = 20000


class Geo:
    """Pre-collected world-space snap geometry for one modal session. Built once
    in invoke() since the candidate objects do not move while drawing.

    verts : list[Vector]               -- world vertex positions
    mids  : list[Vector]               -- world edge midpoints
    edges : list[(Vector, Vector)]     -- world edge endpoint pairs
    edge_verts : list[(int, int)]      -- the same edges as indices into verts
    screen : (view key, projection)    -- cache owned by _screen_geo
    enabled : bool                     -- False when the scene is too dense
    """

    __slots__ = ("verts", "mids", "edges", "edge_verts", "screen",
                 "enabled")

    def __init__(self):
        self.verts = []
        self.mids = []
        self.edge_verts = []
        self.screen = None
        self.edges = []
        self.enabled = False


def _mesh_objects(context, target):
    """Candidate objects to snap against. target='ACTIVE' -> the active object
    only; 'VISIBLE' -> every visible mesh in the view layer."""
    if target == 'VISIBLE':
        return [o for o in context.visible_objects if o.type == 'MESH']
    obj = context.active_object
    return [obj] if obj is not None and obj.type == 'MESH' else []


def _obj_world_geo(obj):
    """(world verts, world edge index pairs) for one object. When the object is
    in Edit Mode its LIVE edit-mesh (bmesh.from_edit_mesh, unapplied) is read so
    vertex/edge snap tracks geometry mid-edit; otherwise the object data is used."""
    mw = obj.matrix_world
    if obj.mode == 'EDIT':
        import bmesh
        bm = bmesh.from_edit_mesh(obj.data)
        wverts = [mw @ v.co for v in bm.verts]
        edges = [(e.verts[0].index, e.verts[1].index) for e in bm.edges]
        return wverts, edges
    me = obj.data
    wverts = [mw @ v.co for v in me.vertices]
    edges = [tuple(e.vertices) for e in me.edges]
    return wverts, edges


def collect_geo(context, target='ACTIVE', max_verts=GEO_MAX_VERTS):
    """Gather world-space vertices, edge midpoints and edge segments from the
    candidate objects. Returns a Geo; geo.enabled is False (and the lists empty)
    when the total vertex count exceeds max_verts. Edit-Mode objects expose their
    live (unapplied) edit-mesh so snap works mid-edit (v1.3)."""
    geo = Geo()
    objects = _mesh_objects(context, target)

    def _count(o):
        if o.mode == 'EDIT':
            import bmesh
            return len(bmesh.from_edit_mesh(o.data).verts)
        return len(o.data.vertices)

    total = sum(_count(o) for o in objects)
    if total == 0 or total > max_verts:
        return geo
    geo.enabled = True
    for obj in objects:
        wverts, edges = _obj_world_geo(obj)
        base = len(geo.verts)
        geo.verts.extend(wverts)
        for i, j in edges:
            a, b = wverts[i], wverts[j]
            geo.edges.append((a, b))
            geo.edge_verts.append((base + i, base + j))
            geo.mids.append((a + b) * 0.5)
    return geo


def _to_screen(region, rv3d, world_pts):
    out = []
    for w in world_pts:
        s = raycast.world_to_screen(region, rv3d, w)
        out.append((s[0], s[1]) if s is not None else None)
    return out


def _screen_geo(region, rv3d, geo):
    """The snap geometry projected to this view: (verts, midpoints, edge
    segments). Kept until the view changes, so moving the mouse over a still
    view projects nothing."""
    key = (region.width, region.height,
           tuple(c for row in rv3d.perspective_matrix for c in row))
    if geo.screen is None or geo.screen[0] != key:
        verts = _to_screen(region, rv3d, geo.verts)
        geo.screen = (key, (verts, _to_screen(region, rv3d, geo.mids),
                            [(verts[i], verts[j]) for i, j in geo.edge_verts]))
    return geo.screen[1]


def _segment_t(point, a, b):
    """Parameter t in [0, 1] of `point`'s projection onto segment [a, b] (2D)."""
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    ll = dx * dx + dy * dy
    if ll <= 1e-12:
        return 0.0
    t = ((point[0] - ax) * dx + (point[1] - ay) * dy) / ll
    return max(0.0, min(1.0, t))


def geo_snap_3d(region, rv3d, coord, geo, threshold_px):
    """Nearest vertex / edge-midpoint / on-edge point to the cursor, returned as
    (point3d, kind) with kind in {'VERT', 'MID', 'EDGE'}, or None if nothing is
    within threshold_px. Picks the geometrically nearest target (snap.resolve_snap
    disambiguates), with vertex precedence only breaking near-ties -- so a close
    edge isn't hijacked by a far vertex."""
    if geo is None or not geo.enabled:
        return None

    vscr, mscr, segs = _screen_geo(region, rv3d, geo)

    best = snap.resolve_snap([
        ('VERT', snap.nearest_point(coord, vscr, threshold_px)),
        ('MID', snap.nearest_point(coord, mscr, threshold_px)),
        ('EDGE', snap.nearest_on_segments(coord, segs, threshold_px)),
    ])
    if best is None:
        return None
    kind, hit = best
    if kind == 'VERT':
        return (geo.verts[hit[0]], 'VERT')
    if kind == 'MID':
        return (geo.mids[hit[0]], 'MID')
    idx = hit[0]
    a2, b2 = segs[idx]
    a3, b3 = geo.edges[idx]
    t = _segment_t(hit[1], a2, b2)
    return (a3.lerp(b3, t), 'EDGE')


def snap_insert_point(point, spacing, anchors=(), threshold=0.0):
    """Snap an INSERT placement point to existing insert anchors or a regular
    world grid (grid/anchor snapping, v1.8). Priority: the
    nearest anchor within `threshold`, else the world grid of `spacing`, else the
    raw point. `anchors` are world Vectors. Returns a Vector."""
    p = Vector(point)
    best = None
    for a in anchors:
        d = (Vector(a) - p).length
        if d <= threshold and (best is None or d < best[0]):
            best = (d, Vector(a))
    if best is not None:
        return best[1]
    if spacing > 0.0:
        return grid_snap_3d(p, spacing, True)
    return p


def grid_snap_3d(point, size, enabled):
    """Round a free 3D world point onto the world grid. Thin Vector wrapper over
    the pure grid.snap_world_3d so the rounding stays unit-tested."""
    x, y, z = grid.snap_world_3d(point[0], point[1], point[2], size, enabled)
    return Vector((x, y, z))


# --- surface drape (pipe routing) ---------------------------------------

def surface_query(context, target='VISIBLE', ignore=()):
    """nearest_surface_point as a reusable closure: the candidate meshes and
    their matrices are gathered once, for callers that ask many times in a row.
    Only valid until the scene changes, so never keep it across events."""
    depsgraph = context.evaluated_depsgraph_get()
    meshes = []
    for obj in _mesh_objects(context, target):
        if obj in ignore:
            continue
        eval_obj = obj.evaluated_get(depsgraph)
        mw = eval_obj.matrix_world.copy()
        inv = mw.inverted_safe()
        # Normals need the inverse transpose, or a non-uniform scale tilts them.
        box = [mw @ Vector(c) for c in eval_obj.bound_box]
        lo = [min(c[k] for c in box) for k in range(3)]
        hi = [max(c[k] for c in box) for k in range(3)]
        meshes.append((eval_obj, mw, inv, inv.to_3x3().transposed(), lo, hi))

    def box_gap2(co, lo, hi):
        gap = 0.0
        for k in range(3):
            d = lo[k] - co[k] if co[k] < lo[k] else co[k] - hi[k]
            if d > 0.0:
                gap += d * d
        return gap

    def query(world_co):
        co = Vector(world_co)
        best = None
        # Nearest box first; a mesh is never nearer than its box, so the search
        # ends at the first box beyond the best hit.
        near = sorted(((box_gap2(co, m[4], m[5]), i)
                       for i, m in enumerate(meshes)))
        for gap, i in near:
            if best is not None and gap > best[0]:
                break
            eval_obj, mw, inv, nmat = meshes[i][:4]
            ok, loc, nrm, _idx = eval_obj.closest_point_on_mesh(inv @ co)
            if not ok:
                continue
            wloc = mw @ loc
            d = (wloc - co).length_squared
            if best is None or d < best[0]:
                best = (d, wloc, (nmat @ nrm).normalized())
        return None if best is None else (best[1], best[2])

    return query


def nearest_surface_point(context, world_co, target='VISIBLE', ignore=()):
    """Closest point on the candidate meshes to `world_co`, as (location,
    normal) in world space (the surface evaluated with modifiers), or None when
    there is no mesh. Uses Object.closest_point_on_mesh, so -- unlike a raycast
    -- it needs no ray direction and always finds the nearest surface, which is
    what lets a draped pipe wrap around an edge it crosses in mid-air. `ignore`
    skips objects -- a tool's own live preview must never attract itself."""
    return surface_query(context, target, ignore)(world_co)


def drape_path(context, points, segments=8, lift=0.0, target='VISIBLE',
               ignore=()):
    """Drape a poly-line over the model surface: every span between consecutive
    `points` is sub-divided into `segments` steps and each sample (anchors
    included) is snapped onto the nearest surface, then lifted `lift` metres
    along that surface's normal so the tube rests on top instead of sinking in.
    Samples that find no surface keep their straight-line position (lifted along
    world +Z as a harmless fallback). Returns a list of Vectors >= len(points).
    bpy data + mathutils only -- no bpy.ops -- so it sits in the logic layer."""
    pts = [Vector(p) for p in points]
    if len(pts) < 2:
        return pts
    segments = max(1, int(segments))

    def place(world_co):
        near = nearest_surface_point(context, world_co, target, ignore)
        if near is None:
            return Vector(world_co) + Vector((0.0, 0.0, lift))
        loc, nrm = near
        return loc + nrm * lift

    out = [place(pts[0])]
    for a, b in zip(pts[:-1], pts[1:]):
        for i in range(1, segments + 1):
            t = i / segments
            out.append(place(a.lerp(b, t)))
    return out
