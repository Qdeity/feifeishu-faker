"""Build the three-view "Furry Professor" character from geometric primitives.

The build is deliberately procedural and entirely mesh based: no reference image
is loaded into the scene, and no texture trick is used.  All sizes are expressed
in a working coordinate system where 100 reference pixels = 1 Blender unit.
Front faces -Y; +X is screen right in the front view.  The character is a visual
interpretation of the supplied three-view sheet, not a metrically calibrated scan.

Run:
    blender -b --factory-startup --python scripts/build_model.py
"""

from pathlib import Path
import math
import time
import bpy
import bmesh
from mathutils import Vector, Matrix


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
BLEND_PATH = PROJECT / "furry_professor.blend"
TAU = math.tau
RAD = math.radians


# ---------------------------------------------------------------------------
# Scene bootstrap
# ---------------------------------------------------------------------------

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.name = "FurryProfessor_Turnaround"
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 0.25


def make_collection(name, parent):
    col = bpy.data.collections.new(name)
    parent.children.link(col)
    return col


ROOT_COLL = make_collection("FurryProfessor", scene.collection)
BODY_COLL = make_collection("01_Body_Head", ROOT_COLL)
FACE_COLL = make_collection("02_Face", ROOT_COLL)
MARK_COLL = make_collection("03_Fur_Markings", ROOT_COLL)
ARM_COLL = make_collection("04_Arms_Feet", ROOT_COLL)
GLASS_COLL = make_collection("05_Glasses", ROOT_COLL)
HAT_COLL = make_collection("06_Beret_Ears", ROOT_COLL)
STUDIO_COLL = make_collection("STUDIO_RenderRig", scene.collection)


# ---------------------------------------------------------------------------
# Materials: simple matte colours only (plus a very light procedural nap bump)
# ---------------------------------------------------------------------------

def srgb(hexstr):
    h = hexstr.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
                 for v in c) + (1.0,)


