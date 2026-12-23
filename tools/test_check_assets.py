import contextlib
import io
import runpy
import tempfile
import unittest
from pathlib import Path

import check_assets
from check_assets import find_problems

TEXTURE = "a" * 32
MESH = "b" * 32
MATERIAL = "c" * 32
SCENE = "d" * 32


class FindProblems(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.add("Wall.png", TEXTURE, "", "TextureImporter:\n  textureShape: 1\n")
        self.add("Bunny.asset", MESH, "--- !u!43 &4300000\nMesh:\n")
        self.add_material(f"{{fileID: 2800000, guid: {TEXTURE}, type: 3}}")
        self.write("CREDITS.md", "| `Assets/Wall.png` | own work |\n")

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def add(self, name, guid, text, importer="NativeFormatImporter:\n"):
        self.write(f"Assets/{name}", text)
        self.write(
            f"Assets/{name}.meta", f"fileFormatVersion: 2\nguid: {guid}\n{importer}"
        )

    def add_material(self, texture):
        self.add(
            "Wall.mat", MATERIAL, f"--- !u!21 &2100000\n    m_Texture: {texture}\n"
        )

    def add_scene(self, reference):
        self.add("Scene.unity", SCENE, f"--- !u!33 &7\n  m_Mesh: {reference}\n")

    def test_accepts_a_project_where_every_reference_resolves(self):
        self.add_scene(f"{{fileID: 4300000, guid: {MESH}, type: 2}}")
        self.assertEqual(find_problems(self.root), [])

    def test_accepts_unity_built_in_resources(self):
        self.add_scene(
            "{fileID: 10209, guid: 0000000000000000e000000000000000, type: 0}"
        )
        self.assertEqual(find_problems(self.root), [])

    def test_reports_a_reference_to_a_removed_file(self):
        (self.root / "Assets/Wall.png").unlink()
        (self.root / "Assets/Wall.png.meta").unlink()
        self.assertEqual(
            find_problems(self.root),
            [f"Assets/Wall.mat: no file has guid {TEXTURE}"],
        )

    def test_reports_a_reference_unity_wrapped_onto_two_lines(self):
        self.add_scene(f"{{fileID: 1, guid: {'e' * 32},\n    type: 2}}")
        self.assertEqual(
            find_problems(self.root),
            [f"Assets/Scene.unity: no file has guid {'e' * 32}"],
        )

    def test_reports_an_object_the_target_file_does_not_hold(self):
        self.add_scene(f"{{fileID: 4300002, guid: {MESH}, type: 2}}")
        self.assertEqual(
            find_problems(self.root),
            ["Assets/Scene.unity: Assets/Bunny.asset has no object 4300002"],
        )

    def test_reports_a_cubemap_reference_to_a_flat_texture(self):
        self.add_material(f"{{fileID: 8900000, guid: {TEXTURE}, type: 3}}")
        self.assertEqual(
            find_problems(self.root),
            ["Assets/Wall.mat: Assets/Wall.png has no object 8900000"],
        )

    def test_reports_a_meta_file_whose_asset_is_gone(self):
        self.write("Assets/Poster.jpg.meta", f"guid: {'f' * 32}\n")
        self.assertEqual(
            find_problems(self.root), ["Assets/Poster.jpg.meta: its asset is gone"]
        )

    def test_reports_an_asset_without_a_meta_file(self):
        self.write("Assets/New.shader", "")
        self.assertEqual(find_problems(self.root), ["Assets/New.shader: no .meta file"])

    def test_reports_a_picture_the_credits_do_not_list(self):
        self.add("Poster.jpg", "f" * 32, "")
        self.assertEqual(
            find_problems(self.root), ["Assets/Poster.jpg: not listed in CREDITS.md"]
        )

    def test_reports_a_picture_inside_a_folder(self):
        self.write("Assets/CH1.meta", f"guid: {'e' * 32}\n")
        self.add("CH1/Poster.jpg", "f" * 32, "")
        self.assertEqual(
            find_problems(self.root),
            ["Assets/CH1/Poster.jpg: not listed in CREDITS.md"],
        )

    def test_reports_every_asset_without_a_meta_file(self):
        self.write("Assets/New.shader", "")
        self.write("Assets/Old.shader", "")
        self.assertEqual(
            find_problems(self.root),
            ["Assets/New.shader: no .meta file", "Assets/Old.shader: no .meta file"],
        )

    def test_reports_a_broken_reference_next_to_a_built_in_one(self):
        self.add_scene(
            "{fileID: 10209, guid: 0000000000000000e000000000000000, type: 0}\n"
            f"  m_Mesh: {{fileID: 4300000, guid: {'e' * 32}, type: 2}}"
        )
        self.assertEqual(
            find_problems(self.root),
            [f"Assets/Scene.unity: no file has guid {'e' * 32}"],
        )

    def run_script(self):
        printed = io.StringIO()
        with (
            contextlib.chdir(self.root),
            contextlib.redirect_stdout(printed),
            self.assertRaises(SystemExit) as stopped,
        ):
            runpy.run_path(check_assets.__file__, run_name="__main__")
        return int(stopped.exception.code), printed.getvalue()

    def test_script_prints_ok_and_exits_0_when_nothing_is_wrong(self):
        self.assertEqual(
            self.run_script(),
            (0, "OK: every reference resolves and every asset is credited\n"),
        )

    def test_script_prints_each_problem_and_exits_1(self):
        self.write("Assets/New.shader", "")
        self.write("Assets/Old.shader", "")
        self.assertEqual(
            self.run_script(),
            (1, "Assets/New.shader: no .meta file\nAssets/Old.shader: no .meta file\n"),
        )


if __name__ == "__main__":
    unittest.main()
