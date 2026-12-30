import bmesh
import bpy
import numpy as np

import camera_body as base
from shapes import add_object

BUTTON_X = -2.95
IRIS_OPENING, IRIS_BLADES = 0.4, 9


def add_node(tree, kind, **values):
    node = tree.nodes.new(kind)
    for name, value in values.items():
        if hasattr(node, name):
            setattr(node, name, value)
        else:
            node.inputs[name.replace("_", " ")].default_value = value
    return node


def spread(tree, value, low, high, from_low=0.3, from_high=0.7):
    node = tree.nodes.new("ShaderNodeMapRange")
    for name, number in (("From Min", from_low), ("From Max", from_high), ("To Min", low), ("To Max", high)):
        node.inputs[name].default_value = number
    tree.links.new(value, node.inputs["Value"])
    return node.outputs["Result"]


def worn_chrome():
    material, tree, inputs = base.new_material("worn satin chrome", "#DDD9D2", 0.3, metallic=1)
    place = tree.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    handled = add_node(tree, "ShaderNodeTexNoise", Scale=1.1, Detail=6.0, Roughness=0.65)
    grain = add_node(tree, "ShaderNodeTexNoise", Scale=110.0, Detail=2.0)
    for node in (handled, grain):
        tree.links.new(place, node.inputs["Vector"])
    tree.links.new(spread(tree, handled.outputs["Fac"], 0.27, 0.35), inputs["Roughness"])
    base.relief(tree, inputs, grain.outputs["Fac"], 0.1, 0.01)
    return material


def grained_leather(colour):
    material, tree, inputs = base.new_material("grained leather", colour, 0.45, specular=0.5)
    place = tree.nodes.new("ShaderNodeTexCoord").outputs["Object"]
    wander = add_node(tree, "ShaderNodeTexNoise", Scale=5.0, Detail=3.0)
    tree.links.new(place, wander.inputs["Vector"])
    bent = add_node(tree, "ShaderNodeVectorMath", operation="MULTIPLY_ADD")
    bent.inputs[1].default_value = (0.09, 0.09, 0.09)
    tree.links.new(wander.outputs["Color"], bent.inputs[0])
    tree.links.new(place, bent.inputs[2])
    creases = add_node(tree, "ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE", Scale=11.0)
    tree.links.new(bent.outputs[0], creases.inputs["Vector"])
    pebbles = spread(tree, creases.outputs["Distance"], 0, 1, 0.0, 0.22)
    base.relief(tree, inputs, pebbles, 0.5, 0.035)
    tree.links.new(spread(tree, wander.outputs["Fac"], 0.38, 0.56), inputs["Roughness"])
    return material


def button(name, x, depth, profile, material):
    build = bmesh.new()
    rings = [[build.verts.new((x + r * np.cos(a), y, depth + r * np.sin(a))) for a in np.linspace(0, 2 * np.pi, 129)[:-1]] for r, y in profile]
    for first, second in zip(rings, rings[1:]):
        for k in range(128):
            n = (k + 1) % 128
            build.faces.new((first[k], first[n], second[n], second[k]))
    build.faces.new(rings[-1])
    base.finish(name, build, material)


def iris(material):
    for k in range(IRIS_BLADES):
        angle = 2 * np.pi * k / IRIS_BLADES
        along, across = np.array((np.cos(angle), np.sin(angle))), np.array((-np.sin(angle), np.cos(angle)))
        corners = [along * r + across * s for r, s in ((IRIS_OPENING, -0.36), (IRIS_OPENING, 0.62), (1.3, 0.62), (1.3, -0.45))]
        mesh = bpy.data.meshes.new("blade")
        mesh.from_pydata([(x, base.LENS_Y + y, 2.58 + 0.006 * k + lift) for (x, y), lift in zip(corners, (0.0, 0.03, 0.03, 0.0))], [], [(0, 1, 2, 3)])
        add_object("blade", mesh, material)


def lens():
    chrome = worn_chrome()
    enamel = base.new_material("black enamel", "#0C0D0F", 0.24, specular=0.6)[0]
    matt = base.new_material("matt black", "#060607", 0.5, specular=0.4)[0]
    blades = base.new_material("blades", "#55565C", 0.32, metallic=0.9)[0]
    outer = base.LENS_RADIUS
    base.turned("mount", [(outer, 1.5), (outer, 2.0), (outer - 0.05, 2.06), (outer - 0.13, 2.06), (outer - 0.15, 2.02), (1.4, 2.02), (1.4, 1.5)], chrome)
    base.turned("barrel", [(1.53, 1.6), (1.53, 3.28), (1.5, 3.35), (1.45, 3.38), (1.4, 3.38), (1.37, 3.35), (1.36, 3.25), (1.36, 1.6)], enamel)
    grooves = [(r, 3.3 - 0.8 * (1.37 - r) + 0.022 * (k % 2)) for k, r in enumerate(np.linspace(1.37, base.GLASS_RADIUS + 0.03, 23))]
    base.turned("filter thread", grooves + [(base.GLASS_RADIUS, 3.06), (base.GLASS_RADIUS, 2.8), (1.37, 2.8)], matt)
    base.turned("lens floor", [(1.15, 2.0), (1.15, 2.1), (0.001, 2.1), (0.001, 2.0)], matt)
    iris(blades)
    for name, rim, height, bulge, tint, amount in (("front", base.GLASS_RADIUS, 3.03, 0.34, "#A3A0EC", 3.0), ("middle", 1.02, 2.92, -0.2, "#7FC4F2", 1.6), ("rear", 0.9, 2.66, 0.16, "#F0A070", 1.0)):
        base.turned(f"{name} element", base.cap(rim, height, bulge), base.lens_coating(f"{name} coating", tint, amount), closed=False)


def build_camera(leather_colour):
    chrome = worn_chrome()
    base.body_slab("bottom plate", base.PLATE_BOTTOM, base.LEATHER_BOTTOM, 0, base.CORNER, 0.03, chrome)
    base.body_slab("leather", base.LEATHER_BOTTOM - 0.1, base.LEATHER_TOP + 0.1, 0.045, 0.02, 0.02, grained_leather(leather_colour))
    base.body_slab("top plate", base.LEATHER_TOP, base.PLATE_TOP, 0, 0.03, base.CORNER, chrome)
    base.prism(chrome)
    base.dial(chrome)
    top = base.PLATE_TOP
    button("collar", BUTTON_X, 1.05, ((0.42, top - 0.05), (0.42, top + 0.1), (0.38, top + 0.14), (0.3, top + 0.14)), chrome)
    button("release", BUTTON_X, 1.05, ((0.24, top), (0.24, top + 0.27), (0.2, top + 0.31), (0.12, top + 0.31)), chrome)
    lens()