def make_mat(name, hexcol, rough=0.65, spec=0.32, sheen=0.0, coat=0.0,
             metallic=0.0, alpha=1.0, emission=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = srgb(hexcol)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    for key, val in (
        ("Specular IOR Level", spec),
        ("Sheen Weight", sheen),
        ("Sheen Roughness", 0.55),
        ("Coat Weight", coat),
        ("Coat Roughness", 0.12),
        ("Alpha", alpha),
    ):
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = val
    if emission is not None:
        bsdf.inputs["Emission Color"].default_value = srgb(emission)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    mat.diffuse_color = srgb(hexcol)
    if alpha < 1.0:
        try:
            mat.surface_render_method = "DITHERED"
        except Exception:
            pass
    return mat


def add_nap(mat, scale=90.0, strength=0.13, distance=0.018):
    """Fine, procedural only bump; gives soft cloth a little tooth without texture."""
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if not bsdf:
        return
    tex = nt.nodes.new("ShaderNodeTexNoise")
    tex.name = "Procedural_Felt_Nap"
    tex.inputs["Scale"].default_value = scale
    tex.inputs["Detail"].default_value = 2.5
    tex.inputs["Roughness"].default_value = 0.68
    bump = nt.nodes.new("ShaderNodeBump")
    bump.name = "Very_Soft_Nap_Bump"
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = distance
    nt.links.new(tex.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


def add_variegation(mat, dark_hex, light_hex, scale=4.2):
    """Low-contrast, object-space colour mottling to suggest mottled plush fur."""
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if not bsdf:
        return
    coord = nt.nodes.new("ShaderNodeTexCoord")
    tex = nt.nodes.new("ShaderNodeTexNoise")
    tex.name = "Procedural_Fur_Mottle"
    tex.inputs["Scale"].default_value = scale
    tex.inputs["Detail"].default_value = 4.0
    tex.inputs["Roughness"].default_value = 0.62
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.name = "Soft_Coat_Tint_Ramp"
    ramp.color_ramp.elements[0].position = 0.30
    ramp.color_ramp.elements[0].color = srgb(dark_hex)
    ramp.color_ramp.elements[1].position = 0.70
    ramp.color_ramp.elements[1].color = srgb(light_hex)
    nt.links.new(coord.outputs["Generated"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])


MAT = {
    "fur": make_mat("MAT_Fur_Warm_Grey", "#978c86", rough=0.88, spec=0.18, sheen=0.22),
    "fur_ear": make_mat("MAT_Fur_Ear_Outer", "#9d928d", rough=0.88, spec=0.18, sheen=0.24),
    "pale": make_mat("MAT_Fur_Pale_Markings", "#c4bab4", rough=0.9, spec=0.16, sheen=0.23),
    "spot": make_mat("MAT_Belly_Spot", "#6f6864", rough=0.86, spec=0.18, sheen=0.14),
    "charcoal": make_mat("MAT_Hands_Feet_Charcoal", "#48423f", rough=0.86, spec=0.22, sheen=0.16),
    "pink": make_mat("MAT_Ear_Inner_Pink", "#d5a69f", rough=0.8, spec=0.2, sheen=0.18),
    "nose": make_mat("MAT_Nose_Taupe", "#aa9e98", rough=0.58, spec=0.3, sheen=0.08),
    "nostril": make_mat("MAT_Nostril_Recess", "#251e1c", rough=0.72, spec=0.12),
    "lip_upper": make_mat("MAT_Upper_Lip", "#736864", rough=0.58, spec=0.28, sheen=0.06),
    "lip_lower": make_mat("MAT_Lower_Lip", "#b1a49e", rough=0.54, spec=0.3, sheen=0.06),
    "lip_light": make_mat("MAT_Lower_Lip_Highlight", "#b1a59f", rough=0.5, spec=0.3, sheen=0.05),
    "seam": make_mat("MAT_Mouth_Seam", "#2c2422", rough=0.75, spec=0.12),
    "whisker": make_mat("MAT_Whisker_Dots", "#665c57", rough=0.8, spec=0.12),
    "eye_white": make_mat("MAT_Eye_Sclera", "#ede8e3", rough=0.28, spec=0.38, coat=0.12),
    "iris": make_mat("MAT_Iris_Dark_Brown", "#2e2724", rough=0.26, spec=0.42, coat=0.12),
    "pupil": make_mat("MAT_Pupil_Black", "#0d0b0a", rough=0.22, spec=0.42, coat=0.18),
    "highlight": make_mat("MAT_Eye_Catchlight", "#ffffff", rough=0.1, spec=0.3,
                          emission="#ffffff", emission_strength=1.2),
    "lid_dark": make_mat("MAT_Upper_Lid_Fold", "#796e68", rough=0.82, spec=0.18, sheen=0.12),
    "lid_pale": make_mat("MAT_Lower_Eyelid_Pad", "#bfb4ae", rough=0.82, spec=0.18, sheen=0.18),
    "frame": make_mat("MAT_Glasses_Dark_Frame", "#241d1a", rough=0.3, spec=0.46, coat=0.12),
    "lens": make_mat("MAT_Glasses_Clear_Lens", "#ffffff", rough=0.035, spec=0.16, alpha=0.018),
    "beret": make_mat("MAT_Beret_Felt_Black", "#090808", rough=0.93, spec=0.11, sheen=0.07),
    "button": make_mat("MAT_Beret_Button", "#090808", rough=0.8, spec=0.18, sheen=0.05),
    "floor": make_mat("MAT_Studio_Floor", "#f5f4f1", rough=0.88, spec=0.2),
}
for key in ("fur", "fur_ear", "pale", "charcoal", "pink", "beret"):
    add_nap(MAT[key], scale=75.0 if key != "beret" else 120.0,
            strength=0.22 if key != "beret" else 0.24,
            distance=0.021 if key != "beret" else 0.012)
add_variegation(MAT["fur"], "#8f857f", "#9c918b", scale=17.0)
add_variegation(MAT["fur_ear"], "#958a85", "#a49994", scale=17.0)
add_variegation(MAT["pale"], "#bbb1ab", "#c7bdb7", scale=17.0)
add_variegation(MAT["charcoal"], "#433e3b", "#4d4744", scale=20.0)
add_variegation(MAT["pink"], "#d0a099", "#daa9a3", scale=17.0)
add_variegation(MAT["beret"], "#080707", "#100f0e", scale=22.0)


# ---------------------------------------------------------------------------
# Small numeric and mesh helpers
# ---------------------------------------------------------------------------

def pchip(xs, ys, x):
    """Shape-preserving cubic Hermite interpolation (clamped ends)."""
    n = len(xs)
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    lo, hi = 0, n - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if xs[mid] <= x:
            lo = mid
        else:
            hi = mid
    i = lo
    h = xs[i + 1] - xs[i]

    def slope(j):
        if j == 0:
            return (ys[1] - ys[0]) / (xs[1] - xs[0])
        if j == n - 1:
            return (ys[-1] - ys[-2]) / (xs[-1] - xs[-2])
        a = (ys[j] - ys[j - 1]) / (xs[j] - xs[j - 1])
        b = (ys[j + 1] - ys[j]) / (xs[j + 1] - xs[j])
        if a * b <= 0:
            return 0.0
        m = 0.5 * (a + b)
        lim = 3.0 * min(abs(a), abs(b))
        return math.copysign(min(abs(m), lim), m)

    m0, m1 = slope(i), slope(i + 1)
    u = (x - xs[i]) / h
    h00 = 2 * u ** 3 - 3 * u ** 2 + 1
    h10 = u ** 3 - 2 * u ** 2 + u
    h01 = -2 * u ** 3 + 3 * u ** 2
    h11 = u ** 3 - u ** 2
    return h00 * ys[i] + h10 * h * m0 + h01 * ys[i + 1] + h11 * h * m1


class Curve:
    def __init__(self, pairs):
        pairs = sorted((float(a), float(b)) for a, b in pairs)
        self.xs = [p[0] for p in pairs]
        self.ys = [p[1] for p in pairs]
        assert all(self.xs[i + 1] > self.xs[i] for i in range(len(self.xs) - 1))

    def __call__(self, x):
        return pchip(self.xs, self.ys, x)


def smoothstep(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3.0 - 2.0 * x)


def catmull(ctrl, per_seg=8, closed=False):
    pts = [tuple(float(v) for v in p) for p in ctrl]
    out = []
    n = len(pts)
    if closed:
        for i in range(n):
            p0, p1, p2, p3 = (pts[(i - 1) % n], pts[i], pts[(i + 1) % n],
                              pts[(i + 2) % n])
            for k in range(per_seg):
                u = k / per_seg
                out.append(tuple(0.5 * ((2 * p1[d]) + (-p0[d] + p2[d]) * u +
                                        (2 * p0[d] - 5 * p1[d] + 4 * p2[d] - p3[d]) * u * u +
                                        (-p0[d] + 3 * p1[d] - 3 * p2[d] + p3[d]) * u ** 3)
                                 for d in range(len(p1))))
        return out
    for i in range(n - 1):
        p0, p1, p2, p3 = (pts[max(i - 1, 0)], pts[i], pts[i + 1],
                          pts[min(i + 2, n - 1)])
        for k in range(per_seg):
            u = k / per_seg
            out.append(tuple(0.5 * ((2 * p1[d]) + (-p0[d] + p2[d]) * u +
                                    (2 * p0[d] - 5 * p1[d] + 4 * p2[d] - p3[d]) * u * u +
                                    (-p0[d] + 3 * p1[d] - 3 * p2[d] + p3[d]) * u ** 3)
                             for d in range(len(p1))))
    out.append(pts[-1])
    return out


def mesh_object(name, verts, faces, coll, mat=None, smooth=True, recalc=False,
                face_mats=None):
    mesh = bpy.data.meshes.new(name + "_mesh")
    mesh.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    mesh.update(calc_edges=True)
    obj = bpy.data.objects.new(name, mesh)
    coll.objects.link(obj)
    if mat is not None:
        if isinstance(mat, (list, tuple)):
            for m in mat:
                mesh.materials.append(m)
        else:
            mesh.materials.append(mat)
    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True
    if recalc:
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(mesh)
        bm.free()
    if face_mats is not None:
        for i, mi in enumerate(face_mats):
            mesh.polygons[i].material_index = mi
    mesh.update()
    return obj


def reverse_faces(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def align_front(obj):
    """Make the averaged face normal of an open patch point toward -Y."""
    me = obj.data
    me.update()
    avg = Vector((0.0, 0.0, 0.0))
    for poly in me.polygons:
        avg += poly.normal * poly.area
    if avg.y > 0:
        reverse_faces(obj)


def add_subsurf(obj, levels=1, render_levels=None):
    mod = obj.modifiers.new("Subdivision_Smooth", "SUBSURF")
    mod.levels = levels
    mod.render_levels = levels if render_levels is None else render_levels
    mod.subdivision_type = "CATMULL_CLARK"
    return mod


def add_solidify(obj, thickness=0.006, offset=-1.0):
    mod = obj.modifiers.new("Shell_Thickness", "SOLIDIFY")
    mod.thickness = thickness
    mod.offset = offset
    mod.use_rim = True
    return mod


def select_only(obj):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def join_objects(objects, name, coll=None):
    select_only(objects[0])
    for o in objects[1:]:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = name
    obj.data.name = name + "_mesh"
    if coll is not None:
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        coll.objects.link(obj)
    return obj


def make_ellipsoid(name, center, radii, coll, mat, p=2.0, nseg=48, nring=28,
                   basis=None, subsurf=0, recalc=True):
    """Superellipsoid with local axes from a 3x3 basis (columns) or world axes."""
    cx, cy, cz = center
    rx, ry, rz = radii
    if basis is None:
        U, V, W = (Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)))
    elif isinstance(basis, Matrix):
        U, V, W = (basis.col[0].to_3d(), basis.col[1].to_3d(), basis.col[2].to_3d())
    else:
        U, V, W = [Vector(b) for b in basis]
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=nseg, v_segments=nring, radius=1.0)
    origin = Vector(center)
    for v in bm.verts:
        n = v.co.normalized()
        if abs(p - 2.0) > 1e-6:
            denom = (abs(n.x) ** p + abs(n.y) ** p + abs(n.z) ** p) ** (1.0 / p)
            n = n / denom
        v.co = origin + U * (n.x * rx) + V * (n.y * ry) + W * (n.z * rz)
    if recalc:
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    coll.objects.link(obj)
    mesh.materials.append(mat)
    for poly in mesh.polygons:
        poly.use_smooth = True
    if subsurf:
        add_subsurf(obj, subsurf)
    return obj


