# Pure cable-settle physics, stdlib arithmetic only: a deterministic
# position-based (Jakobsen Verlet) relaxation of a particle chain under
# gravity, with pinned anchors, segment distance constraints and an injected
# collision callback -- the Cable tool's G "gravity" mode. Unlike the parabolic
# sag in core/transform.cable_points, the settled rope reacts to the scene: the
# operator wires `collide` to a nearest-surface query so the cable drapes over
# obstacles and rests on geometry. No bpy / mathutils and no time or
# randomness (fixed iteration counts), so the settle is unit-tested without
# Blender with synthetic colliders.
import math


def _dist(a, b):
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2
                     + (a[2] - b[2]) ** 2)


def chain_rest_lengths(points, slack=1.0):
    """Per-segment rest lengths for a particle chain: each segment's current
    (straight) length scaled by `slack`. slack 1.0 = taut; > 1.0 gives the
    rope extra length to droop with. Pure arithmetic."""
    s = max(0.0, float(slack))
    return [_dist(a, b) * s for a, b in zip(points[:-1], points[1:])]


def settle_chain(points, pinned=(), gravity=(0.0, 0.0, -1.0), strength=None,
                 slack=1.15, iterations=48, passes=4, damping=0.94,
                 collide=None, collide_every=2, contact=None):
    """Relax a particle chain into its hanging shape and return the settled
    points (tuples). `points` are the initial particles IN ORDER (build them by
    sub-dividing the anchor spans); `pinned` are indices held exactly fixed --
    pin at least both ends or the chain just falls. `gravity` is a direction
    (normalized here); `strength` is the per-iteration pull in metres, default
    0.3% of the rope's rest length (scale-free). `slack` scales the segment
    rest lengths (1.0 = taut, 1.15 = 15% extra rope). Each of the `iterations`
    steps applies inertia (damped Verlet) + gravity -- the step capped to half
    the shortest segment so a falling rope cannot overshoot geometry its own
    resolution can see -- then `passes` sweeps of distance-constraint
    projection; every `collide_every` iterations (and once at the end) free
    particles are passed through `collide(p) -> corrected point or None`, so
    the rope comes to rest on obstacles instead of passing through them (a
    nearest-surface collider ejects through the CLOSEST face, so keep
    `collide_every` low or a fast particle can cross a slab's midplane between
    passes and be pushed out the far side). `contact` (metres, a fraction of the
    collider's stand-off) also keeps the SEGMENTS out: two particles outside a
    corner still leave a chord through it, so spans that cut into the scene are
    split down to about that length and wrapped around it -- the result then has
    MORE points than the input. Deterministic: no time step, no randomness.
    Fewer than 2 points, or no free particles, come back unchanged."""
    cur = [tuple(p) for p in points]
    n = len(cur)
    pins = {i for i in pinned if -n <= i < n}
    pins = {i % n for i in pins}
    if n < 2 or len(pins) >= n or iterations <= 0:
        return cur

    rest = chain_rest_lengths(cur, slack)
    total = sum(rest)
    if total <= 0.0:
        return cur
    g_len = _dist(gravity, (0.0, 0.0, 0.0))
    if g_len <= 0.0:
        return cur
    if strength is None:
        strength = total * 0.003
    g = tuple(gravity[k] / g_len * strength for k in range(3))
    max_step = 0.5 * min((r for r in rest if r > 1e-12), default=total)

    prev = list(cur)
    wrap = contact is not None and contact > 0.0
    for it in range(int(iterations)):
        start = list(cur) if wrap else None
        # Inertia + gravity (pins never move), the step speed-capped.
        for i in range(n):
            if i in pins:
                continue
            px, py, pz = prev[i]
            x, y, z = cur[i]
            dx = (x - px) * damping + g[0]
            dy = (y - py) * damping + g[1]
            dz = (z - pz) * damping + g[2]
            step = math.sqrt(dx * dx + dy * dy + dz * dz)
            if step > max_step:
                k = max_step / step
                dx, dy, dz = dx * k, dy * k, dz * k
            prev[i] = cur[i]
            cur[i] = (x + dx, y + dy, z + dz)
        # Project the segment length constraints.
        _project_lengths(cur, pins, rest, passes, it % 2)
        # Push free particles out of the scene every few iterations.
        if collide is not None and (it % max(1, int(collide_every))) == 0:
            if wrap:
                _collide_spans(cur, pins, prev, collide, contact)
            _collide_free(cur, pins, prev, collide, start)
    if collide is not None:
        _collide_free(cur, pins, prev, collide)
        if wrap:
            cur = _wrap_contacts(cur, pins, rest, collide, contact, passes)
    return cur


def _project_lengths(cur, pins, rest, passes, first=0):
    """Sweep the segment distance constraints `passes` times, in place,
    in alternating directions so neither end of the rope is favoured."""
    order = range(len(cur) - 1)
    for i in range(max(1, int(passes))):
        for s in (order if (i + first) % 2 == 0 else reversed(order)):
            a, b = cur[s], cur[s + 1]
            d = _dist(a, b)
            if d <= 1e-12:
                continue
            diff = (d - rest[s]) / d
            a_pin, b_pin = s in pins, (s + 1) in pins
            if a_pin and b_pin:
                continue
            # Split the correction between the free ends.
            wa = 0.0 if a_pin else (1.0 if b_pin else 0.5)
            wb = 0.0 if b_pin else (1.0 if a_pin else 0.5)
            delta = tuple((b[k] - a[k]) * diff for k in range(3))
            if wa:
                cur[s] = tuple(a[k] + delta[k] * wa for k in range(3))
            if wb:
                cur[s + 1] = tuple(b[k] - delta[k] * wb for k in range(3))


