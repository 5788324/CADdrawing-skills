---
name: cad-markup-to-dxf
description: Convert engineering PDF markups, plans, details, scans, or reference DXF templates into editable AutoCAD drawings. Use for PDF-to-DXF redraws, targeted template additions, and checking dimensions, annotations, and plot scale before CAD delivery. Not for engineering design or structural verification.
---

# 工程图重绘与 DXF 交付

接到源图和要求后，先读 [工程重绘与验收](references/redraw-and-qa.md)。从本次图纸定单位、标高、比例和出图范围；尺寸有可靠证据时自行推进。默认写工作副本，最终交可编辑图、预览和短验收清单。

## 按源件选择路径

- **PDF 矢量批注 + 配套 DXF**：用 `scripts/inspect_pdf_markup.py` 读 PDF 批注及旋转页坐标；批注工具只读 /Annots，未列出的线和文字仍需从页面内容核对。再用 `scripts/inspect_dxf_template.py` 检查模板单位、DIMSTYLE、图层、图块、线型缩放和图框基点。闭合校验不过的尺寸链不要猜；其余明确部分继续。
- **无批注的矢量 PDF**：优先提取矢量路径和文字，配合页面预览消除坐标变换与裁剪误差。按图面语义重建原生对象，不把整张 PDF 转成参照或一堆碎线了事。
- **扫描图或截图**：以可靠控制尺寸定标，OCR 只作候选；难读内容定位标记，不能自行补编结构信息。

## 模板增补与检查

1. 能复用模板时直接继承图层、块、字体、标注样式和相对位置。增补前核查基点、单位、两方向尺寸闭合、图层和实际线型缩放；图签是否保留听当前要求。
2. `scripts/dxf_appender.py` 是随包带来的 AC1024 模板增补辅助器，部分默认样式来自标牌模板。先对照 [DXF 结构检查](references/dxf_ac1024_spec.md) 核实单位、编码和样式；不匹配时显式指定或选更适合当前模板的 CAD 导出方式。不要把辅助器当通用无损转换器。
3. 运行 `scripts/qa_render_dxf.py OUTPUT.dxf --out preview.png` 检查句柄、HANDSEED、块记录、所有者指针及预览。辅助器的文本重叠提示仅为近似，预览不是 AutoCAD 实测。用目标 CAD 重新打开复核尺寸、文字、线型和打印效果；做不到就明确记“未验”。
4. 只有做标牌背立面时，读 [标牌模板例](references/sign_face_detail_rules.md) 和 `scripts/example_cedd_sign_face.py`；其中图层、比例、尺寸和线型缩放不外推。

每次真实项目出现新失误：记下触发条件、怎么发现、如何复验；可通用的修订进 reference，只适用于本图的参数留在项目内。