def make_tube_path(name, points, radius, coll, mat, nseg=12, closed=False,
                   caps=True, up_hint=(0, 1, 0), face_mats=None, smooth=True):
    """Round tube lofted through a polyline using stable parallel-transport frames."""
    pts = [Vector(p) for p in points]
    n = len(pts)
    if n < 2:
        raise ValueError("tube needs at least two points")
    rads = list(radius) if isinstance(radius, (list, tuple)) else [float(radius)] * n
    tangents = []
    for i in range(n):
        if closed:
            t = pts[(i + 1) % n] - pts[(i - 1) % n]
        elif i == 0:
            t = pts[1] - pts[0]
        elif i == n - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        tangents.append(t.normalized())
    hint = Vector(up_hint)
    if abs(tangents[0].dot(hint.normalized())) > 0.95:
        hint = Vector((1, 0, 0))
    u = (hint - tangents[0] * hint.dot(tangents[0])).normalized()
    frames = []
    for i, t in enumerate(tangents):
        u = (u - t * u.dot(t))
        if u.length < 1e-6:
            u = t.cross(Vector((0, 0, 1)))
        u.normalize()
        v = t.cross(u).normalized()
        frames.append((u.copy(), v.copy()))
    verts = []
    rings = []
    for i, (p, u, v) in enumerate(zip(pts, [f[0] for f in frames], [f[1] for f in frames])):
        r = max(rads[i], 0.0005)
        ring = []
        for j in range(nseg):
            a = TAU * j / nseg
            ring.append(len(verts))
            verts.append(p + u * (r * math.cos(a)) + v * (r * math.sin(a)))
        rings.append(ring)
    faces = []
    fm = [] if face_mats is not None else None
    pairs = [(i, (i + 1) % n) for i in range(n if closed else n - 1)]
    for i, k in pairs:
        a, b = rings[i], rings[k]
        for j in range(nseg):
            jj = (j + 1) % nseg
            faces.append((a[j], a[jj], b[jj], b[j]))
            if fm is not None:
                fm.append((i, k))
    if not closed and caps:
        c0 = len(verts)
        verts.append(pts[0])
        c1 = len(verts)
        verts.append(pts[-1])
        for j in range(nseg):
            jj = (j + 1) % nseg
            faces.append((c0, rings[0][jj], rings[0][j]))
            if fm is not None:
                fm.append((-1, -1))
        for j in range(nseg):
            jj = (j + 1) % nseg
            faces.append((c1, rings[-1][j], rings[-1][jj]))
            if fm is not None:
                fm.append((-1, -1))
    return mesh_object(name, verts, faces, coll, mat, smooth=smooth, recalc=True,
                       face_mats=None)


def make_z_loft(name, rows, coll, mat, nseg=40, p=2.0, cap=True, subsurf=0):
    """Closed loft from rows (z, rx, y_front, y_back)."""
    rows = sorted(rows)
    verts, faces = [], []
    rings = []
    for z, rx, yf, yb in rows:
        yc = 0.5 * (yf + yb)
        ry = 0.5 * (yb - yf)
        ring = []
        for j in range(nseg):
            a = TAU * j / nseg
            sx, sy = math.sin(a), math.cos(a)
            if abs(p - 2.0) > 1e-6:
                sx = math.copysign(abs(sx) ** (2.0 / p), sx)
                sy = math.copysign(abs(sy) ** (2.0 / p), sy)
            ring.append(len(verts))
            verts.append((rx * sx, yc - ry * sy, z))
        rings.append(ring)
    for a, b in zip(rings[:-1], rings[1:]):
        for j in range(nseg):
            jj = (j + 1) % nseg
            faces.append((a[j], a[jj], b[jj], b[j]))
    if cap:
        z0, rx0, yf0, yb0 = rows[0]
        z1, rx1, yf1, yb1 = rows[-1]
        c0 = len(verts)
        verts.append((0.0, 0.5 * (yf0 + yb0), z0))
        c1 = len(verts)
        verts.append((0.0, 0.5 * (yf1 + yb1), z1))
        for j in range(nseg):
            jj = (j + 1) % nseg
            faces.append((c0, rings[0][jj], rings[0][j]))
            faces.append((c1, rings[-1][j], rings[-1][jj]))
    obj = mesh_object(name, verts, faces, coll, mat, smooth=True, recalc=True)
    if subsurf:
        add_subsurf(obj, subsurf)
    return obj


# ---------------------------------------------------------------------------
# Core body: pear-shaped head/torso, analytically shared by markings and limbs
# ---------------------------------------------------------------------------

# (z, half width X, front Y, back Y).  The front contour already contains the
# broad lens-shaped "face mask" from brow to chest so that its pale fur markings
# sit on one uninterrupted surface.  Nose and lips are separate protruding mesh.
BODY_TABLE = [
    (0.76, 0.08, 0.05, 0.25),
    (0.80, 0.45, -0.25, 0.62),
    (0.86, 0.95, -0.52, 0.92),
    (0.95, 1.27, -0.78, 1.20),
    (1.08, 1.42, -1.00, 1.37),
    (1.25, 1.50, -1.20, 1.53),
    (1.45, 1.55, -1.33, 1.62),
    (1.70, 1.59, -1.44, 1.70),
    (2.00, 1.65, -1.50, 1.77),
    (2.30, 1.68, -1.53, 1.80),
    (2.60, 1.72, -1.54, 1.81),
    (2.80, 1.69, -1.56, 1.82),
    (3.00, 1.66, -1.59, 1.82),
    (3.20, 1.65, -1.62, 1.82),
    (3.40, 1.63, -1.66, 1.83),
    (3.60, 1.63, -1.69, 1.83),
    (3.80, 1.63, -1.72, 1.83),
    (4.00, 1.64, -1.75, 1.83),
    (4.20, 1.65, -1.77, 1.83),
    (4.40, 1.67, -1.77, 1.83),
    (4.60, 1.69, -1.75, 1.83),
    (4.80, 1.71, -1.72, 1.82),
    (5.00, 1.72, -1.68, 1.80),
    (5.20, 1.71, -1.62, 1.78),
    (5.40, 1.67, -1.56, 1.75),
    (5.60, 1.63, -1.49, 1.72),
    (5.80, 1.58, -1.42, 1.68),
    (5.95, 1.53, -1.35, 1.64),
    (6.10, 1.46, -1.26, 1.60),
    (6.25, 1.36, -1.12, 1.56),
    (6.40, 1.20, -0.90, 1.45),
    (6.50, 0.75, -0.45, 1.05),
    (6.56, 0.08, 0.39, 0.48),
]
BODY_RX = Curve([(z, rx) for z, rx, _, _ in BODY_TABLE])
BODY_YF = Curve([(z, yf) for z, _, yf, _ in BODY_TABLE])
BODY_YB = Curve([(z, yb) for z, _, _, yb in BODY_TABLE])
BODY_P = 2.3
BODY_ZMIN, BODY_ZMAX = 0.748, 6.572


def body_front_y(x, z):
    rx = max(BODY_RX(z), 0.03)
    yf, yb = BODY_YF(z), BODY_YB(z)
    yc, ry = 0.5 * (yf + yb), 0.5 * (yb - yf)
    q = min(0.999999, abs(x) / rx) ** BODY_P
    return yc - ry * (1.0 - q) ** (1.0 / BODY_P)


def face_front_y(x, z):
    return body_front_y(x, z)


def build_body():
    nseg = 112
    nz = 224
    zs = [BODY_ZMIN + (BODY_ZMAX - BODY_ZMIN) * i / (nz - 1) for i in range(nz)]
    verts, faces, rings = [], [], []
    for z in zs:
        rx = max(BODY_RX(z), 0.015)
        yf, yb = BODY_YF(z), BODY_YB(z)
        yc, ry = 0.5 * (yf + yb), 0.5 * (yb - yf)
        ring = []
        for j in range(nseg):
            a = TAU * j / nseg
            sx, sy = math.sin(a), math.cos(a)
            sx = math.copysign(abs(sx) ** (2.0 / BODY_P), sx)
            sy = math.copysign(abs(sy) ** (2.0 / BODY_P), sy)
            ring.append(len(verts))
            verts.append((rx * sx, yc - ry * sy, z))
        rings.append(ring)
    for a, b in zip(rings[:-1], rings[1:]):
        for j in range(nseg):
            jj = (j + 1) % nseg
            faces.append((a[j], a[jj], b[jj], b[j]))
    c0 = len(verts)
    verts.append((0.0, 0.5 * (BODY_YF(zs[0]) + BODY_YB(zs[0])), zs[0] - 0.02))
    c1 = len(verts)
    verts.append((0.0, 0.5 * (BODY_YF(zs[-1]) + BODY_YB(zs[-1])), zs[-1] + 0.02))
    for j in range(nseg):
        jj = (j + 1) % nseg
        faces.append((c0, rings[0][jj], rings[0][j]))
        faces.append((c1, rings[-1][j], rings[-1][jj]))
    body = mesh_object("Body_Core_Head_Torso", verts, faces, BODY_COLL, MAT["fur"],
                       smooth=True, recalc=True)
    return body


# ---------------------------------------------------------------------------
# Front fur markings (all are thin, real mesh shells sitting on the body)
# ---------------------------------------------------------------------------

