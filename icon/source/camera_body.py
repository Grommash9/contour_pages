from math import radians

import bmesh
import bpy
import numpy as np

from shapes import add_object, linear, rounded

HALF_WIDTH = 4.2
PLATE_TOP, PLATE_BOTTOM = 1.75, -2.5
LEATHER_TOP, LEATHER_BOTTOM = 0.9, -2.1
CORNER = 0.3
BODY_BACK, BODY_FRONT = 0.03, 1.9
BODY_END_RADIUS = 0.92
PRISM_TOP, PRISM_FOOT_HALF, PRISM_TOP_HALF = 2.75, 1.8, 1.12
PRISM_CORNER = 0.2
DIAL_X, DIAL_RADIUS, DIAL_TOP = 2.95, 0.62, 2.13
LENS_Y, LENS_RADIUS = -0.27, 1.7
GLASS_RADIUS = 1.08


def finish(name, build, material):
    bmesh.ops.remove_doubles(build, verts=build.verts, dist=1e-4)
    bmesh.ops.recalc_face_normals(build, faces=build.faces)
    mesh = bpy.data.meshes.new(name)
    build.to_mesh(mesh)
    build.free()
    mesh.shade_smooth()
    mesh.set_sharp_from_angle(angle=radians(32))
    thing = add_object(name, mesh, material)
    weighted = thing.modifiers.new("flat faces stay flat", "WEIGHTED_NORMAL")
    weighted.keep_sharp = True
    return thing


def body_slab(name, low, high, inset, bevel_low, bevel_high, material):
    side, back, front, end = HALF_WIDTH - inset, BODY_BACK + inset, BODY_FRONT - inset, BODY_END_RADIUS - inset
    plan = rounded([(-side, back, end), (side, back, end), (side, front, end), (-side, front, end)], steps=40)
    build = bmesh.new()
    face = build.faces.new([build.verts.new((x, low, z)) for x, z in plan])
    raised = bmesh.ops.extrude_face_region(build, geom=[face])["geom"]
    bmesh.ops.translate(build, vec=(0, high - low, 0), verts=[v for v in raised if isinstance(v, bmesh.types.BMVert)])
    for height, width in ((low, bevel_low), (high, bevel_high)):
        rim = [e for e in build.edges if all(abs(v.co.y - height) < 1e-5 for v in e.verts)]
        bmesh.ops.bevel(build, geom=rim, offset=width, segments=8, profile=0.5, affect="EDGES")
    finish(name, build, material)


def prism(material):
    slope = (PRISM_FOOT_HALF - PRISM_TOP_HALF) / (PRISM_TOP - PLATE_TOP)
    low = PLATE_TOP - 0.35
    foot = PRISM_TOP_HALF + slope * (PRISM_TOP - low)
    build = bmesh.new()
    rings = [[build.verts.new((x, y, z)) for x, z in ((-w, back), (w, back), (w, front), (-w, front))]
             for w, y, back, front in ((foot, low, 0.25, BODY_FRONT - 0.03), (PRISM_TOP_HALF, PRISM_TOP, 0.4, BODY_FRONT - 0.33))]
    build.faces.new(rings[0])
    build.faces.new(rings[1])
    for k in range(4):
        n = (k + 1) % 4
        build.faces.new((rings[0][k], rings[0][n], rings[1][n], rings[1][k]))
    upper = [e for e in build.edges if any(v.co.y > low + 0.1 for v in e.verts)]
    bmesh.ops.bevel(build, geom=upper, offset=PRISM_CORNER * 0.75, segments=8, profile=0.5, affect="EDGES")
    finish("prism", build, material)


def dial(material):
    build = bmesh.new()
    count = 360
    rings = []
    for y, radius, depth in ((PLATE_TOP - 0.05, DIAL_RADIUS, 0.022), (DIAL_TOP - 0.07, DIAL_RADIUS, 0.022), (DIAL_TOP - 0.02, DIAL_RADIUS - 0.03, 0), (DIAL_TOP, DIAL_RADIUS - 0.09, 0)):
        ring = []
        for k in range(count):
            angle = 2 * np.pi * k / count
            r = radius - depth * (k % 6 in (0, 1, 2))
            ring.append(build.verts.new((DIAL_X + r * np.cos(angle), y, 0.98 + r * np.sin(angle))))
        rings.append(ring)
    for first, second in zip(rings, rings[1:]):
        for k in range(count):
            n = (k + 1) % count
            build.faces.new((first[k], first[n], second[n], second[k]))
    build.faces.new(rings[-1])
    finish("dial", build, material)


def turned(name, profile, material, closed=True, count=256):
    build = bmesh.new()
    rings = []
    for k in range(count):
        angle = 2 * np.pi * (k + 0.5) / count
        rings.append([build.verts.new((r * np.cos(angle), LENS_Y + r * np.sin(angle), z)) for r, z in profile])
    last = len(profile) if closed else len(profile) - 1
    for first, second in zip(rings, rings[1:] + rings[:1]):
        for k in range(last):
            n = (k + 1) % len(profile)
            build.faces.new((first[k], first[n], second[n], second[k]))
    if closed:
        return finish(name, build, material)
    bmesh.ops.recalc_face_normals(build, faces=build.faces)
    mesh = bpy.data.meshes.new(name)
    build.to_mesh(mesh)
    build.free()
    mesh.shade_smooth()
    return add_object(name, mesh, material)


def cap(rim, rim_height, bulge, inner=0.002, steps=48):
    return [(r, rim_height + bulge * (1 - (r / rim) ** 2)) for r in np.linspace(rim, inner, steps)]


def new_material(name, colour="#808080", roughness=0.5, metallic=0.0, specular=0.5):
    material = bpy.data.materials.new(name)
    tree = material.node_tree
    inputs = tree.nodes["Principled BSDF"].inputs
    inputs["Base Color"].default_value = linear(colour)
    inputs["Roughness"].default_value = roughness
    inputs["Metallic"].default_value = metallic
    inputs["Specular IOR Level"].default_value = specular
    return material, tree, inputs


def relief(tree, inputs, height, strength, distance):
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = distance
    tree.links.new(height, bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], inputs["Normal"])


def lens_coating(name, tint, amount):
    material = bpy.data.materials.new(name)
    tree = material.node_tree
    mirror = tree.nodes.new("ShaderNodeBsdfGlossy")
    mirror.inputs["Color"].default_value = linear(tint)
    mirror.inputs["Roughness"].default_value = 0.015
    clear = tree.nodes.new("ShaderNodeBsdfTransparent")
    fresnel = tree.nodes.new("ShaderNodeFresnel")
    fresnel.inputs["IOR"].default_value = 1.5
    share = tree.nodes.new("ShaderNodeMath")
    share.operation, share.use_clamp = "MULTIPLY", True
    share.inputs[1].default_value = amount
    mix = tree.nodes.new("ShaderNodeMixShader")
    tree.links.new(fresnel.outputs[0], share.inputs[0])
    tree.links.new(share.outputs[0], mix.inputs[0])
    tree.links.new(clear.outputs[0], mix.inputs[1])
    tree.links.new(mirror.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], tree.nodes["Material Output"].inputs["Surface"])
    return material

