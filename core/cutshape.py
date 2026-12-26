# Pure description of a drawn cut: from a shape and its parameters to the world
# corner loops a cutter is built from. The draw tool and the after-the-fact cut
# editor (operators/cut_params.py) both go through here, so an edited cut is
# rebuilt by exactly the code that first drew it.
#
# A recipe is a plain JSON-able dict:
#   shape, a, b, sides, sweep   the two-point shape and its anchors (plane u, v)
#   outline                     the drawn loop in plane (u, v) metres
#   basis                       (origin, right, up, normal) of the drawing plane
#   scale                       (su, sv) stretch about the outline's centre
#   corner_radius, corner_segments, rotation, inset, vent_ratio
#   array_count, array_axis, array_step
#   mirror_axis, mirror_origin
#   depth, side                 how far the prism goes, and to which side of the
#                               plane: -1 into the surface, +1 out of it, 0 = the
#                               depth straddles the plane
#   apex, chamfer
#
# Layer rule: stdlib + pure siblings only, no bpy / mathutils.
import json
import math

from . import grid, offset, transform

AXES = {'X': (1.0, 0.0, 0.0), 'Y': (0.0, 1.0, 0.0), 'Z': (0.0, 0.0, 1.0)}

CIRCLE_SEGMENTS = 32

# Two-point shapes whose outline depends on a side / segment count. VENT is not
# here: its outline is a plain box, `sides` only counts the slats.
SIDED_SHAPES = {'CIRCLE', 'NGON', 'SLOT', 'STAR', 'ARC'}

DEFAULTS = {
    'shape': 'POLY', 'a': None, 'b': None, 'sides': 6, 'sweep': math.pi / 2,
    'scale': (1.0, 1.0), 'corner_radius': 0.0, 'corner_segments': 6,
    'rotation': 0.0, 'inset': 0.0, 'vent_ratio': 0.5,
    'array_count': 1, 'array_axis': 'X', 'array_step': 0.1,
    'mirror_axis': '', 'mirror_origin': (0.0, 0.0, 0.0),
    'depth': 1.0, 'side': 0, 'apex': None, 'chamfer': False,
}


def shape_points(shape, a, b, sides=6, sweep=math.pi / 2):
    """Outline of a two-point shape from its centre / corner `a` and edge /
    opposite corner `b`, in whatever 2D space they live in (screen pixels or
    plane metres). [] for POLY, whose points the caller already has."""
    if shape in {'BOX', 'VENT'}:     # VENT's slats are expanded in uv_sets
        return grid.box_points(a, b)
    if shape == 'CIRCLE':
        return grid.circle_points(a, b, max(3, int(sides)))
    if shape == 'NGON':
        return grid.ngon_points(a, b, sides)
    if shape == 'SLOT':
        return grid.slot_points(a, b, sides)
    if shape == 'STAR':
        return grid.star_points(a, b, sides)
    if shape == 'ARC':
        return grid.arc_points(a, b, sides, sweep)
    return []


def extents(points):
    """(width, height) of a 2D loop's bounding box."""
    if not points:
        return (0.0, 0.0)
    us = [p[0] for p in points]
    vs = [p[1] for p in points]
    return (max(us) - min(us), max(vs) - min(vs))


def _box_centre(points):
    us = [p[0] for p in points]
    vs = [p[1] for p in points]
    return ((max(us) + min(us)) * 0.5, (max(vs) + min(vs)) * 0.5)


def can_resegment(recipe, tol=1e-3):
    """Can the outline be regenerated from its anchors with another side count?
    Only when doing so with the current count reproduces the stored outline --
    a screen-aligned shape drawn on a spun plane, for one, does not."""
    if recipe['shape'] not in SIDED_SHAPES or not recipe['a'] or not recipe['b']:
        return False
    again = shape_points(recipe['shape'], recipe['a'], recipe['b'],
                         recipe['sides'], recipe['sweep'])
    outline = recipe['outline']
    if len(again) != len(outline):
        return False
    limit = max(extents(outline)) * tol
    return all(math.hypot(p[0] - q[0], p[1] - q[1]) <= limit
               for p, q in zip(again, outline))


def round_corners(points, radius, segments=6, min_turn=math.radians(25.0)):
    """Fillet the corners of a closed 2D loop with arcs of `radius`. Corners that
    turn less than `min_turn` are left alone, so a circle's facets are not
    corners. Where an edge is too short for the full radius the arc shrinks to
    use at most half of it, so neighbouring fillets never overlap. Works for
    either winding and for concave corners."""
    n = len(points)
    if radius <= 0.0 or n < 3:
        return [tuple(p) for p in points]
    segments = max(1, int(segments))
    out = []
    for i in range(n):
        p, c, q = points[i - 1], points[i], points[(i + 1) % n]
        ax, ay = p[0] - c[0], p[1] - c[1]
        bx, by = q[0] - c[0], q[1] - c[1]
        la, lb = math.hypot(ax, ay), math.hypot(bx, by)
        if la < 1e-12 or lb < 1e-12:
            out.append(tuple(c))
            continue
        ax, ay, bx, by = ax / la, ay / la, bx / lb, by / lb
        inner = math.acos(max(-1.0, min(1.0, ax * bx + ay * by)))
        if math.pi - inner < min_turn or inner < 1e-6:
            out.append(tuple(c))
            continue
        half_tan = math.tan(inner * 0.5)
        reach = min(radius / half_tan, la * 0.5, lb * 0.5)
        r = reach * half_tan
        # Arc centre: on the bisector, r / sin(half) from the corner.
        mx, my = ax + bx, ay + by
        ml = math.hypot(mx, my)
        d = r / math.sin(inner * 0.5)
        ox, oy = c[0] + mx / ml * d, c[1] + my / ml * d
        start = math.atan2(c[1] + ay * reach - oy, c[0] + ax * reach - ox)
        end = math.atan2(c[1] + by * reach - oy, c[0] + bx * reach - ox)
        turn = (end - start + math.pi) % (2.0 * math.pi) - math.pi
        for k in range(segments + 1):
            t = start + turn * k / segments
            pt = (ox + r * math.cos(t), oy + r * math.sin(t))
            # Fillets that meet mid-edge share a point; keep it once.
            if not out or math.dist(out[-1], pt) > 1e-9:
                out.append(pt)
    if len(out) > 3 and math.dist(out[0], out[-1]) <= 1e-9:
        out.pop()
    return out


