"""Reusable AC1024 lossless DXF appender with native DIMENSION + *D block support."""


def read_dxf_template(path, encoding='gb18030'):
    with open(path, 'r', encoding=encoding, errors='replace') as f:
        lines = [line.rstrip('\r\n') for line in f]
    pairs = [(int(lines[i].strip()), lines[i + 1]) for i in range(0, len(lines) - 1, 2)]

    sec_list = []
    i = 0
    while i < len(pairs):
        if pairs[i] == (0, 'SECTION') and i + 1 < len(pairs) and pairs[i + 1][0] == 2:
            name = pairs[i + 1][1].strip()
            j = i + 2
            while j < len(pairs) and pairs[j] != (0, 'ENDSEC'):
                j += 1
            sec_list.append((name, i + 2, j))
            i = j + 1
        else:
            i += 1

    sec_map = {name: pairs[s:e] for name, s, e in sec_list}

    max_h = 0
    for sec_name in ('TABLES', 'BLOCKS', 'ENTITIES', 'OBJECTS'):
        for c, v in sec_map.get(sec_name, []):
            if c in (5, 105):
                try:
                    max_h = max(max_h, int(v.strip(), 16))
                except ValueError:
                    pass

    max_d = 0
    bp = sec_map.get('BLOCKS', [])
    for idx, (c, v) in enumerate(bp):
        if c == 2 and v.strip().startswith('*D'):
            try:
                max_d = max(max_d, int(v.strip()[2:]))
            except ValueError:
                pass

    return sec_list, sec_map, max_h, max_d


