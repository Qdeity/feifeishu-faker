# 毛绒教授 / Furry Professor — Blender 三视图重建

**结论先行：**这是一个依据用户提供的单张 1774×887 三视图、在 Blender 5.2.3 LTS 中从空场景开始、用 Python 程序化建立的可编辑角色工程。它优先拟合参考的**轮廓与比例、灰/浅灰/炭色分区、贝雷帽与圆眼镜、兔耳、大鼻、厚唇、胸腹斑和企鹅式垂臂**。它是视觉拟合的**风格化三维转译**，不是逐像素复制，也不能声称“一比一、一模一样”。具体差距与折中见[假设与已知偏差](#假设与已知偏差)。

> 原需求中的「对象名称/描述」「本次优先处理」为空。本工程把角色命名为 **毛绒教授 / Furry Professor**，并把“整体还原优先”作为默认目标。

![毛绒教授三视图总览](renders/overview_threeview.png)

![参考三视图与模型对照](renders/comparison_reference_vs_model.png)

## 1. 交付物

| 文件 | 用途 |
|---|---|
| [furry_professor.blend](furry_professor.blend) | **可编辑源工程**（8,114,114 bytes；SHA-256 `0d69347c…1bfbe4`）；角色、标记、眼镜、帽子、四肢、影棚、相机与灯光都在其中 |
| [renders/furry_professor_front.png](renders/furry_professor_front.png) | 正面正交渲染，840×1200，白底，Cycles 64 samples |
| [renders/furry_professor_side.png](renders/furry_professor_side.png) | 侧面（从 +X 看，角色面向屏幕左）840×1200 |
| [renders/furry_professor_back.png](renders/furry_professor_back.png) | 背面正交渲染，840×1200 |
| [renders/furry_professor_beauty.png](renders/furry_professor_beauty.png) | 额外 3/4 透视展示图，840×1200 |
| [renders/overview_threeview.png](renders/overview_threeview.png) | 三视图总览排版，2736×1650 |
| [renders/comparison_reference_vs_model.png](renders/comparison_reference_vs_model.png) | 上排参考图 / 下排模型、同序同列对照，2712×2949 |
| [verification_report.json](verification_report.json) | 重新打开保存的 `.blend` 后的自动核验：**36/36 PASS** |
| [scripts/build_model.py](scripts/build_model.py) | 从空场景重建全部角色 + 材质 + 影棚 + 相机 + 灯光并存盘 |
| [scripts/render_views.py](scripts/render_views.py) | 从已保存的 `.blend` 渲染指定相机与分辨率 |
| [scripts/verify_project.py](scripts/verify_project.py) | Blender 后台重开工程并生成核验 JSON |
| [scripts/make_deliverables.py](scripts/make_deliverables.py) | 用 Pillow 生成总览与参考对照图 |
| [scripts/analyze_reference.py](scripts/analyze_reference.py)、[scripts/diagnostics_overlay.py](scripts/diagnostics_overlay.py) | 参考量测/裁切和轮廓叠影的内部诊断脚本 |
| [reference/reference_threeview.jpg](reference/reference_threeview.jpg) | 用户提供的原参考图（只读来源的副本）；`reference/` 其余图是量测放大与裁切 |
| `diagnostics/` | 迭代预览、日志和轮廓叠影。**不是最终图**，仅保留迭代证据；早期预览里的问题以 `renders/` 与 `.blend` 为准 |

最终四张单图、总览和对照图都来自同一个最后保存的 [furry_professor.blend](furry_professor.blend)。没有用参考图或其裁切做贴图。

## 2. 工程内容与模型规格

* 坐标：**Z 向上、角色面向 −Y**；正视图相机在 −Y，侧视图相机在 +X（轮廓脸朝屏幕左），背视图相机在 +Y。
* 场景单位：`scale_length = 0.25 m / Blender unit`。100 个参考像素 ≈ 1 Blender unit。
* 角色包围盒（含修改器求值后）：宽 4.472 × 深 3.982 × 高 7.900 units，即约 **1.118 × 0.996 × 1.975 m**；脚底 z=0。
* **51 个角色 mesh**（基础网格合计 98,961 顶点 / 100,614 面）、23 个材质数据块、18 个 SUBSURF / 3 个 REMESH / 3 个 SMOOTH 修改器保留未应用。
* 场景默认相机为 `CAM_Front`；渲染引擎 Cycles，画幅 840×1200，64 samples、自适应阈值 0.02、OIDN 降噪；Standard 视图变换、曝光 0、gamma 1。
* 全部材质为节点程序化材质：Principled BSDF + 低强度 Noise 驱动 Bump（微绒面）+ 低对比 Noise 色斑；**0 个图像纹理节点，0 张文件贴图**（见核验报告）。

集合结构（`FurryProfessor_ROOT` 为空物体根，以下 51 个 mesh 都直接挂在它下面）：

```
FurryProfessor                FurryProfessor_ROOT (Empty)
├─ 01_Body_Head        1      Body_Core_Head_Torso（单一连续头身，224层 × 112段）
├─ 02_Face            22      Nose_Sculpt / Nostril_L、R / UpperLip_Moustache /
│                              LowerLip / Mouth_Seam / Whisker_Dot_×4 /
│                              Eye_White、Iris、Pupil、Catchlight、LowerLid、
│                              UpperLidFold ×2侧
├─ 03_Fur_Markings     4      Marking_Face_Chest_Belly / Cheek_L、R / Belly_Oval
├─ 04_Arms_Feet        6      Arm_L、R_Mitten / Leg_L、R_Upper / Foot_L、R
├─ 05_Glasses         11      Rim、Hinge、Temple、Earpiece、InnerBoss ×2侧 + Bridge_Arch
└─ 06_Beret_Ears       7      Beret_Puffed_Crown / Button_Small / Button_Stem /
                               Ear_Outer_L、R / Ear_Inner_Pink_L、R

STUDIO_RenderRig              Studio_Floor / Contact_Shadow / 5×AREA 灯 / 4 台相机
```

建模方式（全部在 `build_model.py` 内，无外部模型、无导入资产）：

* **头身**：`BODY_TABLE` 的 (z, 半宽, 前 Y, 后 Y) 用 PCHIP 插值成连续梨形超椭圆截面。前表面直接塑出眼镜到腹部的鼓起面部体块，浅色标记是贴合该解析表面的真实网格薄壳，而不是图片或纹理。
* **鼻**：鼻梁 Z-loft + 鼻尖 + 左右鼻翼合并，经 Voxel Remesh 与 Smooth 成一整块，再叠两个深色鼻孔槽；鼻孔是独立暗色几何。
* **唇**：上唇两个斜置瓣 + 中央垫经 Voxel Remesh 融合成 `UpperLip_Moustache`；下唇是两块体素融合的厚唇（中间有浅凹），另有深色 `Mouth_Seam` 与 4 个凸起的胡须点。
* **眼**：超椭球眼白 + 球面压扁的暗棕虹膜/黑瞳/自发光高光点；下方大眼袋 + 上方眼睑折痕。没有照片眼贴图。
* **眼镜**：倾斜 23° 的圆框管（正视为圆，侧视保留椭圆投影）、拱形鼻梁桥、铰链、镜腿、耳端、内圈螺丝座；**无实体镜片**（见偏差 3）。
* **帽与耳**：参数化径向剖面的充气贝雷帽，带 3、5 次谐波轻微起伏与后倾；帽顶圆钮+短柄；双耳为带 5° 后倾和 ±30° 外张的椭球，前方叠粉色内耳。
* **四肢**：手臂为变半径截面扫掠管，以多边形材质索引在 t≈0.705 处分两色（上灰下炭）；腿为椭球；脚为 p=3.05 扁超椭球，2.5° 外八。
* **影棚**：白色发光地板 + 纯白相机射线世界；一盏主灯、四盏补/轮廓光；脚下另有一张透明渐变椭圆 **接触阴影卡片**（属于 `STUDIO_RenderRig`，不是角色）。

更细的尺寸表、配色和公式都在 `build_model.py` 顶部与各 `build_*` 函数里。

## 3. 相机、灯光与渲染

三台正交机位共用同一画幅与同一 `ortho_scale=9.02`；只有视角朝向不同，没有单独为某个视角改模型、改灯或改画幅。

| 相机 | 类型 | 位置 → 目标 | 说明 |
|---|---|---|---|
| `CAM_Front` | ORTHO | (0, −30, 5.39) → (0, 0, 3.74) | 3.15° 轻俯视，默认相机 |
| `CAM_Side_LeftProfile` | ORTHO | (30, −0.12, 5.39) → (0, −0.12, 3.74) | 同一俯角，角色面向画面左 |
| `CAM_Back` | ORTHO | (0, 30, 5.39) → (0, 0, 3.74) | 同一俯角 |
| `CAM_Beauty_ThreeQuarter` | PERSP | (11.6, −24.5, 7.8) → (0, −0.05, 3.95) | 额外 3/4 展示，不是三视图量测依据；lens 96 mm |

正交机位：`CAM_ELEV_TAN=0.055`（≈3.15°）、`ortho_scale=9.02`、840 × 1200、FOV 由正交比例决定。

灯光（`STUDIO_RenderRig`，同一套灯照三个正交视角）：

| 名称 | 类型 | 功率 W | 尺寸 |
|---|---|---:|---:|
| `KEY_Softbox_FrontLeft` | AREA disk | 920 | 5.5 |
| `FILL_Softbox_FrontRight` | AREA disk | 230 | 6.5 |
| `RIM_Softbox_Back` | AREA disk | 560 | 6.0 |
| `BACKFILL_Softbox_RearLeft` | AREA disk | 250 | 6.0 |
| `TOP_Softbox` | AREA disk | 170 | 7.0 |

World 的相机射线为纯白，照明射线为 `#e9eaee` × 0.42；地板有面向相机的 Emission Add 提亮，因此底面是近白棚拍背景。接触阴影来自半透明 Radial 渐变卡片与 Area Light 的软阴影叠加。

最终渲染参数：Cycles CPU，64 samples，adaptive threshold 0.02，OIDN denoise 开启，max_bounces 6；实际画幅 **840 × 1200**。输出为 RGB PNG（8-bit）。

## 4. 复现

在 Windows 上、从工作区根目录（即 `furry_professor` 的父目录）执行。下面路径是本机测试路径，可按自己的安装位置替换。脚本的 `--outdir` 若是相对路径，会相对**项目目录**（不是当前 shell 目录）解析。

```powershell
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
$py = 'C:\Users\11577\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'

# 1) 从空场景重建并覆盖保存 .blend（约 0.9 秒；确定性程序化建模）
& $blender -b --factory-startup --python 'furry_professor\scripts\build_model.py'

# 2) 从刚保存的 .blend 渲染最终四张图（本机约 67 秒）
& $blender -b 'furry_professor\furry_professor.blend' --python 'furry_professor\scripts\render_views.py' -- `
  --views front,side,back,beauty --resx 840 --resy 1200 --samples 64 `
  --prefix furry_professor --outdir renders --threshold 0.02

# 3) 生成两张排版图（需要 Pillow；使用自带 Python）
& $py 'furry_professor\scripts\make_deliverables.py'

# 4) 重新打开保存的工程并自动核验（必须在上一步之后，因有 2 项检查排版文件）
& $blender -b 'furry_professor\furry_professor.blend' --python `
  'furry_professor\scripts\verify_project.py'
```

单视重渲：把 `--views` 改成 `front`、`side`、`back` 或 `beauty`，注意同步改 `--prefix`。`render_views.py` 只改相机选择、输出尺寸和采样；几何、材质、灯光、白色影棚和三台正交机位都从打开的 `.blend` 里来。`build_model.py` 会覆盖 `furry_professor.blend`，再次运行后若改过参数，请按上面的顺序重渲并重跑核验。

最新一次本机日志：[diagnostics/build_final.log](diagnostics/build_final.log)、[diagnostics/render_final.log](diagnostics/render_final.log)、[diagnostics/verify_final.log](diagnostics/verify_final.log)。

## 5. 重新打开验证

`verify_project.py` 用后台 Blender 重新打开保存的 `.blend`，检查并写入 [verification_report.json](verification_report.json)：

* **36/36 PASS**；结果为 `PASS`。报告自带 Blender 版本、文件大小、SHA-256、时间戳和每条检查的 detail。
* 角色：51 个 mesh、全部有材质、全部父级为 `FurryProfessor_ROOT`、六个子集合计数之和 = 51。
* 台架：4 台相机存在，3 台正交相机均为 ORTHO 且 `ortho_scale` 完全一致（9.02），默认相机是 `CAM_Front`，三个正交机位分别位于 −Y/+X/+Y。
* 影棚：5 盏 AREA 灯；`Studio_World` 存在；CYCLES、denoise + adaptive、Standard、840×1200、64 samples。
* 材质：`TEX_IMAGE` 节点数 = 0；文件来源 `bpy.data.images` = 0；程序化 Noise 节点 = 12。
* 几何：求值后包围盒 (4.472, 3.982, 7.900) units，脚底 z=0，换算高度 1.975 m；18 SUBSURF、3 REMESH、3 SMOOTH 保留。
* 输出：四张最终单图存在且都是 840×1200；总览和对照排版 PNG 存在且非空。

本次最终 `.blend` 的 SHA-256：`0d69347cf0aa1ae1dabbb0782dbd88559dcb26602a3abb101522234cfe1bfbe4`。重新 build 后哈希变化属正常；核验报告会按当时文件重新计算。最终渲染的前视 PNG SHA-256 为 `8b53002b96d84df0d55a20376d07f4b784bf40e97eb0fd9944b6b727da7168bc`。

## 6. 假设与已知偏差

下面是关键的诚实声明，也是“还不能算一模一样”的具体原因：

1. **单张参考的视觉拟合不是一比一。** 参考只有一张三视图、且各视角本身互有画法矛盾。模型按正面轮廓为主、侧面轮廓与背面体块为辅来折中；没有真值 3D、没有多角度照片、没有可用的扫描或骨骼。因此可以从大外形/配色识别，但面部雕刻细节、毛绒微质感、轮廓逐像素对齐均达不到照片级或原画级。当前结果更接近“同一角色的较干净、风格化的三维转译”。
2. **参考内部的耳朵矛盾。** 侧视图两只耳朵明显一前一后分开，正/背视图却是对称耳。为在侧视得到类似的两耳分离，模型故意给两耳前后错位：−X 耳中心 y=0.15，+X 耳中心 y=0.68（按 ±30° 外张、±5° 后倾）。代价是 3/4 图里两耳不完全对称，正/背视图的耳根遮挡会与参考有微小出入。
3. **镜片被有意省略。** `05_Glasses` 里有完整的圆框、鼻桥、铰链、镜腿、耳端、螺钉座，但**没有实体透明镜片网格**（`MAT_Glasses_Clear_Lens` 只是遗留材质数据）。参考图中镜片的反光/高光未复现，换来的是瞳孔和眼白在正视图里不被半透明反光遮挡。若要加镜片，可自行加薄面并给高透射/低反射材质。
4. **毛绒材质是占位程序化材质。** 没有毛发粒子/曲线、没有 Alpha 毛卡片、没有 UV 贴图或法线贴图、没有真实绒毛层次；仅用 Principled BSDF 的粗糙度/Sheen + Noise 微凹凸 + 低对比 Noise 色斑。它还带一点手绘/毛毡的平滑感；参考里的密集毛流和颗粒比模型明显得多。颜色（暖灰、浅灰、炭灰、粉、鼻、唇等）是目测取色并打光校准，不是从参考提取的精确 PBR。
5. **帽子的折中。** 参考帽檐高度在正面与侧/背面不一致：按正面拟合会在侧/背面显得偏低。模型令帽檐随 Y 向后下斜（`beret_bottom(y)=6.35−0.085(y+1.55)`，帽顶也略后倾），是两视图的折中。帽子及帽顶圆钮比参考更圆润/略平，贝雷帽褶皱与呢料纹理未复现。
6. **面部与四肢是简化雕塑。** 鼻翼/鼻梁交界、上唇中央唇峰、下唇中沟都用体素融合后的光滑体近似，缺少参考里细微的皱褶、鼻孔内部结构、皮肤/毛发渐变和不对称小细节；眼袋和上眼睑比参考更“睁大/卡通”，眼神不完全一致；胡须只有 4 个凸起圆点（没有须毛）；没有牙齿、舌头等内部结构。手臂是扫掠管而非连续融合肩部，腋下有相交接缝；脚和腿是简化椭球，缺少参考里与躯干更连续的过渡和脚趾线。
7. **标记是几何壳而非贴图。** `03_Fur_Markings` 的四块标记网格贴着头身前表面，边界形状用点表拟合；能随模型几何一起渲染，但边界是硬边，不能像手绘毛边那样自然。正面中央浅色斑下缘在腹部略有小折线（点表最底端收窄造成），仅在高倍近看时可见。
8. **没有绑定/动画/UV/可打印实体。** 工程是渲染用静态模型，无 Armature、无动画、未做 UV 展开，也未把所有相交部件熔成单一水密网格，因此不建议直接 3D 打印。修改器仍保留可编辑，想要烘焙可自行 Apply。
9. **尺寸是推定值。** “100 参考像素 = 1 unit、1 unit = 0.25 m、总高 ≈1.98 m”只是让角色放进现实尺度的约定，不是参考给出的权威尺寸。`.blend` 里 `scale_note` 的约 1.96 m 与求值后的 1.975 m 是同一条目测约定。
10. **重渲的极小差异。** Cycles 降噪/采样在逐次运行可能有像素级噪声差异；文件哈希也可能随 Blender 版本和字体/系统而变。核验与对照的结论基于本次保存的工程与 PNG。

## 7. 可能继续提升的方向

若要更接近参考，优先做：有方向的短毛（几何毛发/发片）、更贴合参考的鼻唇造型与眼睑皱褶、为透明镜片加不受光干扰的假反射、用更细的帽檐卷边与衣料褶皱。这些都会显著增加面数/节点复杂度，本次没有纳入最终交付。

---

*环境：Windows · Blender 5.2.3 LTS（build `e13b728c6880`）· Cycles CPU · Pillow· 微软雅黑字体用于中文标签。*
