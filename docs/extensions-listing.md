# extensions.blender.org — Listing Content

The copy that is **live** on the
[listing page](https://extensions.blender.org/add-ons/hardflow/), kept here so
it stops drifting behind the code — it was still describing 1.21 when 1.23
shipped. The platform is the only place this text lives, so update this file
and the listing in the same pass whenever a release adds something worth
naming.

**Text below: 1.24.1, prepared 2026-12-27 and not uploaded yet.** The page still shows
1.23.0 (synced 2026-11-30); 1.24.0 was only released on GitHub, so the notes below
cover both. Change this line once 1.24.1 is up.

Images are generated; regenerate them any time with:

```
"F:\...\blender.exe" --background --factory-startup --python promo/render_listing_images.py
```

(add `-- --only featured|shapes|radial|curves|icon` to re-render one image).
Outputs land in `promo/out/`.

## How a new version goes up

1. Build and check the zip:
   `blender --command extension build --source-dir . --output-dir dist`, then
   `blender --command extension validate dist/hardflow-<ver>.zip`. The
   manifest's `[build] paths_exclude_pattern` mirrors the release workflow's
   rsync list, so this zip and the GitHub release asset carry the same payload.
2. Listing page → **Edit** → **Upload New Version**
   (`/add-ons/hardflow/manage/versions/new/`): the zip plus the terms checkbox.
3. A new version of an already-approved add-on whose manifest permissions have
   not changed is **auto-approved** — it goes live on save, with no moderation
   wait. (A permissions change does go to the queue.)
4. On the finalize page, paste §1 into **Release notes** and Save. Leave
   *Max. Blender Version* empty: latest is supported by default.
5. After a version is published, **no new version can be uploaded for 2 hours**
   — so review the zip before step 2, not after.
6. If §2 changed, save it from the **Edit** page as well; the icon, featured
   image and preview slots survive that save untouched.

---

## 1. Release notes (the "Release notes" box, Markdown)

Only the version being uploaded goes in this box; the full history lives in
`CHANGELOG.md`. For **1.24.1** (with 1.24.0, which the platform never got):

```markdown
**Cuts you can see, set and change.**

**Set the depth with the mouse**: draw the shape, move for the depth, click.
Clicking at once cuts all the way through. You can turn the step off in the
preferences.

**Live cuts stay editable**: width, height, depth, corners, rotation, array and
mirror are in the sidebar's new **Cuts** section, with a Live / Permanent switch
above it.

**Cut presets**: M3-M8 screw holes, a nut pocket, a slot, pockets and a vent, placed
with one click. Save your own from any live cut.

**Easier to learn**: one short status line and the few keys that matter while you
work, and **F1** for every key of the running tool. There is a right-click menu, and
the toolbar's Draw tool has its settings in the header.

**Your units, your language**: lengths follow the scene's unit and can be typed with
one (`5mm`, `3in`). The interface is also available in Turkish.

**Surface From Curves**: loft through sections, fill four joined curves, or sweep a
profile along two rails.

**HardFlow Mode is now part of the Draw tool**: Ctrl+Shift+X starts Draw with a
polygon on Knife, and Tab goes on to the other operations.

**Fixed**

- A cable hung with gravity bends around the edges it rests on instead of cutting
  through them.
- Push/Pull and Offset in Edit Mode could undo the work done since entering it.
- A boolean that erases the model or changes nothing now rolls back and says so.
- Cutting one linked duplicate no longer changes the others.
- A cut with a set depth on a surface goes the full depth, not half.
- Offset, Edge Bevel and the bake cage use real sizes on scaled objects.
- Many more; the full list is in the changelog.
```

---

## 2. Listing description (the main "Description" field, Markdown)

For **1.24.1**; paste it into the Description field:

```markdown
Hardflow is one free GPLv3 extension for Blender 4.2+ covering the whole
hard-surface loop — draw-to-cut booleans, precision snapping, direct modeling,
curves, decals, kitbash assets, and the game-ready UV/bake pass — in a single
add-on.

### ✂️ Boolean workflow

- **Draw-to-cut** — Box / Circle / Polygon / N-gon / Slot / Star / Arc /
  **Vent (grill)** shapes, with Cut / Slice / Make / Join / Intersect / Face /
  Knife modes — in Object **and** Edit Mode. Press-drag-release or click-click,
  whichever your hands already know.
- **Mouse depth & presets** — draw the shape, move for the depth, click. M3–M8
  screw holes, slots, pockets and a vent are built in, and you can save your own.
- **Editable cuts** — a live cut keeps its size, depth, corners, rotation, array
  and mirror as values in the sidebar.
- **Precision** — world-scale (meter) grid snap, vertex/edge snap, angle lock,
  a rotatable drawing plane, live grid density, and **numeric exact-size entry**
  (type a dimension, with a unit if you like: `5mm`).
- **In-draw ops** — inset, array (linear or **radial bolt-circle**), mirror,
  bevel-on-cut, in-plane rotation, and stamp/repeat, all while drawing — plus a
  **live boolean preview** of the real result before you commit
  (high-poly-friendly: it culls non-intersecting targets and skips idle frames).
- **Panel lines** — select edges, get a recessed **groove** seam or a raised
  **weld bead** in one click; open strips, closed loops, and T/X junctions all
  resolve cleanly — destructively or as live cutters.
- **Non-destructive** — live cutters in their own collection + a modifier-stack
  manager; bake when ready.

### 🧱 Modeling

- **Build & direct modeling** — cube / plane / cylinder / cone / sphere / tube
  primitives, Push/Pull, Offset, Object-Mode Edge Bevel + Loop Cut, a
  construction grid, guides, and loft/bridge.
- **Mirror** (`Alt+X`) — one press. The axis comes from how you are looking at
  the model and the half you can see is the half that is kept, so there is
  nothing to pick: live Mirror modifier or real welded geometry (Bisect), with
  the pivot at the object origin, the 3D cursor or another object.
- **One undo step per tool** — a whole tool session commits as **one** Blender undo
  step.
- **Smart Bevel** — drops support/holding loops so the edge survives
  Subdivision; topology-safe on irregular post-boolean n-gons and validated
  against a live Subdivision pass (the loop pins the flat, fillet radius ≈ the
  bevel width).
- **Gizmos** — opt-in viewport handles for move / rotate / scale / bevel /
  push-pull, mirror planes, an in-plane Offset ring and Loop Slide.

### ➰ Curves & sweeps

- **Freehand drawing** — stroke a pipe/cable/sweep path (or click it point by
  point); the ink hugs the surface and reduces to clean anchors on release, and
  `C` smooths it into a Catmull-Rom spline that commits as an **editable
  Bezier**.
- **Cable gravity settle** — the rope relaxes with **real scene collision**, so
  it drapes over obstacles and rests on your geometry.
- **Custom profiles & details** — sweep **CUSTOM cross-sections** from a mesh
  outline or a curve bevel-object, and **Detail Along Path** repeats a detail
  mesh along the curve (chain links, cable clips, corrugated hoses).
- **Surface From Curves** — loft through sections, fill four joined curves, or
  sweep a profile along two rails.

### 🎨 Decals & trim sheets

- **Full decal pipeline** — placement, PBR material, bake, image library,
  atlasing, create/match/retrim/conform + an editable library.
- **Trim-sheet UV editor** — carve a sheet into free named rectangles right in
  the viewport, with **background removal** (chroma-key a flat/green-screen
  background to transparency).
- **Heightmap decals** — a **dedicated grayscale height map** (or the color's
  own luminance) drives depth independently of the albedo: **Parallax Occlusion
  Mapping** (recessed lines slide behind their lip at grazing angles) plus a
  **normal-relief bump** for real shaded depth, with an invert-polarity toggle.

### 📦 Kitbash assets

- **INSERTs** from a .blend library with a live preview, auto-scale,
  insert-grid snap, material inserts, and asset-pack export.
- **A starter library ships with the add-on** — 16 hard-surface decals, a 4×4
  trim sheet and 8 INSERT kit parts, all generated in-house and GPLv3 like the
  code, so none of this opens as an empty grid on a fresh install (your own
  library folder still wins when you set one).
- **Asset Shelf & drag-and-drop** — the decal and INSERT library in Blender's
  own preview strip (View ▸ Asset Shelf), and dragging a PNG or a `.blend` out
  of your file manager onto a model places it under the cursor.

### 🎮 Game-ready pass

- **Game-Ready audit** — checks the selected mesh for what an engine will
  object to (unapplied or non-uniform scale, inverted normals, non-manifold
  geometry, n-gons, loose geometry, missing or out-of-range UVs, texel density)
  with a **Fix** button next to each finding it can safely repair, and
  re-measures afterwards.
- **Cut-aware UV seams** — on a boolean model the seams belong on the cut
  boundaries, and Hardflow already marked those while cutting; **Hard-Surface
  Unwrap** does seams, unwrap, island scale and packing in one go, with padding
  specified in **pixels** of the target texture.
- **Cage-based high-to-low bake** — bake the detail mesh onto the game mesh
  through a real cage built along the low poly's smooth normals, which is what
  keeps normal maps from skewing at bevelled corners.

---

The sidebar is three workflow tabs: **Hardflow** to model, **HF Detail** to
dress, **HF Output** to finish. **F1** lists every key of the tool you are in, and
the interface is available in English and Turkish.

The pure-logic core is unit-tested (210/210, no Blender needed), every bpy path
is verified headless (218 tests, a real Cycles cage bake among them) in Blender
5.3.1; the minimum is 4.2 LTS, and the modal tools' interactive feel goes
through a manual checklist — so bug reports are very welcome.

**Repo / install:** https://github.com/ugulay/hardflow

Hardflow is and stays free — it's GPLv3, and the architecture is built so
features stay isolated, so feedback and contributions are welcome.
```

---

## 3. Icon

Upload `promo/out/icon_256.png` — 256 × 256 PNG, transparent background
(a chamfered dark block with a corner notch and a glowing boolean bore).

## 4. Featured image

Upload `promo/out/featured_1920x1080.png` — 1920 × 1080 PNG, 16:9
(required for approval submission).

## 5. Preview slots (image + description per slot)

| # | File | Description to paste |
|---|------|----------------------|
| 1 | `promo/out/featured_1920x1080.png` (or a UI screenshot) | One free GPLv3 toolkit for the whole hard-surface loop — booleans, snapping, curves, decals. |
| 2 | `promo/out/preview_1_shapes.png` | Draw-to-cut booleans: Box, Circle, N-gon, Slot, Star, Arc and Vent shapes with world-scale snapping. |
| 3 | `promo/out/preview_2_radial_vent.png` | In-draw operations: radial bolt-circle arrays, vent grills and panel-line grooves. |
| 4 | `promo/out/preview_3_curves.png` | Pipes, sweeps and cables with real gravity settle — the rope drapes over scene geometry. |

At least one preview is required; the order above tells the story
(hero → shapes → in-draw ops → curves).

**Strongly recommended extras** (converts better than stills — the form also
accepts MP4):

- a 10–20 s screen capture of **drawing a cut** (shape → live preview → commit),
- the **cable gravity settle** (`G`) landing on scene geometry,
- a **vent + radial array** drawn in one go.

Keep clips 16:9 (1920×1080), no music needed. Suggested slot descriptions:
"Draw a shape, watch the live boolean preview, commit — all snapped to the
world grid." / "Cable gravity settle: the rope collides with and rests on your
scene."

Real viewport screenshots (N-panel open + the framed HUD visible) also make
good preview slots — grab them while running `tests/manual_checklist.md`.

---

## 6. Other form fields (for reference)

- **Tagline** (from `blender_manifest.toml`): "Open source hard surface
  boolean modeling toolkit" (64-char limit on the site).
- **Website**: https://github.com/ugulay/hardflow
- **Tags**: Modeling, Mesh, Object (already in the manifest).
- **License**: GPL-3.0-or-later (already in the manifest).
