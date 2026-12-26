# Pure freeform-surface math: turn a few section curves into a clean quad grid.
# Three constructions, all working on plain 3D poly-lines:
#   loft_grid     -- skin a surface through two or more sections
#   coons_patch   -- fill four curves that meet at their ends
#   birail_grid   -- sweep a profile between two rails
# Each returns a list of rows (lists of (x, y, z)) with equal lengths, which
# core/geometry.build_surface turns into a mesh. Meshes, not NURBS: the result is
# ordinary topology every other Hardflow tool can cut.
#
# Layer rule: stdlib only and dependency-free, so tests load it standalone.
import math


def _sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _unit(a):
    n = math.sqrt(_dot(a, a))
    return tuple(x / n for x in a) if n > 1e-12 else None


def _centroid(pts):
    return tuple(sum(p[i] for p in pts) / len(pts) for i in range(3))


def resample(points, spans, closed=False):
    """`points` re-sampled evenly by arc length into `spans` equal steps. Open:
    spans + 1 points, exact endpoints. Closed: `spans` points, seam not
    repeated. A zero-length input comes back as copies of its first point."""
    pts = [tuple(p) for p in points]
    if closed and math.dist(pts[0], pts[-1]) > 1e-9:
        pts.append(pts[0])
    cum = [0.0]
    for a, b in zip(pts, pts[1:]):
        cum.append(cum[-1] + math.dist(a, b))
    total = cum[-1]
    count = spans if closed else spans + 1
    if total <= 1e-12:
        return [pts[0]] * count
    out, k = [], 0
    for i in range(count):
        d = total * i / spans
        while k < len(cum) - 2 and cum[k + 1] < d:
            k += 1
        seg = cum[k + 1] - cum[k]
        t = (d - cum[k]) / seg if seg > 1e-12 else 0.0
        t = max(0.0, min(1.0, t))
        out.append(tuple(a + (b - a) * t for a, b in zip(pts[k], pts[k + 1])))
    if not closed:
        out[-1] = pts[-1]
    return out


def order_sections(sections):
    """Indices of the sections in lofting order: a nearest-neighbour walk over
    their centres, from one end of the farthest-apart pair. Selection order in
    Blender is arbitrary, so it can't be trusted for this."""
    n = len(sections)
    if n < 3:
        return list(range(n))
    c = [_centroid(s) for s in sections]
    start = max(((i, j) for i in range(n) for j in range(i + 1, n)),
                key=lambda ij: math.dist(c[ij[0]], c[ij[1]]))[0]
    order, left = [start], set(range(n)) - {start}
    while left:
        nxt = min(left, key=lambda j: (math.dist(c[order[-1]], c[j]), j))
        order.append(nxt)
        left.remove(nxt)
    return order


def align_open(prev, cur):
    """`cur`, reversed when that brings its ends closer to `prev`'s -- curves
    drawn in opposite directions would otherwise loft into a bow-tie."""
    same = math.dist(prev[0], cur[0]) + math.dist(prev[-1], cur[-1])
    swapped = math.dist(prev[0], cur[-1]) + math.dist(prev[-1], cur[0])
    return list(reversed(cur)) if swapped < same else list(cur)


def align_closed(prev, cur):
    """`cur` (same count as `prev`) with the start point and direction that
    twist the least against `prev`. Compared about each ring's own centre, so
    rings of different size or offset still line up."""
    cp, cc = _centroid(prev), _centroid(cur)
    a = [_sub(p, cp) for p in prev]
    n = len(cur)
    best, best_cost = list(cur), math.inf
    for ring in (list(cur), list(reversed(cur))):
        b = [_sub(p, cc) for p in ring]
        for shift in range(n):
            cost = 0.0
            for i in range(n):
                q = b[(i + shift) % n]
                cost += sum((x - y) ** 2 for x, y in zip(a[i], q))
                if cost >= best_cost:
                    break
            if cost < best_cost - 1e-12:
                best, best_cost = ring[shift:] + ring[:shift], cost
    return best


def _blend(p0, p1, p2, p3, t):
    """Uniform Catmull-Rom between p1 and p2."""
    t2, t3 = t * t, t * t * t
    return tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t2
                        + (3 * b - a - 3 * c + d) * t3)
                 for a, b, c, d in zip(p0, p1, p2, p3))


def loft_grid(sections, spans=24, steps=6, smooth=True, closed=False):
    """Skin through two or more sections. Every section is re-sampled to `spans`
    segments and matched to the previous one; `steps` rows are laid between
    neighbours, along a spline through all of them (`smooth`) or straight.
    `closed`: the sections are rings, so the grid wraps around. None when there
    are fewer than two usable sections."""
    if len(sections) < 2 or any(len(s) < 2 for s in sections):
        return None
    spans, steps = max(3 if closed else 1, int(spans)), max(1, int(steps))
    rows = []
    for s in sections:
        row = resample(s, spans, closed)
        if rows:
            row = (align_closed if closed else align_open)(rows[-1], row)
        rows.append(row)
    n = len(rows)
    out = []
    for k in range(n - 1):
        a, b = rows[k], rows[k + 1]
        # Mirror the end sections outwards so the spline leaves them naturally.
        for s in range(steps):
            t = s / steps
            if smooth and n > 2:
                row = []
                for i, (p, q) in enumerate(zip(a, b)):
                    before = (rows[k - 1][i] if k > 0 else
                              tuple(2 * x - y for x, y in zip(p, q)))
                    after = (rows[k + 2][i] if k + 2 < n else
                             tuple(2 * y - x for x, y in zip(p, q)))
                    row.append(_blend(before, p, q, after, t))
            else:
                row = [tuple(x + (y - x) * t for x, y in zip(p, q))
                       for p, q in zip(a, b)]
            out.append(row)
    out.append(rows[-1])
    return out