# z, half-width for the continuous pale mask: forehead -> eye area -> nose strip
# -> muzzle -> chest -> rounded belly patch.  Calibrated from the reference.
CENTRAL_MASK = [
    (0.865, 0.015), (0.885, 0.20), (0.915, 0.42), (0.96, 0.66), (1.03, 0.86),
    (1.12, 1.02), (1.24, 1.12), (1.38, 1.21), (1.55, 1.27), (1.75, 1.30),
    (1.95, 1.31), (2.15, 1.30), (2.35, 1.255), (2.55, 1.20), (2.75, 1.13),
    (2.95, 1.02), (3.10, 0.93), (3.24, 0.85), (3.42, 0.77), (3.60, 0.72),
    (3.78, 0.70), (3.95, 0.71), (4.10, 0.73), (4.25, 0.70), (4.40, 0.65),
    (4.55, 0.59), (4.72, 0.545), (4.90, 0.49), (5.10, 0.455), (5.27, 0.48),
    (5.38, 0.67), (5.48, 1.00), (5.57, 1.28), (5.68, 1.38), (5.80, 1.32),
    (5.91, 1.02), (6.02, 0.50), (6.13, 0.40), (6.24, 0.35), (6.34, 0.29),
    (6.40, 0.20),
]
CENTRAL_MASK_CURVE = Curve(CENTRAL_MASK)

# Sidereal cheek band: z, x-centre, half-width (left side; right is mirrored).
CHEEK_BAND = [
    (2.965, -0.60, 0.02), (3.04, -0.67, 0.065), (3.12, -0.76, 0.105),
    (3.20, -0.85, 0.12), (3.30, -0.90, 0.14),
    (3.34, -0.92, 0.15), (3.48, -0.98, 0.24),
    (3.66, -1.01, 0.29), (3.85, -1.05, 0.33), (4.05, -1.10, 0.355),
    (4.25, -1.17, 0.34), (4.45, -1.23, 0.31), (4.60, -1.26, 0.25),
    (4.68, -1.275, 0.17), (4.75, -1.28, 0.02),
]
CHEEK_CX = Curve([(z, cx) for z, cx, _ in CHEEK_BAND])
CHEEK_HW = Curve([(z, hw) for z, _, hw in CHEEK_BAND])


def make_symmetric_mark(name, prof, coll, mat, offset=0.004, nz=130, nu=54):
    z0, z1 = prof.xs[0], prof.xs[-1]
    verts, faces = [], []
    for iz in range(nz):
        z = z0 + (z1 - z0) * iz / (nz - 1)
        hw = max(0.007, prof(z))
        for iu in range(nu + 1):
            x = -hw + 2.0 * hw * iu / nu
            verts.append((x, face_front_y(x, z) - offset, z))
    for iz in range(nz - 1):
        for iu in range(nu):
            a = iz * (nu + 1) + iu
            b = a + 1
            c = a + (nu + 1) + 1
            d = a + (nu + 1)
            faces.append((a, b, c, d))
    obj = mesh_object(name, verts, faces, coll, mat, smooth=True)
    align_front(obj)
    return obj


def make_cheek_mark(name, sign, coll, mat, offset=0.0045):
    z0, z1 = CHEEK_BAND[0][0], CHEEK_BAND[-1][0]
    nz, nu = 72, 26
    verts, faces = [], []
    for iz in range(nz):
        z = z0 + (z1 - z0) * iz / (nz - 1)
        cx = sign * abs(CHEEK_CX(z))
        hw = max(0.007, CHEEK_HW(z))
        for iu in range(nu + 1):
            x = cx - hw + 2 * hw * iu / nu
            verts.append((x, face_front_y(x, z) - offset, z))
    for iz in range(nz - 1):
        for iu in range(nu):
            a = iz * (nu + 1) + iu
            faces.append((a, a + 1, a + nu + 2, a + nu + 1))
    obj = mesh_object(name, verts, faces, coll, mat, smooth=True)
    align_front(obj)
    return obj


def make_oval_mark(name, center_x, center_z, rx, rz, coll, mat, offset=0.006,
                   p=2.0, nseg=80, nr=18):
    verts, faces = [], []
    verts.append((center_x, face_front_y(center_x, center_z) - offset, center_z))
    rings = []
    for ir in range(1, nr + 1):
        rad = ir / nr
        ring = []
        for j in range(nseg):
            a = TAU * j / nseg
            ca, sa = math.cos(a), math.sin(a)
            if abs(p - 2.0) > 1e-6:
                ca = math.copysign(abs(ca) ** (2.0 / p), ca)
                sa = math.copysign(abs(sa) ** (2.0 / p), sa)
            x = center_x + rx * rad * ca
            z = center_z + rz * rad * sa
            ring.append(len(verts))
            verts.append((x, face_front_y(x, z) - offset, z))
        rings.append(ring)
    for j in range(nseg):
        jj = (j + 1) % nseg
        faces.append((0, rings[0][j], rings[0][jj]))
    for a, b in zip(rings[:-1], rings[1:]):
        for j in range(nseg):
            jj = (j + 1) % nseg
            faces.append((a[j], b[j], b[jj], a[jj]))
    obj = mesh_object(name, verts, faces, coll, mat, smooth=True)
    align_front(obj)
    return obj


def build_markings():
    objs = []
    objs.append(make_symmetric_mark("Marking_Face_Chest_Belly", CENTRAL_MASK_CURVE,
                                    MARK_COLL, MAT["pale"], offset=0.004))
    objs.append(make_cheek_mark("Marking_Cheek_L", -1, MARK_COLL, MAT["pale"]))
    objs.append(make_cheek_mark("Marking_Cheek_R", +1, MARK_COLL, MAT["pale"]))
    objs.append(make_oval_mark("Marking_Belly_Oval", 0.0, 2.26, 0.72, 0.275,
                               MARK_COLL, MAT["spot"], offset=0.0075, p=2.15))
    return objs


# ---------------------------------------------------------------------------
# Nose, nostrils, moustache-like upper lip, lower lip and whisker dots
# ---------------------------------------------------------------------------

def build_nose():
    parts = []
    # Nose bridge loft: z, front half width, centre Y, front-back half depth.
    bridge_rows = [
        # z, rx, yf, yb
        (4.92, 0.365, -2.03, -1.16),
        (5.10, 0.350, -2.03, -1.20),
        (5.25, 0.330, -2.00, -1.20),
        (5.40, 0.300, -1.93, -1.16),
        (5.55, 0.265, -1.83, -1.12),
        (5.70, 0.235, -1.72, -1.08),
        (5.85, 0.205, -1.62, -1.03),
        (6.00, 0.175, -1.52, -0.98),
        (6.15, 0.155, -1.44, -0.93),
        (6.30, 0.145, -1.36, -0.88),
    ]
    parts.append(make_z_loft("Nose_Bridge_Component", bridge_rows, FACE_COLL,
                             MAT["nose"], nseg=36, p=2.0))
    # Central bulbous, slightly drooping tip.
    parts.append(make_ellipsoid("Nose_Tip_Component", (0.0, -1.80, 4.925),
                                (0.385, 0.355, 0.285), FACE_COLL, MAT["nose"],
                                p=2.08, nseg=48, nring=30))
    for sign, tag in ((-1, "L"), (1, "R")):
        parts.append(make_ellipsoid(f"Nose_Ala_{tag}_Component",
                                    (sign * 0.335, -1.69, 4.805),
                                    (0.235, 0.26, 0.195), FACE_COLL, MAT["nose"],
                                    p=2.05, nseg=40, nring=26))
    nose = join_objects(parts, "Nose_Sculpt", FACE_COLL)
    rem = nose.modifiers.new("Voxel_Union_Cleanup", "REMESH")
    rem.mode = "VOXEL"
    rem.voxel_size = 0.021
    rem.use_smooth_shade = True
    try:
        rem.use_remove_disconnected = False
    except Exception:
        pass
    sm = nose.modifiers.new("Gentle_Organic_Smooth", "SMOOTH")
    sm.factor = 0.68
    sm.iterations = 7
    # Nostrils: soft dark recesses tucked under the alae.  They sit just in
    # front of the remeshed alae so the dark cavities read in both front/side.
    for sign, tag in ((-1, "L"), (1, "R")):
        mat = Matrix.Rotation(RAD(sign * 22), 3, "Z") @ Matrix.Rotation(RAD(14), 3, "X")
        make_ellipsoid(f"Nostril_{tag}", (sign * 0.300, -1.930, 4.768),
                       (0.112, 0.072, 0.070), FACE_COLL, MAT["nostril"],
                       p=2.15, basis=mat, nseg=32, nring=18)
    return nose


