"""Re-open the saved project in Blender and verify its integrity.

Run:
  blender -b furry_professor.blend --python scripts/verify_project.py

Writes verification_report.json next to the .blend file.  The checks cover
project structure, camera/light rig, absence of image textures, evaluated
bounds, and the existence/dimensions of the final PNG renders.  Exit status is
non-zero if any check fails.
"""
import bpy
import datetime
import hashlib
import json
import os
import struct
from pathlib import Path
from mathutils import Vector

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
BLEND = PROJECT / "furry_professor.blend"
REPORT = PROJECT / "verification_report.json"

checks = []


def check(name, ok, detail=""):
    checks.append({"name": name, "passed": bool(ok), "detail": str(detail)})
    print(("PASS  " if ok else "FAIL  ") + name + (" :: " + str(detail) if detail else ""))
    return bool(ok)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def png_size(path):
    with open(path, "rb") as f:
        sig = f.read(24)
    if sig[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    w, h = struct.unpack(">II", sig[16:24])
    return [w, h]


scene = bpy.context.scene
check("file_opened_is_the_saved_project", Path(bpy.data.filepath).resolve() == BLEND.resolve(), bpy.data.filepath)
check("blend_file_exists", BLEND.is_file(), str(BLEND))

character_root = bpy.data.collections.get("FurryProfessor")
check("character_root_collection_exists", character_root is not None)
if character_root is not None:
    character = [o for o in character_root.all_objects if o.type == "MESH"]
else:
    character = []

check("character_mesh_count", len(character) == 51, f"{len(character)} meshes")
check("character_meshes_have_materials", all(len(o.data.materials) > 0 for o in character),
      "all meshes have at least one material slot")
check("all_character_meshes_parented_to_root",
      all(o.parent is not None and o.parent.name == "FurryProfessor_ROOT" for o in character),
      "every FurryProfessor mesh has FurryProfessor_ROOT as its direct parent")
root = bpy.data.objects.get("FurryProfessor_ROOT")
check("root_empty_present", root is not None and root.type == "EMPTY", "FurryProfessor_ROOT")
check("root_has_no_parent", root is not None and root.parent is None)

# Collection membership and counts.
expected_collections = ["01_Body_Head", "02_Face", "03_Fur_Markings", "04_Arms_Feet",
                        "05_Glasses", "06_Beret_Ears"]
col_counts = {}
for cname in expected_collections:
    coll = bpy.data.collections.get(cname)
    n = 0 if coll is None else len([o for o in coll.all_objects if o.type == "MESH"])
    col_counts[cname] = n
check("six_character_subcollections_present",
      all(bpy.data.collections.get(n) is not None for n in expected_collections),
      col_counts)
check("sum_of_subcollections_matches_character_count", sum(col_counts.values()) == len(character),
      str(sum(col_counts.values())))
print("COLLECTION COUNTS", json.dumps(col_counts, ensure_ascii=False))

# Camera rig.
cam_front = bpy.data.objects.get("CAM_Front")
cam_side = bpy.data.objects.get("CAM_Side_LeftProfile")
cam_back = bpy.data.objects.get("CAM_Back")
cam_beauty = bpy.data.objects.get("CAM_Beauty_ThreeQuarter")
cams = [cam_front, cam_side, cam_back, cam_beauty]
check("four_cameras_exist", all(c is not None for c in cams))
orthos = [cam_front, cam_side, cam_back]
check("three_ortho_cameras_are_ORTHO", all(c.data.type == "ORTHO" for c in orthos),
      [c.data.type for c in orthos])
check("three_ortho_cameras_share_scale", len({round(c.data.ortho_scale, 4) for c in orthos}) == 1,
      [round(c.data.ortho_scale, 4) for c in orthos])
check("scene_default_camera_is_front", scene.camera == cam_front, scene.camera.name if scene.camera else "None")
check("beauty_camera_is_perspective", cam_beauty.data.type == "PERSP", cam_beauty.data.type)
check("front_camera_is_on_negative_Y", cam_front.location.y < -20 and abs(cam_front.location.x) < 0.01,
      list(round(v, 3) for v in cam_front.location))
check("side_camera_is_on_positive_X", cam_side.location.x > 20, list(round(v, 3) for v in cam_side.location))
check("back_camera_is_on_positive_Y", cam_back.location.y > 20, list(round(v, 3) for v in cam_back.location))
check("same_canvas_settings_in_file", scene.render.resolution_x == 840 and scene.render.resolution_y == 1200
      and scene.render.resolution_percentage == 100,
      f"{scene.render.resolution_x} x {scene.render.resolution_y} at {scene.render.resolution_percentage}%")
check("cycles_engine_set", scene.render.engine == "CYCLES", scene.render.engine)
check("denoise_and_adaptive_sampling_enabled", scene.cycles.use_denoising and scene.cycles.use_adaptive_sampling,
      f"samples={scene.cycles.samples}, threshold={scene.cycles.adaptive_threshold}")
check("standard_view_transform", scene.view_settings.view_transform == "Standard",
      f"{scene.view_settings.view_transform}, exposure={scene.view_settings.exposure}, gamma={scene.view_settings.gamma}")

# Light rig.
lights = [o for o in bpy.data.objects if o.type == "LIGHT"]
light_info = {o.name: {"type": o.data.type, "energy": round(o.data.energy, 1),
                       "size": round(o.data.size, 2)} for o in lights}
check("five_area_lights_present", len(lights) == 5 and all(o.data.type == "AREA" for o in lights), light_info)
check("studio_world_present", scene.world is not None and scene.world.name == "Studio_World",
      scene.world.name if scene.world else "None")

# Procedural-only materials / no image textures.
image_nodes = []
for m in bpy.data.materials:
    if m.use_nodes and m.node_tree:
        for n in m.node_tree.nodes:
            if n.type == "TEX_IMAGE":
                image_nodes.append((m.name, n.name))
file_images = [i.name for i in bpy.data.images
               if i.source in {"FILE", "SEQUENCE", "MOVIE"} and i.filepath]
check("no_image_texture_nodes", len(image_nodes) == 0, image_nodes)
check("no_file_backed_images_in_blend", len(file_images) == 0, file_images)
noise_nodes = sum(1 for m in bpy.data.materials if m.use_nodes and m.node_tree
                  for n in m.node_tree.nodes if n.type == "TEX_NOISE")
check("procedural_noise_nodes_are_used", noise_nodes > 0, f"{noise_nodes} Noise Texture nodes")
print("MATERIALS", len(bpy.data.materials), "IMAGE_TEXTURE_NODES", len(image_nodes), "NOISE_NODES", noise_nodes)

# Evaluated bounding box of the character (with modifiers).
depsgraph = bpy.context.evaluated_depsgraph_get()
mn = Vector((1e9, 1e9, 1e9))
mx = Vector((-1e9, -1e9, -1e9))
for o in character:
    eo = o.evaluated_get(depsgraph)
    for corner in eo.bound_box:
        p = eo.matrix_world @ Vector(corner)
        for i in range(3):
            mn[i] = min(mn[i], p[i])
            mx[i] = max(mx[i], p[i])
size = mx - mn
scale_m = scene.unit_settings.scale_length
check("character_bounds_are_reasonable", 7.0 < size.z < 8.5 and 4.0 < size.x < 5.0 and 3.2 < size.y < 4.8,
      {"min": [round(v, 3) for v in mn], "max": [round(v, 3) for v in mx],
       "size_units": [round(v, 3) for v in size]})
check("character_stands_on_ground", abs(mn.z) < 0.06, f"min z={mn.z:.4f}")
check("scene_units_are_25cm_per_unit", abs(scale_m - 0.25) < 1e-6,
      f"scale_length={scale_m}; height={size.z * scale_m:.3f} m")

# Useful statistics and modifier inventory.
stats = {"character_meshes": len(character),
         "base_vertices": sum(len(o.data.vertices) for o in character),
         "base_polygons": sum(len(o.data.polygons) for o in character),
         "materials": len(bpy.data.materials),
         "collections": col_counts,
         "dimensions_units": [round(v, 3) for v in size],
         "dimensions_meters": [round(v * scale_m, 3) for v in size],
         "bbox_min": [round(v, 3) for v in mn], "bbox_max": [round(v, 3) for v in mx]}
check("base_mesh_statistics_recorded", stats["base_vertices"] > 50000 and stats["base_polygons"] > 50000, stats)
mods = {}
for o in character:
    for m in o.modifiers:
        mods[m.type] = mods.get(m.type, 0) + 1
print("MODIFIERS", json.dumps(mods, ensure_ascii=False))
check("subdivision_surface_and_remesh_modifiers_retained", mods.get("SUBSURF", 0) > 10 and mods.get("REMESH", 0) >= 2,
      mods)

# Final bitmap outputs.
render_files = ["furry_professor_front.png", "furry_professor_side.png",
                "furry_professor_back.png", "furry_professor_beauty.png"]
render_info = {}
for fn in render_files:
    path = PROJECT / "renders" / fn
    dims = png_size(path) if path.is_file() else None
    render_info[fn] = {"exists": path.is_file(), "bytes": path.stat().st_size if path.is_file() else 0,
                       "dimensions": dims}
check("all_four_final_renders_exist_and_are_840x1200",
      all(v["exists"] and v["dimensions"] == [840, 1200] for v in render_info.values()), render_info)
for extra in ["overview_threeview.png", "comparison_reference_vs_model.png"]:
    path = PROJECT / "renders" / extra
    check("deliverable_present_" + extra, path.is_file() and path.stat().st_size > 10000,
          {"bytes": path.stat().st_size if path.is_file() else 0,
           "dimensions": png_size(path) if path.is_file() else None})

provided_props = {k: scene.get(k) for k in ("reference_image", "model_note", "scale_note", "views")}
check("scene_metadata_notes_present", all(bool(v) for v in provided_props.values()), provided_props)

failed = [c for c in checks if not c["passed"]]
report = {
    "report_version": 1,
    "generated_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
    "blender_version": bpy.app.version_string,
    "blender_file": str(BLEND),
    "blender_file_bytes": BLEND.stat().st_size,
    "blender_file_sha256": sha256_file(BLEND),
    "blender_file_saved": datetime.datetime.fromtimestamp(BLEND.stat().st_mtime).astimezone().isoformat(timespec="seconds"),
    "summary": {"checks": len(checks), "passed": len(checks) - len(failed), "failed": len(failed),
                "result": "PASS" if not failed else "FAIL"},
    "stats": stats,
    "modifiers": mods,
    "camera_scale": round(cam_front.data.ortho_scale, 4),
    "camera_names": [c.name for c in cams if c is not None],
    "light_rig": light_info,
    "renders": render_info,
    "checks": checks,
}
REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("REPORT WRITTEN:", REPORT)
print("SUMMARY:", json.dumps(report["summary"], ensure_ascii=False))
if failed:
    print("FAILED CHECKS:")
    for c in failed:
        print(" -", c["name"], c["detail"])
    raise SystemExit(1)
