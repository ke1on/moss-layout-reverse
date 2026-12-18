"""Convert a pixel layout draft to a MOSS prompt using only the standard library."""
import json
import math
import sys
from pathlib import Path


def check(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    obj = dict(pairs)
    check(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def nonempty(value):
    return isinstance(value, str) and value.strip()


def fields(obj, required, optional, name):
    check(isinstance(obj, dict), name + " must be an object")
    missing = set(required.split()) - obj.keys()
    unknown = obj.keys() - set((required + " " + optional).split())
    check(not missing and not unknown, f"{name}: missing={missing}, unknown={unknown}")
    for key in ("meta", "palette", "tags"):
        if key in obj:
            check(isinstance(obj[key], list) and all(map(nonempty, obj[key])),
                  f"{name}.{key} must be a string array")


def compile_layout(d):
    fields(d, "width height bbox_coord_space bbox_format summary items", "", "draft")
    w, h = d["width"], d["height"]
    check(all(type(n) is int and n > 0 for n in (w, h)), "invalid dimensions")
    check(w % 16 == 0 and h % 16 == 0, "width and height must be multiples of 16")
    check((d["bbox_coord_space"], d["bbox_format"]) == ("abs", "xyxy"), "expected abs xyxy")
    s = d["summary"]
    fields(s, "caption", "meta canvas palette", "summary")
    check(nonempty(s["caption"]), "empty summary.caption")
    check(s.get("canvas", "single") in ("single", "multi_panel", "collage"), "invalid canvas")
    check(isinstance(d["items"], list) and d["items"], "items must be a nonempty list")
    output = []
    for i, item in enumerate(d["items"]):
        name = f"items[{i}]"
        check(isinstance(item, dict), name + " must be an object")
        label = item.get("label")
        check(label in ("object", "character", "text"), name + ": invalid label")
        fields(item, "label caption bbox" + (" text" if label == "text" else ""),
               "tags palette", name)
        check(nonempty(item["caption"]), name + ": empty caption")
        if label == "text":
            check(nonempty(item["text"]), name + ": empty text")
        box = item["bbox"]
        check(isinstance(box, list) and len(box) == 4 and
              all(type(n) in (float, int) and math.isfinite(n) for n in box),
              name + ": expected four finite coordinates")
        left, top, right, bottom = box
        check(0 <= left < right <= w and 0 <= top < bottom <= h, name + ": invalid bounds")
        values = [math.floor(top) - h/2, math.floor(left) - w/2,
                  math.ceil(bottom) - h/2, math.ceil(right) - w/2]
        output.append(dict(item, bbox=[int(v) if v.is_integer() else v for v in values]))
    return dict(summary=s, items=output, bbox_coord_space="abs_centralized", bbox_format="yxyx")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: compile_layout.py draft.json")
    try:
        draft = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
        print(json.dumps(compile_layout(draft), ensure_ascii=False, separators=(",", ":"), allow_nan=False))
    except (ValueError, OSError, OverflowError) as error:
        sys.exit(str(error))