def build_mouth():
    # Two dark-taupe, cupid-bow upper-lip lobes plus a small centre cushion.
    # They are fused by a fine voxel remesh so that the middle has a soft dip
    # rather than the hard seam of intersecting ellipsoids.
    parts = []
    for sign, tag, rot in ((-1, "L", 13), (1, "R", -13)):
        basis = Matrix.Rotation(RAD(rot), 3, "Y")
        parts.append(make_ellipsoid(f"UpperLip_{tag}_Component",
                                    (sign * 0.320, -1.80, 3.865),
                                    (0.405, 0.185, 0.205), FACE_COLL,
                                    MAT["lip_upper"], p=2.15, basis=basis,
                                    nseg=52, nring=28))
    parts.append(make_ellipsoid("UpperLip_Centre_Component",
                                (0.0, -1.845, 3.845),
                                (0.195, 0.155, 0.135), FACE_COLL,
                                MAT["lip_upper"], p=2.1, nseg=44, nring=24))
    lips = join_objects(parts, "UpperLip_Moustache", FACE_COLL)
    rem = lips.modifiers.new("Moustache_Voxel_Fuse", "REMESH")
    rem.mode = "VOXEL"
    rem.voxel_size = 0.014
    rem.use_smooth_shade = True
    sm = lips.modifiers.new("Moustache_Soften", "SMOOTH")
    sm.factor = 0.55
    sm.iterations = 4
    add_subsurf(lips, 1)
    # Full lower lip: two slightly overlapping pillows fused into one pouty
    # form, producing the soft central cleft visible in the sheet.
    lower_parts = []
    for sign, tag in ((-1, "L"), (1, "R")):
        lower_parts.append(make_ellipsoid(
            f"LowerLip_{tag}_Component", (sign * 0.115, -1.70, 3.410),
            (0.320, 0.225, 0.232), FACE_COLL, MAT["lip_lower"],
            p=2.15, nseg=56, nring=30))
    lower = join_objects(lower_parts, "LowerLip", FACE_COLL)
    rem = lower.modifiers.new("LowerLip_Voxel_Fuse", "REMESH")
    rem.mode = "VOXEL"
    rem.voxel_size = 0.014
    rem.use_smooth_shade = True
    sm = lower.modifiers.new("LowerLip_Soften", "SMOOTH")
    sm.factor = 0.5
    sm.iterations = 3
    add_subsurf(lower, 1)
    # Dark mouth seam tucked between the two lip masses.
    seam_ctrl = [(-0.34, -1.84, 3.672), (-0.23, -1.91, 3.658),
                 (0.0, -1.945, 3.646), (0.23, -1.91, 3.658),
                 (0.34, -1.84, 3.672)]
    seam_pts = catmull(seam_ctrl, per_seg=8)
    seam_rad = [0.009 + 0.014 * math.sin(math.pi * i / (len(seam_pts) - 1)) ** 0.7
                for i in range(len(seam_pts))]
    make_tube_path("Mouth_Seam", seam_pts, seam_rad, FACE_COLL, MAT["seam"],
                   nseg=12, closed=False, caps=True, up_hint=(0, 1, 0))
    # Four whisker spots (two sizes, slightly asymmetric only in shading).
    dots = [
        ("Whisker_Dot_Upper_L", -0.275, 4.325, 0.022, 0.025),
        ("Whisker_Dot_Lower_L", -0.166, 4.188, 0.042, 0.041),
        ("Whisker_Dot_Lower_R", 0.166, 4.190, 0.042, 0.041),
        ("Whisker_Dot_Upper_R", 0.283, 4.326, 0.022, 0.025),
    ]
    for name, x, z, rr, rz in dots:
        y = face_front_y(x, z) - 0.019
        make_ellipsoid(name, (x, y, z), (rr, 0.016, rz), FACE_COLL,
                       MAT["whisker"], p=2.0, nseg=24, nring=14)


# ---------------------------------------------------------------------------
# Eyes: protruding sclera, dark iris/pupil, lid folds and under-eye pads
# ---------------------------------------------------------------------------

EYE_X, EYE_Y, EYE_Z = 0.64, -1.14, 5.965


def build_eyes():
    for sign, tag in ((-1, "L"), (1, "R")):
        ex = sign * EYE_X
        # Large ovoid eyeball embedded in the head; only its upper/front dome
        # should read as "eye white" above the lower lid pad.
        make_ellipsoid(f"Eye_White_{tag}", (ex, EYE_Y, EYE_Z),
                       (0.335, 0.34, 0.34), FACE_COLL, MAT["eye_white"],
                       p=2.08, nseg=64, nring=36, subsurf=1)
        # Iris and pupil are shallow convex discs placed onto the eyeball front.
        px = ex - sign * 0.015
        pz = EYE_Z + 0.050
        py = EYE_Y - 0.330
        make_ellipsoid(f"Eye_Iris_{tag}", (px, py, pz),
                       (0.132, 0.030, 0.138), FACE_COLL, MAT["iris"],
                       p=2.0, nseg=48, nring=24)
        make_ellipsoid(f"Eye_Pupil_{tag}", (px, py - 0.020, pz + 0.002),
                       (0.078, 0.017, 0.084), FACE_COLL, MAT["pupil"],
                       p=2.0, nseg=40, nring=20)
        make_ellipsoid(f"Eye_Catchlight_{tag}", (px - 0.035, py - 0.039, pz + 0.045),
                       (0.023, 0.011, 0.026), FACE_COLL, MAT["highlight"],
                       p=2.0, nseg=24, nring=14)
        # Big puffy pale lower lid/eye-bag.  It overlaps the lower third of the
        # sclera and produces the characteristic sleepy hooded eye silhouette.
        make_ellipsoid(f"Eye_LowerLid_{tag}", (ex, -1.35, 5.755),
                       (0.405, 0.145, 0.148), FACE_COLL, MAT["lid_pale"],
                       p=2.05, nseg=56, nring=28, subsurf=1,
                       basis=Matrix.Rotation(RAD(sign * 4.5), 3, "Y"))
        # Raised dark upper lid fold, following the top arc of the sclera.
        ctrl = []
        npts = 23
        for i in range(npts):
            a = RAD(18 + (164 - 18) * i / (npts - 1))
            ctrl.append((ex + 0.335 * math.cos(a), -1.290 - 0.020 * math.sin(a),
                         EYE_Z + 0.335 * math.sin(a) - 0.022 * math.cos(a)))
        rads = [0.024 + 0.018 * math.sin(math.pi * i / (npts - 1)) ** 0.7
                for i in range(npts)]
        make_tube_path(f"Eye_UpperLidFold_{tag}", ctrl, rads, FACE_COLL,
                       MAT["lid_dark"], nseg=14, caps=True, up_hint=(0, 1, 0))


# ---------------------------------------------------------------------------
# Glasses: tilted round rims, clear lens discs, arched bridge and temple arms
# ---------------------------------------------------------------------------

LENS_X, LENS_Y, LENS_Z = 0.70, -1.555, 5.78
LENS_R = 0.545
LENS_TILT = RAD(23.0)


