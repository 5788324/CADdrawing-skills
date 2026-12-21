#!/usr/bin/env python3
"""Audit AC1024 DXF integrity and optionally render a dark-mode CAD preview PNG."""
import argparse
import re
import matplotlib.pyplot as plt


def load_sections(path, encoding='gb18030'):
    with open(path, 'r', encoding=encoding, errors='replace') as f:
        lines = [line.rstrip('\r\n') for line in f]
    assert len(lines) % 2 == 0, f"Odd line count: {len(lines)}"
    pairs = [(int(lines[i].strip()), lines[i + 1]) for i in range(0, len(lines), 2)]
    assert pairs[-1] == (0, 'EOF'), "Missing EOF!"
    secs = {}
    i = 0
    while i < len(pairs):
        if pairs[i] == (0, 'SECTION'):
            name = pairs[i + 1][1].strip()
            j = i + 2
            while pairs[j] != (0, 'ENDSEC'):
                j += 1
            secs[name] = pairs[i + 2:j]
            i = j + 1
        else:
            i += 1
    return secs


def audit_dxf(secs):
    handseed = None
    hp = secs['HEADER']
    for idx, (c, v) in enumerate(hp):
        if c == 9 and v.strip() == '$HANDSEED':
            handseed = int(hp[idx + 1][1].strip(), 16)
            break

    all_handles = set()
    max_h = 0
    for sec in ('TABLES', 'BLOCKS', 'ENTITIES', 'OBJECTS'):
        for c, v in secs.get(sec, []):
            if c in (5, 105):
                hv = v.strip().upper()
                all_handles.add(hv)
                max_h = max(max_h, int(hv, 16))
    all_handles.add('0')

    missing_owners = []
    for sec in ('TABLES', 'BLOCKS', 'ENTITIES', 'OBJECTS'):
        for c, v in secs.get(sec, []):
            if c == 330 and v.strip().upper() not in all_handles:
                missing_owners.append((sec, v.strip()))

    tp = secs['TABLES']
    br_names, br_header_cnt = set(), None
    in_br = False
    for idx, (c, v) in enumerate(tp):
        if c == 0 and v.strip() == 'TABLE' and idx + 1 < len(tp) and tp[idx + 1] == (2, 'BLOCK_RECORD'):
            in_br = True
        elif in_br and c == 70 and idx > 0 and tp[idx - 1] == (100, 'AcDbSymbolTable'):
            br_header_cnt = int(v.strip())
        elif in_br and c == 0 and v.strip() == 'BLOCK_RECORD':
            for k in range(idx + 1, min(idx + 15, len(tp))):
                if tp[k][0] == 2:
                    br_names.add(tp[k][1].strip())
                    break
        elif in_br and c == 0 and v.strip() == 'ENDTAB':
            in_br = False

    bp = secs['BLOCKS']
    blk_names = set()
    for idx, (c, v) in enumerate(bp):
        if c == 0 and v.strip() == 'BLOCK':
            for k in range(idx + 1, min(idx + 15, len(bp))):
                if bp[k][0] == 2:
                    blk_names.add(bp[k][1].strip())
                    break

    ep = secs['ENTITIES']
    dim_blks = []
    for idx, (c, v) in enumerate(ep):
        if c == 0 and v.strip() == 'DIMENSION':
            for k in range(idx + 1, min(idx + 25, len(ep))):
                if ep[k][0] == 2:
                    dim_blks.append(ep[k][1].strip())
                    break

    missing_br = [b for b in dim_blks if b not in br_names]
    missing_blk = [b for b in dim_blks if b not in blk_names]

    print(f"Audit: max_handle={max_h:X}, $HANDSEED={handseed:X} (valid={handseed > max_h})")
    print(f"  Missing 330 owners: {len(missing_owners)}")
    print(f"  BLOCK_RECORD header={br_header_cnt}, actual={len(br_names)}")
    print(f"  DIMENSIONs={len(dim_blks)}, missing BLOCK_RECORD={len(missing_br)}, missing BLOCK={len(missing_blk)}")
    assert handseed > max_h and not missing_owners and not missing_br and not missing_blk, "DXF audit failed!"
    print("  STATUS: PASS")


