from math import cos, pi, radians, sin
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import camera_details
import camera_body as base
from shapes import add_object, rounded

LONGER = 0.85
WORLDS = Path(bpy.utils.system_resource("DATAFILES")) / "studiolights/world"


def ring_with_ribs(name, radius, low, high, ribs, depth, material, share=0.5):
    build = bmesh.new()
    count = ribs * 8
    profile = [(radius - depth * 1.2, low), (radius, low + 0.04), (radius, high - 0.04), (radius - depth * 1.2, high)]
    rings = []
    for r, z in profile:
        ring = []
        for k in range(count):
            angle = 2 * pi * k / count
            lowered = depth if (k % 8) / 8 >= share else 0
            ring.append(build.verts.new(((r - lowered) * cos(angle), base.LENS_Y + (r - lowered) * sin(angle), z)))
        rings.append(ring)
    for first, second in zip(rings, rings[1:]):
        for k in range(count):
            n = (k + 1) % count
            build.faces.new((first[k], first[n], second[n], second[k]))
    return base.finish(name, build, material)


def words(text, size, material, place, thickness=0.004):
    letters = bpy.data.curves.new(text, "FONT")
    letters.body, letters.size = text, size
    letters.align_x, letters.align_y = "CENTER", "CENTER"
    letters.extrude = thickness
    thing = add_object("words " + text, letters, material)
    thing.matrix_world = place
    return thing


def around_the_lens(texts, radius, height, size, material, first, step):
    for k, text in enumerate(texts):
        angle = radians(first + step * k)
        outwards = Vector((cos(angle), sin(angle), 0))
        up = Vector((0, 0, 1))
        across = up.cross(outwards)
        place = Matrix((across, up, outwards)).transposed().to_4x4()
        place.translation = Vector((radius * cos(angle), base.LENS_Y + radius * sin(angle), height))
        words(text, size, material, place)


def on_the_front_ring(text, radius, height, size, material, middle, step):
    for k, letter in enumerate(text):
        if letter == " ":
            continue
        angle = radians(middle - step * (k - (len(text) - 1) / 2))
        place = Matrix.Translation((radius * cos(angle), base.LENS_Y + radius * sin(angle), height)) @ Matrix.Rotation(angle - pi / 2, 4, "Z")
        words(letter, size, material, place, 0.002)


def block(name, low, high, corner, material, bevel=0.03):
    build = bmesh.new()
    face = build.faces.new([build.verts.new((x, low[1], z)) for x, z in rounded([(low[0], low[2], corner), (high[0], low[2], corner), (high[0], high[2], corner), (low[0], high[2], corner)])])
    raised = bmesh.ops.extrude_face_region(build, geom=[face])["geom"]
    bmesh.ops.translate(build, vec=(0, high[1] - low[1], 0), verts=[v for v in raised if isinstance(v, bmesh.types.BMVert)])
    rim = [e for e in build.edges if all(abs(v.co.y - high[1]) < 1e-5 for v in e.verts)]
    bmesh.ops.bevel(build, geom=rim, offset=bevel, segments=5, profile=0.5, affect="EDGES")
    return base.finish(name, build, material)


