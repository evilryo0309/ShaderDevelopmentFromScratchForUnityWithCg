# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow"]
# ///
"""Make the bunny model and the pictures the scenes use, from code alone.

Run from the project root: uv run tools/make_assets.py
"""

from pathlib import Path
from typing import NamedTuple

import numpy as np
from PIL import Image, ImageDraw

COMMON, CH8 = Path("Assets/Common"), Path("Assets/CH8")

# --- bunny model -----------------------------------------------------------


class Mesh(NamedTuple):
    position: np.ndarray
    normal: np.ndarray
    tangent: np.ndarray
    uv: np.ndarray
    triangles: np.ndarray


class Part(NamedTuple):
    center: tuple
    radii: tuple
    lean: float  # degrees around z
    uv_box: tuple  # left, bottom, right, top
    segments: tuple = (18, 12)
    taper: float = 0  # how much narrower the top is than the bottom


PARTS = {
    "body": Part((0, 0.40, 0), (0.34, 0.38, 0.30), 0, (0, 0, 0.5, 0.5), (32, 22), 0.3),
    "head": Part((0, 0.88, 0.03), (0.37, 0.27, 0.31), 0, (0.5, 0, 1, 0.5), (32, 22)),
    "left ear": Part(
        (-0.20, 1.24, 0), (0.10, 0.25, 0.06), 14, (0, 0.5, 0.25, 0.75), taper=-0.2
    ),
    "right ear": Part(
        (0.20, 1.24, 0), (0.10, 0.25, 0.06), -14, (0.25, 0.5, 0.5, 0.75), taper=-0.2
    ),
    "left arm": Part(
        (-0.50, 0.50, 0.03), (0.08, 0.28, 0.08), 70, (0.5, 0.5, 0.75, 0.75)
    ),
    "right arm": Part(
        (0.50, 0.50, 0.03), (0.08, 0.28, 0.08), -70, (0.75, 0.5, 1, 0.75)
    ),
    "left foot": Part((-0.17, 0.075, 0.16), (0.13, 0.075, 0.20), 0, (0, 0.75, 0.25, 1)),
    "right foot": Part(
        (0.17, 0.075, 0.16), (0.13, 0.075, 0.20), 0, (0.25, 0.75, 0.5, 1)
    ),
    "tail": Part(
        (0, 0.24, -0.29), (0.10, 0.10, 0.10), 0, (0.5, 0.75, 0.75, 1), (12, 8)
    ),
    "left eye": Part(
        (-0.15, 0.93, 0.29), (0.05, 0.06, 0.04), 0, (0.75, 0.75, 0.875, 1), (12, 8)
    ),
    "right eye": Part(
        (0.15, 0.93, 0.29), (0.05, 0.06, 0.04), 0, (0.75, 0.75, 0.875, 1), (12, 8)
    ),
    "nose": Part((0, 0.85, 0.34), (0.045, 0.03, 0.03), 0, (0.875, 0.75, 1, 1), (12, 8)),
}


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def surface(part, u, v):
    """The point at (u, v). u runs around from the back, v from bottom to top."""
    around, up = 2 * np.pi * u, np.pi * v
    width = np.sin(up) * (1 + part.taper * np.cos(up))
    rx, ry, rz = part.radii
    x, y, z = (
        rx * width * np.sin(around),
        -ry * np.cos(up),
        rz * width * -np.cos(around),
    )
    lean = np.radians(part.lean)
    x, y = x * np.cos(lean) - y * np.sin(lean), x * np.sin(lean) + y * np.cos(lean)
    return np.stack([x, y, z], axis=-1) + part.center


