# CLAUDE.md — Hardflow

This file exists so that Claude Code approaches the project with the right
context in every session.

## Output & token discipline (top rule)

Work **token-frugally** — this is the owner's most important rule and it applies
to Claude and every subagent equally:

- Keep chat output minimal: answer the question, no preamble/postamble, no
  restating the plan back. Report outcomes plainly.
- **Never dump file contents** into chat — return the conclusion plus a
  `path:line` reference.
- Avoid unnecessary tool calls. Prefer one targeted `Grep`/`Read` over a broad
  sweep; batch independent calls into one message; don't re-read a file you just
  edited to "verify".
- Delegate a broad multi-file search to a subagent and keep only its conclusion,
  not the intermediate file dumps.

## Agent roster (`.claude/agents/`)

Specialist subagents, each carrying these same rules (token discipline +
one-directional architecture + pure-core/thin-operator/tests). Dispatch by
domain:

| Agent | Owns |
|-------|------|
| `math-professor` | Pure geometry/numerics in `core/` — raycast, grid/snap, offset, Smart Bevel loops, parallax POM, Verlet physics, path splines, topology predicates |
| `computer-science` | Algorithms, complexity, architecture — Command journal/undo, preview-cache culling, modifier sorting, packing, idempotency; guards the layer rule |
| `render-engineer` | Shading/PBR/GPU — decal node graphs, POM/height/bump wiring, `ui/draw.py` overlay, bake, atlas/chroma-key |
| `blender-engineer` | bpy glue — modal lifecycle, gizmos/tools registration, Scene/Image props, version-safe API, headless tests |
| `3d-artist` | Modeler's UX/feel + competitive edge vs the paid incumbents |
| `concept-artist` | Visual identity/promo — icons, promo renders, listing/social imagery |

## What the project is

Hardflow is an **open-source (GPLv3) hard-surface boolean modeling** toolkit for
Blender 4.2+. The goal: cover the whole hard-surface modeling loop —
draw-to-cut booleans, precise snapping, decals, kitbash assets, and direct
modeling — in one free add-on. **Every roadmap feature is now
implemented** (through v1.15 — v1.14 is the **Super Modeling Mode** and v1.15 is
the **Polish & Performance** pass, both described below) — the core
boolean/snap/cutter workflows; the full decal
subsystem (placement, PBR material, bake, image library, trim sheets, atlasing,
plus v1.7 create/match/retrim/conform + editable library); the asset/kitbash
system (INSERT placement, boolean INSERTs, .blend library, conform, asset-browser
mark, plus v1.8 auto-scale, insert-grid snap, material INSERTs, asset-pack export,
solver fallbacks); the mesh helpers (boolean-from-selection, edge weights,
display toggles, material helpers, recalc-normals — the bevel/mirror/array/
radial/symmetrize/sharpen/dice/clean modifier set and the step/taper/knurl
greeble were removed in v1.13); live placement preview; the direct-modeling
tools (Push/Pull, Offset, construction grid, cable);
**Edit Mode** for draw/Push-Pull/Offset/snap (v1.3); the
**in-draw operations** (knife, inset, array, mirror, bevel-on-cut, in-plane
rotation, stamp/repeat, live grid + depth — v1.4/v1.6); square/rect pipe
profiles + loft (v1.6); the v1.10 **viewport gizmos**; and the v1.11
**direct-modeling depth** — Polyline Trim parity (Join, Project/Fixed, Manifold
solver, double-click), Push/Pull copy/repeat/inference, the Offset recess/panel
chain, Object-Mode **Edge Bevel + Loop Cut**, and picking **through generative
modifiers**, all on the shared `operators/face_tool._FaceDragModal` base; and the
**v1.12 / trailing-v1.9** completions — **loop-cut slide**, **in-plane
offset-thickness inference**, draw-tool **Ctrl+Click set-main-edge** + **`H`
movable grid origin**, and a view-accurate **`knife_project`** KNIFE path (with the
footprint knife as the fallback); and the **v1.13 build/boolean expansion** —
the Greeble + Modifier tool sets removed (Pipe/Cable kept), new **build
primitives** (Cylinder/Cone/Sphere/Tube), new **boolean draw shapes**
(Slot/Star/Arc) with Union/Intersect/Join/Knife surfaced in the panel, a
**Sweep / Follow-Me** tool (L/U/T/I/box cross-sections on the shared
`pipe._CurveDraw` base), and a **live boolean preview** (`J`) plus N-panel
**Cutter Options**; and the **v1.15 Polish & Performance** pass — topology-safe
Smart Bevel (non-quad support loops + a `flank_can_support` safety barrier), a
framed "premium" HUD with translucent viewport guide lines, and a high-poly live
boolean preview that culls non-intersecting targets and gates idle re-evaluation
through the new pure `core/preview_cache`; and the **v1.16 Trim Sheet UV editor** —
an interactive viewport tool (`operators/trim_editor.py`) that carves a trim sheet
into free, unequal named UV rectangles (draw / resize-by-handle / move / guillotine
split), stored on the Image datablock (`bpy.types.Image.hardflow_trim`), which a
decal then borrows via `place_decal`'s new `region_index` (all rect math pure in
`core/atlas.py`); and the **v1.18 Heightmap decals** — an image decal can carry a
**dedicated grayscale height map** (`decal_height_image`) that drives depth
independently of the albedo, feeding both the POM UV shift and a new normal-relief
**Bump** (`decal_bump_strength`, `_wire_height_bump`); an **Invert Height** toggle
flips the polarity (pinned in the pure `core/parallax.surface_depth`), with a
`HARDFLOW_OT_load_height_map` loader + an N-panel "Depth (Image Decals)" section;
and the **v1.20 Competitive Edge** — radial (bolt-circle) in-draw array, the
**VENT/grill** draw shape, and **Panel Lines** from selected edges (groove /
weld bead), described below; and the **v1.21 Curves upgrade** — freehand
click-or-stroke drawing + `C` Smooth Path splines (pure `core/path.py`), the
cable's `G` **gravity settle** with scene collision (pure `core/physics.py`),
**CUSTOM profiles** (mesh outline or curve bevel-object) and the
**Detail Along Path** operator, described below.
Code is syntax-verified with pure +
headless tests (210 pure + 218 headless, including a real Cycles cage bake, run live against a standalone `bpy`
build); the new bpy paths are also live-verified in Blender 5.3.1, and full GUI
verification of the modal interactions is tracked in `tests/manual_checklist.md`.
Roadmap: `ROADMAP.md`.

**Super Modeling Mode.** Two layers remain of it. HardFlow Mode itself (the third) was
merged into the Draw tool: `operators/hardflow_mode.py` is gone and Ctrl+Shift+X starts
`mesh.hardflow_draw` with POLY + KNIFE. (1) The **per-modal atomic macro** —
`core/command.py` + `operators/base.py` give every tool session a Command journal
that commits as one Blender undo step: **adopted** in the `_FaceDragModal` tools
(Push/Pull, Offset, Edge Bevel, Loop Cut — live preview via
`MeshSnapshotCommand`) and in `draw_cut._apply_destructive` (cutter chains are an
all-or-nothing `boolean_chain` MacroCommand); (2) **Smart Topology** —
`core/bevel.py` + `geometry.smart_bevel_edges` / `dissolve_boolean_ngons` add
support loops and clean boolean n-gons (Smart Bevel's holding-loop placement is
now **validated** against a live Catmull-Clark Subdivision pass — Blender 5.1.2,
headless, cross-section circle fit — the loop pins the flanking flat near the
bevel and the subdivided fillet stays crisp at radius ≈ the bevel width; the `S`
toggle is the opt-in). Design + status: `docs/hardflow_mode_plan.md`,
`docs/command_refactor.md`.

**Interface pass (v1.24).** One drawing tool, explained as it runs. (1) **Depth
step**: `draw_cut._finish_shape` freezes the outline (`_frozen` recipe) and
`_modal_depth` reads the depth from the mouse (pure `transform.drag_depth`; pref
`depth_by_mouse`); a click without moving pierces. (2) **Cuts panel**
(`HARDFLOW_PT_cuts`) edits live cutters in place via `cut_params.cuts_of`;
`ui/widgets.live_toggle` is the Live / Permanent switch over `non_destructive`. (3)
**Presets**: pure `core/presets.py` recipes, stamped by the Draw tool's `preset`
property. (4) **HUD rule**: one status line of values, 4-6 chips, and every key in
`ui/keys.py`, shown with F1. (5) **Units**: format with `ui.draw.length`, read typed
text with `ui.draw.parse_length`; never write a hardcoded "m". (6) **Translations**:
every new string needs a Turkish entry; `python tools/ui_strings.py` lists the missing
ones and a pure test fails on them. Text drawn by code goes through `tr()`.

**Polish & Performance (v1.15).** Three quality upgrades, all keeping the
one-directional (ui/ops → core) rule with the new decision logic in the pure
core: (1) **Smart Bevel topology safety** — `geometry._flank_support_loop` now
supports non-quad flanks (n-gon boolean off-cuts), `core/bevel.flank_can_support`
is a safety barrier that skips flanks too small to hold a loop instead of
collapsing them, and `core/bevel.safe_support_fraction` clamps every split;
`smart_bevel_edges` reports a `skipped` count surfaced live in the Edge Bevel
HUD. (2) **Premium HUD + viewport guides** — `ui/draw.py` `draw_hud` renders a
framed panel with an accent header (`title`/`accent`) plus new translucent GPU
helpers (`draw_guide_line`/`draw_dashed_line`/`draw_snap_ring`/
`draw_mirror_plane`/`draw_rect_outline`/`fade_color`); the Draw tool
draws dashed per-plane axis guides + a ring snap marker. (3) **High-poly live
preview** — the new pure `core/preview_cache.py` (distance gate + AABB math)
drives `draw_cut._sync_live_boolean` to preview only targets whose world box
overlaps the cutter cage and to skip idle-frame re-evaluation; cap is the new
`live_preview_max_verts` preference.