def lens_point(sign, phi, radius=LENS_R):
    u = Vector((sign * math.cos(LENS_TILT), math.sin(LENS_TILT), 0.0))
    return (Vector((sign * LENS_X, LENS_Y, LENS_Z)) +
            u * (radius * math.cos(phi)) + Vector((0, 0, radius * math.sin(phi))))


def build_glasses():
    for sign, tag in ((-1, "L"), (1, "R")):
        # closed rim tube
        pts = [lens_point(sign, TAU * i / 96) for i in range(96)]
        make_tube_path(f"Glasses_Rim_{tag}", pts, 0.027, GLASS_COLL,
                       MAT["frame"], nseg=12, closed=True, caps=False,
                       up_hint=(0, 0, 1))
        # Open wire rims only: a physically transparent sheet is intentionally
        # omitted because reflections would obscure the already tiny eyes.  The
        # clear lenses are conceptually represented by the unpainted openings.
        # hinge knuckle just outside the outer rim
        hx, hy = sign * 1.195, -1.342
        make_ellipsoid(f"Glasses_Hinge_{tag}", (hx, hy, LENS_Z + 0.012),
                       (0.085, 0.065, 0.055), GLASS_COLL, MAT["frame"],
                       p=2.4, nseg=28, nring=16)
        # Temple: starts at hinge, bends around the head, ends with earpiece.
        ctrl = [
            (sign * 1.195, -1.342, 5.792),
            (sign * 1.285, -1.315, 5.802),
            (sign * 1.365, -1.130, 5.815),
            (sign * 1.440, -0.760, 5.832),
            (sign * 1.528, -0.260, 5.846),
            (sign * 1.560, 0.230, 5.842),
            (sign * 1.525, 0.555, 5.822),
            (sign * 1.455, 0.685, 5.790),
        ]
        cpts = catmull(ctrl, per_seg=8)
        make_tube_path(f"Glasses_Temple_{tag}", cpts, 0.027, GLASS_COLL,
                       MAT["frame"], nseg=12, caps=True, up_hint=(0, 0, 1))
        make_ellipsoid(f"Glasses_Earpiece_{tag}", (sign * 1.452, 0.676, 5.787),
                       (0.100, 0.125, 0.064), GLASS_COLL, MAT["frame"],
                       p=2.2, nseg=36, nring=20)
    # Arched bridge between the inner upper rims.
    bridge_ctrl = [
        (-0.205, -1.760, 5.875), (-0.165, -1.788, 5.927),
        (-0.090, -1.803, 5.967), (0.0, -1.808, 5.980),
        (0.090, -1.803, 5.967), (0.165, -1.788, 5.927),
        (0.205, -1.760, 5.875),
    ]
    bpts = catmull(bridge_ctrl, per_seg=10)
    brads = [0.029 + 0.012 * math.sin(math.pi * i / (len(bpts) - 1)) for i in range(len(bpts))]
    make_tube_path("Glasses_Bridge_Arch", bpts, brads, GLASS_COLL, MAT["frame"],
                   nseg=12, caps=True, up_hint=(0, 1, 0))
    # small round inner-rim screw bosses (each side)
    for sign, tag in ((-1, "L"), (1, "R")):
        make_ellipsoid(f"Glasses_InnerBoss_{tag}", (sign * 0.205, -1.763, 5.873),
                       (0.052, 0.036, 0.052), GLASS_COLL, MAT["frame"],
                       p=2.0, nseg=24, nring=14)


# ---------------------------------------------------------------------------
# Beret and ears
# ---------------------------------------------------------------------------

BERET_RX, BERET_RY, BERET_CX, BERET_CY = 1.46, 1.55, 0.02, 0.10
BERET_PROFILE = Curve([
    (0.00, 0.010), (0.025, 0.54), (0.060, 0.80), (0.10, 0.925),
    (0.15, 0.98), (0.22, 1.0), (0.30, 1.0), (0.38, 0.992),
    (0.46, 0.970), (0.55, 0.925), (0.64, 0.865), (0.73, 0.780),
    (0.81, 0.675), (0.88, 0.535), (0.93, 0.385), (0.97, 0.235),
    (0.992, 0.110), (1.0, 0.010),
])


def beret_bottom(y):
    # Slightly higher at the front, drooping at the back, matching the sheet:
    # the back/side views place the beret rim lower than the front view does.
    return 6.35 - 0.085 * (y + 1.55)


def beret_top(y):
    return 7.53 - 0.025 * (y + 1.0)


def build_beret():
    nseg, ns = 144, 64
    verts, faces, rings = [], [], []
    ss = [0.004 + (0.992 - 0.004) * i / (ns - 1) for i in range(ns)]
    for s in ss:
        f = BERET_PROFILE(s)
        ring = []
        for j in range(nseg):
            a = TAU * j / nseg
            # tiny low-frequency soft-fabric undulation; almost invisible
            wobble = 1.0 + 0.010 * math.cos(3 * a + 0.5) + 0.007 * math.sin(5 * a - 0.8)
            x = BERET_CX + BERET_RX * f * wobble * math.sin(a)
            y = BERET_CY - BERET_RY * f * wobble * math.cos(a)
            zb = beret_bottom(y)
            zt = beret_top(y)
            z = zb + s * (zt - zb)
            # crown softly drifts; gives the cushion an organic hand-made lean
            x += 0.022 * math.sin(math.pi * s) * math.cos(a)
            ring.append(len(verts))
            verts.append((x, y, z))
        rings.append(ring)
    for a, b in zip(rings[:-1], rings[1:]):
        for j in range(nseg):
            jj = (j + 1) % nseg
            faces.append((a[j], a[jj], b[jj], b[j]))
    cb = len(verts)
    verts.append((BERET_CX, BERET_CY, beret_bottom(BERET_CY) - 0.01))
    ct = len(verts)
    verts.append((BERET_CX, BERET_CY, beret_top(BERET_CY) + 0.015))
    for j in range(nseg):
        jj = (j + 1) % nseg
        faces.append((cb, rings[0][jj], rings[0][j]))
        faces.append((ct, rings[-1][j], rings[-1][jj]))
    beret = mesh_object("Beret_Puffed_Crown", verts, faces, HAT_COLL, MAT["beret"],
                        smooth=True, recalc=True)
    add_subsurf(beret, 1)
    # little top knob and its short stem
    make_ellipsoid("Beret_Button_Small", (0.025, -0.025, 7.638),
                   (0.103, 0.103, 0.103), HAT_COLL, MAT["button"],
                   p=2.0, nseg=40, nring=24, subsurf=1)
    make_ellipsoid("Beret_Button_Stem", (0.023, -0.010, 7.528),
                   (0.055, 0.055, 0.070), HAT_COLL, MAT["button"],
                   p=2.0, nseg=28, nring=16)
    return beret


def build_ears():
    # The ears in the middle sheet are staggered in depth: the near (+X) ear is
    # deliberately a little further back.  This resolves the otherwise impossible
    # two-ear side silhouette while keeping the symmetric front/back reading.
    for sign, tag in ((-1, "L"), (1, "R")):
        center = Vector((sign * 0.855, 0.15 if sign < 0 else 0.68, 7.38))
        R = (Matrix.Rotation(RAD(sign * 30.0), 3, "Z") @
             Matrix.Rotation(RAD(sign * 5.0), 3, "Y"))
        make_ellipsoid(f"Ear_Outer_{tag}", center, (0.45, 0.22, 0.52),
                       HAT_COLL, MAT["fur_ear"], p=2.12, nseg=56, nring=32,
                       basis=R, subsurf=1)
        # recessed-looking inner petal, set just proud of the front face
        local_c = Vector((0.0, -0.197, 0.015))
        ic = center + R @ local_c
        make_ellipsoid(f"Ear_Inner_Pink_{tag}", ic, (0.250, 0.036, 0.345),
                       HAT_COLL, MAT["pink"], p=2.05, nseg=48, nring=28,
                       basis=R, subsurf=1)


