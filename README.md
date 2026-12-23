# Shader Development from Scratch for Unity with Cg

> Chapter-by-chapter Unity shader practice in Cg/ShaderLab, from surface shaders to vertex and fragment shaders.

Unity Shader 練習專案,2021 年 4 月提交。專案名稱是 "Shader Development from Scratch for Unity with Cg",內容依章節放在 `Assets/CH1` 到 `Assets/CH8`,共 49 個 shader。

這是跟著 Penny de Byl (Holistic3D) 的線上課程 [Shader Development from Scratch for Unity with Cg](https://www.udemy.com/course/unity-shaders/) 邊學邊做,用來練習與驗證所學的 repo。課程的講義、圖片與模型不在目前的版本裡,場景改用自製或可自由使用的素材,來源與授權列在 [CREDITS.md](CREDITS.md)。

**[作品頁 Work page](https://evilryo0309.github.io/work/shader-development/)** · [49 個 shader 的畫面 All 49 shaders](https://evilryo0309.github.io/shaders/) · [執行方式 How to run](#執行方式-how-to-run)

![八個 shader 同時在動。上排是條紋 Cutoff、全像投影、Toon Ramp、把法線顯示成顏色，下排是描邊、Stencil 視窗、Plasma、波浪 Eight of the shaders in motion](docs/shaders.gif)

## 執行方式 How to run

1. 用 Unity 2020.3.3f1 開啟專案資料夾。
2. 開啟各章節資料夾內的場景,例如 `Assets/CH6/CH6-40.Stencil Buffer.unity`。Build Settings 沒有設定場景。

*English: Open the project folder in Unity 2020.3.3f1, then open a scene in a chapter folder, such as `Assets/CH6/CH6-40.Stencil Buffer.unity`.*

## 內容

| 章節 | 主題 (依檔名) |
|---|---|
| CH1 | 第一個 surface shader |
| CH2 | Properties 的各種型別 |
| CH3 | 法線貼圖、反射、把法線顯示成顏色 |
| CH4 | 內積、Rim、Cutoff |
| CH5 | 光照模型,Lambert、Blinn、自訂光照、Standard PBR、Toon Ramp |
| CH6 | Alpha、Blending、全像投影、樹葉與 Culling、Stencil Buffer |
| CH7 | Vertex/Fragment shader,頂點著色、材質、光照、陰影 |
| CH8 | 頂點擠出、描邊、玻璃、波浪、捲動貼圖、Plasma |

## 學到的東西

- 用 `#pragma surface` 寫 surface shader,以及用 `#pragma vertex` 和 `#pragma fragment` 寫 vertex/fragment shader。
- 自訂光照模型。
- 透明混合與 Stencil Buffer。
- 在 vertex 階段移動頂點,做出描邊和波浪。

## 技術

Unity 2020.3.3f1、Cg/ShaderLab、少量 C#。自製素材由 Python 腳本產生。

## 素材工具

- `uv run tools/make_assets.py` 重新產生自製的兔子模型與貼圖。
- `python tools/check_assets.py` 檢查場景、材質與 prefab 的每個引用都找得到檔案,而且每個素材都列在 `CREDITS.md`。
- 在 `tools` 資料夾執行 `uv run --with numpy --with pillow python -m unittest`,跑這兩支腳本的測試。
