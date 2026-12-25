# CADdrawing-skills

把 PDF 批注、矢量图、扫描件和 CAD 模板做成**可编辑、可复核**的工程图。

- [技能入口](cad-markup-to-dxf/SKILL.md)：按输入类型选择流程。
- [重绘与验收](cad-markup-to-dxf/references/redraw-and-qa.md)：单位、字高、尺寸闭合、原生对象、实机验收。
- [矢量 PDF 导出 DXF 清理](cad-markup-to-dxf/references/pdf-dxf-cleanup.md)：测量坐标、模板布局、原生填充与裁剪。
- [DXF 结构与填充验证](cad-markup-to-dxf/references/dxf_ac1024_spec.md)：生成文件使用 `scripts/validate_dxf.py` 逐张检查（需要 ezdxf）。
- 随技能带有 DXF 模板与审查脚本；PDF 批注提取需要 `pypdf`，PNG 预览需要 `matplotlib`。不是所有模板都适用同一套样式和编码。

后续把真实验收发现沉淀到技能，不上传项目源图，不把某一张图的特例变成默认。交付模板、预览或脚本判定通过，不代表目标 AutoCAD 已实测。