def render_preview(secs, out_png, xlim=None, ylim=None):
    def parse_ents(sp):
        ents, cur = [], None
        for c, v in sp:
            if c == 0:
                if cur:
                    ents.append(cur)
                cur = {'type': v.strip(), 'pairs': []}
            elif cur:
                cur['pairs'].append((c, v))
        if cur:
            ents.append(cur)
        return ents

    ents = parse_ents(secs['ENTITIES'])
    blocks, cur_b, cur_e = {}, None, None
    for c, v in secs['BLOCKS']:
        if c == 0 and v.strip() == 'BLOCK':
            cur_b, cur_e = {'name': None, 'ents': []}, None
        elif c == 0 and v.strip() == 'ENDBLK':
            if cur_e and cur_b:
                cur_b['ents'].append(cur_e)
            if cur_b and cur_b['name']:
                blocks[cur_b['name']] = cur_b['ents']
            cur_b, cur_e = None, None
        elif cur_b is not None:
            if cur_e is None:
                if c == 2:
                    cur_b['name'] = v.strip()
                elif c == 0:
                    cur_e = {'type': v.strip(), 'pairs': []}
            else:
                if c == 0:
                    cur_b['ents'].append(cur_e)
                    cur_e = {'type': v.strip(), 'pairs': []}
                else:
                    cur_e['pairs'].append((c, v))

    def clean(s):
        return re.sub(r'\\[A-Za-z][^;]*;', '', s).replace('%%U', '')

    fig, ax = plt.subplots(figsize=(18, 8), facecolor='#111111')
    ax.set_facecolor('#111111')

    def draw(elist):
        for e in elist:
            t, ps = e['type'], e['pairs']
            layer = next((v.strip() for c, v in ps if c == 8), '')
            lt = next((v.strip() for c, v in ps if c == 6), 'Continuous')
            if t == 'LINE':
                d = {c: float(v) for c, v in ps if c in (10, 20, 11, 21)}
                ls = '--' if lt == 'HIDDEN' else ('-.' if 'Style 4' in lt else '-')
                col = '#00d4ff' if layer == 'MIE890__' else ('#999999' if layer == 'MIE031__' else '#ffffff')
                ax.plot([d[10], d[11]], [d[20], d[21]], color=col, linestyle=ls, linewidth=0.6)
            elif t == 'LWPOLYLINE':
                xs, ys, cx, f70 = [], [], None, 0
                for c, v in ps:
                    if c == 70:
                        f70 = int(v.strip())
                    elif c == 10:
                        cx = float(v)
                    elif c == 20 and cx is not None:
                        xs.append(cx)
                        ys.append(float(v))
                        cx = None
                if xs:
                    if f70 & 1:
                        xs.append(xs[0])
                        ys.append(ys[0])
                    col = '#444444' if layer == 'MIE010__' else ('#00d4ff' if layer == 'MIE890__' else '#ffffff')
                    ax.plot(xs, ys, color=col, linestyle='--' if lt == 'HIDDEN' else '-', linewidth=0.6)
            elif t == 'LEADER':
                xs, ys, cx = [], [], None
                for c, v in ps:
                    if c == 10:
                        cx = float(v)
                    elif c == 20 and cx is not None:
                        xs.append(cx)
                        ys.append(float(v))
                        cx = None
                if xs:
                    ax.plot(xs, ys, color='#ffd166', linewidth=0.5)
            elif t == 'DIMENSION':
                bname = next((v.strip() for c, v in ps if c == 2), '')
                if bname in blocks:
                    draw(blocks[bname])
            elif t in ('MTEXT', 'TEXT'):
                x = next((float(v) for c, v in ps if c == 10), 0.0)
                y = next((float(v) for c, v in ps if c == 20), 0.0)
                txt = clean(''.join(v for c, v in ps if c in (1, 3)))
                dy = next((float(v) for c, v in ps if c == 21), 0.0)
                dx = next((float(v) for c, v in ps if c == 11), 1.0)
                rot = 90 if (t == 'MTEXT' and abs(dy) > abs(dx)) else 0
                ax.text(x, y, txt, color='#90ee90', fontsize=4, rotation=rot, ha='center', va='center')

    draw(ents)
    if xlim:
        ax.set_xlim(*xlim)
    if ylim:
        ax.set_ylim(*ylim)
    ax.set_aspect('equal')
    plt.tight_layout()
    plt.savefig(out_png, dpi=180, facecolor='#111111')
    plt.close(fig)
    print(f"Saved preview: {out_png}")


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('dxf', help='Path to DXF file')
    ap.add_argument('--out', help='Optional PNG preview output path')
    ap.add_argument('--encoding', default='gb18030')
    args = ap.parse_args()
    secs = load_sections(args.dxf, args.encoding)
    audit_dxf(secs)
    if args.out:
        render_preview(secs, args.out)
