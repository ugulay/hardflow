# List the interface strings the source shows, to keep translations.py complete.
#
#   python tools/ui_strings.py            strings with no Turkish entry
#   python tools/ui_strings.py --unused   catalog entries nothing shows any more
#
# Reads the source with `ast`; needs no Blender. tests/test_core.py runs the same
# check. A string built at run time is found through its tr() template.
import ast
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLDERS = ("", "core", "operators", "ui", "gizmos")
SKIP = {"translations.py"}

# Key names, identifiers and marks that read the same in every language.
_NEUTRAL = set("ABCDEFGHJLMNOPRSTUVXYZ") | {
    "Hardflow", "HF Detail", "HF Output", "HARDFLOW_MT_pie", "SLICE", "JOIN",
    "FACE", "SQUARE", "CHECKMARK", "F1", "Esc", "Enter", "PgUp/Dn", "PgUp / PgDn",
    "Backspace", "Tab", "Sh+C", "Q W E R", "T Y U I", "Enter / Z", "S / Tab",
    "Ctrl+S", "Alt+Q", "Alt+X", "Ctrl+Shift+D", "Ctrl+Shift+X"}


def _text(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _strings(tree):
    """Every literal a user can read: labels, names, descriptions, enum items,
    menu tables, HUD chips and tr() templates."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            name = getattr(func, 'id', getattr(func, 'attr', ''))
            if name == 'tr' and node.args:
                yield _text(node.args[0])
                continue
            is_prop = name.endswith('Property')
            for kw in node.keywords:
                if kw.arg == 'text' or (is_prop and kw.arg in {'name',
                                                               'description'}):
                    yield _text(kw.value)
                    if isinstance(kw.value, ast.IfExp):
                        yield _text(kw.value.body)
                        yield _text(kw.value.orelse)
            if name in {'_draw', '_open'} and len(node.args) > 2:
                yield _text(node.args[2])
                yield _text(node.args[1]) if name == '_open' and not (
                    _text(node.args[1]) or "").startswith("HARDFLOW") else None
            if name == '_kv' and len(node.args) == 3:
                yield _text(node.args[1])
                yield _text(node.args[2])
            if name == '_section' or name == 'entry':
                for a in node.args:
                    t = _text(a)
                    if t and not t.isupper() and "_" not in t:
                        yield t
        elif isinstance(node, ast.ClassDef):
            described = False
            for stmt in node.body:
                if not isinstance(stmt, ast.Assign):
                    continue
                target = getattr(stmt.targets[0], 'id', '')
                if target in {'bl_label', 'bl_description', '_hud_title', '_title'}:
                    described |= target == 'bl_description'
                    yield _text(stmt.value)
        elif isinstance(node, ast.Tuple):
            items = [_text(e) for e in node.elts]
            # Enum item: (ID, name, description[, icon, number]).
            if (len(items) >= 3 and items[0] is not None
                    and items[1] is not None and items[2] is not None
                    and (items[0].isupper() or len(items) == 3)
                    and not items[2].isupper()):
                yield items[1]
                yield items[2]
            # (condition, text) pair, read through tr() in a loop.
            elif (len(items) == 2 and items[1] and items[1][:1].isupper()
                  and "_" not in items[1] and not items[1].isupper()
                  and isinstance(node.elts[0], (ast.Compare, ast.Attribute))):
                yield items[1]
            # Menu table row: (operator, label, icon, {...}).
            elif (len(items) >= 3 and items[0] is not None
                  and items[1] is not None and items[2] is not None
                  and items[2].isupper()):
                yield items[1]
            # Built-in cut preset: (ID, label, recipe call).
            elif (len(items) == 3 and items[0] and items[1]
                  and items[0].isupper() and isinstance(node.elts[2], ast.Call)
                  and "_" not in items[1] and " " in items[1]):
                yield items[1]
            # HUD chip or key row: (key, label[, on]).
            elif (len(items) in {2, 3} and items[0] and items[1]
                  and not items[0].startswith("HARDFLOW")
                  and "." not in items[0].strip(", .")
                  and not items[0].islower()
                  and "_" not in items[0] + items[1]):
                yield items[0]
                yield items[1]


def collect():
    """{string: first file it appears in}"""
    found = {}
    for folder in FOLDERS:
        path = os.path.join(ROOT, folder)
        for fname in sorted(os.listdir(path)):
            if not fname.endswith(".py") or fname in SKIP or (
                    folder == "core" and fname != "presets.py"):
                continue
            with open(os.path.join(path, fname), encoding="utf-8") as fh:
                tree = ast.parse(fh.read())
            for s in _strings(tree):
                if s and s not in _NEUTRAL and any(c.isalpha() for c in s):
                    found.setdefault(s, os.path.join(folder, fname))
    return found


def catalog():
    """The English -> Turkish table, read without importing bpy."""
    with open(os.path.join(ROOT, "translations.py"), encoding="utf-8") as fh:
        tree = ast.parse(fh.read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and node.targets[0].id == "_TR":
            return ast.literal_eval(node.value)
    raise SystemExit("translations.py has no _TR table")


if __name__ == "__main__":
    shown, known = collect(), catalog()
    if "--unused" in sys.argv:
        rows = sorted(set(known) - set(shown))
    else:
        rows = ["%s\t%r" % (f, s) for s, f in shown.items() if s not in known]
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(rows))
    print(len(rows), file=sys.stderr)
