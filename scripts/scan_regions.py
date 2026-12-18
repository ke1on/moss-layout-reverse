"""Scan a whole image for frame, content columns and text/photo bands.

Reads the image once, never crops and never writes images. Output is a
measurement aid for moss-layout-reverse: the model still decides which
regions become Layout items.

Usage:
    python -X utf8 scan_regions.py IMAGE [--dark 190] [--tol 3]
"""
import argparse
import json
import sys

import numpy as np
from PIL import Image


def runs(mask):
    """Contiguous True spans of a 1D bool array as (start, end) pairs."""
    idx = np.flatnonzero(mask)
    if idx.size == 0:
        return []
    spans = []
    start = prev = int(idx[0])
    for i in idx[1:]:
        i = int(i)
        if i == prev + 1:
            prev = i
        else:
            spans.append((start, prev))
            start = prev = i
    spans.append((start, prev))
    return spans


def merge_runs(spans, gap):
    merged = []
    for start, end in spans:
        if merged and start - merged[-1][1] <= gap:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def ink_mask(gray, dark):
    return gray < dark


def longest_runs(ink, limit, axis, min_run):
    """Per-row (axis=0) or per-column (axis=1) longest ink run, kept if long enough."""
    found = []
    for pos in range(limit):
        spans = runs(ink[pos, :] if axis == 0 else ink[:, pos])
        if spans:
            start, end = max(spans, key=lambda s: s[1] - s[0])
            if end - start + 1 >= min_run:
                found.append((pos, start, end))
    return found


def group_lines(found, gap=2):
    lines = []
    merged = []
    for pos, start, end in sorted(found):
        if merged and pos - merged[-1][1] <= gap:
            first, _, s0, e0 = merged[-1]
            merged[-1] = (first, pos, min(s0, start), max(e0, end))
        else:
            merged.append((pos, pos, start, end))
    for first, last, start, end in merged:
        lines.append((int(round((first + last) / 2)), int(start), int(end)))
    return lines


def closed_rects(h_lines, v_lines, tol):
    rects = []
    for i, (top, l1, r1) in enumerate(h_lines):
        for bottom, l2, r2 in h_lines[i + 1:]:
            if bottom - top < 8:
                continue
            left, right = max(l1, l2), min(r1, r2)
            if right - left < 8:
                continue
            if any(abs(vx - left) <= tol and y0 <= top + tol and y1 >= bottom - tol
                   for vx, y0, y1 in v_lines) and \
               any(abs(vx - right) <= tol and y0 <= top + tol and y1 >= bottom - tol
                   for vx, y0, y1 in v_lines):
                rects.append([left, top, right, bottom])
    return rects


def span_rects(h_lines, tol):
    """Rectangles implied by two horizontal lines with matching spans."""
    rects = []
    for i, (top, l1, r1) in enumerate(h_lines):
        for bottom, l2, r2 in h_lines[i + 1:]:
            if bottom - top >= 8 and abs(l2 - l1) <= tol * 2 and abs(r2 - r1) <= tol * 2:
                rects.append([min(l1, l2), top, max(r1, r2), bottom])
    return rects


def pick_frame(gray, thresholds, tol):
    width, height = gray.shape[1], gray.shape[0]
    best = None
    for dark in thresholds:
        ink = ink_mask(gray, dark)
        h_lines = group_lines(longest_runs(ink, height, 0, max(8, int(width * 0.3))))
        v_lines = group_lines(longest_runs(ink, width, 1, max(8, int(height * 0.3))))
        candidates = closed_rects(h_lines, v_lines, tol) + span_rects(h_lines, tol)
        for rect in candidates:
            area = (rect[2] - rect[0]) * (rect[3] - rect[1])
            if 0.2 * width * height <= area <= width * height and (best is None or area > best[0]):
                best = (area, rect, dark)
    if best is None:
        return [0, 0, width, height], min(thresholds)
    return best[1], best[2]


def columns(ink, frame, min_gap, min_width):
    left, top, right, bottom = frame
    sub = ink[top:bottom, left:right]
    if sub.size == 0:
        return []
    active = merge_runs(runs(sub.mean(axis=0) >= 0.02), min_gap)
    return [(left + s, left + e + 1) for s, e in active if e - s + 1 >= min_width]


def refine_box(ink, box, pad=8, min_frac=0.25):
    """Tighten a block-rounded box to the real ink extent."""
    height, width = ink.shape
    left, top, right, bottom = box
    l2, t2 = max(0, left - pad), max(0, top - pad)
    r2, b2 = min(width, right + pad), min(height, bottom + pad)
    sub = ink[t2:b2, l2:r2]
    if sub.size == 0:
        return box
    rows = np.flatnonzero(sub.mean(axis=1) >= min_frac)
    cols = np.flatnonzero(sub.mean(axis=0) >= min_frac)
    if rows.size == 0 or cols.size == 0:
        return box
    return [int(l2 + cols[0]), int(t2 + rows[0]), int(l2 + cols[-1] + 1), int(t2 + rows[-1] + 1)]


