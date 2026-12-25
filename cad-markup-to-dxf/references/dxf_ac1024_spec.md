# AC1024 (AutoCAD 2010+) Template Splicing Notes

## When to Reuse a Template
Reusing the project's reference `.dxf` can preserve custom linetypes (`DGN Style 4`, `HIDDEN`), text styles (`Style-ENGINEERING`), `DIMSTYLE` tables (`TKD`), plot tables, and existing title blocks/frames without requiring `ezdxf` or external CAD libraries.

## Mandatory Structural Invariants

1. **Handle Allocation (`5` / `105`)**
   - Scan `TABLES`, `BLOCKS`, `ENTITIES`, `OBJECTS` for max hex handle.
   - Allocate all new handles monotonically above `max_handle`.
   - Update `HEADER` -> `(9, '$HANDSEED')` -> `(5, <next_free_hex>)`.
   - Note: `SORTENTSTABLE` in `OBJECTS` repeats entity handles under code `5` for draw-order; do not treat template `SORTENTSTABLE` entries as duplicates, and never collide new handles with existing ones.

2. **Native `DIMENSION` Trio**
   Every linear `DIMENSION` requires three synchronized parts:
   - `TABLES` -> `BLOCK_RECORD`: record with name `*D<n>`, owner `330 = <BLOCK_RECORD table handle>`, and incremented table header count (`70`).
   - `BLOCKS`: `BLOCK` `*D<n>` containing extension `LINE`s, dimension `LINE`, arrowhead `SOLID`s (`AcDbTrace`), `MTEXT` value, `Defpoints` `POINT`s, and `ENDBLK`.
   - `ENTITIES`: `DIMENSION` (`AcDbDimension` + `AcDbAlignedDimension` + `AcDbRotatedDimension`) referencing `(2, '*D<n>')`, `(3, '<DIMSTYLE>')`, and matching `DSTYLE` XDATA overrides.
   - Optional but clean: append each new `DIMENSION` handle (`330`) into the target `DIMSTYLE`'s `{ACAD_REACTORS}` block.

3. **Common Pitfalls**
   - **Linetype Scale (Code `48`)**: In meter-unit drawings, standard imperial/mm `HIDDEN` patterns (`0.375` cycle) look like solid lines unless code `48` is explicitly set (typically `0.05`).
   - **Open vs. Closed `LWPOLYLINE` (Code `70`)**:
     - `129` (`128 + 1`): closed polyline with plinegen enabled.
     - `128`: open polyline (used for C-brackets / stiffening flat edge profiles that butt against connection plates).
   - **Encoding & Line Endings**: Confirm the actual byte encoding before using the helper; modern DXF normally uses UTF-8, while legacy templates may use a regional code page. The bundled reader's GB18030 default is template-specific and replacement characters can hide a mismatch. Check non-ASCII text after export and reopen in CAD.


## 模板重建与原生 HATCH

- 读取真实的 BLOCK_RECORD 表和 *Model_Space / 对应 *Paper_Space 的句柄；不要把 A、9、5 或其他样例句柄当成固定值。每个新增对象的 owner 必须对应实际容器；保留未修改的布局、表、样式和对象。新句柄不低于旧 HANDSEED，并大于已有真实对象句柄及需保留的 draw-order 值；最终 HANDSEED 必须大于已分配句柄。
- 如果删除示例实体或重建模型空间，删除 SORTENTSTABLE 中对应的 331/5 配对，以及明确指向已删除对象的 reactor / dictionary 指针；不要批量删除所有 330。新增 LAYER/LTYPE/BLOCK_RECORD 按实际表定义与所有权生成。不用残缺的手写表和 OBJECTS 假冒现代 DXF，优先 CAD 原生输出或 ezdxf 生成完整结构。
- HATCH 组码 91 为环数、92 为路径标志，bit 2 表示 polyline、bit 4 表示 derived。Polyline 路径的 93 为顶点数（10/20 及可选 42）；edge 路径的 93 为边数，不能都按顶点数处理。97 为源边界对象数（样条边内部可能另有 97）。闭合多段线两顶点均 bulge=1 可合法表示圆。
- 70=0 为图案填充，70=1 为实体填充；71 是关联性。通过 75 填充样式、76 图案类型、52 角度、41 比例、77/78、每行 53/43/44/45/46/79/49 和 98 种子点正确生成。外环/孔的 92 标志按实际嵌套及样式定义，常见外环 3、孔 18；种子点置于真实填充区域。不要盲目复制渐变扩展字段或硬编码短线图案。
- **组码 47（pixel size）**：Autodesk 将它定义用于关联或 Flood 填充。自行构建明确边界、非关联、非 Flood 的多段线图案填充时不要生成 47；如用 ezdxf，必要时移除生成对象的 pixel_size 属性。它也是 ezdxf 文档列出的 AutoCAD 兼容故障线索。已有源图的合法关联/Flood 填充不可按此一律删除。
- 一次真实交付中，用户报告打不开的 5 个文件共检出 44 个上述可疑 HATCH，而同批 3 个对照文件未检出；8 个均可由 ezdxf 读取，且共有一处 AEC 字典引用警告。该差异是高度相关的线索，不代表 AutoCAD 实机已证实因果。对生成文件先运行 `python scripts/validate_dxf.py --generated <files>`；源图只读审查省略 --generated（可疑 47 为 WARN）。不要覆盖图纸，先在工作副本最小修复，打开同一 CAD 版本验证，再批量复验。
- 椭圆须检查实际长轴向量、轴比、参数与法向；仅在已证明为完整圆且不改变 OCS/几何时转 CIRCLE，不能看到轴比接近 1 就转。

参考：[Autodesk HATCH](https://help.autodesk.com/view/ACD/2026/ENU/?guid=GUID-C6C71CED-CE0F-4184-82A5-07AD6241F15B)、[Boundary Path Data](https://help.autodesk.com/view/ACD/2026/ENU/?guid=GUID-DC5215D6-E73F-4DFF-8BE9-01CA9610FAEE)、[Pattern Data](https://help.autodesk.com/view/ACD/2026/ENU/?guid=GUID-7C05C0EC-B0FB-4A86-A164-B9E5C6C03990)、[ezdxf HATCH](https://ezdxf.readthedocs.io/en/stable/dxfentities/hatch.html)。
