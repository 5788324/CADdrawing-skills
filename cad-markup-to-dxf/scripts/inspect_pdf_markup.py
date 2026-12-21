#!/usr/bin/env python3
"""Extract vector markup annotations (/FreeText, /Square, /Line) from a PDF."""
import argparse
import pypdf


def to_visual_rect(rect, rotate):
    x1, y1, x2, y2 = [float(v) for v in rect]
    if rotate == 90:
        # Visual H (left->right) = y, Visual V (top->bottom) = x
        return round(min(y1, y2), 1), round(max(y1, y2), 1), round(min(x1, x2), 1), round(max(x1, x2), 1)
    return round(min(x1, x2), 1), round(max(x1, x2), 1), round(min(y1, y2), 1), round(max(y1, y2), 1)


def inspect_pdf(pdf_path, pages=None):
    reader = pypdf.PdfReader(pdf_path)
    target_pages = pages or list(range(1, len(reader.pages) + 1))

    for pno in target_pages:
        page = reader.pages[pno - 1]
        rot = int(page.get('/Rotate') or 0)
        annots = page.get('/Annots') or []
        print(f"\n=== Page {pno} (Rotate={rot}, Annots={len(annots)}) ===")

        texts, squares = [], []
        for ref in annots:
            a = ref.get_object()
            st = str(a.get('/Subtype'))
            rect = a.get('/Rect')
            if not rect:
                continue
            h1, h2, v1, v2 = to_visual_rect(rect, rot)
            if st == '/FreeText' and a.get('/Contents'):
                txt = str(a.get('/Contents')).strip().replace('\r', ' ').replace('\n', ' ')
                texts.append((round((h1 + h2) / 2, 1), round((v1 + v2) / 2, 1), txt))
            elif st == '/Square':
                dh, dv = round(h2 - h1, 1), round(v2 - v1, 1)
                if dh > 10 or dv > 10:
                    squares.append((h1, h2, dh, v1, v2, dv))

        print(f"  [FreeText: {len(texts)}]")
        for h, v, txt in sorted(texts, key=lambda z: (z[1], z[0])):
            print(f"    H={h:6.1f}  V={v:6.1f}  | {txt}")

        print(f"  [Squares >10pt: {len(squares)}]")
        for h1, h2, dh, v1, v2, dv in sorted(squares, key=lambda z: -z[2] * z[5])[:20]:
            print(f"    H=[{h1:6.1f}, {h2:6.1f}] (dH={dh:5.1f})  V=[{v1:6.1f}, {v2:6.1f}] (dV={dv:5.1f})")


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('pdf', help='Path to markup PDF')
    ap.add_argument('--pages', nargs='*', type=int, help='1-based page numbers')
    args = ap.parse_args()
    inspect_pdf(args.pdf, args.pages)