def merge_boxes(boxes, gap=4):
    boxes = [list(b) for b in boxes]
    changed = True
    while changed:
        changed = False
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a, b = boxes[i], boxes[j]
                if (a[0] <= b[2] + gap and b[0] <= a[2] + gap and
                        a[1] <= b[3] + gap and b[1] <= a[3] + gap):
                    boxes[i] = [min(a[0], b[0]), min(a[1], b[1]),
                                max(a[2], b[2]), max(a[3], b[3])]
                    boxes.pop(j)
                    changed = True
                    break
            if changed:
                break
    return boxes


def density_blocks(ink, block=8, thresh=0.2, min_blocks=4, min_side=32):
    """Connected dense regions: halftone photos and text blocks."""
    height, width = ink.shape
    bh, bw = height // block, width // block
    if bh == 0 or bw == 0:
        return []
    mass = ink[:bh * block, :bw * block].reshape(bh, block, bw, block).mean(axis=(1, 3)) >= thresh
    visited = np.zeros_like(mass)
    boxes = []
    for y in range(bh):
        for x in range(bw):
            if not mass[y, x] or visited[y, x]:
                continue
            stack = [(y, x)]
            visited[y, x] = True
            ys, xs = [], []
            while stack:
                cy, cx = stack.pop()
                ys.append(cy)
                xs.append(cx)
                for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                    if 0 <= ny < bh and 0 <= nx < bw and mass[ny, nx] and not visited[ny, nx]:
                        visited[ny, nx] = True
                        stack.append((ny, nx))
            if max(ys) - min(ys) + 1 < min_blocks or max(xs) - min(xs) + 1 < min_blocks:
                continue
            boxes.append([min(xs) * block, min(ys) * block,
                          (max(xs) + 1) * block, (max(ys) + 1) * block])
    boxes = [refine_box(ink, b) for b in boxes]
    boxes = merge_boxes(boxes)
    return [b for b in boxes if b[2] - b[0] >= min_side and b[3] - b[1] >= min_side]


def bands(ink, x0, x1, top, bottom, min_gap=3, min_height=4):
    sub = ink[top:bottom, x0:x1]
    if sub.size == 0:
        return []
    rows = merge_runs(runs(sub.mean(axis=1) >= 0.004), min_gap)
    result = []
    for s, e in rows:
        if e - s + 1 < min_height:
            continue
        cols = np.flatnonzero(sub[s:e + 1].any(axis=0))
        if cols.size == 0:
            continue
        result.append({
            "bbox": [x0 + int(cols[0]), top + s, x0 + int(cols[-1]) + 1, top + e + 1],
            "ink": round(float(sub[s:e + 1].mean()), 4),
        })
    return result


def main():
    parser = argparse.ArgumentParser(description="Scan an image for layout regions.")
    parser.add_argument("image")
    parser.add_argument("--dark", type=int, default=None,
                        help="force one ink threshold instead of auto 150/170/190/210")
    parser.add_argument("--tol", type=int, default=3, help="line tolerance in px")
    args = parser.parse_args()

    gray = np.asarray(Image.open(args.image).convert("L"))
    height, width = gray.shape
    thresholds = [args.dark] if args.dark else [150, 170, 190, 210]
    frame, dark = pick_frame(gray, thresholds, args.tol)
    ink = ink_mask(gray, dark)

    l, t, r, b = frame
    h_lines = group_lines(longest_runs(ink, height, 0, max(8, int(width * 0.12))))
    v_lines = group_lines(longest_runs(ink, width, 1, max(8, int(height * 0.08))))

    cols = []
    for x0, x1 in columns(ink, frame, max(6, width // 100), 8):
        cols.append({"bbox": [x0, t, x1, b], "bands": bands(ink, x0, x1, t, b)})

    blocks = sorted(density_blocks(ink), key=lambda r: (r[1], r[0]))

    print(json.dumps({
        "image": {"path": str(args.image), "width": int(width), "height": int(height)},
        "params": {"dark": dark, "tol": args.tol},
        "frame": frame,
        "h_lines": [{"y": y, "x0": x0, "x1": x1} for y, x0, x1 in h_lines],
        "v_lines": [{"x": x, "y0": y0, "y1": y1} for x, y0, y1 in v_lines],
        "columns": cols,
        "blocks": [{"bbox": r, "w": r[2] - r[0], "h": r[3] - r[1]} for r in blocks],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(str(error))
