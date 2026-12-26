# Cut presets: a cut recipe (core.cutshape) without its place in the world --
# shape, size, depth, corners, array -- ready to be stamped on any surface.
# Lengths are metres. depth 0 = pierce the target.
#
# Pure: stdlib + pure siblings, no bpy. operators/presets.py keeps the user's own
# presets in a file.
import json

from . import cutshape

# What a saved preset keeps. The basis, the anchors on it and the mirror plane
# belong to the place it was cut, not to the cut.
KEYS = ('shape', 'a', 'b', 'outline', 'sides', 'sweep', 'scale',
        'corner_radius', 'corner_segments', 'rotation', 'inset', 'vent_ratio',
        'array_count', 'array_axis', 'array_step', 'depth', 'chamfer')

_LENGTHS = ('corner_radius', 'inset', 'array_step', 'depth')


def _round(diameter, depth=0.0):
    r = diameter * 0.5
    return {'shape': 'CIRCLE', 'a': (0.0, 0.0), 'b': (r, 0.0),
            'sides': cutshape.CIRCLE_SEGMENTS, 'depth': depth}


def _rect(shape, width, height, depth=0.0, **extra):
    return dict({'shape': shape, 'a': (-width / 2, -height / 2),
                 'b': (width / 2, height / 2), 'depth': depth}, **extra)


def _hexagon(across_flats, depth):
    # ngon_points puts a corner on `b`: circumradius = flats / sqrt(3).
    return {'shape': 'NGON', 'a': (0.0, 0.0), 'b': (across_flats / 3 ** 0.5, 0.0),
            'sides': 6, 'depth': depth}


# (id, label, recipe). Screw holes are ISO 273 medium-fit clearance diameters.
BUILTIN = (
    ('M3', "M3 Screw Hole", _round(0.0034)),
    ('M4', "M4 Screw Hole", _round(0.0045)),
    ('M5', "M5 Screw Hole", _round(0.0055)),
    ('M6', "M6 Screw Hole", _round(0.0066)),
    ('M8', "M8 Screw Hole", _round(0.009)),
    ('NUT_M6', "M6 Nut Pocket", _hexagon(0.0102, 0.0055)),
    ('SLOT_30', "Slot 30 x 8 mm", _rect('SLOT', 0.030, 0.008, sides=8)),
    ('POCKET_40', "Rounded Pocket 40 x 20 mm",
     _rect('BOX', 0.040, 0.020, 0.005, corner_radius=0.003)),
    ('POCKET_BEVEL', "Bevelled Pocket 40 x 20 mm",
     _rect('BOX', 0.040, 0.020, 0.005, chamfer=True)),
    ('VENT_60', "Vent 60 x 40 mm",
     _rect('VENT', 0.060, 0.040, sides=6, vent_ratio=0.5)),
)


def build(preset):
    """A full recipe (centred on the plane's origin, no basis yet) from a preset
    dict, or None when it describes no closed outline."""
    r = dict(cutshape.DEFAULTS)
    r.update({k: v for k, v in preset.items() if k in KEYS})
    if not r.get('outline'):
        if not r['a'] or not r['b']:
            return None
        r['outline'] = cutshape.shape_points(r['shape'], r['a'], r['b'],
                                             r['sides'], r['sweep'])
    r['outline'] = [tuple(p) for p in r['outline']]
    return r if len(r['outline']) >= 3 else None


def scaled(recipe, factor):
    """The recipe with every length multiplied by `factor`."""
    def pt(p):
        return None if p is None else (p[0] * factor, p[1] * factor)
    out = dict(recipe, a=pt(recipe['a']), b=pt(recipe['b']),
               outline=[pt(p) for p in recipe['outline']])
    for key in _LENGTHS:
        out[key] = recipe[key] * factor
    return out


def from_recipe(recipe, scale=1.0):
    """A preset from a placed cut: centred, in metres (`scale` = metres per
    Blender unit), without anything that says where it was."""
    us = [p[0] for p in recipe['outline']]
    vs = [p[1] for p in recipe['outline']]
    cu, cv = (max(us) + min(us)) / 2, (max(vs) + min(vs)) / 2

    def shift(p):
        return None if p is None else (p[0] - cu, p[1] - cv)
    r = dict(cutshape.DEFAULTS, **recipe)
    r.update(a=shift(r['a']), b=shift(r['b']),
             outline=[shift(p) for p in r['outline']])
    return {k: v for k, v in scaled(r, scale).items() if k in KEYS}


def dumps(presets):
    """{name: preset} -> file text."""
    return json.dumps({'version': 1, 'presets': presets}, indent=1)


def loads(text):
    """File text -> {name: preset}, dropping entries that build nothing. A
    damaged file reads as empty instead of breaking the menu."""
    try:
        items = json.loads(text)['presets'].items()
    except (TypeError, ValueError, KeyError, AttributeError):
        return {}
    out = {}
    for name, preset in items:
        try:
            if isinstance(preset, dict) and build(preset) is not None:
                out[str(name)] = preset
        except (TypeError, ValueError, IndexError, KeyError):
            continue
    return out