# ---------------------------------------------------------------------------
# Limbs: swept arms with dark mitten ends, upper legs, two big boxy feet
# ---------------------------------------------------------------------------

ARM_X = Curve([(0.0, 1.30), (0.15, 1.50), (0.35, 1.68), (0.55, 1.85),
               (0.74, 1.92), (0.88, 1.91), (0.96, 1.85), (1.0, 1.81)])
ARM_Y = Curve([(0.0, 0.13), (0.35, 0.12), (0.55, 0.10), (0.74, 0.07),
               (0.88, 0.035), (0.96, 0.015), (1.0, 0.005)])
ARM_Z = Curve([(0.0, 3.58), (0.15, 3.38), (0.35, 3.08), (0.55, 2.72),
               (0.74, 2.37), (0.88, 2.10), (0.96, 1.94), (1.0, 1.865)])
ARM_RP = Curve([(0.0, 0.20), (0.15, 0.27), (0.35, 0.31), (0.55, 0.325),
                (0.74, 0.315), (0.88, 0.265), (0.96, 0.18), (1.0, 0.035)])
ARM_RD = Curve([(0.0, 0.25), (0.15, 0.33), (0.35, 0.36), (0.55, 0.38),
                (0.74, 0.37), (0.88, 0.32), (0.96, 0.23), (1.0, 0.045)])
ARM_SPLIT = 0.705


def build_arm(sign, tag):
    nt, nseg = 64, 36
    verts, faces, fm = [], [], []
    rings, ts = [], []
    up_y = Vector((0, 1, 0))
    for i in range(nt):
        t = i / (nt - 1)
        c = Vector((sign * ARM_X(t), ARM_Y(t), ARM_Z(t)))
        eps = 1e-4
        t0, t1 = max(0.0, t - eps), min(1.0, t + eps)
        T = Vector((sign * (ARM_X(t1) - ARM_X(t0)), ARM_Y(t1) - ARM_Y(t0),
                    ARM_Z(t1) - ARM_Z(t0))).normalized()
        V = T.cross(up_y).normalized()
        U = up_y
        ring = []
        for j in range(nseg):
            a = TAU * j / nseg
            p = c + U * (ARM_RD(t) * math.cos(a)) + V * (ARM_RP(t) * math.sin(a))
            ring.append(len(verts))
            verts.append(p)
        rings.append(ring)
        ts.append(t)
    for i in range(nt - 1):
        a, b = rings[i], rings[i + 1]
        mi = 0 if 0.5 * (ts[i] + ts[i + 1]) < ARM_SPLIT else 1
        for j in range(nseg):
            jj = (j + 1) % nseg
            faces.append((a[j], a[jj], b[jj], b[j]))
            fm.append(mi)
    c0 = len(verts)
    verts.append(Vector((sign * ARM_X(0), ARM_Y(0), ARM_Z(0))))
    c1 = len(verts)
    verts.append(Vector((sign * ARM_X(1), ARM_Y(1), ARM_Z(1) - 0.015)))
    for j in range(nseg):
        jj = (j + 1) % nseg
        faces.append((c0, rings[0][jj], rings[0][j]))
        fm.append(0)
        faces.append((c1, rings[-1][j], rings[-1][jj]))
        fm.append(1)
    obj = mesh_object(f"Arm_{tag}_Mitten", verts, faces, ARM_COLL,
                      [MAT["fur"], MAT["charcoal"]], smooth=True, recalc=True,
                      face_mats=fm)
    add_subsurf(obj, 1)
    return obj


def build_legs_feet():
    for sign, tag in ((-1, "L"), (1, "R")):
        make_ellipsoid(f"Leg_{tag}_Upper", (sign * 0.745, 0.17, 0.70),
                       (0.555, 0.67, 0.55), ARM_COLL, MAT["fur"], p=2.45,
                       nseg=52, nring=28, subsurf=1)
        foot = make_ellipsoid(f"Foot_{tag}", (sign * 0.745, 0.075, 0.22),
                              (0.595, 0.81, 0.22), ARM_COLL, MAT["charcoal"],
                              p=3.05, nseg=64, nring=32, subsurf=1)
        # subtle toe-out, pivoting about the foot centre
        piv = Vector((sign * 0.745, 0.085, 0.0))
        rot = Matrix.Rotation(RAD(sign * 2.5), 4, "Z")
        # geometry is generated around the world origin; apply a rotation
        # around the foot centre directly on vertex coordinates
        for v in foot.data.vertices:
            v.co = piv + (rot @ (v.co - piv))
        foot.data.update()


# ---------------------------------------------------------------------------
# Actual build
# ---------------------------------------------------------------------------

start_time = time.time()
print("Building body core ...")
body = build_body()
print("Building markings ...")
build_markings()
print("Building nose and mouth ...")
nose = build_nose()
build_mouth()
print("Building eyes and glasses ...")
build_eyes()
build_glasses()
print("Building beret and ears ...")
beret = build_beret()
build_ears()
print("Building limbs ...")
build_arm(-1, "L")
build_arm(+1, "R")
build_legs_feet()


# ---------------------------------------------------------------------------
# Character root and ancestry
# ---------------------------------------------------------------------------

root = bpy.data.objects.new("FurryProfessor_ROOT", None)
ROOT_COLL.objects.link(root)
root.empty_display_type = "PLAIN_AXES"
root.empty_display_size = 0.6
for o in list(ROOT_COLL.all_objects):
    if o is root or o.parent is not None:
        continue
    o.parent = root


# ---------------------------------------------------------------------------
# Studio: orthographic cameras, softboxes, white floor and contact shadow card
# ---------------------------------------------------------------------------

def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def add_camera(name, loc, target, ortho_scale, cam_type="ORTHO"):
    data = bpy.data.cameras.new(name + "_data")
    data.type = cam_type
    data.lens = 70.0
    data.ortho_scale = ortho_scale
    data.clip_start = 0.1
    data.clip_end = 200.0
    ob = bpy.data.objects.new(name, data)
    STUDIO_COLL.objects.link(ob)
    ob.location = loc
    look_at(ob, target)
    return ob


CAM_Z = 3.74
CAM_ELEV_TAN = 0.055  # ~3.15 degree gentle look-down; identical for all 3 views
CAM_DIST = 30.0
CAM_TGT = Vector((0.0, -0.08, CAM_Z))
CAM_FRONT = add_camera("CAM_Front", (0.0, -CAM_DIST, CAM_Z + CAM_DIST * CAM_ELEV_TAN),
                       (0.0, 0.0, CAM_Z), 9.02)
CAM_SIDE = add_camera("CAM_Side_LeftProfile",
                      (CAM_DIST, -0.12, CAM_Z + CAM_DIST * CAM_ELEV_TAN),
                      (0.0, -0.12, CAM_Z), 9.02)
CAM_BACK = add_camera("CAM_Back", (0.0, CAM_DIST, CAM_Z + CAM_DIST * CAM_ELEV_TAN),
                      (0.0, 0.0, CAM_Z), 9.02)
CAM_BEAUTY = add_camera("CAM_Beauty_ThreeQuarter", (11.6, -24.5, 7.8),
                        (0.0, -0.05, 3.95), 9.0, cam_type="PERSP")
CAM_BEAUTY.data.lens = 96.0
scene.camera = CAM_FRONT

# ground plane.  Camera rays see a gentle emission lift added to the diffuse
# floor, so the studio reads clean white while actual light still shapes feet.
floor_mesh = bpy.data.meshes.new("Studio_Floor_mesh")
fs = 120.0
floor_mesh.from_pydata([(-fs, -fs, -0.004), (fs, -fs, -0.004),
                        (fs, fs, -0.004), (-fs, fs, -0.004)], [], [(0, 1, 2, 3)])