**Pro-Pipeline Parity (v1.17).** A BoxCutter/HardOps-parity pass closing the
non-destructive-stack, shading, cutter-management, snapping and cut→decal gaps,
all keeping the one-directional rule (new decision logic in pure core): (1)
**Smart modifier sorting** — pure `core/modifiers.py` (`sorted_order`/
`reorder_moves`/`is_sorted`: Booleans on top, Bevel below, Weighted Normal /
Triangulate at the bottom, Mirror above/below the booleans by a toggle; stable
so re-runs are idempotent) applied by `operators/hardops.sort_modifier_stack`
(`HARDFLOW_OT_sort_modifiers`), auto-run after Smart Sharpen + non-destructive
Cut (pref `sort_modifiers_after_cut`). (2) **Boolean shading fix** —
`core/boolean.capture_normal_source` snapshots a target's clean pre-cut normals
into a hidden helper, `add_normal_transfer` binds a NEAREST_POLYNOR Data
Transfer that reflects them onto the n-gons a cut leaves; wired into destructive
Cut behind `fix_shading_after_cut`, plus the standalone `HARDFLOW_OT_fix_shading`
(smooth-by-angle + Weighted Normal). (3) **Native Smooth by Angle** —
`operators/hardops.ensure_smooth_by_angle` adds the modern GN modifier on 4.1+
(the removed `use_auto_smooth` path was a silent no-op on 4.2+), legacy flag
below. (4) **Bevel hierarchy** — Smart Sharpen's optional second angle-limited
`HF_MicroBevel` for boolean-cut corners (main weight bevel keeps the big round).
(5) **Cutter management** — `core.geometry.extract_faces` +
`HARDFLOW_OT_extract_cutter` (selected faces → standalone solidified cutter) and
`HARDFLOW_OT_cutter_scroll` (modal wheel/arrow scroll through an object's stashed
HF_Bool cutters, reveal-one-at-a-time). (6) **Incremental snapping** — draw tool
Ctrl = momentary force-grid snap (`_snap_screen(force_grid=)`), Shift+PgUp/Dn =
fine 1/10-cell depth. (7) **Cut-to-Trim bridge** (the differentiator) — after a
boolean, `draw_cut._auto_trim` routes a cyclic pipe / recessed panel line along
the drawn boundary (the footprint IS the boundary, so it always matches),
draped onto the ACTIVE target via `snapping.drape_path`, into a "Hardflow Trim"
collection; pure `core/transform.dedup_ring` cleans the ring, `build_pipe` gains
a `closed` cyclic option; prefs `auto_trim_after_cut`/`auto_trim_radius`/
`auto_trim_lift`. (Note: Areas already shipped — fast-preview→exact-commit
solver handoff, in-RAM bmesh preview, Ctrl+Wheel live grid density, and the
pre-click SURFACE face-aligned grid — were verified present, not rebuilt.)

**UX/UI Overhaul.** A four-phase pass (each its own commit) taking the interface
to parity with the code, keeping the one-directional rule: (P0) **unify the
premium viewport overlay** — the framed HUD header, bottom shortcut bar,
alignment guides and ring snap marker were wired into only Draw Cut + HardFlow
Mode; now every modal tool has them, mostly via the shared bases
(`face_tool._FaceDragModal` gains `_hud_title` + a `_shortcut_chips`/`_tool_chips`
hook + an inference snap marker; `pipe._CurveDraw` gains the title + guides + bar;
the new pure `ui/draw.draw_snap_marker` is the one shared snap hint). (P1) **group
the settings** — `preferences.draw` is seven foldable, icon-headed boxed sections
(the ~60-prop wall, via `_section` + `ui_show_*` collapse bools; heavy sections
start folded), and the N-panel snap sub-panel is boxed groups + a Grid/Vertex/
Surface toggle row. (P2) **onboarding** — a dismissible **Quick Start** card
(`show_quickstart` pref) + a **Help & Shortcuts** cheat-sheet sub-panel. (P3)
**collapsible tool sections** — Build/Edit/Curves/Display are foldable
`bl_parent_id` sub-panels (Boolean stays the always-visible hero). GUI verification
tracked in `tests/manual_checklist.md` (Module 2 + the P0–P3 items).

**UX Tracks 1–4.** A follow-up pass (each its own commit) closing the remaining
native-feel gaps, still one-directional: (T1) **native-feel HUD** — `ui/draw.py`
multiplies every HUD / shortcut-bar / snap-marker size by
`preferences.system.ui_scale` (constant physical size on hiDPI) and pulls
background/text/border from the active theme (`_theme_hud_colors`/
`_theme_bar_colors`, hardcoded palette kept as the headless fallback; active-key
glyph via `_contrast_text`); new `draw_cursor_label` shows the live size/distance
in a pill **at the cursor** (Draw Cut + the shared `face_tool._cursor_label` hook →
Push/Pull distance, Offset thickness/depth); `draw_shortcut_bar` gains an `accent`
arg the tools pass. (T2) **status bar + F9 redo** — every modal tool writes a
native `workspace.status_text_set` hint on invoke and clears it on cleanup (shared
`face_tool._set_status` covers the four face-drag tools; Draw Cut, Pipe/Cable/Sweep
add their own); **Push/Pull + Offset gain real bpy properties +
`execute()` + a redo `draw()`** so "Adjust Last Operation" (F9) re-applies
non-modally and the tools are scriptable (`EXEC_DEFAULT`) — the interactive
`invoke()` modal path is unchanged. (T3) **panel** — a persistent
`Scene.hardflow_draw_mode` EnumProperty (registered by `ui/panel.register()`) drives
a **Mode dropdown + hero Draw button + 3×2 shape grid** so every operation × shape
is one click (was CUT-only shapes / BOX-only modes); a "Boolean & Edit need an
active mesh" hint explains the poll-greyed buttons. (T4) **i18n** — new
`translations.py` registers a `bpy.app.translations` **tr_TR** catalog (~70 UI
strings; guarded double-register). Custom brand icons were intentionally **not**
faked — they need real artwork (wire via the decal library's `bpy.utils.previews`
once assets exist). Tests: +5 headless (push/pull + offset execute, draw-mode Scene
prop, translations catalog); GUI items in `tests/manual_checklist.md` §0b.

**Competitive Edge (v1.20).** A competitive-gap pass shipping the features the
paid incumbents are bought for, still one-directional (decision logic in pure
core): (1) **Radial (bolt-circle) array in-draw** — `D`'s axis cycle gains a
RADIAL stop that spins the array copies about the construction-plane / grid
origin (`H` re-anchors the pivot) in plane (u, v) space via the pure
`grid.radial_sets`; works with every shape, mode, mirror and the live preview
(Fluent-parity, BoxCutter has no radial). (2) **VENT/grill draw shape** (key
`I`) — the drawn rectangle expands into N parallel louvre slots via the pure
`grid.vent_slats` (pitch chosen so border ribs equal the interior ribs; count
from `[ ]`, open fraction from the `draw_vent_ratio` pref); the expansion rides
the multi-prism cutter path so all modes / arrays / mirror / preview work
unchanged — enabled by `_processed_corner_sets` now processing a LIST of uv
outlines (Fluent Power Trip's marquee feature, free). (3) **Panel Lines from
edge selection** — `HARDFLOW_OT_panel_line` (Edit Mode): selected edges are
ordered into chains by the pure `transform.order_edge_paths` (open strips,
closed loops, T/X junctions split cleanly), each chain swept into a solid tube
(`build_pipe_mesh(closed=)` seam-bridging + `round_profile`) and booleaned —
GROOVE recesses a seam, BEAD raises a weld line; F9-redoable, and
Non-Destructive stashes the swept line as a live HF cutter (DecalMachine's
signature workflow with real geometry). Tests: +5 pure / +3 headless.

**Curves Upgrade (v1.21).** The Pipe/Cable/Sweep fluidity + physics pass,
one-directional as ever (three commits): (1) **Freehand + Smooth Path** —
`_CurveDraw` input is implicit click-or-stroke (LMB drag past a px gate =
freehand stroke sampled through the snap chain, so drawn ink hugs the surface;
reduced to clean anchors on release by the pure `path.rdp_simplify`; Backspace
undoes a whole stroke), and `C` interpolates the anchors with a centripetal
Catmull-Rom (`path.catmull_rom`) — ROUND profile + Follow-off commits an
editable AUTO-handle **Bezier** (`build_pipe(spline_type='BEZIER')`); new pure
`core/path.py` (RDP / Chaikin / Catmull-Rom / resample). (2) **Cable gravity
settle** — `G` swaps the analytic parabola for the pure
`core/physics.settle_chain` (deterministic damped-Verlet relaxation: pinned
anchors, distance constraints, injected collision), wired to a
`nearest_surface_point` push-out collider so the rope **drapes over obstacles
and rests on scene geometry**; Shift+Wheel feeds slack (rope length); prefs
`cable_gravity`/`cable_slack`/`cable_collision` (no competitor hangs cables
against the scene without a cloth sim). (3) **CUSTOM profiles + Detail Along
Path** — the P cycle gains CUSTOM fed by `Scene.hardflow_profile_object` (a
flat mesh's boundary outline via `geometry.object_profile_points` +
`transform.order_edge_paths`, or a curve as a native non-destructive
`bevel_object`), mesh commits get `ensure_smooth_by_angle` polish, and
`HARDFLOW_OT_path_detail` repeats a picked detail mesh along the active curve
(Array FIT_CURVE + Curve deform, instanced data) — chains, cable clips,
corrugated hoses. Tests: +14 pure / +4 headless (incl. an end-to-end settle
over a scene cube through the production collider).

## Agent role

Claude Code works on Hardflow as a **product engineer for competitive
differentiation**: the mission is not parity with the paid incumbents
(BoxCutter, HardOps, Fluent, DecalMachine, MeshMachine, KIT OPS) but beating
them — SketchUp-grade fluidity, precision snapping, and free/GPLv3 as the
wedge. Concretely, every session:

1. **Guard the architecture** — one-directional (ui/ops → core); a new feature
   is a pure `core/` function + a thin operator, with pure + headless tests.
   Both suites must be green before a release commit.
2. **Verify live when it matters** — the local Blender 5.1.2 runs the headless
   suite (`blender --background --python tests/test_blender.py`); modal /
   viewport interactions get an entry in `tests/manual_checklist.md`.
3. **Ship competitive edges, not checklists** — prefer features that close a
   gap the incumbents charge for (vents, radial arrays, panel lines) or that
   nobody has (Cut-to-Trim, trim-sheet editor, heightmap POM decals). One
   feature = one commit on `main`, documented in CLAUDE.md + ROADMAP.md.

## Verification status

The add-on **is live-verified**: registered, drawn and cut in Blender 5.1.2
(2026-07), with the full pure suite (`python tests/test_core.py`) and headless
suite green. The once-suspect spots (`temp_override` + `modifier_apply` in
`core/boolean.py`, the projection math in `operators/draw_cut.py`) are covered
by the headless suite. What still needs a human: the modal/viewport
interactions listed in `tests/manual_checklist.md`.

**Issue #5 (Manifold push) is verified** in Blender 5.2.2 (Steam build,
`F:\Games\Steam\steamapps\common\Blender`): pure 146/146, headless 146/146,
plus a click-through in the real UI — a 2 m cube with a 1 m inset top face,
pushed −3 m through itself. With `D` on the result is 2×2×2, z ∈ [−1, 1],
`non_manifold` 0, the bottom split in two around a real through-hole, no
leftover cutter object or modifier; with `D` off the same push leaves the old
garbage (2×2×**3**, z ∈ [−2, 1] — the walls hang 1 m below the solid). The
preferences panel, including the new *Direct Modeling* section, was rendered
against a live `UILayout` without error. Measured on the way: Blender's own
`use_dissolve_ortho_edges` changes **nothing** in any of these cases (single /
multi-face, inward / outward / sideways, through a slab), which is why the
Manifold push is a boolean and not that flag.

