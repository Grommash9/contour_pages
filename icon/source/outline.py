import sys
from pathlib import Path

import numpy as np
import OpenImageIO as oiio

FOLDER, OUT = map(Path, sys.argv[sys.argv.index("--") + 1:])
WAYS = [(0, -1), (-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1)]
LINE, DASH, GAP, MARGIN = 0.030, 0.062, 0.058, 0.012
SCALES = {"ios": 1.0, "android": 11.6 / 20.6}
OLD_PAPER, OLD_INK, OLD_WALL = "#DDC296", "#4A3222", ("#C49A5F", "#96693A")
SQUARE_SIZES = (1024, 512, 192, 180, 167, 152, 144, 120, 96, 87, 80, 76, 72, 60, 58, 48, 40, 32, 29, 20, 16)
ANDROID_LAYER_SIZES = (1024, 432, 324, 216, 162, 108)
ROUNDED_SIZES = (1024, 512, 256)


def load(name, which):
    return oiio.ImageBuf(str(FOLDER / f"{name}_{which}.png")).get_pixels(oiio.FLOAT)


def save(file, picture, size):
    channels = picture.shape[2]
    source = oiio.ImageBuf(np.ascontiguousarray(picture.clip(0, 1), dtype=np.float32))
    if size != len(picture):
        source = oiio.ImageBufAlgo.resize(source, roi=oiio.ROI(0, size, 0, size, 0, 1, 0, channels))
    target = oiio.ImageBuf(oiio.ImageSpec(size, size, channels, oiio.UINT8))
    pixels = source.get_pixels(oiio.FLOAT).clip(0, 1)
    if channels == 4:
        pixels[..., :3] = np.minimum(pixels[..., :3], pixels[..., 3:])
    target.set_pixels(oiio.ROI(0, size, 0, size, 0, 1, 0, channels), np.ascontiguousarray(pixels))
    file.parent.mkdir(parents=True, exist_ok=True)
    assert target.write(str(file)), target.geterror()


def rgb(colour):
    return np.array([int(colour[k:k + 2], 16) / 255 for k in (1, 3, 5)])


def distance_to_path(points, size):
    rows, columns = np.mgrid[0:size, 0:size] + 0.5
    nearest = np.full((size, size), np.inf)
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        length = (bx - ax) ** 2 + (by - ay) ** 2
        along = np.clip(((columns - ax) * (bx - ax) + (rows - ay) * (by - ay)) / max(length, 1e-9), 0, 1)
        nearest = np.minimum(nearest, np.hypot(columns - ax - along * (bx - ax), rows - ay - along * (by - ay)))
    return nearest


def strokes(pieces, width, size):
    ink = np.zeros((size, size))
    for piece in pieces:
        ink = np.maximum(ink, np.clip(width / 2 - distance_to_path(piece, size) + 0.5, 0, 1))
    return ink


def lay_over(picture, cover, colour):
    return picture + (rgb(colour) - picture) * cover[..., None]


def blurred(values, spread):
    height, width = values.shape
    padded = np.pad(values, int(spread * 4), mode="edge")
    rows, columns = np.fft.fftfreq(padded.shape[0]), np.fft.fftfreq(padded.shape[1])
    kernel = np.exp(-2 * (np.pi * spread) ** 2 * (rows[:, None] ** 2 + columns[None, :] ** 2))
    edge = int(spread * 4)
    return np.real(np.fft.ifft2(np.fft.fft2(padded) * kernel))[edge:edge + height, edge:edge + width]


def backdrop(size, light, deep):
    rows, columns = (np.mgrid[0:size, 0:size] + 0.5) / size
    fall = np.clip(np.hypot((columns - 0.62) * 0.9, rows - 0.30) / 0.95, 0, 1)
    fall = (fall * fall * (3 - 2 * fall))[..., None]
    return rgb(light) * (1 - fall) + rgb(deep) * fall


def closed_edge(cover, smooth):
    size = len(cover)
    solid = np.pad(blurred(cover, size * smooth) > 0.5, 1)
    start = tuple(int(k) for k in np.argwhere(solid)[0])
    place, came, path = start, (0, -1), [start]
    while len(path) < 40 * size:
        first = WAYS.index(came)
        for turn in range(1, 9):
            way = WAYS[(first + turn) % 8]
            following = (place[0] + way[0], place[1] + way[1])
            if solid[following]:
                came = WAYS[(WAYS.index(way) + 5) % 8] if way[0] * way[1] else WAYS[(WAYS.index(way) + 6) % 8]
                place = following
                break
        if place == start:
            break
        path.append(place)
    points = np.array(path, dtype=float)[:, ::-1] - 0.5
    spread = size * smooth * 0.6
    reach = int(spread * 4)
    weights = np.exp(-(np.arange(-reach, reach + 1) / spread) ** 2 / 2)
    around = np.concatenate([points[-reach:], points, points[:reach]])
    return np.stack([np.convolve(around[:, axis], weights / weights.sum(), mode="valid") for axis in (0, 1)], axis=1)


