#!/usr/bin/env python3
"""Example: Parametric CEDD sign face rear elevation builder using dxf_appender.py."""
import argparse
from pathlib import Path
from dxf_appender import DxfAppender, read_dxf_template, splice_and_save_dxf


def mm(v):
    return v / 1000.0


def build_flats(y_bot, steps_bottom_to_top):
    """First/last steps measure to 70x10 outer edge; middle steps measure to 90x10 centerlines."""
    ys = [y_bot]
    for s in steps_bottom_to_top:
        ys.append(ys[-1] + s)
    flats = [(ys[1], ys[1] + 70.0, '70')]
    for yc in ys[2:-2]:
        flats.append((yc - 45.0, yc + 45.0, '90'))
    flats.append((ys[-2] - 70.0, ys[-2], '70'))
    return flats, ys


def draw_panel_module(app, ox, oy, x_min, x_max, y_min, y_max, flats, joint_xs, post_xs):
    app.add_lwpoly_rect(ox + mm(x_min), oy + mm(y_min), ox + mm(x_max), oy + mm(y_max), layer='MIE170__')
    fx1, fx2 = x_min + 75.0, x_max - 75.0
    post_spans = [(max(fx1, px - 45.0), min(fx2, px + 45.0)) for px in sorted(post_xs)]
    post_spans = [(a, b) for a, b in post_spans if b > a + 1e-6]

    for yb, yt, _ in flats:
        app.add_line(ox + mm(fx1), oy + mm(yb), ox + mm(fx1), oy + mm(yt), layer='MIE890__', ltscale='0.05')
        app.add_line(ox + mm(fx2), oy + mm(yb), ox + mm(fx2), oy + mm(yt), layer='MIE890__', ltscale='0.05')
        for ye in (yb, yt):
            cur = fx1
            for pa, pb in post_spans:
                if pa > cur + 1e-6:
                    app.add_line(ox + mm(cur), oy + mm(ye), ox + mm(pa), oy + mm(ye), layer='MIE890__', ltscale='0.05')
                app.add_line(ox + mm(pa), oy + mm(ye), ox + mm(pb), oy + mm(ye),
                             layer='MIE890__', ltype='HIDDEN', ltscale='0.05')
                cur = pb
            if fx2 > cur + 1e-6:
                app.add_line(ox + mm(cur), oy + mm(ye), ox + mm(fx2), oy + mm(ye), layer='MIE890__', ltscale='0.05')

    for jx in joint_xs:
        app.add_line(ox + mm(jx), oy + mm(y_min), ox + mm(jx), oy + mm(y_max),
                     layer='MIE170__', ltype='DGN Style 4')
        for idx in range(len(flats) - 1):
            ylt, yhb = flats[idx][1], flats[idx + 1][0]
            # Open C-brackets (flag70=128) for 60x10 stiffening flat
            app.add_lwpoly([
                (ox + mm(jx - 19), oy + mm(yhb - 3)), (ox + mm(jx - 30), oy + mm(yhb - 3)),
                (ox + mm(jx - 30), oy + mm(ylt + 3)), (ox + mm(jx - 19), oy + mm(ylt + 3)),
            ], closed=False, layer='MIE170__')
            app.add_lwpoly([
                (ox + mm(jx + 19), oy + mm(yhb - 3)), (ox + mm(jx + 30), oy + mm(yhb - 3)),
                (ox + mm(jx + 30), oy + mm(ylt + 3)), (ox + mm(jx + 19), oy + mm(ylt + 3)),
            ], closed=False, layer='MIE170__')
            # Closed 38x50 connection plates (flag70=129)
            app.add_lwpoly_rect(ox + mm(jx - 19), oy + mm(ylt - 25), ox + mm(jx + 19), oy + mm(ylt + 25))
            app.add_lwpoly_rect(ox + mm(jx - 19), oy + mm(yhb - 25), ox + mm(jx + 19), oy + mm(yhb + 25))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('template_dxf', help='Reference DXF file')
    ap.add_argument('output_dxf', help='Output DXF file')
    args = ap.parse_args()

    if Path(args.template_dxf).resolve() == Path(args.output_dxf).resolve() or Path(args.output_dxf).exists():
        ap.error('Use a new output file; do not overwrite the template or a prior delivery.')
    sec_list, sec_map, max_h, max_d = read_dxf_template(args.template_dxf)
    app = DxfAppender(start_handle=max_h + 0x10, start_dim_idx=max_d + 1)

    # Generic demo origin; use the current template's frame datum for real jobs.
    ox, oy = 0.0, 0.0
    H = 2900.0
    v_steps = [75, 475, 600, 600, 600, 475, 75]
    panel_w = [1220, 1220, 1220, 1220, 1220, 600, 600]
    post_s = [400, 1300, 1300, 1300, 1300, 1300, 400]
    if sum(panel_w) != sum(post_s) or sum(v_steps) != H:
        ap.error("Example dimension chain does not close.")

    joints, acc = [], 0
    for w in panel_w[:-1]:
        acc += w
        joints.append(acc)
    posts, acc = [], 0
    for s in post_s[:-1]:
        acc += s
        posts.append(acc)

    flats, dim_ys = build_flats(0.0, v_steps)
    draw_panel_module(app, ox, oy, 0.0, sum(panel_w), 0.0, H, flats, joints, posts)
    for px in posts:
        app.add_lwpoly_rect(ox + mm(px - 45), oy + mm(50), ox + mm(px + 45), oy + mm(H - 50))

    # Dimensions
    for a, b in zip([0] + joints, joints + [sum(panel_w)]):
        app.add_linear_dim(ox + mm(a), oy + mm(H), ox + mm(b), oy + mm(H), oy + mm(H) + 0.15, 'H', tag='EX')
    for a, b in zip([0] + posts, posts + [sum(post_s)]):
        app.add_linear_dim(ox + mm(a), oy, ox + mm(b), oy, oy - 0.14, 'H', tag='EX')
    for a, b in zip(dim_ys[:-1], dim_ys[1:]):
        app.add_linear_dim(ox, oy + mm(a), ox, oy + mm(b), ox - 0.19, 'V', tag='EX')

    overlaps = app.check_text_overlaps()
    print(f"Overlap check: {len(overlaps)} overlaps")
    handseed = splice_and_save_dxf(sec_list, sec_map, app, args.output_dxf)
    print(f"Saved {args.output_dxf} ($HANDSEED={handseed})")


if __name__ == '__main__':
    main()
