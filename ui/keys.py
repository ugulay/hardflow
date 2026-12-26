# Every modal tool's keys, once: the F1 list in the viewport and the panel's Help
# section both read these tables. Keep DRAW_KEYS in step with
# HARDFLOW_OT_draw._modal and README.md's "Drawing shortcuts" table.

# ((section, icon, ((key, what it does), ...)), ...)
DRAW_KEYS = (
    ("Draw", 'MOD_BOOLEAN', (
        ("LMB drag", "Draw the shape in one gesture"),
        ("LMB click x2", "Corner, then corner"),
        ("Q W E R", "Box, circle, polygon, n-gon"),
        ("T Y U I", "Slot, star, arc, vent"),
        ("Tab", "Next operation (Shift = previous)"),
        ("Type a number", "Exact size, with a unit if you like: 5mm"),
        ("[ ] / Shift+Wheel", "Sides, arc sweep or vent slats"),
        ("Enter / Z", "Close the polygon"),
        ("Backspace", "Undo the last point"),
        ("G", "Repeat the previous shape"),
    )),
    ("Depth", 'EMPTY_SINGLE_ARROW', (
        ("Move, then click", "Set the depth"),
        ("Click at once / T", "Cut all the way through"),
        ("Type a number", "Exact depth"),
        ("R", "Last depth again"),
        ("PgUp / PgDn", "Step the depth (Shift = fine)"),
        ("Backspace", "Back to the shape"),
    )),
    ("Plane and snapping", 'SNAP_GRID', (
        ("Left / Right", "Drawing plane"),
        ("Shift+Left / Right", "Rotate the grid"),
        ("X", "Grid snap"),
        ("V", "Vertex and edge snap"),
        ("Ctrl (held)", "Force grid snap"),
        ("Shift (held)", "Lock to angle steps"),
        ("Ctrl+Wheel", "Grid density"),
        ("H", "Set or clear the grid origin"),
    )),
    ("Change the shape", 'MOD_ARRAY', (
        ("- / =", "Inset the outline"),
        (", / .", "Rotate in the plane"),
        ("A", "Array count"),
        ("D", "Array axis (X, Y, Z, radial)"),
        ("M", "Mirror axis"),
        ("B", "Bevel the cut edge"),
        ("C", "Bevelled cutter"),
        ("O", "Straight or perspective cut"),
    )),
    ("Result", 'CHECKMARK', (
        ("N", "Live or permanent cut"),
        ("J", "Preview the boolean"),
        ("Ctrl+S", "Save these settings as defaults"),
        ("Esc", "Cancel"),
    )),
)

_DRAG_TAIL = (
    ("Type a number", "Exact value, with a unit if you like: 5mm"),
    ("X", "Grid snap"),
    ("Click / Enter", "Apply"),
    ("Esc", "Cancel"),
)

PUSH_PULL_KEYS = (("Push/Pull", 'EMPTY_SINGLE_ARROW', (
    ("Click a face", "Pick it, then move the mouse"),
    ("C", "Keep the starting face (copy)"),
    ("D", "Cut inward as a clean boolean"),
    ("R", "Last distance again"),
) + _DRAG_TAIL),)

OFFSET_KEYS = (("Offset", 'MOD_SOLIDIFY', (
    ("Click a face", "Pick it, then move the mouse"),
    ("E", "Go on to push or pull the inner face"),
    ("R", "Last thickness again"),
) + _DRAG_TAIL),)

EDGE_BEVEL_KEYS = (("Edge Bevel", 'MOD_BEVEL', (
    ("Click an edge", "Pick it, then move the mouse"),
    ("[ ]", "Segments"),
    ("L", "Whole edge loop"),
    ("S", "Smart bevel: adds support loops"),
    ("- / =", "How tightly the support loops sit"),
    ("R", "Last width again"),
) + _DRAG_TAIL),)

LOOP_CUT_KEYS = (("Loop Cut", 'MOD_MULTIRES', (
    ("Click an edge", "Insert the loop across it"),
    ("Mouse", "Slide a single loop"),
    ("[ ] / Type a number", "Number of loops"),
    ("Click / Enter", "Apply"),
    ("Esc", "Cancel"),
)),)

CURVE_KEYS = (("Curve", 'MOD_SCREW', (
    ("LMB click", "Place a point"),
    ("LMB drag", "Draw freehand"),
    ("Wheel", "Radius"),
    ("Ctrl+Wheel", "Clearance from the surface"),
    ("Shift+Wheel", "Cable sag or slack"),
    ("V", "Vertex and edge snap"),
    ("S / Tab", "Surface snap"),
    ("X", "Grid snap"),
    ("F", "Follow the surface"),
    ("C", "Smooth path"),
    ("P", "Next cross-section"),
    ("G", "Hang the cable with gravity"),
    ("Backspace", "Undo the last point"),
    ("Enter", "Create"),
    ("Esc", "Cancel"),
)),)