class DxfAppender:
    """Builds native AC1024 DXF entities and matching *D anonymous dimension blocks."""

    def __init__(self, start_handle, start_dim_idx, dimstyle='TKD', textstyle='Style-ENGINEERING',
                 dim_scale_factor=1000.0, text_height=0.05, arrow_size=0.05):
        self.next_h = start_handle
        self.next_d = start_dim_idx
        self.dimstyle = dimstyle
        self.textstyle = textstyle
        self.dim_scale_factor = dim_scale_factor
        self.text_height = text_height
        self.arrow_size = arrow_size

        self.new_block_records = []
        self.new_blocks = []
        self.new_entities = []
        self.new_dim_handles = []
        self.added_br_count = 0
        self.text_boxes = []

    def h(self):
        val = f"{self.next_h:X}"
        self.next_h += 1
        return val

    def _record_text_box(self, tag, kind, x, y, text, height, attach=1, vertical=False):
        clean = (text.replace(r'\W0.800000x;', '').replace(r'\H0.050000;', '')
                 .replace(r'\C7;', '').replace('%%U', ''))
        w = len(clean) * height * 0.8 * 0.72
        h = height
        if vertical:
            w, h = h, w
        if attach == 5:
            x1, x2, y1, y2 = x - w / 2, x + w / 2, y - h / 2, y + h / 2
        elif attach == 1:
            x1, x2, y1, y2 = x, x + w, y - h, y
        else:
            x1, x2, y1, y2 = x, x + w, y, y + h
        self.text_boxes.append((tag, kind, clean, x1, y1, x2, y2))

    def check_text_overlaps(self):
        overlaps = []
        tb = self.text_boxes
        for i in range(len(tb)):
            t1, _, s1, ax1, ay1, ax2, ay2 = tb[i]
            for j in range(i + 1, len(tb)):
                t2, _, s2, bx1, by1, bx2, by2 = tb[j]
                if ax1 < bx2 and ax2 > bx1 and ay1 < by2 and ay2 > by1:
                    overlaps.append((t1, s1, t2, s2))
        return overlaps

    def add_lwpoly(self, pts, closed=True, layer='MIE170__', ltype='Continuous', color=7, lw=13, ltscale=None):
        flag70 = 129 if closed else 128
        p = [
            (0, 'LWPOLYLINE'), (5, self.h()), (330, 'A'),
            (100, 'AcDbEntity'), (8, layer), (6, ltype), (62, f"{color:6d}"),
        ]
        if ltscale is not None:
            p.append((48, f"{ltscale}"))
        p.extend([
            (370, f"{lw:6d}"),
            (100, 'AcDbPolyline'), (90, f"{len(pts):9d}"), (70, f"{flag70:6d}"), (43, '0.0'),
        ])
        for px, py in pts:
            p.append((10, f"{px:.8f}"))
            p.append((20, f"{py:.8f}"))
        self.new_entities.extend(p)

    def add_lwpoly_rect(self, x1, y1, x2, y2, layer='MIE170__', ltype='Continuous', color=7, lw=13, ltscale=None):
        self.add_lwpoly([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], closed=True,
                        layer=layer, ltype=ltype, color=color, lw=lw, ltscale=ltscale)

    def add_line(self, x1, y1, x2, y2, layer='MIE170__', ltype=None, color=7, lw=13, ltscale=None):
        p = [(0, 'LINE'), (5, self.h()), (330, 'A'), (100, 'AcDbEntity'), (8, layer)]
        if ltype is not None:   p.append((6, ltype))
        if color is not None:   p.append((62, f"{color:6d}"))
        if ltscale is not None: p.append((48, f"{ltscale}"))
        if lw is not None:      p.append((370, f"{lw:6d}"))
        p.extend([
            (100, 'AcDbLine'),
            (10, f"{x1:.8f}"), (20, f"{y1:.8f}"), (30, '0.0'),
            (11, f"{x2:.8f}"), (21, f"{y2:.8f}"), (31, '0.0'),
        ])
        self.new_entities.extend(p)

    def add_mtext(self, x, y, text, layer='MIE031__', height=None, width=0.0, attach=1, color=7, lw=13, tag=''):
        ht = height if height is not None else self.text_height
        p = [(0, 'MTEXT'), (5, self.h()), (330, 'A'), (100, 'AcDbEntity'), (8, layer), (6, 'Continuous')]
        if color is not None: p.append((62, f"{color:6d}"))
        if lw is not None:    p.append((370, f"{lw:6d}"))
        p.extend([
            (100, 'AcDbMText'),
            (10, f"{x:.8f}"), (20, f"{y:.8f}"), (30, '0.0'),
            (40, f"{ht:.6f}"), (41, f"{width:.6f}"), (46, '0.0'),
            (71, f"{attach:6d}"), (72, '     1'),
            (1, text), (7, self.textstyle), (73, '     2'), (44, '0.9'),
        ])
        self.new_entities.extend(p)
        if tag:
            self._record_text_box(tag, 'MTEXT', x, y, text, ht, attach=attach)

    def add_text(self, x, y, text, layer='MIE040_5', height=0.1, width_factor=0.8, color=7, lw=0, tag=''):
        p = [
            (0, 'TEXT'), (5, self.h()), (330, 'A'),
            (100, 'AcDbEntity'), (8, layer), (62, f"{color:6d}"), (370, f"{lw:6d}"),
            (100, 'AcDbText'),
            (10, f"{x:.8f}"), (20, f"{y:.8f}"), (30, '0.0'),
            (40, f"{height:.6f}"), (1, text), (50, '0.0'),
            (41, f"{width_factor:.6f}"), (7, self.textstyle),
            (100, 'AcDbText'),
        ]
        self.new_entities.extend(p)
        if tag:
            self._record_text_box(tag, 'TEXT', x, y, text, height, attach=0)

    def add_leader(self, pts, layer='MIE031__', arrow=1, hook_dir=1.0):
        p = [
            (0, 'LEADER'), (5, self.h()), (330, 'A'),
            (100, 'AcDbEntity'), (8, layer), (6, 'Continuous'), (370, '     0'),
            (100, 'AcDbLeader'), (3, self.dimstyle),
            (71, f"{arrow:6d}"), (74, '     0'), (76, f"{len(pts):6d}"),
        ]
        for px, py in pts:
            p.extend([(10, f"{px:.8f}"), (20, f"{py:.8f}"), (30, '0.0')])
        p.extend([
            (211, f"{hook_dir:.6f}"), (221, '0.0'), (231, '0.0'),
            (1001, 'ACAD'), (1000, 'DSTYLE'), (1002, '{'),
            (1070, '   140'), (1040, f"{self.text_height}"),
            (1070, '   340'), (1005, '7'),
            (1070, '    77'), (1070, '     1'),
            (1070, '   147'), (1040, f"{self.text_height / 2}"),
            (1070, '    41'), (1040, f"{self.arrow_size}"),
            (1002, '}'),
        ])
        self.new_entities.extend(p)

    def add_linear_dim(self, x1, y1, x2, y2, dim_pos, orient='H', layer='MIE031__',
                       text_offset=0.0, text_perp_offset=0.0, tag=''):
        bname = f"*D{self.next_d}"
        self.next_d += 1
        br_h, blk_h, end_h, dim_h = self.h(), self.h(), self.h(), self.h()
        self.new_dim_handles.append(dim_h)
        self.added_br_count += 1

        self.new_block_records.extend([
            (0, 'BLOCK_RECORD'), (5, br_h), (330, '9'),
            (100, 'AcDbSymbolTableRecord'), (100, 'AcDbBlockTableRecord'),
            (2, bname), (340, '0'), (70, '     0'), (280, '     1'), (281, '     0'),
        ])

        asz = self.arrow_size
        ahw = asz / 6.0
        exo = asz / 2.0
        exe = asz / 2.0
        txt_h = self.text_height
        dimgap = txt_h / 2.0
        blk_ents = []

        def blk_line(ax, ay, bx, by, col=None, lw=0):
            e = [(0, 'LINE'), (5, self.h()), (330, br_h), (100, 'AcDbEntity'), (8, layer), (6, 'Continuous')]
            if col is not None:
                e.append((62, f"{col:6d}"))
            e.extend([
                (370, f"{lw:6d}"), (100, 'AcDbLine'),
                (10, f"{ax:.8f}"), (20, f"{ay:.8f}"), (30, '0.0'),
                (11, f"{bx:.8f}"), (21, f"{by:.8f}"), (31, '0.0'),
            ])
            blk_ents.extend(e)

        def blk_solid(p0, p1, p2):
            blk_ents.extend([
                (0, 'SOLID'), (5, self.h()), (330, br_h),
                (100, 'AcDbEntity'), (8, layer), (6, 'Continuous'), (62, '     0'), (370, '     0'),
                (100, 'AcDbTrace'),
                (10, f"{p0[0]:.8f}"), (20, f"{p0[1]:.8f}"), (30, '0.0'),
                (11, f"{p1[0]:.8f}"), (21, f"{p1[1]:.8f}"), (31, '0.0'),
                (12, f"{p2[0]:.8f}"), (22, f"{p2[1]:.8f}"), (32, '0.0'),
                (13, f"{p2[0]:.8f}"), (23, f"{p2[1]:.8f}"), (33, '0.0'),
            ])

        def blk_point(px, py):
            blk_ents.extend([
                (0, 'POINT'), (5, self.h()), (330, br_h),
                (100, 'AcDbEntity'), (8, 'Defpoints'), (6, 'Continuous'), (62, '     0'), (370, '     0'),
                (100, 'AcDbPoint'), (10, f"{px:.8f}"), (20, f"{py:.8f}"), (30, '0.0'),
            ])

        if orient == 'H':
            if x1 > x2:
                x1, y1, x2, y2 = x2, y2, x1, y1
            meas = abs(x2 - x1)
            disp = int(round(meas * self.dim_scale_factor))
            dim_x, dim_y = x2, dim_pos
            txt_x = (x1 + x2) / 2.0 + text_offset
            txt_y = dim_pos + dimgap + txt_h / 2.0 + text_perp_offset
            angle = 0.0

            s1 = 1.0 if dim_pos >= y1 else -1.0
            s2 = 1.0 if dim_pos >= y2 else -1.0
            blk_line(x1, y1 + s1 * exo, x1, dim_pos + s1 * exe)
            blk_line(x2, y2 + s2 * exo, x2, dim_pos + s2 * exe)

            if meas >= 2.8 * asz:
                blk_line(x1 + asz, dim_pos, x2 - asz, dim_pos, col=0, lw=-2)
                blk_solid((x1 + asz, dim_pos + ahw), (x1 + asz, dim_pos - ahw), (x1, dim_pos))
                blk_solid((x2 - asz, dim_pos + ahw), (x2 - asz, dim_pos - ahw), (x2, dim_pos))
            else:
                blk_line(x1, dim_pos, x2, dim_pos, col=0, lw=-2)
                blk_line(x1 - 2 * asz, dim_pos, x1 - asz, dim_pos, col=0, lw=-2)
                blk_line(x2 + asz, dim_pos, x2 + 2 * asz, dim_pos, col=0, lw=-2)
                blk_solid((x1 - asz, dim_pos + ahw), (x1 - asz, dim_pos - ahw), (x1, dim_pos))
                blk_solid((x2 + asz, dim_pos + ahw), (x2 + asz, dim_pos - ahw), (x2, dim_pos))

            blk_ents.extend([
                (0, 'MTEXT'), (5, self.h()), (330, br_h),
                (100, 'AcDbEntity'), (8, layer), (6, 'Continuous'), (370, '     0'),
                (100, 'AcDbMText'),
                (10, f"{txt_x:.8f}"), (20, f"{txt_y:.8f}"), (30, '0.0'),
                (40, f"{txt_h:.6f}"), (41, '0.0'), (46, '0.0'),
                (71, '     5'), (72, '     1'),
                (1, fr"\W0.800000x;{disp}"), (7, self.textstyle), (73, '     1'), (44, '1.0'),
            ])
            if tag:
                self._record_text_box(tag, 'DIM_H', txt_x, txt_y, str(disp), txt_h, attach=5, vertical=False)
        else:
            if y1 > y2:
                x1, y1, x2, y2 = x2, y2, x1, y1
            meas = abs(y2 - y1)
            disp = int(round(meas * self.dim_scale_factor))
            dim_x, dim_y = dim_pos, y1
            txt_x = dim_pos - (dimgap + txt_h / 2.0) + text_perp_offset
            txt_y = (y1 + y2) / 2.0 + text_offset
            angle = 90.0

            s1 = 1.0 if dim_pos >= x1 else -1.0
            s2 = 1.0 if dim_pos >= x2 else -1.0
            blk_line(x1 + s1 * exo, y1, dim_pos + s1 * exe, y1)
            blk_line(x2 + s2 * exo, y2, dim_pos + s2 * exe, y2)

            if meas >= 2.8 * asz:
                blk_line(dim_pos, y1 + asz, dim_pos, y2 - asz, col=0, lw=-2)
                blk_solid((dim_pos - ahw, y1 + asz), (dim_pos + ahw, y1 + asz), (dim_pos, y1))
                blk_solid((dim_pos - ahw, y2 - asz), (dim_pos + ahw, y2 - asz), (dim_pos, y2))
            else:
                blk_line(dim_pos, y1, dim_pos, y2, col=0, lw=-2)
                blk_line(dim_pos, y1 - 2 * asz, dim_pos, y1 - asz, col=0, lw=-2)
                blk_line(dim_pos, y2 + asz, dim_pos, y2 + 2 * asz, col=0, lw=-2)
                blk_solid((dim_pos - ahw, y1 - asz), (dim_pos + ahw, y1 - asz), (dim_pos, y1))
                blk_solid((dim_pos - ahw, y2 + asz), (dim_pos + ahw, y2 + asz), (dim_pos, y2))

            blk_ents.extend([
                (0, 'MTEXT'), (5, self.h()), (330, br_h),
                (100, 'AcDbEntity'), (8, layer), (6, 'Continuous'), (370, '     0'),
                (100, 'AcDbMText'),
                (10, f"{txt_x:.8f}"), (20, f"{txt_y:.8f}"), (30, '0.0'),
                (40, f"{txt_h:.6f}"), (41, '0.0'), (46, '0.0'),
                (71, '     5'), (72, '     1'),
                (1, fr"\W0.800000x;{disp}"), (7, self.textstyle),
                (11, '0.0'), (21, '1.0'), (31, '0.0'), (73, '     1'), (44, '1.0'),
            ])
            if tag:
                self._record_text_box(tag, 'DIM_V', txt_x, txt_y, str(disp), txt_h, attach=5, vertical=True)

        blk_point(x1, y1)
        blk_point(x2, y2)
        blk_point(dim_x, dim_y)

        self.new_blocks.extend([
            (0, 'BLOCK'), (5, blk_h), (330, br_h),
            (100, 'AcDbEntity'), (8, '0'), (62, '     7'), (48, '0.05'), (370, '     0'),
            (100, 'AcDbBlockBegin'), (2, bname), (70, '     1'),
            (10, '0.0'), (20, '0.0'), (30, '0.0'), (3, bname), (1, ''),
        ] + blk_ents + [
            (0, 'ENDBLK'), (5, end_h), (330, br_h),
            (100, 'AcDbEntity'), (8, '0'), (62, '     7'), (48, '0.05'), (370, '     0'),
            (100, 'AcDbBlockEnd'),
        ])

        self.new_entities.extend([
            (0, 'DIMENSION'), (5, dim_h), (330, 'A'),
            (100, 'AcDbEntity'), (8, layer), (6, 'Continuous'), (370, '     0'),
            (100, 'AcDbDimension'), (280, '     0'), (2, bname),
            (10, f"{dim_x:.8f}"), (20, f"{dim_y:.8f}"), (30, '0.0'),
            (11, f"{txt_x:.8f}"), (21, f"{txt_y:.8f}"), (31, '0.0'),
            (70, '   160'), (1, r'\W0.800000x;<>'), (71, '     5'),
            (42, f"{meas * self.dim_scale_factor:.6f}"),
            (73, '     0'), (74, '     0'), (75, '     0'), (3, self.dimstyle),
            (100, 'AcDbAlignedDimension'),
            (13, f"{x1:.8f}"), (23, f"{y1:.8f}"), (33, '0.0'),
            (14, f"{x2:.8f}"), (24, f"{y2:.8f}"), (34, '0.0'),
            (50, f"{angle:.6f}"),
            (100, 'AcDbRotatedDimension'),
            (1001, 'ACAD'), (1000, 'DSTYLE'), (1002, '{'),
            (1070, '    41'), (1040, f"{asz}"),
            (1070, '    42'), (1040, f"{exo}"),
            (1070, '    44'), (1040, f"{exe}"),
            (1070, '   140'), (1040, f"{txt_h}"),
            (1070, '   146'), (1040, '1.0'),
            (1070, '   147'), (1040, f"{dimgap}"),
            (1070, '   176'), (1070, '     0'),
            (1070, '   177'), (1070, '   256'),
            (1070, '   178'), (1070, '   256'),
            (1070, '   371'), (1070, '    -2'),
            (1070, '   372'), (1070, '     0'),
            (1002, '}'),
        ])


