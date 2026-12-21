#!/usr/bin/env python3
"""Reverse-engineer layers, units, DIMSTYLE, code 48 ltscale, code 70 flags, and frames from a reference DXF."""
import argparse
from collections import Counter


def load_sections(dxf_path, encoding='gb18030'):
    with open(dxf_path, 'r', encoding=encoding, errors='replace') as f:
        lines = [line.rstrip('\r\n') for line in f]
    pairs = [(int(lines[i].strip()), lines[i + 1]) for i in range(0, len(lines) - 1, 2)]
    secs = {}
    i = 0
    while i < len(pairs):
        if pairs[i] == (0, 'SECTION') and i + 1 < len(pairs) and pairs[i + 1][0] == 2:
            name = pairs[i + 1][1].strip()
            j = i + 2
            while j < len(pairs) and pairs[j] != (0, 'ENDSEC'):
                j += 1
            secs[name] = pairs[i + 2:j]
            i = j + 1
        else:
            i += 1
    return secs


def parse_records(sec_pairs):
    recs, cur = [], None
    for c, v in sec_pairs:
        if c == 0:
            if cur:
                recs.append(cur)
            cur = {'type': v.strip(), 'pairs': []}
        elif cur is not None:
            cur['pairs'].append((c, v))
    if cur:
        recs.append(cur)
    return recs


def inspect_dxf(dxf_path, encoding='gb18030'):
    secs = load_sections(dxf_path, encoding)
    print("Sections:", list(secs.keys()))

    # Header summary
    header_keys = {'$ACADVER', '$DWGCODEPAGE', '$INSUNITS', '$LTSCALE', '$DIMSTYLE', '$HANDSEED'}
    hp = secs.get('HEADER', [])
    for idx, (c, v) in enumerate(hp):
        if c == 9 and v.strip() in header_keys and idx + 1 < len(hp):
            print(f"  HEADER {v.strip()}: {hp[idx + 1][1].strip()}")

    # Entities summary
    ents = parse_records(secs.get('ENTITIES', []))
    print(f"\nTotal ENTITIES: {len(ents)}")
    print("  Types:", dict(Counter(e['type'] for e in ents)))
    print("  Layers:", dict(Counter(next((v.strip() for c, v in e['pairs'] if c == 8), '') for e in ents)))

    # Code 48 (ltscale) & Code 70 (LWPOLYLINE flags)
    lt_summary = Counter()
    flag_summary = Counter()
    for e in ents:
        layer = next((v.strip() for c, v in e['pairs'] if c == 8), '')
        lt = next((v.strip() for c, v in e['pairs'] if c == 6), 'ByLayer')
        c48 = next((v.strip() for c, v in e['pairs'] if c == 48), 'None')
        lt_summary[(e['type'], layer, lt, c48)] += 1
        if e['type'] == 'LWPOLYLINE':
            f70 = next((v.strip() for c, v in e['pairs'] if c == 70), '0')
            flag_summary[(layer, f70)] += 1

    print("\nLinetype & Code 48 (ltscale) breakdown:")
    for k, cnt in sorted(lt_summary.items()):
        print(f"  {k}: {cnt}")

    print("\nLWPOLYLINE Code 70 flags (129=closed, 128=open):")
    for k, cnt in sorted(flag_summary.items()):
        print(f"  {k}: {cnt}")

    # DIMSTYLE summary
    tables = parse_records(secs.get('TABLES', []))
    print("\nDIMSTYLEs:")
    for t in tables:
        if t['type'] == 'DIMSTYLE':
            d = {c: v.strip() for c, v in t['pairs']}
            print(f"  {d.get(2)}: txt={d.get(140)}, asz={d.get(41)}, dimlfac(144)={d.get(144)}, dec(271)={d.get(271)}")

    # Layer bounding boxes
    print("\nLayer Bounding Boxes:")
    lbox = {}
    for e in ents:
        layer = next((v.strip() for c, v in e['pairs'] if c == 8), '')
        xs = [float(v) for c, v in e['pairs'] if c in (10, 11, 13, 14)]
        ys = [float(v) for c, v in e['pairs'] if c in (20, 21, 23, 24)]
        if xs and ys:
            b = lbox.setdefault(layer, [min(xs), max(xs), min(ys), max(ys)])
            b[0], b[1] = min(b[0], min(xs)), max(b[1], max(xs))
            b[2], b[3] = min(b[2], min(ys)), max(b[3], max(ys))
    for layer, (x1, x2, y1, y2) in sorted(lbox.items()):
        print(f"  {layer:12s} X=[{x1:10.4f}, {x2:10.4f}] (W={x2-x1:8.4f})  Y=[{y1:10.4f}, {y2:10.4f}] (H={y2-y1:8.4f})")


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('dxf', help='Path to reference DXF')
    ap.add_argument('--encoding', default='gb18030')
    args = ap.parse_args()
    inspect_dxf(args.dxf, args.encoding)
