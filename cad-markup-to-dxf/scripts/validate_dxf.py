#!/usr/bin/env python3
"""Read-only ASCII DXF delivery check; requires ezdxf. No repair or CAD launch."""
import argparse
import math
from collections import Counter
from pathlib import Path
import sys

import ezdxf


def raw_records(path, encoding):
    """Yield (section, record type, [(group code, value, line number)])."""
    lines = Path(path).read_text(encoding=encoding, errors="strict").splitlines()
    if len(lines) % 2:
        raise ValueError("odd number of DXF lines")
    pairs = [(int(lines[i].strip()), lines[i + 1], i + 1)
             for i in range(0, len(lines), 2)]
    if not pairs or pairs[-1][:2] != (0, "EOF"):
        raise ValueError("missing final EOF")
    section = None
    record = None
    for i, (code, value, line) in enumerate(pairs):
        if code == 0:
            if record:
                yield record
                record = None
            if value == "SECTION":
                if section is not None or i + 1 >= len(pairs) or pairs[i + 1][0] != 2:
                    raise ValueError(f"line {line}: invalid SECTION")
                section = pairs[i + 1][1]
            elif value == "ENDSEC":
                if section is None:
                    raise ValueError(f"line {line}: unexpected ENDSEC")
                section = None
            elif value != "EOF" and section not in (None, "HEADER", "CLASSES"):
                record = (section, value, [])
        elif record:
            record[2].append((code, value, line))
    if section is not None:
        raise ValueError(f"unclosed section: {section}")


def check(path, generated=False):
    doc = ezdxf.readfile(path)
    encoding = "utf-8-sig" if doc.dxfversion >= "AC1021" else doc.encoding
    errors, warnings = [], []
    handles = Counter()
    hatch_types = Counter()
    pixel_count = 0
    for section, kind, tags in raw_records(path, encoding):
        def first(code, default=None):
            return next((v.strip() for c, v, _ in tags if c == code), default)

        # First object identity only; subsequent SORTENTSTABLE code 5 values
        # are draw-order handles, not separate objects.
        handle = first(105 if kind == "DIMSTYLE" else 5)
        if handle:
            handles[handle.upper()] += 1
        if section in ("BLOCKS", "ENTITIES"):
            for code, value, line in tags:
                if (10 <= code <= 59 or 110 <= code <= 149 or 210 <= code <= 239) and not math.isfinite(float(value)):
                    errors.append(f"{section} {kind} #{handle or '?'}: non-finite group {code} at line {line}")
        if kind != "HATCH":
            continue
        hatch_types[first(2, "?")] += 1
        label = f"{section} HATCH #{handle or '?'}"
        boundaries = [i for i, (c, _, _) in enumerate(tags) if c == 92]
        if first(91) is None or int(first(91)) != len(boundaries):
            errors.append(f"{label}: 91 boundary count mismatch")
        for start in boundaries:
            flags = int(tags[start][1])
            if not flags & 2:
                continue  # edge paths use 93 for edge count, not vertex count
            end = next((i for i in range(start + 1, len(tags)) if tags[i][0] in (92, 97, 75)), len(tags))
            loop = tags[start + 1:end]
            num = next((int(v) for c, v, _ in loop if c == 93), None)
            if (num is None or num != sum(c == 10 for c, _, _ in loop)
                    or num != sum(c == 20 for c, _, _ in loop)):
                errors.append(f"{label}: polyline 93 vertex count mismatch at line {tags[start][2]}")
        code47 = next((line for c, _, line in tags if c == 47), None)
        # 47 is documented for associative/flood hatching. Do not reject
        # arbitrary imported or derived hatches just because it exists.
        if (code47 and first(70) == "0" and first(71) == "0" and boundaries
                and all(int(tags[i][1]) & 2 and not int(tags[i][1]) & 4 for i in boundaries)):
            pixel_count += 1
            message = f"{label}: group 47 on non-associative polyline pattern at line {code47}"
            (errors if generated else warnings).append(message)
    duplicates = [h for h, n in handles.items() if n > 1]
    if duplicates:
        errors.append(f"duplicate object handles: {duplicates[:10]}")
    seed = doc.header.get("$HANDSEED")
    if seed and handles and int(seed, 16) <= max(int(h, 16) for h in handles):
        errors.append("$HANDSEED must be above all allocated object handles")
    # audit may fix objects in memory; never save this document.
    audit = doc.audit()
    errors.extend(f"audit {e.code}: {e.message}" for e in audit.errors)
    warnings.extend(f"audit would repair {e.code}: {e.message}" for e in audit.fixes)
    return errors, warnings, len(handles), dict(hatch_types), pixel_count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+")
    parser.add_argument("--generated", action="store_true",
                        help="fail group 47 check for generated explicit non-flood pattern hatches")
    args = parser.parse_args()
    failed = False
    for path in args.files:
        try:
            errors, warnings, handles, hatches, pixels = check(path, args.generated)
            status = "FAIL" if errors else "WARN" if warnings else "PASS"
            print(f"{status} {path}: handles={handles}, HATCH={hatches}, suspicious_47={pixels}")
            for message in errors + warnings:
                print("  " + message)
            failed |= bool(errors)
        except Exception as exc:
            print(f"FAIL {path}: {type(exc).__name__}: {exc}")
            failed = True
    print("Static validation only; AutoCAD open/plot not tested.")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