def build_part(part):
    columns, rows = part.segments
    v, u = np.meshgrid(
        np.linspace(0, 1, rows + 1), np.linspace(0, 1, columns + 1), indexing="ij"
    )
    u, v = u.ravel(), v.ravel()
    inside, step = np.clip(v, 1e-3, 1 - 1e-3), 1e-4
    along_u = surface(part, u + step, inside) - surface(part, u - step, inside)
    along_v = surface(part, u, inside + step) - surface(part, u, inside - step)
    normal = unit(np.cross(along_v, along_u))
    tangent = unit(along_u - normal * np.sum(along_u * normal, axis=1, keepdims=True))
    handed = np.sign(np.sum(np.cross(normal, tangent) * along_v, axis=1, keepdims=True))

    left, bottom, right, top = part.uv_box
    margin = 0.008
    uv = np.stack(
        [
            left + margin + u * (right - left - 2 * margin),
            bottom + margin + v * (top - bottom - 2 * margin),
        ],
        axis=1,
    )
    triangles = []
    for row in range(rows):
        for column in range(columns):
            a = row * (columns + 1) + column
            b, c, d = a + 1, a + columns + 1, a + columns + 2
            if row > 0:
                triangles.append((a, c, b))
            if row < rows - 1:
                triangles.append((b, c, d))
    return Mesh(
        surface(part, u, v),
        normal,
        np.hstack([tangent, handed]),
        uv,
        np.array(triangles),
    )


def bunny():
    parts = [build_part(part) for part in PARTS.values()]
    starts = np.cumsum([0] + [len(part.position) for part in parts[:-1]])
    triangles = np.vstack(
        [part.triangles + start for part, start in zip(parts, starts)]
    )
    return Mesh(*(np.vstack(arrays) for arrays in list(zip(*parts))[:4]), triangles)


def vector(v):
    x, y, z = v
    return f"{{x: {x:.6g}, y: {y:.6g}, z: {z:.6g}}}"


def mesh_yaml(name, mesh):
    vertices = np.hstack([mesh.position, mesh.normal, mesh.tangent, mesh.uv]).astype(
        "<f4"
    )
    indices = mesh.triangles.astype("<u2")
    low, high = mesh.position.min(axis=0), mesh.position.max(axis=0)
    center, extent = vector((low + high) / 2), vector((high - low) / 2)
    unused = (0, 0)
    channels = [(0, 3), (12, 3), (24, 4), unused, (40, 2)] + [unused] * 9
    channel_text = "\n".join(
        f"    - stream: 0\n      offset: {offset}\n      format: 0\n      dimension: {dimension}"
        for offset, dimension in channels
    )
    packed = "\n".join(
        f"    m_{key}:\n      m_NumItems: 0\n"
        + ranged
        + "      m_Data: \n      m_BitSize: 0"
        for key, ranged in [
            *[
                (key, "      m_Range: 0\n      m_Start: 0\n")
                for key in ("Vertices", "UV", "Normals", "Tangents")
            ],
            *[(key, "") for key in ("Weights", "NormalSigns", "TangentSigns")],
            ("FloatColors", "      m_Range: 0\n      m_Start: 0\n"),
            *[(key, "") for key in ("BoneIndices", "Triangles")],
        ]
    )
    return f"""%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!43 &4300000
Mesh:
  m_ObjectHideFlags: 0
  m_CorrespondingSourceObject: {{fileID: 0}}
  m_PrefabInstance: {{fileID: 0}}
  m_PrefabAsset: {{fileID: 0}}
  m_Name: {name}
  serializedVersion: 10
  m_SubMeshes:
  - serializedVersion: 2
    firstByte: 0
    indexCount: {indices.size}
    topology: 0
    baseVertex: 0
    firstVertex: 0
    vertexCount: {len(vertices)}
    localAABB:
      m_Center: {center}
      m_Extent: {extent}
  m_Shapes:
    vertices: []
    shapes: []
    channels: []
    fullWeights: []
  m_BindPose: []
  m_BoneNameHashes:
  m_RootBoneNameHash: 0
  m_BonesAABB: []
  m_VariableBoneCountWeights:
    m_Data:
  m_MeshCompression: 0
  m_IsReadable: 1
  m_KeepVertices: 1
  m_KeepIndices: 1
  m_IndexFormat: 0
  m_IndexBuffer: {indices.tobytes().hex()}
  m_VertexData:
    serializedVersion: 3
    m_VertexCount: {len(vertices)}
    m_Channels:
{channel_text}
    m_DataSize: {vertices.nbytes}
    _typelessdata: {vertices.tobytes().hex()}
  m_CompressedMesh:
{packed}
    m_UVInfo: 0
  m_LocalAABB:
    m_Center: {center}
    m_Extent: {extent}
  m_MeshUsageFlags: 0
  m_BakedConvexCollisionMesh:
  m_BakedTriangleCollisionMesh:
  m_MeshMetrics[0]: 1
  m_MeshMetrics[1]: 1
  m_MeshOptimizationFlags: 1
  m_StreamData:
    serializedVersion: 2
    offset: 0
    size: 0
    path:
"""