floor = bpy.data.objects.new("Studio_Floor", floor_mesh)
STUDIO_COLL.objects.link(floor)
floor.data.materials.append(MAT["floor"])
fnt = MAT["floor"].node_tree
nodes, links = fnt.nodes, fnt.links
bsdf = nodes.get("Principled BSDF")
out = nodes.get("Material Output")
emit = nodes.new("ShaderNodeEmission")
emit.inputs["Color"].default_value = srgb("#f8f7f4")
emit.inputs["Strength"].default_value = 1.0
addn = nodes.new("ShaderNodeAddShader")
mix = nodes.new("ShaderNodeMixShader")
lp = nodes.new("ShaderNodeLightPath")
links.new(bsdf.outputs[0], addn.inputs[0])
links.new(emit.outputs[0], addn.inputs[1])
links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
links.new(bsdf.outputs[0], mix.inputs[1])
links.new(addn.outputs[0], mix.inputs[2])
links.new(mix.outputs[0], out.inputs["Surface"])

# Alpha contact-shadow card (studio only, not part of character): soft feathered
# two-lobed oval under the feet.  Real softbox bounce shadows still contribute.
def make_contact_shadow():
    sm = bpy.data.materials.new("MAT_Studio_Contact_Shadow")
    sm.use_nodes = True
    nt = sm.node_tree
    ns, ls = nt.nodes, nt.links
    ns.clear()
    outn = ns.new("ShaderNodeOutputMaterial")
    mixn = ns.new("ShaderNodeMixShader")
    trans = ns.new("ShaderNodeBsdfTransparent")
    diff = ns.new("ShaderNodeBsdfDiffuse")
    diff.inputs["Color"].default_value = srgb("#151416")
    ramp = ns.new("ShaderNodeValToRGB")
    tc = ns.new("ShaderNodeTexCoord")
    dist = ns.new("ShaderNodeVectorMath")
    dist.operation = "DISTANCE"
    dist.inputs[1].default_value = (0.5, 0.5, 0.0)
    mul = ns.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = 0.80
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
    ramp.color_ramp.elements[1].position = 0.52
    ramp.color_ramp.elements[1].color = (0.40, 0.40, 0.40, 1)
    e2 = ramp.color_ramp.elements.new(0.78)
    e2.color = (0.10, 0.10, 0.10, 1)
    e3 = ramp.color_ramp.elements.new(1.0)
    e3.color = (0.0, 0.0, 0.0, 1)
    ls.new(tc.outputs["Generated"], dist.inputs[0])
    ls.new(dist.outputs["Value"], ramp.inputs["Fac"])
    ls.new(ramp.outputs["Color"], mul.inputs[0])
    ls.new(mul.outputs[0], mixn.inputs[0])
    ls.new(trans.outputs[0], mixn.inputs[1])
    ls.new(diff.outputs[0], mixn.inputs[2])
    ls.new(mixn.outputs[0], outn.inputs["Surface"])
    try:
        sm.surface_render_method = "DITHERED"
    except Exception:
        pass
    nsh, nrs = 96, 18
    # Generated texture coordinates remain in [0,1] per axis; build the mesh
    # centred on the local origin so the object's location really is its centre.
    vv = [(0.0, 0.0, 0.0)]
    ff = []
    for ir in range(1, nrs + 1):
        rr = ir / nrs
        for j in range(nsh):
            a = TAU * j / nsh
            vv.append((0.5 * rr * math.cos(a), 0.5 * rr * math.sin(a), 0.0))
    for j in range(nsh):
        ff.append((0, 1 + j, 1 + (j + 1) % nsh))
    for ir in range(1, nrs):
        for j in range(nsh):
            jj = (j + 1) % nsh
            a = 1 + (ir - 1) * nsh + j
            b = 1 + (ir - 1) * nsh + jj
            c = 1 + ir * nsh + jj
            d = 1 + ir * nsh + j
            ff.append((a, b, c, d))
    card = mesh_object("Studio_Contact_Shadow", vv, ff, STUDIO_COLL, sm, smooth=True)
    card.scale = (6.8, 4.4, 1.0)
    card.location = (0.0, -0.08, 0.006)
    card.hide_select = True
    return card


shadow_card = make_contact_shadow()

# World: clean white to camera, soft neutral filler for lighting.
world = bpy.data.worlds.new("Studio_World")
world.use_nodes = True
nt = world.node_tree
ns, ls = nt.nodes, nt.links
ns.clear()
wo = ns.new("ShaderNodeOutputWorld")
wm = ns.new("ShaderNodeMixShader")
wp = ns.new("ShaderNodeLightPath")
wv = ns.new("ShaderNodeBackground")
wa = ns.new("ShaderNodeBackground")
wv.inputs["Color"].default_value = srgb("#ffffff")
wv.inputs["Strength"].default_value = 1.0
wa.inputs["Color"].default_value = srgb("#e9eaee")
wa.inputs["Strength"].default_value = 0.42
ls.new(wp.outputs["Is Camera Ray"], wm.inputs[0])
ls.new(wa.outputs[0], wm.inputs[1])
ls.new(wv.outputs[0], wm.inputs[2])
ls.new(wm.outputs[0], wo.inputs["Surface"])
scene.world = world


def add_area(name, loc, target, energy, size, color=(1.0, 0.98, 0.96)):
    ld = bpy.data.lights.new(name + "_data", "AREA")
    ld.energy = energy
    ld.shape = "DISK"
    ld.size = size
    ld.color = color
    ob = bpy.data.objects.new(name, ld)
    STUDIO_COLL.objects.link(ob)
    ob.location = loc
    look_at(ob, target)
    return ob


add_area("KEY_Softbox_FrontLeft", (-5.5, -9.4, 12.4), (0, 0, 4.8), 920, 5.5,
         (1.0, 0.965, 0.93))
add_area("FILL_Softbox_FrontRight", (7.2, -6.5, 6.4), (0, 0, 4.4), 230, 6.5,
         (0.93, 0.96, 1.0))
add_area("RIM_Softbox_Back", (1.8, 7.6, 11.0), (0, 0, 5.0), 560, 6.0,
         (0.96, 0.97, 1.0))
add_area("BACKFILL_Softbox_RearLeft", (-7.2, 4.5, 7.0), (0, 0, 4.0), 250, 6.0,
         (1.0, 0.975, 0.94))
add_area("TOP_Softbox", (0.0, 0.0, 15.5), (0, 0, 0), 170, 7.0,
         (1.0, 1.0, 1.0))


# Render/colour defaults stored with the Blender file.
scene.render.engine = "CYCLES"
scene.cycles.samples = 64
scene.cycles.use_denoising = True
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.020
scene.cycles.max_bounces = 6
scene.cycles.diffuse_bounces = 3
scene.cycles.glossy_bounces = 3
scene.cycles.transparent_max_bounces = 8
scene.render.resolution_x = 840
scene.render.resolution_y = 1200
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.film_transparent = False
try:
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
except Exception as exc:
    print("View transform setup:", exc)
scene.view_settings.exposure = 0.0
scene.view_settings.gamma = 1.0

scene["reference_image"] = "reference/reference_threeview.jpg"
scene["model_note"] = ("Hand-fitted procedural geometric reconstruction from a single "
                       "three-view sheet. Materials are placeholder matte colours; "
                       "this is a visual fit, not a metrically exact copy.")
scene["scale_note"] = ("100 reference pixels = 1 Blender unit; scene scale 0.25 m/unit; "
                       "approximate total height 1.96 m.")
scene["views"] = "Front -Y / profile from +X (faces screen-left) / Back +Y; all ORTHO"

# save
# no object is left active to keep the default selection clean
for o in bpy.context.selected_objects:
    o.select_set(False)
bpy.context.view_layer.objects.active = None
bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH), compress=False)

character_meshes = [o for o in ROOT_COLL.all_objects if o.type == "MESH"]
print("Saved:", BLEND_PATH)
print("CHARACTER MESHES:", len(character_meshes))
print("CHARACTER VERTS:", sum(len(o.data.vertices) for o in character_meshes))
print("CHARACTER POLYS:", sum(len(o.data.polygons) for o in character_meshes))
print("BUILD SECONDS:", round(time.time() - start_time, 2))
