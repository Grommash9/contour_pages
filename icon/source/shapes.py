
import bpy
import numpy as np
from mathutils import Vector


def linear(hex_colour):
    channels = [int(hex_colour[k:k + 2], 16) / 255 for k in (1, 3, 5)]
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels] + [1]


def add_object(name, data, material):
    data.materials.append(material)
    thing = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(thing)
    return thing


def rounded(corners, steps=14):
    points = []
    for before, (x, y, radius), after in zip(corners[-1:] + corners[:-1], corners, corners[1:] + corners[:1]):
        here = np.array((x, y))
        back, ahead = np.array(before[:2]) - here, np.array(after[:2]) - here
        back, ahead = back / np.linalg.norm(back), ahead / np.linalg.norm(ahead)
        if radius == 0:
            points.append(here)
            continue
        half_angle = np.arccos(np.clip(back @ ahead, -1, 1)) / 2
        middle = (back + ahead) / np.linalg.norm(back + ahead)
        centre = here + middle * radius / np.sin(half_angle)
        first, last = here + back * radius / np.tan(half_angle) - centre, here + ahead * radius / np.tan(half_angle) - centre
        turn = np.arctan2(first[0] * last[1] - first[1] * last[0], first @ last)
        for angle in np.linspace(0, turn, steps):
            points.append(centre + (first[0] * np.cos(angle) - first[1] * np.sin(angle), first[0] * np.sin(angle) + first[1] * np.cos(angle)))
    return np.array(points)


def soft_window(name, place, target, size, watts, colour="#FFFFFF"):
    light = bpy.data.lights.new(name, "AREA")
    light.shape, light.size, light.size_y, light.energy = "RECTANGLE", *size, watts
    light.color = linear(colour)[:3]
    light.use_nodes = True
    tree = light.node_tree
    from_middle = tree.nodes.new("ShaderNodeVectorMath")
    from_middle.operation = "DISTANCE"
    from_middle.inputs[1].default_value = (0.5, 0.5, 0)
    tree.links.new(tree.nodes.new("ShaderNodeNewGeometry").outputs["Parametric"], from_middle.inputs[0])
    fade = tree.nodes.new("ShaderNodeMapRange")
    fade.interpolation_type = "SMOOTHERSTEP"
    for socket, value in {"From Min": 0.5, "From Max": 0.05, "To Min": 0.0, "To Max": 2.6}.items():
        fade.inputs[socket].default_value = value
    tree.links.new(from_middle.outputs["Value"], fade.inputs["Value"])
    tree.links.new(fade.outputs["Result"], tree.nodes["Emission"].inputs["Strength"])
    lamp = bpy.data.objects.new(name, light)
    lamp.location = place
    lamp.rotation_euler = (Vector(target) - Vector(place)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(lamp)