# --- picture helpers. A picture is an array of rows from top to bottom, 0 to 1. ---


def grid(width, height=None):
    height = height or width
    return np.meshgrid(
        (np.arange(width) + 0.5) / width, (np.arange(height) + 0.5) / height
    )


def noise(seed, size, roughness, stretch=(1, 1), low=0.0):
    """Tileable noise from 0 to 1. A higher roughness number gives larger, softer shapes."""
    fy, fx = np.meshgrid(
        np.fft.fftfreq(size) * size, np.fft.rfftfreq(size) * size, indexing="ij"
    )
    frequency = np.hypot(fx * stretch[0], fy * stretch[1])
    frequency[0, 0] = 1
    spectrum = np.fft.rfft2(np.random.default_rng(seed).normal(size=(size, size)))
    spectrum *= np.where(frequency < low, 0, frequency**-roughness)
    spectrum[0, 0] = 0
    field = np.fft.irfft2(spectrum, s=(size, size))
    return np.clip(0.5 + field / field.std() / 5, 0, 1)


def cells(seed, size, count, warp=0.0):
    """Tileable cells. Returns each pixel's cell number and its distance to the cell's edge."""
    rng = np.random.default_rng(seed)
    spots = (
        np.stack(np.meshgrid(np.arange(count), np.arange(count)), -1)
        + rng.uniform(0.15, 0.85, (count, count, 2))
    ) / count
    x, y = grid(size)
    if warp:
        x, y = (
            x + warp * (noise(seed + 1, size, 2) - 0.5),
            y + warp * (noise(seed + 2, size, 2) - 0.5),
        )
    nearest, second = np.full((size, size), 9.0), np.full((size, size), 9.0)
    owner = np.zeros((size, size), int)
    for index, (sx, sy) in enumerate(spots.reshape(-1, 2)):
        dx, dy = (x - sx + 0.5) % 1 - 0.5, (y - sy + 0.5) % 1 - 0.5
        distance = np.hypot(dx, dy)
        closer = distance < nearest
        second = np.where(closer, nearest, np.minimum(second, distance))
        owner, nearest = (
            np.where(closer, index, owner),
            np.where(closer, distance, nearest),
        )
    return owner, (second - nearest) * count


def smooth(low, high, x):
    t = np.clip((x - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, amount):
    return np.asarray(a) * (1 - amount[..., None]) + np.asarray(b) * amount[..., None]


def normal_map(height, strength):
    right = np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)
    up = np.roll(height, 1, axis=0) - np.roll(height, -1, axis=0)
    return (
        unit(np.dstack([-right * strength, -up * strength, np.ones_like(height)])) / 2
        + 0.5
    )


def save(path, picture):
    Image.fromarray((np.clip(picture, 0, 1) * 255 + 0.5).astype(np.uint8)).save(
        path, optimize=True
    )


# --- pictures for the bunny ------------------------------------------------

FUR, CREAM, INK, PINK = (
    (0.93, 0.50, 0.33),
    (0.98, 0.90, 0.78),
    (0.09, 0.08, 0.12),
    (0.95, 0.55, 0.60),
)
GLOW = (0.35, 0.95, 0.80)


def in_part(name, size):
    """The part's own (u, v) for every pixel, and which pixels belong to it."""
    left, bottom, right, top = PARTS[name].uv_box
    x, y = grid(size)
    u, v = (x - left) / (right - left), (1 - y - bottom) / (top - bottom)
    return u, v, (u >= 0) & (u < 1) & (v >= 0) & (v < 1)


def knit(size):
    x, y = grid(size)
    row = y * 80
    return np.abs(np.sin(np.pi * (x * 80 + np.abs(row % 2 - 1)))) * 0.7 + 0.3 * noise(
        11, size, 0.6
    )


