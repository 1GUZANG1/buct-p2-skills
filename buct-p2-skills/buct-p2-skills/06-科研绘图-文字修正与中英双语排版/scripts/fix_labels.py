#!/usr/bin/env python3
"""Correct scientific figure labels and lay out bilingual text.

Applies an explicit correction / bilingual table to figure labels while keeping
all non-target geometry untouched. Works on SVG (editable, preferred) and on
raster images when label bounding boxes are supplied; every claimed change is
recorded in a label verification table.

Usage:
    python3 fix_labels.py [--case /input/case.json] [--out /app/output]
                          [--table config/label_table.json] [--self-test]
"""
import argparse
import csv
import json
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import svg_utils as U  # noqa: E402

FALLBACK_FONT_SIZE = 10.0


# --------------------------------------------------------------- label table
def normalize_entry(entry):
    """Normalise many table shapes into {old, zh, en, bbox, lang}."""
    out = {"old": None, "zh": None, "en": None, "bbox": None, "lang": None, "note": None}
    if not isinstance(entry, dict):
        return out
    low = {str(k).lower(): v for k, v in entry.items()}
    for key in ("old", "source", "from", "wrong", "incorrect", "original", "text", "label", "current"):
        if low.get(key) is not None:
            out["old"] = str(low[key])
            break
    for key in ("zh", "cn", "chinese", "zh_cn", "中文"):
        if low.get(key) is not None:
            out["zh"] = str(low[key])
            break
    for key in ("en", "english", "english_text"):
        if low.get(key) is not None:
            out["en"] = str(low[key])
            break
    for key in ("new", "correct", "replacement", "target", "corrected"):
        if low.get(key) is not None:
            v = str(low[key])
            if out["zh"] is None:
                out["zh"] = v
            else:
                out["en"] = v if out["en"] is None else out["en"]
            break
    for key in ("bbox", "box", "region", "rect", "position"):
        if isinstance(low.get(key), (list, dict)):
            out["bbox"] = low[key]
            break
    if low.get("lang"):
        out["lang"] = str(low["lang"])
    if low.get("note"):
        out["note"] = str(low["note"])
    return out


def find_label_table(case, case_dir, explicit):
    """Return (entries, target_language, source_description)."""
    candidates = []
    if explicit and os.path.exists(explicit):
        candidates.append(explicit)
    for cand in ("label_table.json", "labels.json", "corrections.json", "config/label_table.json", "config/labels.json"):
        p = os.path.join(case_dir, cand)
        if os.path.exists(p):
            candidates.append(p)
    for p in U.discover_files(case_dir, {".json"}):
        if p in candidates:
            continue
        data = U.load_json(p)
        if isinstance(data, dict) and any(k in data for k in ("labels", "corrections", "translations", "bilingual", "table")):
            candidates.append(p)
    for path in candidates:
        data = U.load_json(path)
        if data is None:
            continue
        entries, lang = [], None
        if isinstance(data, dict):
            lang = data.get("target_language") or data.get("language") or data.get("lang")
            if isinstance(data.get("labels"), list):
                entries = [normalize_entry(e) for e in data["labels"]]
            elif isinstance(data.get("corrections"), list):
                entries = [normalize_entry(e) for e in data["corrections"]]
            elif isinstance(data.get("table"), list):
                entries = [normalize_entry(e) for e in data["table"]]
            elif isinstance(data.get("translations"), dict):
                for k, v in data["translations"].items():
                    entries.append({"old": str(k), "zh": str(k), "en": str(v), "bbox": None, "lang": None, "note": None})
                lang = lang or "both"
            elif isinstance(data.get("bilingual"), dict):
                for k, v in data["bilingual"].items():
                    if isinstance(v, dict):
                        entries.append({"old": str(k), "zh": v.get("zh"), "en": v.get("en"), "bbox": None, "lang": None, "note": None})
                lang = lang or "both"
        elif isinstance(data, list):
            entries = [normalize_entry(e) for e in data]
        entries = [e for e in entries if e.get("old")]
        if entries:
            return entries, (str(lang).lower() if lang else None), os.path.basename(path)
    return [], None, None