def splice_and_save_dxf(sec_list, sec_map, app, out_path, encoding='gb18030'):
    new_header = list(sec_map['HEADER'])
    handseed = f"{app.next_h + 16:X}"
    for idx in range(len(new_header) - 1):
        if new_header[idx] == (9, '$HANDSEED'):
            new_header[idx + 1] = (5, handseed)
            break

    t_pairs = sec_map['TABLES']
    existing_br = 0
    in_br = False
    for idx, (c, v) in enumerate(t_pairs):
        if c == 0 and v.strip() == 'TABLE' and idx + 1 < len(t_pairs) and t_pairs[idx + 1] == (2, 'BLOCK_RECORD'):
            in_br = True
        elif in_br and c == 0 and v.strip() == 'BLOCK_RECORD':
            existing_br += 1
        elif in_br and c == 0 and v.strip() == 'ENDTAB':
            in_br = False

    new_tables = []
    i = 0
    in_br_table = False
    in_dimstyle = False
    reactors_done = False
    while i < len(t_pairs):
        c, v = t_pairs[i]
        if c == 0 and v.strip() == 'TABLE' and i + 1 < len(t_pairs) and t_pairs[i + 1] == (2, 'BLOCK_RECORD'):
            in_br_table = True
        if in_br_table and c == 70 and i > 0 and t_pairs[i - 1] == (100, 'AcDbSymbolTable'):
            new_tables.append((70, f"{existing_br + app.added_br_count:6d}"))
            i += 1
            continue
        if in_br_table and c == 0 and v.strip() == 'ENDTAB':
            new_tables.extend(app.new_block_records)
            in_br_table = False

        if c == 0 and v.strip() == 'DIMSTYLE':
            for k in range(i + 1, min(i + 80, len(t_pairs))):
                if t_pairs[k][0] == 0:
                    break
                if t_pairs[k][0] == 2 and t_pairs[k][1].strip() == app.dimstyle:
                    in_dimstyle = True
                    break
        if in_dimstyle and not reactors_done and c == 102 and v.strip() == '}':
            for dh in app.new_dim_handles:
                new_tables.append((330, dh))
            reactors_done = True
            in_dimstyle = False

        new_tables.append((c, v))
        i += 1

    new_blocks = list(sec_map['BLOCKS']) + app.new_blocks
    new_entities = list(sec_map['ENTITIES']) + app.new_entities

    out_pairs = []
    for name, _, _ in sec_list:
        out_pairs.append((0, 'SECTION'))
        out_pairs.append((2, name))
        if name == 'HEADER':
            out_pairs.extend(new_header)
        elif name == 'TABLES':
            out_pairs.extend(new_tables)
        elif name == 'BLOCKS':
            out_pairs.extend(new_blocks)
        elif name == 'ENTITIES':
            out_pairs.extend(new_entities)
        else:
            out_pairs.extend(sec_map[name])
        out_pairs.append((0, 'ENDSEC'))
    out_pairs.append((0, 'EOF'))

    with open(out_path, 'w', encoding=encoding, newline='\r\n') as f:
        for c, v in out_pairs:
            f.write(f"{c:3d}\n{v}\n")
    return handseed