def bunny_pictures(size=1024):
    base = np.ones((size, size, 3)) * FUR
    glow = np.zeros((size, size))

    u, v, body = in_part("body", size)
    belly = np.hypot((u - 0.5) / 0.17, (v - 0.45) / 0.33)
    base = mix(base, CREAM, body * (1 - smooth(0.95, 1.02, belly)))
    u, v, head = in_part("head", size)
    muzzle = np.hypot((u - 0.5) / 0.13, (v - 0.36) / 0.17)
    base = mix(base, CREAM, head * (1 - smooth(0.95, 1.02, muzzle)))
    for side in (-1, 1):
        cheek = np.hypot((u - 0.5 - side * 0.17) / 0.045, (v - 0.42) / 0.07)
        base = mix(base, PINK, head * (1 - smooth(0.6, 1.0, cheek)))
    for name in ("left ear", "right ear"):
        u, v, ear = in_part(name, size)
        inner = np.hypot((u - 0.5) / 0.16, (v - 0.48) / 0.34)
        base = mix(base, PINK, ear * (1 - smooth(0.92, 1.0, inner)))
        glow += ear * (v > 0.80)
    for name in ("left arm", "right arm"):
        u, v, arm = in_part(name, size)
        # the hand is at the top of the part
        glow += arm * (np.abs(v - 0.62) < 0.05)
        base = mix(base, CREAM, arm * (v > 0.78))
    for name in ("left foot", "right foot", "tail"):
        base = mix(base, CREAM, 1.0 * in_part(name, size)[2])

    weave = knit(size)
    diffuse = mix(base, GLOW, glow) * (0.72 + 0.28 * weave)[..., None]
    smooth_parts = in_part("left eye", size)[2] | in_part("nose", size)[2]
    diffuse = mix(diffuse, INK, 1.0 * smooth_parts)
    height = np.where(smooth_parts, 1, weave)
    return {
        "BunnyDiffuse": diffuse,
        "BunnyEmissive": np.asarray(GLOW) * (glow * (0.6 + 0.4 * weave))[..., None],
        "BunnyNormals": normal_map(height, 1.2),
        "BunnyOcclusion": 0.45 + 0.5 * weave * (0.7 + 0.3 * noise(12, size, 1.6)),
        "BunnySpecular": np.dstack(
            [np.where(smooth_parts, 0.6, 0.12 + 0.08 * weave)] * 3
        ),
    }


def star_decal(size=512):
    """A white star that lands on the bunny's belly."""
    picture = Image.new("RGB", (size * 4, size * 4))
    angles = np.pi / 2 + np.arange(10) * np.pi / 5
    radius = np.where(np.arange(10) % 2, 0.026, 0.06)
    x, y = 0.25 + radius * np.cos(angles) * 0.55, 0.77 - radius * np.sin(angles)
    ImageDraw.Draw(picture).polygon(
        [(a * size * 4, b * size * 4) for a, b in zip(x, y)], fill="white"
    )
    return np.asarray(picture.resize((size, size), Image.LANCZOS)) / 255


# --- pictures for the other objects ----------------------------------------


def stone_wall(size=512):
    x, y = grid(size)
    rows, columns = 8, 4
    wobble = (noise(21, size, 1.8) - 0.5) * 0.03
    row = np.floor(((y + wobble) % 1) * rows)
    along = ((x + wobble) % 1) * columns + (row % 2) * 0.5
    column = np.floor(along) % columns
    across = np.minimum(along % 1, 1 - along % 1) / columns
    down = ((y + wobble) % 1) * rows % 1
    edge = np.minimum(across, np.minimum(down, 1 - down) / rows)
    block = smooth(0.004, 0.02, edge)
    shade = np.random.default_rng(22).uniform(0, 1, (rows, columns))[
        row.astype(int), column.astype(int)
    ]
    grain = noise(23, size, 1.1)
    height = block * (0.7 + 0.3 * shade) + 0.35 * grain * block + 0.08 * grain
    stone = (
        mix((0.40, 0.42, 0.47), (0.62, 0.56, 0.49), shade)
        * (0.65 + 0.6 * grain)[..., None]
    )
    return mix((0.17, 0.16, 0.17), stone, block), normal_map(height, 3.5)