# Wrapping: most pieces one segment is cut into per round, the relaxed rounds,
# the closing split-only rounds, and the steps of one relaxation.
_WRAP_PIECES = 12
_WRAP_RELAXED = 2
_WRAP_FINAL = 2
_WRAP_STEPS = 6


def _wrap_contacts(cur, pins, rest, collide, spacing, passes):
    """Bend the settled chain around what its segments cut through: split the
    offending segments, pull the rope back to length against the scene, repeat.
    The closing rounds only split, so the last word is the collider's."""
    # An anchor snapped exactly onto a corner sits closer than the stand-off;
    # leave the rope a short run to climb out of it instead of a sharp kink.
    # (One resting at the stand-off is corrected by rounding noise only.)
    buried = []
    for i in sorted(pins):
        fixed = collide(cur[i])
        if fixed is not None and _dist(fixed, cur[i]) > 0.1 * spacing:
            buried.append(cur[i])
    clear = 3.0 * spacing

    def push(p):
        if any(_dist(p, b) < clear for b in buried):
            return None
        return collide(p)

    for rnd in range(_WRAP_RELAXED + _WRAP_FINAL):
        cur, pins, rest, hit = _split_contacts(cur, pins, rest, push, spacing)
        if not hit:
            break
        if rnd < _WRAP_RELAXED:
            for _ in range(_WRAP_STEPS):
                _project_lengths(cur, pins, rest, passes)
                _collide_free(cur, pins, list(cur), push)
    return cur


def _collide_spans(cur, pins, prev, collide, spacing):
    """Push whole segments out while the rope is still falling, so a coarse
    chain cannot straddle an obstacle and sink through it. The deepest
    correction found inside a segment is shared by its two ends, the nearer one
    taking more. All segments are read before any point moves: moving them in
    turn would nudge the rope toward one end. Pushed points lose their velocity."""
    moves = {}
    for s in range(len(cur) - 1):
        a_free, b_free = s not in pins, (s + 1) not in pins
        a, b = cur[s], cur[s + 1]
        if not (a_free or b_free) or _dist(a, b) <= spacing:
            continue
        deepest = None
        for t in (0.25, 0.5, 0.75):
            p = tuple(a[k] + (b[k] - a[k]) * t for k in range(3))
            fixed = collide(p)
            if fixed is not None:
                depth = _dist(fixed, p)
                if deepest is None or depth > deepest[0] * (1.0 + 1e-6):
                    deepest = (depth, t, p, fixed)
        if deepest is None:
            continue
        _depth, t, p, fixed = deepest
        wa = (1.0 - t) if a_free else 0.0
        wb = t if b_free else 0.0
        w = wa * (1.0 - t) + wb * t
        for i, k_i in ((s, wa / w), (s + 1, wb / w)):
            if k_i:
                moves.setdefault(i, []).append(
                    tuple((fixed[k] - p[k]) * k_i for k in range(3)))
    for i, pushes in moves.items():
        cur[i] = tuple(cur[i][k] + sum(m[k] for m in pushes) / len(pushes)
                       for k in range(3))
        prev[i] = cur[i]


def _split_contacts(cur, pins, rest, collide, spacing):
    """Split every segment whose inside is pushed by `collide`, putting the new
    points where it pushes them. Returns (points, pins, rest lengths, any
    split?). Segments already about `spacing` long are left alone."""
    out, new_pins, new_rest = [cur[0]], {0} & pins, []
    hit = False
    for s in range(len(cur) - 1):
        a, b = cur[s], cur[s + 1]
        d = _dist(a, b)
        pieces, inner = 1, []
        if d > 1.5 * spacing:
            n = min(_WRAP_PIECES, int(math.ceil(d / spacing)))
            cut = False
            for i in range(1, n):
                t = i / n
                p = tuple(a[k] + (b[k] - a[k]) * t for k in range(3))
                fixed = collide(p)
                if fixed is not None:
                    # Resting contact is corrected by rounding noise only.
                    cut = cut or _dist(fixed, p) > 0.1 * spacing
                    p = tuple(fixed)
                inner.append(p)
            if cut:
                pieces, hit = n, True
        if pieces > 1:
            out.extend(inner)
        out.append(b)
        new_rest.extend([rest[s] / pieces] * pieces)
        if s + 1 in pins:
            new_pins.add(len(out) - 1)
    return out, new_pins, new_rest, hit


# How much of its sideways slip a touching point loses per collision pass.
_GRIP = 0.8


def _collide_free(cur, pins, prev, collide, start=None):
    """Apply the collision callback to every free particle; a corrected
    particle also loses its velocity (prev = cur) so it rests instead of
    jittering against the surface. With `start` (the positions before this step)
    it grips the surface too: without friction a rope lying over a box creeps
    until all its slack hangs on one side."""
    for i in range(len(cur)):
        if i in pins:
            continue
        p = cur[i]
        fixed = collide(p)
        if fixed is None:
            continue
        fixed = tuple(fixed)
        depth = _dist(fixed, p)
        if start is not None and depth > 1e-12:
            n = tuple((fixed[k] - p[k]) / depth for k in range(3))
            slip = tuple(fixed[k] - start[i][k] for k in range(3))
            out = sum(slip[k] * n[k] for k in range(3))
            fixed = tuple(fixed[k] - _GRIP * (slip[k] - out * n[k])
                          for k in range(3))
        cur[i] = prev[i] = fixed
