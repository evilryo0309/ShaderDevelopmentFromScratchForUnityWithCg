"""Check that no scene, material or prefab points at a missing asset, and that
CREDITS.md lists every asset that is not a text file.

Run from the project root: python tools/check_assets.py
"""

import re
import sys
from pathlib import Path

UNITY_YAML = {".asset", ".mat", ".prefab", ".unity"}
SOURCE_CODE = {".cs", ".shader"}
SINGLE_OBJECT = {".cs": "11500000", ".shader": "4800000"}
TEXTURE, CUBEMAP = "2800000", "8900000"

REFERENCE = re.compile(r"\{fileID: (-?\d+), guid: ([0-9a-f]{32}),\s+type: \d\}")
BUILT_IN_GUID = re.compile(r"0{16}[ef]0{15}")


def object_ids(asset, meta):
    if asset.suffix in UNITY_YAML:
        return set(
            re.findall(
                r"^--- !u!\d+ &(-?\d+)", asset.read_text(encoding="utf-8"), re.MULTILINE
            )
        )
    if asset.suffix in SINGLE_OBJECT:
        return {SINGLE_OBJECT[asset.suffix]}
    return {CUBEMAP if "textureShape: 2" in meta else TEXTURE}


def find_problems(root):
    problems, ids_by_guid, name_by_guid = [], {}, {}
    credits_text = (root / "CREDITS.md").read_text(encoding="utf-8")
    paths = sorted((root / "Assets").rglob("*"))

    for path in paths:
        name = path.relative_to(root).as_posix()
        if path.suffix == ".meta":
            if not path.with_suffix("").exists():
                problems.append(f"{name}: its asset is gone")
            continue
        meta_path = path.with_name(path.name + ".meta")
        if not meta_path.exists():
            problems.append(f"{name}: no .meta file")
            continue
        if path.is_dir():
            continue
        meta = meta_path.read_text(encoding="utf-8")
        guid = re.search(r"^guid: (\w+)", meta, re.MULTILINE)[1]
        name_by_guid[guid] = name
        ids_by_guid[guid] = object_ids(path, meta)
        if (
            path.suffix not in UNITY_YAML | SOURCE_CODE
            and f"`{name}`" not in credits_text
        ):
            problems.append(f"{name}: not listed in CREDITS.md")

    for path in paths:
        if path.suffix not in UNITY_YAML:
            continue
        name = path.relative_to(root).as_posix()
        for file_id, guid in sorted(
            set(REFERENCE.findall(path.read_text(encoding="utf-8")))
        ):
            if BUILT_IN_GUID.fullmatch(guid):
                continue
            if guid not in ids_by_guid:
                problems.append(f"{name}: no file has guid {guid}")
            elif file_id not in ids_by_guid[guid]:
                problems.append(f"{name}: {name_by_guid[guid]} has no object {file_id}")
    return problems


if __name__ == "__main__":
    found = find_problems(Path.cwd())
    print(
        "\n".join(found) or "OK: every reference resolves and every asset is credited"
    )
    sys.exit(bool(found))