def stained_glass(size=512):
    owner, edge = cells(31, size, 9)
    palette = np.array(
        [
            (0.95, 0.45, 0.40),
            (0.98, 0.80, 0.40),
            (0.40, 0.80, 0.75),
            (0.45, 0.55, 0.95),
            (0.80, 0.55, 0.92),
        ]
    )
    glass = (
        palette[np.random.default_rng(32).integers(0, 5, 81)][owner]
        * (0.75 + 0.35 * noise(33, size, 1.5))[..., None]
    )
    lead = smooth(0.05, 0.09, edge)
    return mix((0.06, 0.06, 0.08), glass, lead), normal_map(
        smooth(0, 0.5, edge) + 0.5 * noise(34, size, 2.2), 5
    )


def tiles(size=512):
    x, y = grid(size)
    count = 6
    palette = np.array(
        [(0.16, 0.30, 0.44), (0.90, 0.88, 0.80), (0.86, 0.47, 0.30), (0.35, 0.62, 0.60)]
    )
    color = palette[np.random.default_rng(41).integers(0, 4, (count, count))]
    picture = (
        color[(y * count).astype(int), (x * count).astype(int)]
        * (0.8 + 0.3 * noise(42, size, 1.4))[..., None]
    )
    fx, fy = x * count % 1 - 0.5, y * count % 1 - 0.5
    ring = np.abs(np.hypot(fx, fy) - 0.27)
    picture = mix((0.97, 0.95, 0.90), picture, smooth(0.02, 0.035, ring))
    return mix(
        (0.30, 0.29, 0.28),
        picture,
        smooth(0.02, 0.035, 0.5 - np.maximum(np.abs(fx), np.abs(fy))),
    )


def paint_patches(size=512):
    owner, _ = cells(51, size, 11, warp=0.25)
    palette = np.array(
        [(0.13, 0.22, 0.34), (0.30, 0.52, 0.60), (0.86, 0.84, 0.76), (0.90, 0.52, 0.32)]
    )
    return (
        palette[np.random.default_rng(52).integers(0, 4, 121)][owner]
        * (0.8 + 0.3 * noise(53, size, 1))[..., None]
    )


def pine_branch(width=512, height=1024):
    scale, rng = 2, np.random.default_rng(61)
    mask = Image.new("RGBA", (width * scale, height * scale), (52, 96, 48, 0))
    draw = ImageDraw.Draw(mask)

    def twig(start, angle, length, needle):
        x, y = start
        points = []
        for step in range(int(length / 8)):
            x, y = x + 8 * np.sin(angle), y - 8 * np.cos(angle)
            points.append((x, y))
            angle += rng.normal(0, 0.008)
            size = needle * min(1, (length / 8 - step) / 12 + 0.35)
            draw.line(
                [(x, y), (x - 8 * np.sin(angle), y + 8 * np.cos(angle))],
                (104, 74, 48, 255),
                9,
            )
            for side in (-1, 1):
                for _ in range(3):
                    lean = angle + side * rng.uniform(0.45, 1.1)
                    shade = rng.uniform(0.7, 1.35)
                    color = (int(52 * shade), int(104 * shade), int(50 * shade), 255)
                    tip = (x + size * np.sin(lean), y - size * np.cos(lean))
                    draw.line([(x, y), tip], color, 4)
        return points

    stem = twig(
        (width * scale * 0.5, height * scale * 0.98), 0, height * scale * 0.86, 90
    )
    for level, side in enumerate([-1, 1] * 5):
        twig(stem[30 + level * 17], side * 0.85, 440 - level * 28, 80)
    return np.asarray(mask.resize((width, height), Image.LANCZOS)) / 255


def toon_steps(size=64):
    x, _ = grid(size)
    return np.dstack(
        [np.select([x < 0.35, x < 0.6, x < 0.85], [0.12, 0.42, 0.75], 1.0)] * 3
    )


def water_lines(seed, size, count, width):
    _, edge = cells(seed, size, count, warp=0.12)
    return (1 - smooth(0, width, edge)) ** 2