def boundary_loop(curves, tol):
    """Arrange four open curves into the sides of a patch: (c0, c1, d0, d1) with
    c0 / c1 running the same way and d0 / d1 joining their starts / ends. None
    when they don't form one closed loop within `tol`."""
    if len(curves) != 4 or any(len(c) < 2 for c in curves):
        return None
    c0 = list(curves[0])
    rest = [list(c) for c in curves[1:]]

    def take(point):
        """Remove and return the curve starting at `point` (flipped if needed)."""
        ends = [(math.dist(c[e], point), i, e)
                for i, c in enumerate(rest) for e in (0, -1)]
        d, i, e = min(ends)
        if d > tol:
            return None
        c = rest.pop(i)
        return c if e == 0 else c[::-1]

    d1 = take(c0[-1])
    c1 = take(d1[-1]) if d1 else None        # runs back, end -> start
    d0 = take(c1[-1]) if c1 else None
    if not d0 or math.dist(d0[-1], c0[0]) > tol:
        return None
    return c0, c1[::-1], d0[::-1], d1


def coons_patch(c0, c1, d0, d1, spans_u=24, spans_v=24):
    """Bilinearly blended Coons patch: the smooth sheet spanning four boundary
    curves, which it passes through exactly. c0 / c1 are the v = 0 / 1 sides, d0
    / d1 the u = 0 / 1 sides (see `boundary_loop`)."""
    a, b = resample(c0, spans_u), resample(c1, spans_u)
    c, d = resample(d0, spans_v), resample(d1, spans_v)
    p00, p10, p01, p11 = a[0], a[-1], b[0], b[-1]
    rows = []
    for j in range(spans_v + 1):
        v = j / spans_v
        row = []
        for i in range(spans_u + 1):
            u = i / spans_u
            row.append(tuple(
                (1 - v) * a[i][k] + v * b[i][k]
                + (1 - u) * c[j][k] + u * d[j][k]
                - ((1 - u) * (1 - v) * p00[k] + u * (1 - v) * p10[k]
                   + (1 - u) * v * p01[k] + u * v * p11[k])
                for k in range(3)))
        rows.append(row)
    return rows


def _rail_frame(a, b, tangent):
    """Orthonormal (across, along, up) at a station between the rails, or None
    when the rails touch or run along the chord."""
    x = _unit(_sub(b, a))
    if x is None:
        return None
    y = _unit(_sub(tangent, tuple(_dot(tangent, x) * c for c in x)))
    if y is None:
        return None
    return x, y, _cross(x, y)


def birail_grid(profile, rail_a, rail_b, spans=24, steps=24):
    """Sweep `profile` along two rails: it stays attached to both, scaling with
    the distance between them and turning with their direction. Rails and
    profile may be drawn in any direction. Returns None when the profile's ends
    coincide or the rails give no usable frame at the start."""
    spans, steps = max(1, int(spans)), max(1, int(steps))
    prof = resample(profile, spans)
    ra = resample(rail_a, steps)
    rb = align_open(ra, resample(rail_b, steps))
    # Start at the end where the profile was drawn.
    mid = _centroid([prof[0], prof[-1]])
    if (math.dist(mid, _centroid([ra[-1], rb[-1]]))
            < math.dist(mid, _centroid([ra[0], rb[0]]))):
        ra.reverse()
        rb.reverse()
    if (math.dist(prof[0], rb[0]) + math.dist(prof[-1], ra[0])
            < math.dist(prof[0], ra[0]) + math.dist(prof[-1], rb[0])):
        prof.reverse()
    chord = math.dist(prof[0], prof[-1])
    if chord <= 1e-9:
        return None

    def frame_at(j):
        lo, hi = max(0, j - 1), min(steps, j + 1)
        return _rail_frame(ra[j], rb[j], tuple(
            (ra[hi][k] - ra[lo][k]) + (rb[hi][k] - rb[lo][k])
            for k in range(3)))

    first = frame_at(0)
    if first is None:
        return None
    # The profile's own chord stands in for the rail chord, so a profile that
    # doesn't quite touch the rails is still carried onto them.
    own = _rail_frame(prof[0], prof[-1], first[1])
    if own is None:
        return None
    local = [tuple(_dot(_sub(p, prof[0]), axis) / chord for axis in own)
             for p in prof]
    rows, frame = [], first
    for j in range(steps + 1):
        frame = frame_at(j) or frame     # rails meeting: keep the last frame
        size = math.dist(ra[j], rb[j])
        rows.append([tuple(ra[j][k] + size * sum(c * axis[k]
                                                 for c, axis in zip(q, frame))
                           for k in range(3)) for q in local])
    return rows