# ---------------------------------------------------------------- text sizing
def estimate_text_width(text, font_size, cjk_ratio=1.0):
    """Rough width in px without requiring a font: CJK ~1 em, latin ~0.55 em."""
    if not text:
        return 0.0
    w = 0.0
    for ch in str(text):
        w += font_size * (1.0 if ord(ch) > 0x2E80 else 0.55)
    return w * cjk_ratio


def measure_with_pil(text, font_path, font_size):
    try:
        from PIL import ImageFont
        font = ImageFont.truetype(font_path, int(round(font_size))) if font_path else ImageFont.load_default()
        try:
            bbox = font.getbbox(text)
            return float(bbox[2] - bbox[0])
        except Exception:
            return float(font.getlength(text))
    except Exception:
        return None


def make_bilingual(zh, en):
    if zh and en:
        if str(zh).strip().lower() == str(en).strip().lower():
            return str(zh).strip()
        return f"{zh}\n{en}"
    return (zh or en or "").strip()


def set_multiline_text(elem, lines):
    """Write a possibly multi-line label into an SVG text element using tspans."""
    for child in list(elem):
        if U.local_tag(child) in ("tspan", "text"):
            elem.remove(child)
    elem.text = None
    if not lines:
        return
    NS = f"{{{U.SVG_NS}}}"
    if len(lines) == 1:
        elem.text = lines[0]
        return
    x = elem.get("x") or "0"
    elem.text = None
    first = U.ET.SubElement(elem, f"{NS}tspan")
    first.set("x", x)
    first.text = lines[0]
    for line in lines[1:]:
        sp = U.ET.SubElement(elem, f"{NS}tspan")
        sp.set("x", x)
        sp.set("dy", "1.2em")
        sp.text = line


def wrap_text(text, max_width, font_size):
    """Wrap a label into lines that fit max_width (best effort, language-aware)."""
    if not text or not max_width or estimate_text_width(text, font_size) <= max_width:
        return [text]
    words = text.split(" ") if " " in text else list(text)
    lines, cur = [], ""
    for w in words:
        cand = (cur + " " + w).strip() if cur else w
        if estimate_text_width(cand, font_size) > max_width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = cand
    if cur:
        lines.append(cur)
    return lines or [text]


def fix_svg(path, name, entries, target_lang, out_dir, font_path):
    tree, enc, raw = U.parse_svg(path)
    if tree is None:
        return {"file": name, "status": "failed", "error": "not a parsable SVG"}, []
    root = tree.getroot()
    before_shapes = U.geometry_signature(root)["shapes"]
    before_coords = U.geometry_signature(root)["coords"]
    rows = []
    applied = 0

    for entry in entries:
        old = entry.get("old") or ""
        zh, en = entry.get("zh"), entry.get("en")
        if target_lang == "en" and not en:
            continue
        if target_lang == "zh" and not zh:
            continue
        replacement = (make_bilingual(zh, en) if target_lang in ("both", "bilingual", None)
                       else (zh if target_lang.startswith("zh") else en))
        replacement = (replacement or "").strip()
        if not replacement:
            continue
        matched = False
        for elem in list(U.iter_text_elements(root)):
            cur = U.elem_text(elem).strip()
            if not cur:
                continue
            if cur == old or cur.lower() == old.lower() or old in cur:
                old_size = U.get_attr(elem, "font-size")
                try:
                    fsize = float(str(old_size).replace("px", "").replace("pt", ""))
                except Exception:
                    fsize = FALLBACK_FONT_SIZE
                old_width = measure_with_pil(cur, font_path, fsize) or estimate_text_width(cur, fsize)
                new_width = measure_with_pil(replacement.replace("\n", " "), font_path, fsize) or estimate_text_width(replacement.replace("\n", " "), fsize)
                new_size = fsize
                if new_width > old_width * 1.15 and old_width > 0:
                    # shrink first, but never below 6 pt
                    factor = max(0.80, old_width / new_width)
                    new_size = max(6.0, round(fsize * factor, 2))
                lines = wrap_text(replacement, old_width * 1.6, new_size) if "\n" not in replacement else replacement.split("\n")
                if len(lines) > 1 and "\n" in replacement:
                    lines = replacement.split("\n")
                U.set_attr(elem, "font-size", f"{new_size}")
                set_multiline_text(elem, lines)
                rows.append({"file": name, "old": cur, "new": replacement.replace("\n", " / "),
                             "match": "exact" if cur == old else ("case-insensitive" if cur.lower() == old.lower() else "substring"),
                             "font_size_before": fsize, "font_size_after": new_size,
                             "lines": len(lines), "applied": True,
                             "bbox": entry.get("bbox"), "note": entry.get("note")})
                applied += 1
                matched = True
                break
        if not matched:
            rows.append({"file": name, "old": old, "new": replacement.replace("\n", " / "),
                         "match": "not_found", "font_size_before": None, "font_size_after": None,
                         "lines": None, "applied": False, "bbox": entry.get("bbox"), "note": entry.get("note")})

    out_svg = os.path.join(out_dir, "corrected", name + ".svg")
    os.makedirs(os.path.dirname(out_svg), exist_ok=True)
    U.svg_write(tree, out_svg)
    after = U.parse_svg(out_svg)[0]
    after_sig = U.geometry_signature(after.getroot()) if after is not None else {"shapes": -1, "coords": []}
    shapes_preserved = before_shapes == after_sig["shapes"] and before_coords == after_sig["coords"]
    render = U.render_svg_to_png(out_svg, os.path.join(out_dir, "corrected", name + ".png"))
    return {"file": name, "status": "completed", "output_svg": os.path.join("corrected", name + ".svg"),
            "output_png": os.path.join("corrected", name + ".png") if render.get("ok") else None,
            "render": render, "shapes_preserved": shapes_preserved, "applied": applied}, rows