def pool_water(size=512):
    lines = np.maximum(
        water_lines(71, size, 7, 0.35), 0.6 * water_lines(74, size, 11, 0.4)
    )
    return mix(
        mix((0.05, 0.42, 0.55), (0.10, 0.62, 0.70), noise(77, size, 1.8)),
        (0.75, 0.97, 0.95),
        lines,
    )


def foam(size=512):
    patches = smooth(0.35, 0.75, noise(81, size, 1.5))
    lines = np.maximum(
        water_lines(82, size, 9, 0.5), 0.7 * water_lines(85, size, 17, 0.6)
    )
    return mix(
        (0.28, 0.40, 0.42),
        (0.97, 0.99, 0.98),
        np.clip(lines * 0.8 + patches * 0.55, 0, 1),
    )


def sea_surface(size=512):
    swell = noise(91, size, 1.7, stretch=(2.2, 0.8), low=4)
    slope = (np.roll(swell, 3, axis=0) - np.roll(swell, -3, axis=0)) * 3.2 + 0.5
    return mix(
        mix((0.01, 0.07, 0.16), (0.04, 0.33, 0.52), smooth(0.1, 0.8, slope)),
        (0.45, 0.78, 0.88),
        smooth(0.8, 1.15, slope),
    )


def evening_sky(width=1024, height=512):
    """A full panorama in linear light, with a low sun and a line of hills."""
    x, y = grid(width, height)
    around, up = 2 * np.pi * x, np.pi * (0.5 - y)
    clouds = noise(101, width, 1.7, stretch=(4, 1), low=2)[:height]
    sky = mix((1.00, 0.50, 0.24), (0.07, 0.15, 0.38), smooth(0, 0.9, up))
    sky = mix(
        sky,
        (1.1, 0.72, 0.58),
        0.7
        * smooth(0.5, 0.8, clouds)
        * smooth(0, 0.25, up)
        * (1 - smooth(0.7, 1.3, up)),
    )
    sun = np.hypot((around - np.pi) * np.cos(up), up - 0.30)
    sky += np.asarray((30, 20, 10)) * (sun < 0.06)[..., None]
    sky += np.asarray((1.6, 0.8, 0.35)) * np.exp(-sun * 5)[..., None]
    ground = mix(
        (0.14, 0.15, 0.09), (0.42, 0.33, 0.20), noise(102, width, 1.3)[:height]
    )
    ridge = 0.06 + sum(
        a * np.sin(k * around + p)
        for k, a, p in [(3, 0.030, 1), (7, 0.018, 2), (13, 0.010, 4), (31, 0.005, 0)]
    )
    return mix(ground, sky, smooth(-0.004, 0.004, up - ridge))


def save_hdr(path, picture):
    exponent = np.frexp(picture.max(axis=2))[1]
    mantissa = np.clip(picture * np.exp2(8.0 - exponent)[..., None], 0, 255)
    pixels = np.dstack([mantissa, exponent + 128]).astype(np.uint8)
    header = f"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y {picture.shape[0]} +X {picture.shape[1]}\n"
    path.write_bytes(header.encode() + pixels.tobytes())


def main():
    (COMMON / "Bunny.asset").write_text(
        mesh_yaml("Bunny", bunny()), encoding="utf-8", newline="\n"
    )
    for name, picture in bunny_pictures().items():
        save(COMMON / f"{name}.png", picture)
    save(COMMON / "StarDecal.png", star_decal())
    wall, wall_normal = stone_wall()
    save(COMMON / "StoneWall.png", wall)
    save(COMMON / "StoneWallNormal.png", wall_normal)
    glass, glass_normal = stained_glass()
    save(COMMON / "StainedGlass.png", glass)
    save(COMMON / "StainedGlassNormal.png", glass_normal)
    save(COMMON / "Tiles.png", tiles())
    save(COMMON / "PaintPatches.png", paint_patches())
    save(COMMON / "PineBranch.png", pine_branch())
    save(COMMON / "ToonSteps.png", toon_steps())
    save_hdr(COMMON / "EveningSky.hdr", evening_sky())
    save(CH8 / "PoolWater.png", pool_water())
    save(CH8 / "Foam.png", foam())
    save(CH8 / "SeaSurface.png", sea_surface())


if __name__ == "__main__":
    main()
