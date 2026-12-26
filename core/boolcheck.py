# Pure verdict on a boolean result: did the solver actually do the job? A
# modifier apply only raises on setup errors -- a solver that chokes on the
# geometry returns an empty or untouched mesh and looks like a success. The
# bpy side (core/boolean.mesh_signature) measures, this decides.
#
# A signature is (vert_count, face_count, stats): `stats` are per-axis means
# and mean squares of the vertex positions, so the comparison is independent of
# vertex order (solvers reorder an unchanged mesh).
#
# Layer rule: stdlib only, no bpy.
import math

OK = 'OK'
EMPTY = 'EMPTY'
UNCHANGED = 'UNCHANGED'


def same_signature(a, b, rel_tol=1e-6):
    """True when two signatures describe the same geometry: equal counts and
    position stats equal within `rel_tol` of the mesh's own magnitude."""
    if a[0] != b[0] or a[1] != b[1]:
        return False
    if len(a[2]) != len(b[2]):
        return False
    return all(math.isclose(x, y, rel_tol=rel_tol, abs_tol=1e-9)
               or abs(x - y) <= rel_tol * _scale(a, i)
               for i, (x, y) in enumerate(zip(a[2], b[2])))


def _scale(sig, index):
    """Tolerance scale for stat `index`: the mesh's RMS size (its square for the
    mean-square half), so a mean near zero isn't held to a zero tolerance."""
    half = len(sig[2]) // 2
    mean_sq = sum(sig[2][half:])
    return mean_sq if index >= half else math.sqrt(max(mean_sq, 0.0))


def classify(before, after):
    """EMPTY when a mesh that had faces lost them all, UNCHANGED when nothing
    moved, else OK."""
    if before[1] > 0 and after[1] == 0:
        return EMPTY
    if same_signature(before, after):
        return UNCHANGED
    return OK