def uv_sets(recipe):
    """The in-plane half of the recipe: base outline -> stretch -> VENT slats ->
    corner fillets -> rotation -> inset -> radial array. Returns a list of 2D
    loops."""
    r = dict(DEFAULTS, **recipe)
    base = [tuple(p) for p in r['outline']]
    cu, cv = _box_centre(base)
    su, sv = r['scale']
    uv = [(cu + (u - cu) * su, cv + (v - cv) * sv) for u, v in base]
    sets = [uv]
    if r['shape'] == 'VENT':
        # Before rotating, so the slats stay square with the drawn box.
        sets = grid.vent_slats(uv, r['sides'], r['vent_ratio']) or sets
    if r['corner_radius'] > 1e-9:
        sets = [round_corners(s, r['corner_radius'], r['corner_segments'])
                for s in sets]
    if abs(r['rotation']) > 1e-9:
        pivot = grid.centroid(uv)       # shared pivot keeps the pattern rigid
        sets = [grid.rotate_2d(s, r['rotation'], pivot) for s in sets]
    if abs(r['inset']) > 1e-9:
        # A loop too small for the inset keeps its size rather than vanishing.
        sets = [offset.offset_polygon(s, r['inset']) or s for s in sets]
    if r['array_count'] > 1 and r['array_axis'] == 'RADIAL':
        sets = [spun for s in sets
                for spun in grid.radial_sets(s, r['array_count'])]
    return sets


def world_sets(recipe):
    """The whole recipe: [(corners, direction), ...] in world space as plain
    tuples, one per prism, after the linear array and the mirror."""
    r = dict(DEFAULTS, **recipe)
    o, right, up, normal = r['basis']
    normal = tuple(normal)
    loops = [[tuple(o[i] + right[i] * u + up[i] * v for i in range(3))
              for u, v in s] for s in uv_sets(r)]
    if r['array_count'] > 1 and r['array_axis'] in AXES:
        axis = AXES[r['array_axis']]
        idx = 'XYZ'.index(r['array_axis'])
        coords = [c[idx] for loop in loops for c in loop]
        step = max(coords) - min(coords)     # copies sit edge to edge
        if step < 1e-6:
            step = r['array_step']
        loops = [[tuple(c[i] + axis[i] * step * k for i in range(3))
                  for c in loop]
                 for k in range(r['array_count']) for loop in loops]
    sets = [(loop, normal) for loop in loops]
    if r['mirror_axis']:
        idx = 'XYZ'.index(r['mirror_axis'])
        plane = r['mirror_origin'][idx]

        def flip(p, about):
            return tuple(2.0 * about - c if i == idx else c
                         for i, c in enumerate(p))

        sets += [([flip(c, plane) for c in loop], flip(d, 0.0))
                 for loop, d in sets]
    return sets


def prism_sets(recipe):
    """(sets, thickness) ready for a prism builder that centres its volume on the
    corners it is given. A one-sided cut is shifted so its whole `depth` lies on
    that side of the plane (plus a hair across it, so no cap is coplanar with the
    surface); centring it would sink only half the depth the user asked for."""
    r = dict(DEFAULTS, **recipe)
    sets = world_sets(r)
    if not r['side']:
        return sets, r['depth']
    shift, thickness = transform.sweep_prism_span(r['depth'])
    shift *= r['side']
    return ([([tuple(c[i] + d[i] * shift for i in range(3)) for c in loop], d)
             for loop, d in sets], thickness)


def resegment(recipe, sides):
    """The recipe with its outline regenerated for another side count (see
    `can_resegment`); unchanged when it can't be."""
    if sides == recipe['sides'] or not can_resegment(recipe):
        return recipe
    return dict(recipe, sides=sides, outline=shape_points(
        recipe['shape'], recipe['a'], recipe['b'], sides, recipe['sweep']))


def dumps(recipe):
    return json.dumps(recipe, separators=(',', ':'))


def loads(text):
    """Parse a stored recipe; None when the text is empty or not a recipe (a
    file written by something else must never break a panel draw)."""
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return None
    if not isinstance(data, dict) or 'outline' not in data or 'basis' not in data:
        return None
    return dict(DEFAULTS, **data)
