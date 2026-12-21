# Sign Face Rear Elevation Drafting Rules (CEDD T4 Reference)

## Coordinate & Unit System
- **Model Space Units**: Meters (`1.0` drawing unit = `1000 mm`).
- **Dimension Style**: `TKD` (`DIMLFAC = 1000.0`, integer display, text height `0.05`, arrow size `0.05`, extension offset/extend `0.025`, width factor `\W0.800000x;`).
- **Title & Scale**:
  - Title (`MIE040_5`, `TEXT`, height `0.10`, width factor `0.8`, underlined `%%U`): `%%UREAR ELEVATION OF <NAME> SIGN FACE`
  - Scale (`MIE040_2`, `MTEXT`, height `0.05`): `\W0.800000x;\C7;SCALE 1 : 20`

## Layer Mapping
| Layer | Entities | Key Properties |
| :--- | :--- | :--- |
| `MIE170__` | Sign face outline, sign posts, panel joints, `60x10` vertical flats, `38x50` plates | `Continuous` (outline/posts/flats), `DGN Style 4` (panel joints), color `7`, lw `13` |
| `MIE890__` | Horizontal `70x10` & `90x10` stiffening flats | `ByLayer` outside posts, `HIDDEN` behind posts, **ltscale `48 = 0.05`** |
| `MIE031__` | `DIMENSION`, `LEADER`, callout `MTEXT` | `Continuous`, text height `0.05`, `Style-ENGINEERING` |
| `MIE010__` | Sheet layout frames | Existing reference frames (do not modify) |

## Geometric Rules (All Values in mm)
1. **Sign Posts (`203x133x25kg/m UB`)**:
   - Drawn width: `90 mm` (`±45 mm` about post centerline).
   - Vertical inset: `50 mm` from bottom edge and `50 mm` from top edge of covered panel(s).
2. **Horizontal Stiffening Flats (`MIE890__`)**:
   - Horizontal inset: `75 mm` from left and right edges of each panel module.
   - Edge `70x10` flats: `75 mm` dimension is measured from panel outer edge to flat **outer edge** (flat occupies `[75, 145]` at bottom and `[H-145, H-75]` at top).
   - Intermediate `90x10` flats: vertical dimensions are measured to flat **centerline** (flat occupies `[yc-45, yc+45]`).
   - Post intersection: split horizontal flat lines across `[post_x - 45, post_x + 45]` into `HIDDEN` segments with `ltscale = 0.05`.
3. **Vertical Panel Joints & `60x10` Flats (`MIE170__`)**:
   - Open butt joint centerline: `LINE` with `DGN Style 4` spanning full panel height.
   - Between every adjacent pair of horizontal flats (`y_low_top` to `y_high_bot`):
     - Two `38x50` connection plates (`50x38x8 THK PLATE`): closed `LWPOLYLINE` (`flag70=129`), `x in [jx-19, jx+19]`, centered vertically on `y_low_top` and `y_high_bot` (`±25 mm`).
     - Two `60x10` flat side brackets: **open `LWPOLYLINE` (`flag70=128`)** with `3 mm` clearance from horizontal flats (`y in [y_low_top+3, y_high_bot-3]`):
       - Left C-bracket: `(jx-19, y_top) -> (jx-30, y_top) -> (jx-30, y_bot) -> (jx-19, y_bot)`
       - Right C-bracket: `(jx+19, y_top) -> (jx+30, y_top) -> (jx+30, y_bot) -> (jx+19, y_bot)`
4. **Multi-Panel Gaps**:
   - Standard gap between split upper/lower or left/right sign faces: `25 mm` (`75 | 25 | 75` to adjacent stiffening flat outer edges).
