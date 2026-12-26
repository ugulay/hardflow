# Lengths as the scene shows them: format a distance in the scene's own unit and
# read a typed one back ("5mm", "2.5cm", `5'3"`). Blender stores every length in
# its internal unit; `unit_settings.scale_length` metres make one of those.
#
# Pure: stdlib only. The scene settings come in as plain values (or any object
# with the three attributes), so this is tested without Blender.
import re

# unit id (bpy's unit_settings.length_unit) -> metres, suffix, decimals shown
UNITS = {
    'KILOMETERS': (1000.0, " km", 4),
    'METERS': (1.0, " m", 3),
    'CENTIMETERS': (0.01, " cm", 2),
    'MILLIMETERS': (0.001, " mm", 2),
    'MICROMETERS': (1e-6, " µm", 0),
    'MILES': (1609.344, " mi", 4),
    'FEET': (0.3048, "'", 3),
    'INCHES': (0.0254, '"', 3),
    'THOU': (0.0000254, " thou", 0),
}

# What may follow a typed number.
SUFFIXES = {
    'km': 1000.0, 'm': 1.0, 'cm': 0.01, 'mm': 0.001, 'um': 1e-6, 'µm': 1e-6,
    'mi': 1609.344, 'ft': 0.3048, "'": 0.3048, 'in': 0.0254, '"': 0.0254,
    'thou': 0.0000254, 'mil': 0.0000254,
}

_PART = re.compile(r"(\d+\.?\d*|\.\d+)\s*([a-zµ'\"]*)")


def display_unit(system, unit, metres):
    """The unit id to show `metres` in. An explicit scene unit wins; ADAPTIVE
    follows the size, as Blender's own fields do."""
    if unit in UNITS:
        return unit
    size = abs(metres)
    if system == 'IMPERIAL':
        return 'FEET' if size >= 0.3048 else 'INCHES'
    if size >= 1000.0:
        return 'KILOMETERS'
    if size >= 1.0:
        return 'METERS'
    return 'CENTIMETERS' if size >= 0.01 else 'MILLIMETERS'


def format_length(value, system='METRIC', unit='METERS', scale=1.0,
                  signed=False):
    """`value` (Blender units) as text in the scene's unit. A scene without a
    unit system shows the bare number."""
    sign = "+" if signed else ""
    if system == 'NONE':
        return ("%" + sign + ".3f") % value
    metres = value * scale
    factor, suffix, digits = UNITS[display_unit(system, unit, metres)]
    return ("%" + sign + ".*f%s") % (digits, metres / factor, suffix)


def parse_length(text, system='METRIC', unit='METERS', scale=1.0):
    """Typed text -> Blender units, or None while it is not a complete length.
    A number without a suffix is in the scene's unit (metres / feet when the
    scene's is adaptive). Several parts add up: 5'3"."""
    text = text.strip().lower()
    sign = 1.0
    if text[:1] in {'-', '+'}:
        sign = -1.0 if text[0] == '-' else 1.0
        text = text[1:]
    text = text.strip()
    if not text:
        return None
    if system == 'NONE':
        try:
            return sign * float(text)
        except ValueError:
            return None
    if unit in UNITS:
        bare = UNITS[unit][0]
    else:
        bare = 0.3048 if system == 'IMPERIAL' else 1.0
    total, end = 0.0, 0
    for m in _PART.finditer(text):
        if text[end:m.start()].strip():
            return None
        factor = SUFFIXES.get(m.group(2)) if m.group(2) else bare
        if factor is None:
            return None
        total += float(m.group(1)) * factor
        end = m.end()
    if end == 0 or text[end:].strip():
        return None
    return sign * total / (scale or 1.0)


def accepts(typed, char):
    """May `char` be appended to a number being typed? Digits always, one point
    per number, and a letter only after a number and only while it can still
    become a unit -- so the tools' letter shortcuts keep working otherwise."""
    if not char:
        return False
    if char.isdigit():
        return True
    tail = re.search(r"(\d*\.?\d*)([^\d.]*)$", typed)
    number, suffix = tail.group(1), tail.group(2)
    if char == '.':
        return bool(typed) and ('.' not in number or bool(suffix))
    if not number.strip('.'):
        return False
    return any(s.startswith((suffix + char).lower()) for s in SUFFIXES)
