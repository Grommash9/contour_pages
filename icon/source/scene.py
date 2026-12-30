import sys
from math import radians
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import camera
import camera_body
from shapes import rounded, soft_window

VIEWS = {"ios": {"width": 11.6, "middle": (-0.6, 0.0)}, "android": {"width": 20.6, "middle": (-0.68, 0.12)}}
SMALL_PARTS = ("dial", "collar", "release", "shoe", "strap lug", "timer", "lens release", "words")
LENS_PARTS = ("mount", "aperture ring", "number ring", "focus ring", "barrel", "lens tube", "filter thread")
AWAY = 48


def box(left, right, bottom, top, corner):
    return [(left, bottom, corner), (right, bottom, corner), (right, top, corner), (left, top, corner)]


def plate(name, corners, back, front, bevel, material):
    build = bmesh.new()
    face = build.faces.new([build.verts.new((x, y, back)) for x, y in rounded(corners, steps=20)])
    raised = bmesh.ops.extrude_face_region(build, geom=[face])["geom"]
    bmesh.ops.translate(build, vec=(0, 0, front - back), verts=[v for v in raised if isinstance(v, bmesh.types.BMVert)])
    rim = [e for e in build.edges if all(abs(v.co.z - front) < 1e-5 for v in e.verts)]
    bmesh.ops.bevel(build, geom=rim, offset=bevel, segments=8, profile=0.5, affect="EDGES")
    return camera_body.finish(name, build, material)


def build_wall():
    bpy.ops.mesh.primitive_plane_add(size=160)
    bpy.context.object.name = "wall"
    bpy.context.object.data.materials.append(camera_body.new_material("paper", "#12795A", 0.9, specular=0.12)[0])


def build_lights():
    camera.sky("studio", 0.55, turn=200)
    soft_window("window", (-14, 15, 16), (0, 0, 0), (9, 11), 11000, "#FFF6EA")
    soft_window("front", (3, 9, 26), (0, 0, 0), (10, 6), 3800, "#FFFFFF")
    soft_window("edge", (12, 2, 8), (0, 0, 0), (4, 12), 1500, "#FFF0E0")


def build_view(width, middle):
    lens = bpy.data.cameras.new("view")
    lens.sensor_width, lens.lens, lens.clip_end = 36, 36 * AWAY / width, 500
    view = bpy.data.objects.new("view", lens)
    view.location = Vector((*middle, 1.9 + AWAY))
    bpy.context.scene.collection.objects.link(view)
    bpy.context.scene.camera = view


def build_print():
    place = Matrix.Translation((-2.55, 0.12, 5.6)) @ Matrix.Rotation(radians(3.2), 4, "Z")
    sheet = camera_body.new_material("print paper", "#FFFDF8", 0.55, specular=0.3)[0]
    black = camera_body.new_material("print picture", "#000000", 0.5, specular=0.2)[0]
    plate("print sheet", box(-2.6, 2.6, -3.85, 3.3, 0.1), 0.0, 0.06, 0.015, sheet).matrix_world = place
    plate("print picture", box(-2.22, 2.22, -2.85, 2.92, 0.03), 0.06, 0.066, 0.001, black).matrix_world = place


def render(target, size, samples, shown=lambda name: True, transparent=True):
    scene = bpy.context.scene
    for thing in scene.objects:
        if thing.type in ("MESH", "FONT"):
            thing.hide_render = not shown(thing.name)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.sample_clamp_indirect = 6
    scene.cycles.transparent_max_bounces = 16
    scene.render.film_transparent = transparent
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.render.resolution_x = scene.render.resolution_y = size
    settings = scene.render.image_settings
    settings.file_format, settings.color_mode, settings.color_depth = "PNG", "RGBA", "16"
    scene.render.filepath = str(target)
    bpy.ops.render.render(write_still=True)


def main():
    folder, size, samples = sys.argv[sys.argv.index("--") + 1:]
    folder, size, samples = Path(folder).resolve(), int(size), int(samples)
    for name, view in VIEWS.items():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        camera.build_camera("#232326")
        build_wall()
        build_lights()
        build_view(**view)
        render(folder / f"{name}_camera.png", size, samples // 2, lambda part: part != "wall")
        render(folder / f"{name}_body.png", size, 8, lambda part: part != "wall" and not part.startswith(SMALL_PARTS))
        render(folder / f"{name}_lens.png", size, 8, lambda part: part.startswith(LENS_PARTS))
        build_print()
        render(folder / f"{name}_picture.png", size, 8, lambda part: part == "print picture")
        render(folder / f"{name}_sheet.png", size, 8, lambda part: part == "print sheet")
        render(folder / f"{name}_scene.png", size, samples, transparent=False)
        if name == "ios":
            bpy.context.scene.render.filepath = "//"
            bpy.ops.file.pack_all()
            bpy.ops.wm.save_as_mainfile(filepath=str(folder / "contour_icon.blend"), compress=True)


main()