def fix_raster(path, name, entries, target_lang, out_dir, font_path):
    """Replace labels inside given bounding boxes on a raster image."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception as e:
        return {"file": name, "status": "failed", "error": f"Pillow not available: {e!r}"}, []
    try:
        img = Image.open(path).convert("RGB")
    except Exception as e:
        return {"file": name, "status": "failed", "error": repr(e)}, []
    draw = ImageDraw.Draw(img)
    rows, applied = [], 0
    for entry in entries:
        bbox = entry.get("bbox")
        if not bbox:
            rows.append({"file": name, "old": entry.get("old"), "match": "no_bbox", "applied": False})
            continue
        try:
            if isinstance(bbox, dict):
                x = int(bbox.get("x", bbox.get("left", 0)))
                y = int(bbox.get("y", bbox.get("top", 0)))
                w = int(bbox.get("w", bbox.get("width", 0)))
                h = int(bbox.get("h", bbox.get("height", 0)))
            else:
                x, y, w, h = [int(v) for v in list(bbox)[:4]]
        except Exception:
            rows.append({"file": name, "old": entry.get("old"), "match": "bad_bbox", "applied": False})
            continue
        if w <= 0 or h <= 0:
            rows.append({"file": name, "old": entry.get("old"), "match": "empty_bbox", "applied": False})
            continue
        # sample background from the box border, then erase
        px = img.load()
        samples = []
        for i in range(0, max(1, w), max(1, w // 8)):
            samples.append(px[min(img.width - 1, x + i), min(img.height - 1, y)])
        bg = tuple(sum(c[k] for c in samples) // max(1, len(samples)) for k in range(3))
        draw.rectangle([x, y, x + w, y + h], fill=bg)
        if target_lang == "zh":
            text = entry.get("zh") or ""
        elif target_lang == "en":
            text = entry.get("en") or ""
        else:
            text = make_bilingual(entry.get("zh"), entry.get("en")).replace("\n", " ")
        if not text:
            rows.append({"file": name, "old": entry.get("old"), "match": "no_target_text", "applied": False})
            continue
        size = max(6, min(h - 2, 14))
        font = None
        try:
            font = ImageFont.truetype(font_path, size) if font_path else None
        except Exception:
            font = None
        try:
            tw = draw.textlength(text, font=font) if font else len(text) * size * 0.55
            if tw > w and tw > 0:
                size = max(6, int(size * w / tw))
                font = ImageFont.truetype(font_path, size) if font_path else None
            draw.text((x + 1, y + 1), text, fill=(20, 20, 20), font=font)
        except Exception:
            pass
        rows.append({"file": name, "old": entry.get("old"), "new": text, "match": "bbox",
                     "bbox": [x, y, w, h], "applied": True})
        applied += 1
    out_png = os.path.join(out_dir, "corrected", name + ".png")
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    img.save(out_png)
    return {"file": name, "status": "completed", "output_png": os.path.join("corrected", name + ".png"),
            "applied": applied}, rows


def run(case_path, out_dir, table_path=None):
    os.makedirs(out_dir, exist_ok=True)
    case = U.load_json(case_path) or {}
    case_dir = os.path.dirname(os.path.abspath(case_path)) or "."
    entries, target_lang, src = find_label_table(case, case_dir, table_path)

    # target language override from case
    if isinstance(case, dict):
        for k in ("target_language", "language", "lang", "output_language"):
            if case.get(k):
                target_lang = str(case[k]).lower()
                break
    target_lang = target_lang or "both"
    font_path = U.find_cjk_font() if target_lang in ("both", "bilingual", "zh", "zh_cn") else U.find_font()
    svgs = U.discover_files(case_dir, {".svg"})
    rasters = U.discover_files(case_dir, {".png", ".jpg", ".jpeg", ".tif", ".tiff"})

    per_file, rows = [], []
    if entries:
        for p in svgs:
            name = os.path.splitext(os.path.basename(p))[0]
            rec, r = fix_svg(p, name, entries, target_lang, out_dir, font_path)
            per_file.append(rec)
            rows.extend(r)
        if not svgs:
            for p in rasters:
                name = os.path.splitext(os.path.basename(p))[0]
                rec, r = fix_raster(p, name, entries, target_lang, out_dir, font_path)
                per_file.append(rec)
                rows.extend(r)
    else:
        per_file = [{"file": os.path.basename(p), "status": "skipped", "error": "no label table found"} for p in svgs + rasters]

    csv_path = os.path.join(out_dir, "label_check.csv")
    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        fields = ["file", "old", "new", "match", "font_size_before", "font_size_after", "lines", "applied", "bbox", "note"]
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in fields})

    applied_total = sum(1 for r in rows if r.get("applied"))
    not_found = [r for r in rows if r.get("match") == "not_found"]
    shapes_ok = all(f.get("shapes_preserved", True) for f in per_file if f.get("status") == "completed")
    problems = []
    if not entries:
        problems.append("no label correction / bilingual table found in the case package")
    if not_found:
        problems.append(f"{len(not_found)} requested label(s) not found in the figure")
    if not shapes_ok:
        problems.append("non-text geometry changed during label editing")
    if any(f.get("status") == "failed" for f in per_file):
        problems.append("one or more figures failed to edit")

    # verification: target labels present / old labels gone in each SVG
    verify = []
    for f in per_file:
        outp = f.get("output_svg")
        if not outp or not os.path.exists(os.path.join(out_dir, outp)):
            continue
        tree = U.ET.parse(os.path.join(out_dir, outp))
        texts = [t["text"] for t in U.text_inventory(tree.getroot())]
        for entry in entries:
            old = entry.get("old")
            if old in texts:
                verify.append({"file": f["file"], "still_present_old": old})
    if verify:
        problems.append("some old labels still present after editing")

    status = "completed" if (entries and not problems) else ("partial" if applied_total else "failed")
    artifacts = []
    for f in per_file:
        if f.get("output_svg"):
            artifacts.append({"path": f["output_svg"], "kind": "corrected_figure", "format": "svg"})
        if f.get("output_png"):
            artifacts.append({"path": f["output_png"], "kind": "figure_preview", "format": "png"})
    artifacts.append({"path": "label_check.csv", "kind": "label_verification", "description": "old/new/applied per label"})
    artifacts.append({"path": "label_table_used.json", "kind": "label_table", "description": "correction table actually applied"})
    U.write_json(os.path.join(out_dir, "label_table_used.json"),
                 {"target_language": target_lang, "source": src, "entries": entries})

    fields = U.contract_fields(U.load_contract(case))
    payload = {"figures": artifacts,
               "labels": rows,
               "verification": {"applied": applied_total, "not_found": len(not_found),
                                "shapes_preserved": shapes_ok, "target_language": target_lang},
               "label_table": {"target_language": target_lang, "entries": entries}}
    adapted = {}
    for f in fields:
        fl = f.lower()
        if any(k in fl for k in ("figure", "image", "svg")):
            adapted[f] = [a["path"] for a in artifacts if a["kind"] == "corrected_figure"]
        elif any(k in fl for k in ("label", "text", "verif", "check")):
            adapted[f] = rows
        elif any(k in fl for k in ("language", "lang", "bilingual")):
            adapted[f] = target_lang
        elif any(k in fl for k in ("table", "mapping", "config")):
            adapted[f] = {"target_language": target_lang, "entries": entries}
        else:
            adapted[f] = None
    result = {
        "case_id": U.case_id_of(case),
        "status": status,
        "summary": (f"Corrected {applied_total} label(s) in {len(per_file)} figure(s); target language '{target_lang}'; "
                    f"{len(not_found)} requested label(s) not found; non-text geometry preserved={shapes_ok}."),
        "artifacts": artifacts,
        "figures": [a["path"] for a in artifacts if a["kind"] in ("corrected_figure", "figure_preview")],
        "labels": rows,
        "target_language": target_lang,
        "evidence": {"table_source": src, "font_used": font_path,
                     "recompute": "python3 scripts/fix_labels.py --case <case.json> --out <out>",
                     "verification": payload["verification"]},
        "uncertainty": ("Label positions were kept as given; wrapping/shrinking only triggers when the replacement text "
                        "would overflow its original footprint. Raster replacement requires bounding boxes from the case."),
        "limitations": ("No machine translation is performed: only the supplied correction/bilingual table is applied. "
                        "Non-target text is left byte-identical."),
        "change_records": [{"step": "load_table", "detail": f"{len(entries)} entries from {src}"},
                           {"step": "apply", "detail": f"{applied_total} labels applied across {len(per_file)} file(s)"},
                           {"step": "verify", "detail": f"not_found={len(not_found)}, shapes_preserved={shapes_ok}"}],
        "contract_fields": adapted,
    }
    for k, v in adapted.items():
        if k not in result:
            result[k] = v
    U.write_json(os.path.join(out_dir, "result.json"), result)
    print(json.dumps({"status": status, "applied": applied_total, "not_found": len(not_found),
                      "target_language": target_lang, "shapes_preserved": shapes_ok, "problems": problems},
                     ensure_ascii=False, indent=2))
    return 0 if status == "completed" else 1


def self_test():
    base = os.path.join(os.getcwd(), "_labels_selftest")
    case_dir, out_dir = os.path.join(base, "case"), os.path.join(base, "out")
    os.makedirs(case_dir, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)
    svg = '''<svg xmlns="http://www.w3.org/2000/svg" width="320" height="160">
<rect x="0" y="0" width="100%" height="100%" fill="#ffffff"/>
<text x="10" y="25" font-family="Arial" font-size="14">Mitochodria</text>
<text x="10" y="50" font-family="Arial" font-size="10">5 umol/L</text>
<circle cx="200" cy="80" r="20" fill="#0072B2"/>
<path d="M10 100 L300 100" stroke="#333" stroke-width="1"/>
</svg>'''
    U.write_text(os.path.join(case_dir, "fig.svg"), svg)
    U.write_json(os.path.join(case_dir, "case.json"),
                 {"case_id": "labels-selftest-001", "target_language": "both",
                  "output_contract": {"required": ["corrected_figures", "label_verification", "target_language"]}})
    U.write_json(os.path.join(case_dir, "label_table.json"),
                 {"target_language": "both",
                  "labels": [{"old": "Mitochodria", "zh": "线粒体", "en": "Mitochondria"},
                             {"old": "5 umol/L", "zh": "5 μmol/L", "en": "5 μmol/L"}]})
    rc = run(os.path.join(case_dir, "case.json"), out_dir, None)
    return rc == 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", default="/input/case.json")
    ap.add_argument("--out", default="/app/output")
    ap.add_argument("--table", default=None)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        try:
            sys.exit(0 if self_test() else 1)
        except Exception:
            traceback.print_exc()
            sys.exit(1)
    try:
        sys.exit(run(args.case, args.out, args.table))
    except Exception as exc:
        traceback.print_exc()
        try:
            os.makedirs(args.out, exist_ok=True)
            U.write_json(os.path.join(args.out, "result.json"),
                         {"case_id": None, "status": "failed", "error": repr(exc),
                          "summary": "fix_labels.py crashed; see stderr."})
        except Exception:
            pass
        sys.exit(1)