def small_parts(chrome, black):
    top = base.PLATE_TOP
    dial_top = base.DIAL_TOP + 0.003
    flat = Matrix.Rotation(radians(-90), 4, "X")
    for k, text in enumerate(("B", "4", "8", "15", "30", "60", "125", "250", "500")):
        angle = 2 * pi * k / 9
        place = Matrix.Translation((base.DIAL_X + 0.4 * sin(angle), dial_top, 0.98 + 0.4 * cos(angle))) @ Matrix.Rotation(angle, 4, "Y") @ flat
        words(text, 0.13, black, place, 0.002)
    block("shoe foot", (-0.42, base.PRISM_TOP - 0.02, 0.62), (0.42, base.PRISM_TOP + 0.05, 1.3), 0.04, chrome)
    for side in (-1, 1):
        edges = sorted((side * 0.42, side * 0.31))
        block("shoe rail", (edges[0], base.PRISM_TOP + 0.02, 0.62), (edges[1], base.PRISM_TOP + 0.15, 1.3), 0.03, chrome, 0.015)
        lug = bpy.data.meshes.new("strap lug")
        ring = bmesh.new()
        matrix = Matrix.Translation((side * (base.HALF_WIDTH + 0.1), top - 0.42, 0.98)) @ Matrix.Rotation(radians(90), 4, "X")
        circle = [(matrix @ Vector(((0.17 + 0.045 * cos(b)) * cos(a), (0.17 + 0.045 * cos(b)) * sin(a), 0.045 * sin(b)))) for a in np.linspace(0, 2 * pi, 49)[:-1] for b in np.linspace(0, 2 * pi, 17)[:-1]]
        corners = [ring.verts.new(point) for point in circle]
        for a in range(48):
            for b in range(16):
                ring.faces.new((corners[a * 16 + b], corners[(a + 1) % 48 * 16 + b], corners[(a + 1) % 48 * 16 + (b + 1) % 16], corners[a * 16 + (b + 1) % 16]))
        ring.to_mesh(lug)
        ring.free()
        lug.shade_smooth()
        add_object("strap lug", lug, chrome)
    lens_y, base.LENS_Y = base.LENS_Y, 0.32
    timer = base.turned("timer axle", [(0.27, 1.8), (0.27, 1.99), (0.23, 2.04), (0.001, 2.04), (0.001, 1.8)], chrome)
    base.LENS_Y = lens_y
    timer.location.x = -2.75
    lever = block("timer lever", (-0.13, -1.15, 1.93), (0.13, 0.0, 2.01), 0.02, chrome, 0.02)
    lever.location = (-2.75, 0.3, 0)
    pin = block("lens release", (1.98, -1.35, 1.8), (2.22, -1.0, 2.05), 0.04, chrome, 0.05)
    pin.location = (0, 0.2, 0)


def inside_of(name):
    return name.startswith(("front element", "middle element", "rear element", "blade", "lens floor", "barrel", "filter thread"))


def build_camera(leather):
    camera_details.build_camera(leather)
    for thing in list(bpy.context.scene.objects):
        if inside_of(thing.name):
            thing.location.z += LONGER
    chrome = bpy.data.objects["prism"].data.materials[0]
    enamel = bpy.data.objects["barrel"].data.materials[0]
    rubber = base.new_material("rubber", "#121214", 0.62, specular=0.35)[0]
    white = base.new_material("white paint", "#F2EFE8", 0.5)[0]
    black = base.new_material("black paint", "#141414", 0.5)[0]
    base.turned("lens tube", [(1.44, 1.9), (1.44, 2.6), (1.3, 2.6), (1.3, 1.9)], enamel)
    ring_with_ribs("aperture ring", 1.6, 2.06, 2.36, 44, 0.05, chrome)
    base.turned("number ring", [(1.52, 2.34), (1.52, 2.78), (1.3, 2.78), (1.3, 2.34)], enamel)
    ring_with_ribs("focus ring", 1.62, 2.8, 3.62, 60, 0.055, rubber, 0.62)
    around_the_lens(("22", "16", "11", "8", "5.6", "4", "2.8", "2"), 1.522, 2.55, 0.2, white, 18, 20.5)
    on_the_front_ring("50 mm  1:2", 1.225, 4.085, 0.13, white, 90, 7.2)
    small_parts(chrome, black)
    rig = bpy.data.objects.new("rig", None)
    bpy.context.scene.collection.objects.link(rig)
    for thing in list(bpy.context.scene.objects):
        if thing is not rig and thing.parent is None:
            thing.parent = rig


def sky(name, strength, turn):
    world = bpy.data.worlds.new("studio")
    bpy.context.scene.world = world
    tree = world.node_tree
    picture = tree.nodes.new("ShaderNodeTexEnvironment")
    picture.image = bpy.data.images.load(str(WORLDS / f"{name}.exr"))
    place = tree.nodes.new("ShaderNodeMapping")
    place.inputs["Rotation"].default_value = (0, 0, radians(turn))
    tree.links.new(tree.nodes.new("ShaderNodeTexCoord").outputs["Generated"], place.inputs["Vector"])
    tree.links.new(place.outputs[0], picture.inputs["Vector"])
    tree.links.new(picture.outputs["Color"], tree.nodes["Background"].inputs["Color"])
    tree.nodes["Background"].inputs["Strength"].default_value = strength
