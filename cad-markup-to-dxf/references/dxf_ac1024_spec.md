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