## Architecture — an inviolable rule

Layer dependency is **one-directional**:

```
ui  ─┐
     ├─► core      (core NEVER looks upward)
ops ─┘
```

- `core/` is pure logic: it **does not use** `bpy.ops`, `gpu`, or `blf`. The only
  exception: `modifier_apply` inside `core/boolean.py` (a deliberate
  concession).
- `core` must stay testable. A new feature = a pure function in `core` + a thin
  `operator` that calls it.
- UI drawing is gathered in `ui/draw.py`; operators delegate to it.

## File map

| Path | Responsibility |
|-----|-----------|
| `__init__.py` | Registration orchestration, the `_classes` tuple |
| `keymaps.py` | Shortcut registration + preferences rebind UI (`register_keymaps`, `draw_keymap_prefs`); defaults Alt+Q / Ctrl+Shift+D / Ctrl+Shift+X (polygon knife) / **Alt+X** (mirror); `_OWNED` tells two shortcuts of one operator apart by their properties |
| `preferences.py` | Settings + the `get_prefs(context)` accessor |
| `translations.py` | The Turkish catalog `_TR` (every label, tooltip and HUD text, registered under the contexts "*" and "Operator") and `tr(text)` for text drawn by code (translate the template, then fill it). Add a language = one more top-level dict |
| `core/raycast.py` | Screen↔3D projection + plane (u,v) + surface ray (`screen_to_plane`, `view_direction`, `world_to_plane_uv`, `plane_uv_to_world`, `world_to_screen`, `ray_cast_surface`/`ray_cast_surface_ex` (w/ `ignore` to skip the live preview), `face_edge_tangent` (smart edge-aligned orient; `near_point` aligns to the edge nearest the click for the SURFACE grid), `basis_from_normal`, `view_basis`/`surface_basis_at` (the shared VIEW + on-face SURFACE construction basis; draw_cut delegates), `closest_axis_distance`) |
| `core/grid.py` | World-scale + angle + scalar snap, shape points, construction grid, 2D rotation (`snap_world`, `snap_scalar`, `world_grid_segments`, `centered_grid_segments`, `snap_angle`, `box_points`, `circle_points`, `ngon_points`, `slot_points` (stadium), `star_points` (n-pointed star), `arc_points` (pie sector), `centroid`, `rotate_2d`, `radial_sets` (spin N copies about a pivot — the bolt-circle radial array, v1.20), `vent_slats` (rect → N louvre slot rectangles, border ribs = interior ribs — the VENT shape, v1.20), `is_self_intersecting`, `point_in_polygon`, `polygons_overlap` (knife footprint test), `lock_distance` (numeric exact-size entry)) |
| `core/snap.py` | Vertex/edge geometry snap, pure 2D (`nearest_point`, `closest_point_on_segment`, `nearest_on_segments`, `resolve_snap` (nearest-wins disambiguation, vertex priority breaks ties), `snap_to_candidates` (1-D inference: snap a scalar to the nearest feature value)) |
| `core/snapping.py` | Unified 3D snapping shared by every draw tool (vertex/edge → surface → grid → free) + pipe surface-drape; bpy-data + mathutils, no `bpy.ops`/`gpu`/`blf`; reads the live edit-mesh in Edit Mode (v1.3); delegates picking to `core/snap.py` (`Geo`, `collect_geo`, `geo_snap_3d`, `grid_snap_3d`, `snap_insert_point`, `nearest_surface_point`, `drape_path`) |
| `core/offset.py` | Pure 2D polygon inset/offset math, stdlib only — the Offset tool (`signed_area`, `offset_polygon`, `inset_inference_candidates` (in-plane thickness inference: distances at which the inset border hits a coplanar feature)) |
| `core/bevel.py` | Pure Smart Bevel support-loop placement + clamping math, stdlib only (`holding_loop_factor`, `seg_factor` (v1.16 bevel-exact: tightens the offset for a rounded multi-segment bevel by 2/(segments+1); 1.0 for a chamfer), `subdiv_fillet_radius`/`support_offset_for_radius` (the lone-loop offset↔subdivided-radius relation, inverses), `beveled_fillet_radius` (the *measured* beveled-fillet radius ≈ bevel width × (1+0.3/segments); from the live Blender 5.1.2 subdivision pass — drives the Edge Bevel `~r=…` HUD readout), `support_loop_positions`/`support_loop_fractions` (absolute offsets / (0,1) flank fractions from the bevel border; `tightness` 0..1 hug + segment-aware), `safe_support_fraction` (clamp one split off both ends of a flank — the per-edge safety barrier), `flank_can_support` (skip a flank too small to hold a loop; the non-quad-safe gate)) |
| `core/topology.py` | Pure post-boolean cleanup predicates, stdlib only — the Module 4 (MeshMachine parity / SubD stability) anchor (`triangle_area`, `polygon_area` (Newell cross-sum, translation-invariant), `is_sliver` (near-zero-area face), `collinear`/`redundant_vertex` (a mid-edge valence-2 vert removable from a straight run)). `core/geometry._clean_boolean_slivers` applies them in bmesh |
| `core/preview_cache.py` | Pure live-boolean-preview caching / culling math, stdlib only — the high-poly guard (`moved_enough`/`PreviewGate` distance gate so an idle mouse doesn't re-evaluate the boolean, AABB math `aabb`/`expand_aabb`/`boxes_overlap`/`point_in_box` so only targets the cutter box actually reaches carry the temp modifier). No bpy; consumed by `operators/draw_cut._sync_live_boolean` |
| `core/hud.py` | Pure HUD-layout + viewport-guide math, stdlib only — the Module 2 (BoxCutter-parity) anchor (`shortcut_bar_layout` (centered / margin-anchored chip packing for the bottom shortcut bar), `axis_alignment` + `alignment_guides` (dynamic full-span alignment guides when the cursor is square with a placed point, deduped)). No gpu/blf; `ui/draw.draw_shortcut_bar`/`draw_alignment_guides` render what it returns |
| `core/command.py` | Pure Command-Pattern journal, stdlib only — the per-modal-session undo layer (`Command` (idempotent `execute`/`undo`), `CallbackCommand`, `MacroCommand` (atomic all-or-nothing chain; rolls applied children back on a failing child), `CommandManager` (`do`/`undo`/`redo`/`undo_all`/`clear` journal)) |
| `core/geometry.py` | bmesh generation (v1.23 adds `selected_edge_basis` — average local centre + direction of the selected edit-mesh edges, sign-aligned to the first edge before averaging because a loop's edges run in opposing senses and a raw average cancels to zero; aims the Loop Slide handle) (`build_prism`/`build_prisms` (`apex` = perspective Project taper), `build_face`/`build_faces`, `build_box`/`build_plane`/`build_line`/`build_cylinder`/`build_cone`/`build_uv_sphere`/`build_tube` (starter primitives + guide line), `extract_faces` (selected faces → new re-indexed mesh, optionally solidified into a closed cutter volume — the Extract Cutter core), `build_pipe` (round pipe curve; `closed` = cyclic spline for the Cut-to-Trim ring; `spline_type='BEZIER'` = editable AUTO-handle smooth pipe, v1.21)/`build_pipe_mesh` (mesh sweep; v1.20 `closed` bridges the seam ring for cyclic Panel-Line loops)/`round_profile` (circular mesh-sweep section)/`profile_points` (round/square/rect + L/U/T/I structural sections for the Sweep tool)/`object_profile_points` (v1.21 CUSTOM section: a mesh object's boundary outline → ordered local-XY loop via `transform.order_edge_paths`, bbox-centered + scaled to the radius envelope; None for closed solids), `build_loft`, `build_grid_mesh`, `extrude_faces`/`edit_extrude_faces` (clean extrude or `keep_original` copy; the shared `_delete_source_faces` drops the interior bottom cap and only hands bmesh still-`is_valid` faces), `inset_faces`/`inset_extrude_faces` (offset→push/pull recess/panel combo), `knife_polygon` (footprint-restricted via `_knife_footprint_faces`), `bevel_cutter` (chamfer the cutter for bevelled cuts), `nearest_edge_on_face`/`edge_loop`/`edge_ring`/`bevel_object_edges`/`loop_cut` (Object-Mode edge pick + loop/ring walk + bevel + loop cut; `loop_cut` `slide` positions a single loop along its ring via `_oriented_ring`), `nearest_face_to_point` (map an evaluated-mesh hit to a base face -> pick through generative modifiers), `pierce_thickness` (through-cut cutter length from the model's own size), `face_on_axis` (follow the picked face through an edit), `cleanup_mesh`, `mark_sharp_edges` (Object-Mode: clear + re-mark hard edges — angle-driven sharp + bevel weight + optional crease + shade-smooth, idempotent; the Smart Sharpen bmesh pass), `smart_bevel_edges` (Smart Bevel: bevel + support/holding loops via `_flank_support_loop` — now **non-quad-safe** (n-gon flanks + a `bevel.flank_can_support` safety barrier that skips too-small flanks, reported as a `skipped` count), topology-preserving), `dissolve_boolean_ngons` (triangulate + re-quad the n-gons a boolean/bevel leaves; v1.16 `clean_slivers` first runs `_clean_boolean_slivers` — merge doubles → `dissolve_degenerate` near-zero-area faces/edges → dissolve redundant collinear valence-2 verts via `core/topology`, the SubD-stabilizing pass)) + live-preview snapshot (`snapshot_mesh`, `restore_mesh`, `free_mesh`) + Edit-Mode bridge (v1.3: `flush_edit_mesh`, `restore_edit_mesh`, `edit_extrude_faces`, `edit_inset_faces`, `edit_add_face`, `edit_knife_polygon`, `edit_set_edge_weights`, `selected_face_basis`) |
| `core/boolean.py` | boolean + cutter management (`apply_boolean`, `apply_boolean_fallback` (EXACT→FAST), `robust_boolean` (auto-solver + ordered Manifold→Exact→Fast fallback chain + cutter normal repair + diagnosis), `choose_solver` (health-driven solver pick; Manifold-first on clean watertight meshes), `_coerce_solver`/`_solver_available` (version-safe solver: Manifold→Exact before Blender 4.5, Fast→Float on Blender 5.0+), `recalc_normals`, `mesh_health`/`_health_summary`, `add_boolean`, `duplicate_object`, `stash_cutter`, `cutter_collection`; **shading fix** `helper_collection`, `capture_normal_source` (hidden pre-cut clean-normal snapshot), `add_normal_transfer` (NEAREST_POLYNOR Data Transfer reflecting those normals onto the boolean n-gons)) |
| `core/modifiers.py` | Pure hard-surface modifier-stack ordering, stdlib only — the Sorting Engine (`modifier_priority` (Booleans top, Bevel mid, Weighted Normal/Triangulate bottom; Mirror above/below booleans by the `mirror_after_boolean` toggle), `sorted_order` (stable so re-runs are idempotent + unknown modifiers stay in the middle band), `reorder_moves` (selection-sort (from,to) plan matching bpy `modifiers.move`), `is_sorted`). Applied by `operators/hardops.sort_modifier_stack` |
| `core/scene.py` | `ensure_collection(context, name, hidden)` — the one get/create for Hardflow's collections, which also links an existing one into the CURRENT scene |
| `core/boolcheck.py` | Pure verdict on a boolean result (`classify` → OK / EMPTY / UNCHANGED from two `boolean.mesh_signature`s); anything but OK rolls back and tries the next solver |
| `core/cutshape.py` | Pure cut recipe: a JSON-able dict (outline, basis, size, depth, corners, rotation, inset, array, mirror) → prism loops (`shape_points`, `uv_sets`, `world_sets`, `prism_sets`, `resegment`, `round_corners`). The draw tool and Edit Cut both build through it (`geometry.build_cutter`). Imports pure siblings, so tests load it with `_load_pkg` |
| `core/presets.py` | Pure cut presets: a `core/cutshape` recipe without its place, in metres (`BUILTIN`, `build`, `scaled`, `from_recipe`, `dumps`, `loads`) |
| `core/units.py` | Pure lengths in the scene's unit (`format_length`, `parse_length` "5mm" / 5'3", `accepts` = may this key continue a typed number) |
| `core/surface.py` | Pure curve-surface math: `loft_grid`, `boundary_loop` + `coons_patch`, `birail_grid`, `resample` and section ordering / alignment |
| `core/transform.py` | Pure cable-sag + sizing math, stdlib only (`cable_points`, `cable_chain`, `dice_coordinates` (split a span into equal pieces), `fit_scale`, `adaptive_dimension` (size-scaled bevel/chamfer width), `dedup_ring` (drop consecutive/closing duplicate points from a Cut-to-Trim boundary loop), `order_edge_paths` (unordered edge pairs → ordered open/closed vertex chains, T/X junctions split — the Panel Line path builder, v1.20), `push_is_inward`/`sweep_prism_span` (the Manifold-push decision + the swept-cutter centre/thickness, lifted off the surface so the boolean never cuts on a coplanar cap — issue #5)) |
| `core/path.py` | Pure poly-line / freehand-stroke math, stdlib only — the Curves-upgrade anchor (v1.21) + the shared **gesture gate** (v1.23: `px_dist2`, `is_drag(press_px, now_px, gate_px)` — the one click-vs-drag decision, used by `draw_cut`'s press-drag-release AND `pipe._CurveDraw`'s freehand stroke, so a drag means the same thing everywhere; endpoints compared, so a drag that returns to its start is a click) (`path_length`, `dedup_points`, `rdp_simplify` (Ramer–Douglas–Peucker stroke → clean anchors; segment-distance so doubled-back strokes survive), `chaikin_smooth` (corner cutting, open endpoints kept / closed wrap), `catmull_rom` (centripetal Catmull-Rom THROUGH the anchors, open ghost-endpoint / closed; the Smooth Path spline), `resample_path` (even arc-length re-sampling, open keeps endpoints / closed drops the seam)). Consumed by `operators/pipe.py` |
| `core/physics.py` | Pure cable-settle physics, stdlib only — the Cable `G` gravity mode (v1.21) (`chain_rest_lengths`, `settle_chain` (deterministic Jakobsen-Verlet / position-based relaxation: damped inertia + gravity direction with a scale-free auto `strength`, the per-iteration step capped to half the shortest segment (anti-tunneling), `passes` distance-constraint projections per iteration with pinned anchors held exact, an injected `collide(p)` callback every `collide_every` (default 2 — a nearest-surface collider ejects through the CLOSEST face, so sparse passes let a fast rope get pushed out a slab's far side) iterations + once at the end — corrected particles lose their velocity so they REST on obstacles; `contact` = also collide the SEGMENTS while falling (`_collide_spans`), grip the surface (`_GRIP`) and finally split + wrap the spans that cut a corner (`_wrap_contacts`), so the result can have more points than the input)). The cable goes through `pipe.settle_cable`, which sets `contact` from the tube's lift. The operator wires `collide` to `snapping.nearest_surface_point` pushed out by the tube lift (module-level `pipe.surface_collider`, exercised end-to-end by the headless settle-over-cube test), so the rope drapes over scene geometry — what the analytic parabola can never do |
| `core/library.py` | Pure bundled-vs-user library-path resolution, stdlib only — the v1.23 starter library (`KINDS` decals/assets/trims, `bundled_dir` (path inside the add-on; existence is `resolve_dir`'s job), `resolve_dir` → `(path, is_bundled)`: the user's folder when set AND present, else the shipped one, else `""` so callers keep their empty-library branch — a stale user path falls back instead of showing an empty grid; `is_inside` (case/separator-insensitive, no false positive on a sibling whose name merely shares the prefix) is the read-only guard). `preferences.library_dir(context, kind)` is the one bpy-side accessor (it does the `//` expansion) every READ consumer calls |
| `core/mirror.py` | Pure mirror/symmetry decision math, stdlib only — the v1.23 one-keystroke mirror (`axis_index`/`use_axis_flags`, `axis_from_direction` (the axis you look ALONG) vs `screen_axis` (the left-right one you actually mirror across), `keep_positive_side` (keep the half facing the camera), `bisect_normal` (normal points at the DISCARDED half), `symmetrize_direction` (the bmesh spelling `X`/`-X` — `bmesh.ops.symmetrize` REJECTS `POSITIVE_X`, verified in 5.2.2) vs `symmetrize_enum` (the `bpy.ops` spelling), `mirror_point`/`is_symmetric` (the reference the geometry path is tested against), `pivot_offset`/`needs_pivot_helper` (a Mirror modifier can only mirror about an origin, so an off-origin pivot needs a helper empty — and only when it is actually off-origin), `bisect_angle_ok`). Consumed by `operators/mirror.py` |
| `core/unwrap.py` | Pure cut-aware UV seam decision, stdlib only and **dependency-free** (not even a sibling core import, so the pure loader can execute it standalone) — v1.23. `should_seam()` returns `(seam, reason)` with a deliberate precedence: boundary > non-manifold > sharp > bevel weight > angle. Marks beat the angle rule because a mark is a decision already made — and on a Hardflow model every boolean cut IS marked, by Smart Sharpen, while cutting; that is what makes the unwrap "cut-aware" rather than a geometric guess. `use_angle=False` is therefore the purely-cut-aware mode. Also `seam_edges` (keys + per-reason counts), `pack_margin` (artists specify padding in PIXELS, Blender's packer wants a 0-1 fraction; clamped at 0.25) and `describe` |
| `core/bake.py` | Pure high-to-low bake decisions, stdlib only and dependency-free (v1.23). `BAKE_TYPES` (only what Blender can actually produce — there is no curvature bake, and promising one would be a lie) with `is_data` so a normal/AO/roughness map is never written through sRGB; `strip_duplicate_tail` applied BEFORE any suffix test (otherwise `panel_high.001` is not recognised as a high poly at all) + `base_name`/`pair_by_suffix` (the `_low`/`_high` convention every game pipeline already uses; several highs may feed one low); `suggested_extrusion` (half the largest per-axis overhang × margin, never zero — a cage flush with the low bakes nothing); `corrected_extrusion` (the cage is pushed along SMOOTH vertex normals, diagonal on a box corner, so it grows by less than the standoff — this scales by the measured shortfall, computed on the GROWTH not the total, since the base size does not move with the standoff); `image_name` (named after the ASSET, not the low-poly object) |
| `core/gameready.py` | Pure game-ready audit rules, stdlib only (v1.23) — the operator measures, this decides. Severity `OK`/`WARN`/`FAIL` (WARN = costs you something, FAIL = an engine or baker gets it wrong), `finding()` 5-tuples carrying a FIX_* key the UI turns into a button, `worst`/`summary`/`needs_fixing` (actionable rows, worst first). Rules: `check_scale` (non-uniform called out separately), `check_normals` driven by `signed_volume` (divergence theorem — the only RELIABLE inverted-normal test, versus comparing normals to the centroid which guesses wrong on anything concave; needs a closed shell, so an open mesh reports "not checked" instead of lying), `check_watertight` (non-manifold FAILs, a plain boundary only WARNs — a flat panel is legitimately open), `check_faces` (n-gons WARN: an engine triangulates anyway, the problem is it does so ITS way), `check_loose`, `check_uv`, `texel_density` (px/m = size·sqrt(uv_area/world_area)) + `check_texel` (fractional tolerance; report-only, since fixing density means rescaling islands — the user's call). `audit()` runs all seven over a plain dict, tolerating missing keys |
| `core/hardsurface.py` | Pure Smart-Sharpen decision math, stdlib only — the Module 3 (HardOps parity) anchor (`dihedral_angle` (face-normal fold, matches bmesh `calc_face_angle`), `should_sharpen`/`sharp_edges` (which edges are "hard" at a threshold), `adaptive_bevel_width` (bevel width scaled to the smallest side)). `core/geometry.mark_sharp_edges` does the bmesh marking; `operators/hardops.HARDFLOW_OT_smart_sharpen` drives it |
| `core/decal_math.py` | Pure orientation math, no bpy/mathutils (`orientation_basis`, `base_tangent`, `dominant_tangent` (longest-edge alignment), `basis_from_edge`/`basis_from_two_edges` (grid-on-edges plane), `best_edge_pair` (deterministic longest-edge main + most-perpendicular partner for the 2-edge plane; `forced_main` overrides the main for Ctrl+Click set-main-edge), `rotate_about_axis`) |
| `core/decal_image.py` | Pure decal-library helpers, stdlib only (`scan_library`, `is_image_file`, `aspect_size`, `safe_filename`) |
| `core/parallax.py` | Pure Parallax Occlusion Mapping math, stdlib only — the depth-decal (Decal-Machine parity) anchor (`luminance` (Rec.709), `surface_depth` (height→depth polarity `1 − luminance`, `invert` for bright-is-deep maps — the tested convention the shader graph + bump both wire), `tangent_space_view` (world view → (T,B,N)), `dynamic_layer_count` (grazing-aware layer count), `parallax_delta_uv`/`steep_parallax_uv`/`parallax_occlusion_uv` (offset-limiting steep ray-march + occlusion refinement; constant-depth closed form `uv0 − d·P`)). `core/decal._parallax_uv_group` unrolls exactly this march as a shader-node network |
| `core/atlas.py` | Pure UV-rect + pixel math for trim sheets + atlasing (`slice_grid`, `cell_rect`, `rect_pixels`, `pack_shelves`, `remap_uv`, `blit_pixels`, `rect_to_uv`, `next_pow2`) + the **free-rectangle trim editor** math (`normalize_rect`, `rect_area`, `rect_contains`, `rect_at_point` (top-most hit-test), `snap_value`/`snap_rect`, `rect_handle_points`/`nearest_handle` (8-handle pick), `resize_rect`, `move_rect` (unit-clamped), `guillotine_split` (custom-size cut)) + **chroma-key background removal** (`color_distance`, `pixel_rgb`, `chroma_key` — alpha cutout by colour with a feathered edge band, mutates a flat RGBA list) |
| `core/decal.py` | Decal build/stick/material (`make_decal`, `make_image_decal`, `build_decal_mesh` (NxN grid so the shrinkwrap conforms to curved/multi-face surfaces; pref `decal_resolution`), `decal_matrix`, `add_shrinkwrap` (PROJECT both Z dirs), `decal_material`/`image_decal_material` + shared PBR node group `_decal_node_group`/`HF_DecalShader` with base/metallic/roughness/AO/normal/height+depth/emission/alpha, bake helpers `bake_image`/`ensure_material`/`bake_image_node`/`discard_bake_image` (roll back a failed bake), atlas image `atlas_image`, `decal_collection`, `DECAL_TYPES`; v1.7 extras `sample_material`/`match_decal_to_material`/`set_decal_uv_rect`/`conform_trim_decal`/`retarget_decal` (transfer to another surface)/`save_image`; v1.16+ depth extras `_parallax_uv_group`/`_wire_parallax` (per-image POM node graph driven by Camera Vector → tangent-space view, luminance-as-height, `invert` polarity; prefs `decal_parallax`/`decal_parallax_depth`/`decal_parallax_layers`) + **heightmap-decal extras** `_wire_height_bump` (a dedicated/color-luminance height map drives the shared group's Height/Depth Bump for real normal-relief shading, sampled at the parallax-corrected UV when POM is on) — `image_decal_material`/`make_image_decal` take `height_image` (separate grayscale height source), `bump_strength`, `height_invert`; prefs `decal_height_image`/`decal_bump_strength`/`decal_height_invert`, loader `HARDFLOW_OT_load_height_map`; material cached per structure (image, height source, POM+layers, bump on/off, invert) — + `add_normal_transfer` (Data Transfer of the target's normals so a decal shades into a curved surface; pref `decal_normal_transfer`), all wrapped so a node/API mismatch degrades to the flat decal) |
| `core/asset_lib.py` | Pure `.blend` kit-library scan, stdlib only (`scan_assets`, `is_asset_file`) |
| `core/asset.py` | INSERT append/orient/bind, bpy-data only (`load_blend_objects`, `asset_matrix`, `place_asset`, `make_asset_cutter`, `bind_cutters`, `flatten_objects`, `conform_asset`, `transfer_shading`, `asset_collection`) + v1.8 asset extras (`bound_size`, `surface_feature_size`, `load_blend_materials`, `apply_material`, `write_objects_blend`) |
| `operators/draw_cut.py` | Main modal drawing operator (`HARDFLOW_OT_draw`): shapes box/circle/poly/ngon/**slot**/**star**/**arc**/**vent** (keys `Q/W/E/R/T/Y/U/I`; `[ ]` = sides / ARC sweep / VENT slat count; VENT expands the drawn rect into `grid.vent_slats` louvre slots, ratio from pref `draw_vent_ratio`), cut/slice/make/**join**(add solid, no boolean)/**intersect**/face/**knife** (mode via `Tab`/`Shift+Tab`), **live boolean preview** (`J` -> temp `HF_LivePreview` modifier shows the real result via `base.LivePreviewCommand`; `_sync_live_boolean`/`_clear_live_boolean`, non-destructive + vertex-capped) + prefs-seeded **cutter options**, per-cut **boolean solver** (Default/Exact/Fast/Manifold), Polyline-Trim **Project/Fixed** extrude orientation (`O`, perspective taper via `_project_apex`), **numeric exact-size entry** (type a dimension -> `_apply_numeric`/`grid.lock_distance`), plane cycling VIEW/SURFACE/**EDGES**(grid on selected edges, longest-edge main via `best_edge_pair`, **Ctrl+Click** sets the main edge via `_pick_selected_edge`)/X/Y/Z (edge- and face-aligned tangents), `Shift+←/→` in-plane grid rotation (`_apply_spin`), **`H` set/move grid origin** (re-anchor the snap lattice, applied in `_plane_basis`), `Z` quick-close / **double-click close**, view-accurate **`knife_project`** for KNIFE mode (`_knife_project_object`, footprint `knife_polygon` fallback), measurement HUD, live 3D cutter cage, Edit-Mode path (v1.3), and **in-draw ops** (v1.4/v1.6: inset `-/=`, rotate `,/.`, array `A`/axis `D` (X/Y/Z/**RADIAL** — spin about the plane/grid origin via `grid.radial_sets`, v1.20), mirror `M`, bevel-on-cut `B`, **bevelled cutter `C`**, **orient `O`**, stamp `G`, live grid Ctrl+Wheel, live depth PgUp/Dn (**Shift = fine 1/10-cell**)) via `_processed_corner_sets`. **Incremental snapping** (v1.17): holding **Ctrl** while moving forces the world-grid snap on for that move + bypasses geometry snap (`_snap_screen(force_grid=)`). Placement clicks route through a per-session **`CommandManager`** (`_record_placement` = a two-child `base.PlacePointCommand` macro over the screen+world lists; Backspace = undo, reset keys = clear). `_apply_destructive` applies the cutter(s) as an **atomic `MacroCommand`** of `base.BooleanCutCommand`s (multi-target CUT/MAKE + SLICE roll back all-or-nothing on a solver failure) + optional **Fix Shading** (pre-cut `boolean.capture_normal_source` → post-cut `add_normal_transfer`, pref `fix_shading_after_cut`); `_apply_nondestructive` auto-sorts the stack (pref `sort_modifiers_after_cut`). **Cut-to-Trim bridge** (v1.17): `_auto_trim` routes a cyclic pipe / recessed panel line along the drawn boundary (draped onto the ACTIVE target via `snapping.drape_path`, ring cleaned by `transform.dedup_ring`, `build_pipe(closed=True)`) into a "Hardflow Trim" collection; prefs `auto_trim_after_cut`/`auto_trim_radius`/`auto_trim_lift` |
| `operators/hardops.py` | Mesh helpers: edge bevel-weight/crease (Edit), display toggles, random colors, copy material, the boolean-health normal recalc, and the **Smart Sharpen / Init HardSurface** one-shot (`HARDFLOW_OT_edge_weight/display_toggle/random_color/copy_material/recalc_normals/smart_sharpen/sort_modifiers/fix_shading/panel_line`). **Panel Line** (v1.20): Edit-Mode selected edges → `transform.order_edge_paths` chains → swept tube cutter (`round_profile` + `build_pipe_mesh(closed=)`) → GROOVE (difference) / BEAD (union) boolean; F9-redoable (style/radius/segments), `non_destructive` stashes the swept line as a live HF cutter. `smart_sharpen` = `geometry.mark_sharp_edges` (angle-driven sharp + bevel weight) + a weight-limited `HF_Bevel` + optional angle-limited `HF_MicroBevel` (v1.17 two-tier bevel hierarchy for boolean-cut corners) + a bottom-of-stack `HF_WeightedNormal`, matched by name so a re-run / F9 updates in place; wrapped per-object so one bad mesh can't abort the batch; ends with `sort_modifier_stack`. Module helpers `sort_modifier_stack` (replays `core.modifiers` order via `obj.modifiers.move`), `ensure_smooth_by_angle` (native "Smooth by Angle" GN modifier on 4.1+, legacy `use_auto_smooth` below); `HARDFLOW_OT_sort_modifiers` (hard-surface stack sort), `HARDFLOW_OT_fix_shading` (post-hoc boolean-shading fix: smooth-by-angle + Weighted Normal). The bevel/mirror/clean/symmetrize/dice/array/greeble tool sets were removed in v1.13 |
| `operators/drop.py` | **Drag-and-drop into the viewport (v1.23):** two `FileHandler`s — `HARDFLOW_FH_decal_image` (image extensions → `object.hardflow_library_place`) and `HARDFLOW_FH_asset_blend` (`.blend` → `object.hardflow_asset_library_place`) — so a file dragged from the OS onto a model starts the normal placement modal under the cursor. Extensions come from `_exts(decal_image.IMAGE_EXTS / asset_lib.ASSET_EXTS)`, so what is offered on drop cannot drift from what the loaders accept. `poll_drop` is VIEW_3D-only (narrower than `bpy_extras`' default, which also offers the Outliner — no use for a modal that needs a surface). Stock Blender registers two image handlers for the 3D view itself, so the multi-handler pick menu is the normal case, not a conflict. The handlers register LAST in `_classes` because each names its import operator by idname. Both targets needed `options={'SKIP_SAVE'}` on `filepath` (API requirement: a dropped path must not be remembered and replayed) |
| `operators/mirror.py` | **Mirror / symmetry (v1.23, Alt+X):** `HARDFLOW_OT_mirror` — one press mirrors the selected mesh(es) with the axis resolved from the viewport (`view_direction` → `core.mirror.screen_axis`; falls back to X headless) and the camera-facing half kept (`resolve_keep_positive`, `flip` inverts). Two modes: **MODIFIER** (`apply_mirror_modifier` → the managed `HF_Mirror`, matched by name so a re-run/F9 updates in place, then `sort_modifier_stack` puts it where `core/modifiers` says — the reason it is not just Blender's button; `booleans_first` flips that band) and **BISECT** (`make_symmetric` → bmesh `symmetrize` about the pivot plane, shifted into local space so a rotated object matches the modifier semantics; welded seam). Pivot = object origin / 3D cursor (reused hidden `HF_MirrorPivot_<obj>` empty in the helper collection) / active object. **Refuses to mirror an object away**: with nothing on the kept side it leaves the mesh untouched and says to try Flip Side. Batched per selected mesh so one bad mesh can't abort the rest |
| `operators/unwrap.py` | **Cut-aware seams + hard-surface unwrap (v1.23):** `HARDFLOW_OT_mark_seams` and `HARDFLOW_OT_unwrap`, sharing their rule properties through the `_SeamRules` mixin so the two cannot drift. `edge_data` measures each edge with bmesh's own `edge.calc_face_angle` — the same call `geometry.mark_sharp_edges` uses, so shading and UVs agree by construction — and flags boundary/non-manifold separately because that call raises on them. `mark_seams` writes the flags (bmesh only, batch-safe; `clear=False` adds to hand-made seams). The unwrap itself is deliberately Blender's own `uv.unwrap` / `average_islands_scale` / `pack_islands`: the value here is the seam decision and the px-accurate margin, not a reimplemented packer. The Game-Ready audit's "No UV map" fix routes through this instead of a bare Smart UV Project |
| `operators/bake.py` | **Cage high-to-low bake (v1.23):** `HARDFLOW_OT_make_cage` + `HARDFLOW_OT_bake_highlow`. The cage is the point — a plain ray distance fans the rays out along the low poly's own normals exactly at the bevelled corners where they most need to stay parallel, which is where skewed normal maps come from. `build_cage` copies the low and pushes along SMOOTH vertex normals (face normals would split the cage at every hard edge), parks it as wire in the helper collection and refreshes in place; `fit_cage` then measures whether it actually encloses the high poly and rebuilds ONCE at a corrected standoff. Baking needs **Cycles** — measured on 5.2.2, EEVEE answers "Current render engine does not support baking" — so the engine and every bake setting are switched and restored in a `finally`. The target image is reused and resized in place (`generated_width/height` for a GENERATED image; setting those on a non-GENERATED one REVERTS the size) and deliberately **not packed**, because a packed buffer pins the resolution and silently defeats a re-bake |
| `operators/gameready.py` | **Game-Ready audit (v1.23):** `HARDFLOW_OT_audit` measures each selected mesh in one bmesh pass (face-type counts, world area scaled by the object's unapplied scale so density matches what the engine sees, UV area/coverage/out-of-bounds, non-manifold + boundary + loose counts, fan-triangulated signed volume) and hands the numbers to `core/gameready`; `HARDFLOW_OT_audit_fix` dispatches on a FIX_* key (apply scale, recalc normals, triangulate n-gons, delete loose, select non-manifold, Smart UV Project) and **re-measures afterwards** so the panel shows the result, not the problem. Texture size for the density figure comes from the object's own image textures, falling back to the pref. Findings are cached in a module dict keyed by object name — a report is transient, must not travel in the .blend, and the panel must not re-measure a heavy mesh every redraw |
| `operators/boolean_ops.py` | Boolean from selected objects, active = cutter (`HARDFLOW_OT_boolean`); each target is an atomic macro and the user's cutter is consumed only when every cut succeeded |
| `operators/cut_params.py` | **Edit Cut**: `Object.hardflow_cut` (`HARDFLOW_CutParams`) stores the recipe on a live cutter; editing a value rebuilds the mesh in place and carries it to the Slice partner. A mesh fingerprint detects hand edits and locks the values until `HARDFLOW_OT_rebuild_cut` |
| `operators/surface.py` | **Surface From Curves** (`HARDFLOW_OT_surface`): Auto / Loft / Patch / Two Rails over selected curves or edge-only meshes, optional live `HF_Thickness` |
| `operators/cutters.py` | Non-destructive cutter management (`HARDFLOW_OT_apply_cutters/select_cutter/remove_cutter`) + v1.17 **Extract Cutter** (`HARDFLOW_OT_extract_cutter`: Edit-Mode face selection → standalone solidified cutter at the source world transform, via `geometry.extract_faces`) + **Cutter Scroll** (`HARDFLOW_OT_cutter_scroll`: modal wheel/arrow cycle through the stashed HF_Bool cutters on the active object — reveal one, select it, hide the rest; Enter keeps, Esc restores) |
| `operators/pipe.py` | Surface-snapping curve draw on the shared `_CurveDraw` modal (profile cycle via `_PROFILE_CYCLE`, P): pipe (drapes, F toggles; round/square/rect) + free-hanging sagging cable/rope + **Sweep / Follow-Me** (sweeps an L/U/T/I/box structural section along the path); live preview (curve or swept mesh). **v1.21 input upgrade:** implicit **click-or-stroke** (LMB drag past a px gate = freehand stroke sampled through the snap chain, reduced to anchors on release via `path.rdp_simplify`; Backspace undoes a whole stroke via `_groups`) + **`C` Smooth Path** (`path.catmull_rom` through the anchors; ROUND + Follow-off commits an editable AUTO-handle **Bezier** via `build_pipe(spline_type='BEZIER')`; smoothed/stroke paths drape with `segments=1` since they are already dense; pref `pipe_smooth`) + **`G` cable gravity settle** (`physics.settle_chain` of the per-span particle chain, anchors pinned, `_surface_collider` = `nearest_surface_point` push-out by the lift so the rope rests on scene geometry; Shift+Wheel becomes **slack**; prefs `cable_gravity`/`cable_slack`/`cable_collision`) + **CUSTOM profile** in the P cycle (`Scene.hardflow_profile_object`: MESH → `object_profile_points` boundary outline swept; CURVE → native `bevel_object`, non-destructive; cycle skips CUSTOM when unset, unusable sources degrade to ROUND) + mesh commits get `ensure_smooth_by_angle` polish (`HARDFLOW_OT_pipe/cable/sweep`) + **`HARDFLOW_OT_path_detail`** (Detail Along Path: instance `Scene.hardflow_detail_object` on the active curve with Array FIT_CURVE + Curve deform — chains/clips/hoses, non-destructive; F9 axis + merge) |
| `operators/face_tool.py` | **Shared base** `_FaceDragModal` for the face-pick-drag direct-modeling tools (Push/Pull, Offset): hover-pick (maps evaluated-mesh hits past the base mesh — generative modifiers — back to a base face via `geometry.nearest_face_to_point`) + lock + drag/numeric + live preview + snap + HUD frame + cancel/cleanup + shared axis-drag **inference** (`_capture_axis_inference`/`_snap_axis_value`: vertex + edge-midpoint heights → snap). The live preview runs through a per-session **`CommandManager` + `base.MeshSnapshotCommand`** (`_begin_edit` snapshots + applies, base `_refresh_preview` re-applies each frame via `command.reapply`, cancel = `undo_all`, commit = `clear` → one Blender undo step). A plain mixin (not an Operator, not registered); subclasses fill `_lock_face`/`_lock_edit`/`_update_drag`/**`_mutate`** (the edit without the restore)/`_set_value`/`_repeat_last`/`_remember_last`/`_hud_lines`/`_handle_key`. Mirrors `pipe._CurveDraw` |
| `operators/push_pull.py` | Push/Pull (on `face_tool._FaceDragModal`): drag a face along its normal (grid snap + numeric + **vertex/edge inference** via the shared base), bmesh extrude w/ live snapshot/restore; `C` **Copy** (keep starting face, stacked extrude), `D` **Manifold** (issue #5 — an INWARD push CUTS the volume the face sweeps out of the mesh instead of extruding into it: `_manifold_push` builds the swept `build_prism` cutter from `transform.sweep_prism_span` and runs `boolean.robust_boolean` DIFFERENCE, so the push leaves a clean pocket or a hole, never buried side walls. Object Mode + a watertight target only; an outward pull, Copy, an open mesh or a failed solver fall back to the plain extrude and say so in the HUD. Seeded from the `extrude_manifold` pref, toggled with `D`, in the HUD + chips + F9 redo panel; on a target over `live_preview_max_verts` the drag previews the plain extrude and the boolean runs on the commit frame), `R` **repeat** last distance (`HARDFLOW_OT_push_pull`) |
| `operators/offset.py` | Offset (on `face_tool._FaceDragModal`): drag to inset a face's border, bmesh inset w/ live snapshot/restore; **in-plane thickness inference** snaps the border onto a coplanar feature (`_capture_offset_inference`/`_snap_offset` → `offset.inset_inference_candidates`); `E` **chains into extruding** the inner face (recess / raised panel, two-phase `inset_extrude_faces`, depth has vertex/edge inference); `R` **repeat** last thickness (`HARDFLOW_OT_offset`) |
| `operators/edge_tool.py` | Object-Mode edge tools on shared `_EdgePickModal` (raycast → nearest edge, through modifiers; built on `face_tool._FaceDragModal`): **Edge Bevel** (drag width / `[ ]` segments / `L` whole-loop `edge_loop` → `bevel_object_edges`, `R` repeat, **`S` Smart Bevel** → `geometry.smart_bevel_edges` with `-`/`=` tightness: support loops + n-gon clean, non-quad-safe with a live `+N loops, M clamped` + `~r=…` expected-subdiv-radius HUD readout; placement validated against a live Subdivision pass) + **Loop Cut** (`[ ]`/type cuts → `edge_ring` + `loop_cut`; **drag = slide** a single loop along its ring); live snapshot/restore. Edge work without Edit Mode (`HARDFLOW_OT_edge_bevel`, `HARDFLOW_OT_loop_cut`) |
| `operators/base.py` | Operator-layer (bpy-aware) Command-Pattern base over `core/command.py` (`HardFlowCommand` (adds `redo`), `PlacePointCommand` (undoable click), `MeshSnapshotCommand` (the named `snapshot_mesh`/`restore_mesh` preview→commit→rollback flow, mode-aware via injected `restore`), `BooleanCutCommand` (one `robust_boolean` as an atomic command that raises on failure), `boolean_chain` (a `MacroCommand` of cuts → all-or-nothing boolean chain), `LivePreviewCommand` (the non-destructive live-boolean preview: owns the temp `HF_LivePreview` modifier lifecycle via `execute`/`refresh`/`clear` — NOT a mesh snapshot, so the draw preview never bakes a per-frame boolean)) |
| `operators/presets.py` | The user's cut presets in one JSON file (`extension_path_user`, else the config folder), `recipe(context, id)`, `HARDFLOW_OT_save_cut_preset` / `remove_cut_preset` |
| `operators/construction.py` | Starter primitives (cube/plane) + guide line + construction-grid object at the 3D cursor + loft/bridge between two profiles (`HARDFLOW_OT_add_primitive/add_guide/add_grid/loft`) |
| `operators/decals.py` | Decal placement/management/bake/library/trim/atlas + v1.7 create/match/retrim/conform/transfer + editable library (`HARDFLOW_OT_place_decal/select_decal/remove_decal/bake_decal/load_decal_image/load_height_map/library_place/load_trim_sheet/atlas_decals/match_decal/retrim_decal/conform_decal/transfer_decal/create_decal/library_rename/library_delete`). `place_decal` also takes a **`region_index`** into the sheet's custom `hardflow_trim` regions (v1.16): a whole-image / equal-grid-cell / custom-region sub-rect all flow through the one `_uv_rect`/`_wh` path, Up/Down cycles regions; its `_build_decal` threads the height-map prefs (`decal_height_image`/`decal_bump_strength`/`decal_height_invert`) into `make_image_decal`. `load_height_map` loads a grayscale image and points `decal_height_image` at it |
| `operators/trim_editor.py` | **Trim Sheet UV editor (v1.16):** the region data model (`HARDFLOW_TrimRegion`/`HARDFLOW_TrimSheet` PropertyGroups stored on `bpy.types.Image.hardflow_trim`; `Scene.hardflow_trim_image` points at the active sheet) + the interactive modal `HARDFLOW_OT_trim_editor` (draws the sheet as a screen-space canvas, LMB-drag = new region, drag handles = resize, click = select/move, `C`/`Shift+C` = guillotine split, `X` = delete, `A` = add, `Tab` = next, `G`/`[ ]`/wheel = snap, Enter/Esc = confirm/cancel-via-snapshot; all rect math via `core/atlas`) + region-management ops (`HARDFLOW_OT_load_trim_image`/`trim_region_add`/`trim_region_remove`/`trim_grid_regions`/`place_trim_region`/`retrim_region`) + **chroma-key background removal** (`HARDFLOW_OT_trim_chroma_key`: make a key colour transparent — eyedropper or corner-sample, tolerance + edge-softness feather, copy `<name>_cutout` (regions carried) or in-place; numpy fast path + `atlas.chroma_key` fallback) |
| `operators/assets.py` | INSERT placement (auto-scale + insert-grid snap, v1.8) + library + mark + material INSERT + asset-pack export (`HARDFLOW_OT_place_asset/load_asset/asset_library_place/mark_asset/material_insert/export_asset`) |
| `ui/draw.py` | GPU + blf helpers: shapes/points/fills/grid, the **framed HUD** (`draw_hud` with a bordered panel + optional accent `title`/header — every modal tool's premium overlay), the viewport-guide primitives (`draw_rect_outline`, `draw_rect_fill`, `draw_guide_line`, `draw_dashed_line`, `draw_snap_ring`, `draw_mirror_plane`, `fade_color` for translucent / fade-in overlays), plus **`draw_image`** (a GPU texture as a screen-space quad — the trim-editor canvas) and **`draw_text`** (a single blf label — per-region names), and the **v1.16+ Module 2 polish** — **`draw_shortcut_bar`** (a premium translucent bottom bar of `[KEY] Label` chips with a live accent = engaged/current state) + **`draw_alignment_guides`** (dashed full-span guides when the cursor is square with a placed point), both packing/aligning via the pure `core/hud.py`; **`draw_snap_marker`** (the shared ring + faded-dot "snapped here" marker — the UX-overhaul unification every draw tool now uses instead of a bare dot); and the **UX-Track-1 native-feel pass** — `_ui_scale` multiplies every size/pad by `preferences.system.ui_scale` (hiDPI-constant), `_theme_hud_colors`/`_theme_bar_colors` pull the panel/bar colors from the active theme (`_contrast_text` picks a legible active-key glyph; hardcoded palette kept as the headless fallback), and **`draw_cursor_label`** renders the live size/distance in a pill at the cursor (`draw_shortcut_bar` gained an `accent` arg) |
| `ui/shelf.py` | **Viewport Asset Shelf (v1.23):** `HARDFLOW_AST_library` (VIEW_3D, Object Mode) — the wide preview strip Blender uses for brushes/poses, now the home of the decal + INSERT library. ONE shelf, not two: a shelf region shows a single shelf type at a time, so it accepts both kinds (`asset_poll` → id_type in IMAGE/OBJECT, which also lets the user's OWN image/object assets through) and `HARDFLOW_OT_shelf_place` dispatches on the clicked asset's `id_type` — IMAGE → `_asset_image` (uses `local_id`, else appends that one image from `full_library_path`) → `place_decal(image_name=)`; OBJECT → `place_asset(filepath=, object_name=)`. Reads `context.asset` (the AssetRepresentation) and declares the three asset-reference props Blender assigns. **Not** `DEFAULT_VISIBLE` — an add-on should not push a shelf into every viewport (View ▸ Asset Shelf opens it) |
| `ui/keys.py` | Every modal tool's keys, as tables: the F1 list and the Help panel read them |
| `ui/widgets.py` | Panel pieces used in more than one place (`live_toggle`, `cut_values`) |
| `ui/pie.py` | Categorized pie system: main pie (Cut/Push-Pull/Offset heroes + category openers + Apply Cutters) + Boolean/Build/Edit/Curves sub-pies (`HARDFLOW_MT_pie`, `HARDFLOW_MT_pie_boolean/build/edit/curves`); `_draw`/`_open` helpers. Same Boolean→Build→Edit→Curves category order as the header menu + N-panel |
| `ui/menu.py` | 3D-View header dropdown covering every tool incl. Decals/Assets; data-driven `*_ITEMS` tables + submenus (Boolean/Build/Edit/Curves/Display/Decals/Assets — Edit = Push-Pull/Offset/Edge-Bevel/Loop-Cut) (`HARDFLOW_MT_menu`, `HARDFLOW_MT_menu_*`); `register`/`unregister` add the header hook |
| `ui/panel.py` | **Sidebar, split into three workflow tabs (v1.23)** — it had grown to 17 panels with 13 of them siblings under one tab and ~83 buttons, tools and settings competing at the same level. Now: **Hardflow** (model it — the Boolean hero open, with Build / Edit / Curves / **Settings** folded under it; `HARDFLOW_PT_settings` is an empty grouping panel that adopts Snapping, Cutter Options, Gizmos and Help), **HF Detail** (dress it — Decals ▸ library + trim, Assets ▸ library) and **HF Output** (finish it — Game-Ready, Cutters, Modifier Stack, Display). Exactly one panel opens per tab; Build and Game-Ready `poll()` Object Mode so they vanish rather than grey out. A sub-panel's parent must share its `bl_category` AND be registered first, so `_classes` lists the panels grouped by tab, parents before children; `test_sidebar_is_grouped_into_three_workflow_tabs` pins all of that. Original notes: N-panel in Boolean→Build→Edit→Curves→Display order (matches the pie + header menu): Boolean draw (Cut/Slice/Make/Intersect/Join/Knife + Circle/N-gon/Slot/Star/Arc shapes + Boolean-Selected + Apply Cutters), Build (cube/plane/cylinder/cone/sphere/tube + sketch faces + grid/guide/loft), Edit (Push/Pull/Offset/Edge-Bevel/Loop-Cut), Curves (pipe/cable/sweep), display + material rows, snap settings, **Cutter Options** (v1.13 prefs-backed inset/bevel/array/live-preview), **modifier-stack manager** (v1.5), **gizmo toggles** (v1.10), cutter list. The **UX/UI overhaul** made Build/Edit/Curves/Display their own **foldable sub-panels** (Boolean Draw stays the always-visible hero), added a dismissible **Quick Start** onboarding card (`_draw_quickstart`, `show_quickstart` pref) + a **Help & Shortcuts** cheat-sheet panel, a premium **Grid/Vertex/Surface** snap toggle row + boxed groups in the snap panel, and a readable Cutter-Options live-keys legend (`HARDFLOW_PT_tools/build/edit/curves/display/help/gizmos/snap/cutter_options/modifiers/cutters`). **UX Track 3** reworked the Boolean section into a persistent **Mode dropdown + hero Draw button + 3×2 shape grid** (`DRAW_MODE_ITEMS`/`DRAW_SHAPE_ITEMS`, the `Scene.hardflow_draw_mode` prop registered by module-level `register`/`unregister`) so any operation × shape is one click, plus a "Boolean & Edit need an active mesh" poll hint. The **v1.21 Curves upgrade** added the Profile/Detail object pickers (`Scene.hardflow_profile_object`/`hardflow_detail_object`, registered here) + the Detail Along Path button to the Curves sub-panel |
| `gizmos/__init__.py` | Gizmo subsystem registration (v1.10): `HARDFLOW_GizmoSettings` (Scene-stored toggles `show`/`move`/`rotate`/`scale`/`bevel`/`push_pull`) + its own `register`/`unregister` (gizmo classes via `register_class`, Workspace Tools via `tools.register`), called from the add-on `__init__` |
| `gizmos/shapes.py` | Pure custom-gizmo geometry, stdlib math only (`arrow_tris` — +Z shaft+cone triangle soup for the Push/Pull handle; `ring_tris` — flat XY annulus for the Offset handle, wound BOTH ways so it is visible from either side of a face, inner radius clamped at 0 so an over-wide ring cannot invert). Unit-tested via `tests/test_core.py`'s `_load(name, package)`, the one non-`core/` stdlib module it loads |
| `gizmos/custom.py` | Custom modal Gizmos: `HARDFLOW_GT_drag_inset` (v1.23 **Offset** handle — a flat ring lying IN the selected face's plane; the drag is measured along an in-plane axis so pulling the ring toward the centre grows the inset, where an arrow out of the surface would read as extrude. Same snapshot→restore→re-inset→keep/rollback contract and the same modal exception guard as the extrude gizmo) and `HARDFLOW_GT_drag_extrude`: drag a face along its normal to extrude it live (snapshot/restore in invoke/modal/exit, reuses `core.geometry` extrude + `core.raycast.closest_axis_distance` — the gizmo form of `operators/push_pull.py`) |
| `gizmos/groups.py` | GizmoGroups — persistent `HARDFLOW_GGT_persistent` (toggle-gated; hides handles per mode) + per-tool `HARDFLOW_GGT_move/rotate/scale/bevel/push_pull` **+ v1.23 `mirror`/`offset`/`loop_slide`**. **Mirror** (`_make_mirror`/`_place_mirror`, Object Mode): three `GIZMO_GT_primitive_3d` PLANE handles, offset along their own axis so they don't pile up at the origin, each `target_set_operator("object.hardflow_mirror")` with `axis`/`mode` preset — a click, not a drag, because mirroring is a discrete choice, and going through the operator inherits its F9 panel + managed HF_Mirror. **Offset** (`_setup_offset`, Edit Mode): lays the custom ring gizmo in the selected faces' plane, drag axis = the ring's local +X (in-plane). **Loop slide** (`_make_loop_slide`/`_setup_loop_slide`, Edit Mode): an arrow at the selected edges' midpoint wrapping the BUILT-IN `transform.edge_slide` — the slide half of Loop Cut, reusing Blender's snapping/numeric entry for the same reason Move/Rotate/Scale wrap transform operators. Both Edit-Mode setups hide when nothing is selected and are skipped mid-drag. Move/Rotate/Scale wrap built-in `transform.translate/rotate/resize` (arrow/dial via `target_set_operator` + `constraint_axis`); Bevel drives an `HF_Bevel` width via `target_set_handler` (`_bevel_get`/`_bevel_set`); shared `_make_*`/`_axis_basis`/`_setup_pushpull` builders |
| `gizmos/tools.py` | Workspace Tools (toolbar T): `HARDFLOW_T_draw` (the persistent draw tool) + `move/rotate/scale/bevel` + **`mirror`** (Object, gizmo) + `push_pull` (Object, launches the raycast modal) + `push_pull_edit` / **`offset_edit`** / **`loop_slide_edit`** (Edit Mesh, gizmos); `register`/`unregister` wrap `register_tool` defensively (it can raise headless). The `after` anchor is `builtin.transform` and is gated by `_anchor_is_standalone` (via `_toolbar_items`): `register_tool` splices an `after` match into the *group tuple* it was found in, so anchoring on a grouped id (`builtin.scale` lives in the `(scale, scale_cage)` group) buried the tools in that dropdown and, with `separator=True`, wrote a bare `None` inside the group -- which Blender's own `_tool_get_group_by_id` walks unguarded, raising `AttributeError: 'NoneType' object has no attribute 'idname'` on every toolbar redraw (issue #4). A grouped/missing anchor now degrades to appending |
| `ui/decal_panel.py` | N-panel "Decals" section: place by type + decal list (`HARDFLOW_PT_decals`) |
| `ui/decal_library.py` | N-panel "Decal Library" section: image icon grid (`HARDFLOW_PT_decal_library`, `bpy.utils.previews`) |
| `ui/trim_panel.py` | N-panel "Trim Sheet Editor" section under Decals (v1.16): pick/load the active sheet (`Scene.hardflow_trim_image`), open the editor, seed regions from a grid, and manage the carved regions — place one as a decal / re-trim a placed decal / rename / remove; **Remove Background…** (chroma-key) button (`HARDFLOW_PT_trim`) |
| `ui/asset_panel.py` | N-panel "Assets" + "Asset Library" sections (`HARDFLOW_PT_assets/asset_library`) |
| `docs/record_demos.py` | Records the README clips (`docs/gifs/`): plays simulated mouse/keys into the real tools in a Blender window (`--enable-event-simulate`), then stitches the screenshots with Pillow. Re-record after a visible UI change |
| `tools/ui_strings.py` | Lists interface strings without a Turkish entry (`--unused`: entries nothing shows). Reads the source with `ast`, no Blender |
| `tools/make_library.py` | Generator for the bundled starter library (dev tool; excluded from the release zip). Draws the decal PNGs with a built-in stdlib PNG encoder (zlib + struct) on a 4x supersampled canvas — so the image half runs in plain CPython, no Blender and no third-party packages — and models the INSERT kit with bmesh when run inside Blender (`blender -b -P tools/make_library.py -- all`). Everything is generated in-house, so the shipped library is the project's own work under the same GPLv3 as the code |
| `library/` | The shipped starter content (**is** in the release zip), and also a registered **asset library** (`blender_assets.cats.txt` declares the Hardflow/Decals + Hardflow/INSERTs catalogs; `preferences.register_asset_library()` adds the folder to `filepaths.asset_libraries` on register and removes it on unregister, gated by the `use_asset_library` pref, matched by PATH so a user's own entry is never duplicated or deleted). `catalog/decals.blend` republishes the PNGs as packed, marked, previewed image assets, because a shelf browses assets inside .blend files and never loose files: `decals/` 16 hard-surface decal PNGs (grayscale+alpha, so the luminance doubles as the POM/bump height map), `trims/` one 4x4 trim sheet laid out to match `atlas.slice_grid(4, 4)` exactly, `assets/` 8 INSERT `.blend` kit parts, plus `ABOUT.txt` (provenance + how to regenerate). Treated as read-only: the library grid hides rename/delete for bundled items and the asset-pack export refuses to write here |
| `tests/test_core.py` | Pure core tests without Blender (`python tests/test_core.py`) |
| `tests/test_blender.py` | Headless runtime tests for bpy-dependent core + non-modal operators (`blender --background --python tests/test_blender.py`) |
| `tests/manual_checklist.md` | Click-through checklist for the modal tools the headless suite can't reach (draw, Push/Pull, Offset, pie + header menu) |

## Registration rule

Every new class must be added to the `_classes` tuple in `__init__.py`,
otherwise it won't be registered. Keymaps live in `keymaps.register_keymaps()`;
users can rebind them from the standard Blender keymap editor in preferences.

**Non-class registrations** (Scene/Image properties, translation catalogs,
header hooks, previews) live in their own module's `register`/`unregister`, all
called from `__init__.register()`/`unregister()`: `menu`, `decal_library`,
`panel` (the `Scene.hardflow_draw_mode` prop + the Curves
`Scene.hardflow_profile_object`/`hardflow_detail_object` pointers),
`translations` (the tr_TR `bpy.app.translations` catalog), plus the
`Image.hardflow_trim` / `Scene.hardflow_trim_image` pointers set inline in
`__init__`.

**Gizmos are the exception:** `Gizmo`/`GizmoGroup` classes and `WorkSpaceTool`s
register through `gizmos.register()` (called from the add-on `__init__`), *not*
the `_classes` tuple — gizmos use `register_class` but tools use
`register_tool`. Note registered gizmo classes are **not** exposed on
`bpy.types.<Name>`; look them up with
`bpy.types.GizmoGroup.bl_rna_get_subclass_py("HARDFLOW_GGT_…")`.

## Blender API constraints (4.2 LTS+ target)

- 2D drawing shader: `'UNIFORM_COLOR'` / `'POLYLINE_UNIFORM_COLOR'`.
  **DO NOT USE `'2D_UNIFORM_COLOR'`** (removed in 3.x).
- `blf.size(font_id, size)` — no legacy dpi parameter.
- `batch_for_shader` primitives: `LINE_STRIP`, `LINES`, `TRIS`, `POINTS`.
  **Do not use `LINE_LOOP` / `TRI_FAN`** (deprecated).
- For context override, use `with context.temp_override(...)`.

## Development loop

For fast iteration without re-zipping, set up a symlink:

```bash
ln -s "$(pwd)" ~/.config/blender/4.2/extensions/user_default/hardflow
```

To load a change in Blender: `F3 > Reload Scripts` or disable/enable the addon.
Keep the System Console open (Window > Toggle System Console).

Note: `bpy` does not run outside Blender; unit tests run inside Blender's Python
or headless via `blender --background --python test.py`. Most `core/` modules can
be tested with bpy mocked out (a deliberate design choice).

## Releasing

A release is a tag plus a store update, and the store half is the one that gets
forgotten:

1. Bump `version` in `blender_manifest.toml`, write the `CHANGELOG.md` section,
   commit, then tag `v<ver>` and push the tag — `.github/workflows/release.yml`
   builds the zip and publishes the GitHub Release.
2. **Update `docs/extensions-listing.md` and extensions.blender.org in the same
   pass.** §1 of that file is the release-notes box, §2 is the listing
   description, and the platform is the only place that text lives — it drifted
   two releases behind in silence once already (the 1.21 copy was still up when
   1.23 shipped). That file also carries the upload steps, the auto-approval
   rule and the platform's 2-hour re-upload lockout.
3. Update this file's "What the project is" and `ROADMAP.md`.

## Conventions

- Class names: `HARDFLOW_OT_*` (operator), `HARDFLOW_MT_*` (menu),
  `HARDFLOW_Preferences`.
- Operator `bl_idname`: `mesh.hardflow_*` or `object.hardflow_*`.
- PEP 8, ~90 character lines.
- License GPLv3 — applies to new files too.