def corners_of(points, size, reach_share=0.03, turn_least=0.6, apart=0.07):
    travelled = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))])
    step = size * 0.004
    even = np.arange(0, travelled[-1], step)
    path = np.stack([np.interp(even, travelled, points[:, axis]) for axis in (0, 1)], axis=1)
    reach = round(reach_share * size / step)
    before, after = path - np.roll(path, reach, 0), np.roll(path, -reach, 0) - path
    turn = np.abs(np.arctan2(before[:, 0] * after[:, 1] - before[:, 1] * after[:, 0], (before * after).sum(1)))
    found = []
    for index in np.argsort(-turn):
        if turn[index] < turn_least:
            break
        if all(min(abs(index - other), len(path) - abs(index - other)) * step > apart * size for other in found):
            found.append(index)
    return path[np.sort(np.array(found, dtype=int))] if found else path[:1]


def runs_inside(points, allowed):
    size = len(allowed)
    rows, columns = (np.clip(points[:, axis].astype(int), 0, size - 1) for axis in (1, 0))
    inside = allowed[rows, columns]
    if inside.all():
        return [np.concatenate([points, points[:1]])]
    first = int(np.argmin(inside))
    points, inside = np.roll(points, -first, 0), np.roll(inside, -first)
    borders = np.flatnonzero(np.diff(np.concatenate([[False], inside, [False]]).astype(int)))
    return [points[start:end] for start, end in zip(borders[::2], borders[1::2])]


def even_dashes(run, corners, size, dash, gap):
    travelled = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(run, axis=0), axis=1))])
    half, total = dash / 2, travelled[-1]
    turns = []
    for corner in corners:
        away = np.linalg.norm(run - corner, axis=1)
        if away.min() < 0.01 * size and dash < travelled[away.argmin()] < total - dash:
            turns.append(travelled[away.argmin()])
    fixed = [half, *sorted(turns), total - half]
    centres = [half]
    for first, second in zip(fixed, fixed[1:]):
        steps = max(1, round((second - first) / (dash + gap)))
        centres.extend(np.linspace(first, second, steps + 1)[1:])
    for centre in centres:
        along = np.linspace(centre - half, centre + half, 60)
        yield np.stack([np.interp(along, travelled, run[:, axis]) for axis in (0, 1)], axis=1)


def outline(name, picture):
    size = len(picture)
    unit = size * SCALES[name]
    allowed = blurred(picture, unit * MARGIN) > 0.985
    pieces = []
    for which in ("body", "lens"):
        edge = closed_edge(load(name, which)[..., 3], 0.008)
        corners = corners_of(edge, size, reach_share=0.06, turn_least=1.1) if which == "body" else []
        for run in runs_inside(edge, allowed):
            if len(run) > 0.05 * size:
                pieces.extend(even_dashes(run, corners, size, DASH * unit, GAP * unit))
    return strokes(pieces, LINE * unit, size)


def old_photo(camera):
    grey = np.clip(np.clip(camera[..., :3], 0, 1) @ np.array((0.35, 0.5, 0.15)), 0, 1)[..., None] ** 0.8
    aged = rgb(OLD_INK) + (rgb(OLD_PAPER) - rgb(OLD_INK)) * grey
    return aged * camera[..., 3:] + backdrop(len(camera), *OLD_WALL) * (1 - camera[..., 3:])


def full_icon(name):
    scene, picture = load(name, "scene")[..., :3], load(name, "picture")[..., 3]
    seen = 1 - (1 - old_photo(load(name, "camera"))) * (1 - scene * 0.25)
    return lay_over(scene + (seen - scene) * picture[..., None], outline(name, picture), "#FFFFFF")


def one_colour(name):
    picture, sheet, body, lens = (load(name, which)[..., 3] for which in ("picture", "sheet", "body", "lens"))
    size = len(picture)
    rows, columns = np.where(lens > 0.5)
    radius = (columns.max() - columns.min()) / 2
    down, across = np.mgrid[0:size, 0:size]
    from_lens = np.hypot(down - (rows.min() + rows.max()) / 2, across - (columns.min() + columns.max()) / 2)
    camera = body * (1 - np.clip(radius * 1.12 - from_lens, 0, 1)) + np.clip(radius * 0.72 - from_lens, 0, 1)
    paper = np.maximum(sheet, picture)
    beside_the_paper = 1 - np.clip((blurred(paper, size * 0.006) - 0.02) * 20, 0, 1)
    cover = np.maximum.reduce([paper * (1 - picture), outline(name, picture), camera * beside_the_paper]).clip(0, 1)
    return np.repeat(cover[..., None], 4, axis=2)


def rounded(picture, corner=0.225):
    size = len(picture)
    away = np.abs(np.mgrid[0:size, 0:size] + 0.5 - size / 2) - size * (0.5 - corner)
    inside = np.clip(size * corner - np.hypot(*away.clip(0, None)) + 0.5, 0, 1)[..., None]
    return np.concatenate([picture * inside, inside], axis=2)


icon, layer, themed = full_icon("ios"), full_icon("android"), one_colour("android")
for size in SQUARE_SIZES:
    save(OUT / f"square/contour-icon-{size}.png", icon, size)
for size in ROUNDED_SIZES:
    save(OUT / f"rounded/contour-icon-rounded-{size}.png", rounded(icon), size)
for size in ANDROID_LAYER_SIZES:
    save(OUT / f"android/contour-layer-{size}.png", layer, size)
    save(OUT / f"android/contour-one-colour-{size}.png", themed, size)
