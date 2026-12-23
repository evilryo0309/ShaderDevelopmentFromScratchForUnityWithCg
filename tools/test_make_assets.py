import re
import tempfile
import unittest
from pathlib import Path

import numpy as np
from make_assets import (
    bunny,
    bunny_pictures,
    cells,
    evening_sky,
    mesh_yaml,
    pine_branch,
    save_hdr,
    star_decal,
)


class BunnyMesh(unittest.TestCase):
    def setUp(self):
        self.mesh = bunny()

    def test_stands_where_the_scenes_expect_the_model(self):
        low, high = self.mesh.position.min(axis=0), self.mesh.position.max(axis=0)
        np.testing.assert_allclose([low[1], high[1]], [0, 1.48], atol=0.03)
        np.testing.assert_allclose([low[0], high[0]], [-0.76, 0.76], atol=0.03)

    def test_every_triangle_faces_outwards_in_unity(self):
        a, b, c = (self.mesh.position[self.mesh.triangles[:, k]] for k in range(3))
        volume_enclosed = np.sum(a * np.cross(b, c)) / 6
        self.assertGreater(volume_enclosed, 0.2)

    def test_normals_point_the_way_their_triangles_face(self):
        a, b, c = (self.mesh.position[self.mesh.triangles[:, k]] for k in range(3))
        face = np.cross(b - a, c - a)
        self.assertTrue(
            (
                np.sum(face * self.mesh.normal[self.mesh.triangles[:, 0]], axis=1) > 0
            ).all()
        )

    def test_normals_and_tangents_are_unit_length_and_perpendicular(self):
        normal, tangent = self.mesh.normal, self.mesh.tangent[:, :3]
        np.testing.assert_allclose(np.linalg.norm(normal, axis=1), 1, atol=1e-5)
        np.testing.assert_allclose(np.linalg.norm(tangent, axis=1), 1, atol=1e-5)
        np.testing.assert_allclose(np.sum(normal * tangent, axis=1), 0, atol=1e-5)

    def test_unity_file_holds_every_vertex_and_index(self):
        text = mesh_yaml("Bunny", self.mesh)
        vertices = bytes.fromhex(re.search(r"_typelessdata: (\w+)", text)[1])
        indices = bytes.fromhex(re.search(r"m_IndexBuffer: (\w+)", text)[1])
        first_vertex = np.frombuffer(vertices, "<f4")[:12]
        expected = [
            part[0]
            for part in (
                self.mesh.position,
                self.mesh.normal,
                self.mesh.tangent,
                self.mesh.uv,
            )
        ]
        np.testing.assert_allclose(first_vertex, np.concatenate(expected), atol=1e-6)
        self.assertEqual(len(vertices), len(self.mesh.position) * 48)
        self.assertEqual(
            np.frombuffer(indices, "<u2").tolist(), self.mesh.triangles.ravel().tolist()
        )


class Pictures(unittest.TestCase):
    def test_bunny_eyes_are_dark_and_its_belly_is_light(self):
        diffuse = bunny_pictures(256)["BunnyDiffuse"]
        eyes, belly = diffuse[10:50, 200:215], diffuse[190:210, 58:70]
        self.assertLess(eyes.max(), 0.2)
        self.assertGreater(belly.min(), 0.5)

    def test_only_the_ear_tips_and_sleeve_bands_glow(self):
        glow = bunny_pictures(256)["BunnyEmissive"].max(axis=2)
        body_and_head, ears_and_arms = glow[128:], glow[64:128]
        self.assertEqual(body_and_head.max(), 0)
        self.assertGreater(ears_and_arms.max(), 0.5)

    def test_star_sits_on_the_belly(self):
        rows, columns = np.nonzero(star_decal(256).max(axis=2) > 0.5)
        self.assertAlmostEqual(columns.mean() / 256, 0.25, delta=0.01)
        self.assertAlmostEqual(rows.mean() / 256, 0.77, delta=0.02)

    def test_pine_branch_has_solid_needles_on_a_clear_background(self):
        alpha = pine_branch()[..., 3]
        self.assertEqual(alpha[0].max(), 0)
        self.assertGreater((alpha == 1).mean(), 0.1)
        self.assertGreater((alpha == 0).mean(), 0.4)

    def test_cells_continue_across_the_picture_edge(self):
        _, edge = cells(1, 64, 5)
        inside = np.abs(np.diff(edge, axis=1)).max()
        self.assertLessEqual(np.abs(edge[:, 0] - edge[:, -1]).max(), inside * 1.1)

    def test_sky_file_keeps_light_brighter_than_white(self):
        sky = evening_sky(128, 64)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sky.hdr"
            save_hdr(path, sky)
            header, pixels = path.read_bytes().split(b"-Y 64 +X 128\n")
        self.assertTrue(header.startswith(b"#?RADIANCE\n"))
        rgbe = np.frombuffer(pixels, np.uint8).reshape(64, 128, 4).astype(float)
        restored = rgbe[..., :3] * 2.0 ** (rgbe[..., 3:] - 136)
        self.assertGreater(restored.max(), 10)
        one_step = sky.max(axis=2, keepdims=True) / 128
        self.assertTrue((np.abs(restored - sky) <= one_step).all())


if __name__ == "__main__":
    unittest.main()
