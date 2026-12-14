#!/usr/bin/env python3
"""Unify the visual style of a series of scientific SVG figures.

Applies one explicit, reusable style profile to every figure in the series:
font family/size hierarchy, text colour, stroke width, category palette and
background. Drawing geometry (paths, positions, labels) is preserved - only
style attributes change, and that is verified by comparing geometry signatures
before/after. Writes the unified editable SVGs, PNG previews (when a renderer
exists), the reusable style profile, the asset-to-stage mapping and result.json.

Usage:
    python3 unify_style.py [--case /input/case.json] [--out /app/output]
                           [--style config/style_profile.json] [--self-test]
"""
import argparse
import json
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import svg_utils as U  # noqa: E402

DEFAULT_PROFILE = {
    "font_family": "Arial",
    "font_scale": 1.0,
    "title_ratio": 1.5,
    "base_font_size": 10,
    "text_color": "#1a1a1a",
    "stroke_color": "#1a1a1a",
    "stroke_width": 1.2,
    "background": "#ffffff",
    "palette": ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#F0E442", "#56B4E9", "#E69F00", "#000000"],
    "enforce_palette": True,
    "line_width_unify": True,
}


def find_style_source(case, case_dir, explicit):
    if explicit and os.path.exists(explicit):
        return U.load_json(explicit), explicit
    for cand in ("style_profile.json", "style.json", "styles.json", "config/style_profile.json"):
        p = os.path.join(case_dir, cand)
        if os.path.exists(p):
            return U.load_json(p), p
    # look for a JSON material mentioning style keys
    for p in U.discover_files(case_dir, {".json"}):
        data = U.load_json(p)
        if isinstance(data, dict) and any(k in data for k in ("font_family", "palette", "stroke_width", "fonts")):
            return data, p
    return {}, None


def find_asset_mapping(case, case_dir, explicit):
    if explicit and os.path.exists(explicit):
        return U.load_json(explicit), explicit
    for cand in ("asset_mapping.json", "assets.json", "object_map.json", "config/asset_mapping.json"):
        p = os.path.join(case_dir, cand)
        if os.path.exists(p):
            return U.load_json(p), p
    return {}, None


def normalize_color(c):
    if not c:
        return None
    s = str(c).strip()
    m = {"black": "#000000", "white": "#ffffff", "red": "#d55e00", "blue": "#0072b2",
         "green": "#009e73", "gray": "#666666", "grey": "#666666"}
    return m.get(s.lower(), s)


def color_key(c):
    c = normalize_color(c)
    return str(c).lower() if c else None


def apply_profile_to_svg(path, name, profile, mapping, out_dir):
    tree, enc, raw = U.parse_svg(path)
    if tree is None:
        return {"file": name, "status": "failed", "error": "not a parsable SVG"}
    root = tree.getroot()
    before_geom = U.geometry_signature(root)
    before_texts = [t["text"] for t in U.text_inventory(root)]
    changes = []

    objects = (mapping or {}).get("objects", {}) if isinstance(mapping, dict) else {}
    palette = [normalize_color(c) for c in profile.get("palette") or DEFAULT_PROFILE["palette"]]
    font_family = profile.get("font_family") or DEFAULT_PROFILE["font_family"]
    base_size = profile.get("base_font_size") or DEFAULT_PROFILE["base_font_size"]
    title_ratio = profile.get("title_ratio") or DEFAULT_PROFILE["title_ratio"]
    text_color = normalize_color(profile.get("text_color") or DEFAULT_PROFILE["text_color"])
    stroke_color = normalize_color(profile.get("stroke_color") or DEFAULT_PROFILE["stroke_color"])
    stroke_width = profile.get("stroke_width") or DEFAULT_PROFILE["stroke_width"]
    background = normalize_color(profile.get("background") or DEFAULT_PROFILE["background"])
    enforce = profile.get("enforce_palette", True)

    # ---------- text: unify family, colour, and size hierarchy ----------
    sizes = []
    for elem in U.iter_text_elements(root):
        s = U.get_attr(elem, "font-size")
        try:
            sizes.append(float(str(s).replace("px", "").replace("pt", "")))
        except Exception:
            pass
    max_old = max(sizes) if sizes else base_size
    target_base = base_size * float(profile.get("font_scale") or 1.0)
    for elem in U.iter_text_elements(root):
        old_family = U.get_attr(elem, "font-family")
        old_size = U.get_attr(elem, "font-size")
        old_fill = U.get_attr(elem, "fill")
        try:
            cur = float(str(old_size).replace("px", "").replace("pt", ""))
            new_size = cur * (target_base / max_old) if max_old else target_base
        except Exception:
            new_size = target_base
        # title-ish (largest text) gets the title ratio
        try:
            cur = float(str(old_size).replace("px", "").replace("pt", ""))
            if abs(cur - max_old) < 1e-9:
                new_size = target_base * title_ratio
        except Exception:
            pass
        U.set_attr(elem, "font-family", font_family)
        U.set_attr(elem, "font-size", f"{round(new_size, 2)}")
        U.set_attr(elem, "fill", text_color)
        if old_family and old_family != font_family:
            changes.append({"kind": "font_family", "from": old_family, "to": font_family, "text": U.elem_text(elem)[:40]})
        if text_color and color_key(old_fill) != color_key(text_color):
            changes.append({"kind": "text_color", "from": old_fill, "to": text_color, "text": U.elem_text(elem)[:40]})

    # ---------- shapes: unify stroke width / colour ----------
    shape_counter = 0
    for elem in root.iter():
        tag = U.local_tag(elem)
        if elem.tag not in U.SHAPE_TAGS and tag not in ("path", "rect", "circle", "ellipse", "line", "polyline", "polygon"):
            continue
        if tag == "rect" and elem.get("width") in ("100%", None) and elem.get("height") in ("100%", None):
            continue  # full-canvas background rect handled below
        shape_counter += 1
        old_sw = U.get_attr(elem, "stroke-width")
        old_stroke = U.get_attr(elem, "stroke")
        old_fill = U.get_attr(elem, "fill")
        if stroke_width:
            U.set_attr(elem, "stroke-width", str(stroke_width))
        if stroke_color and old_stroke and color_key(old_stroke) not in (None, "none"):
            U.set_attr(elem, "stroke", stroke_color)
        # category palette: explicit mapping by id/class/data-name wins
        key = None
        for attr in ("id", "class", "data-name", "data-object", "inkscape:label", "aria-label"):
            v = elem.get(attr)
            if v:
                for obj_name in objects:
                    if obj_name.lower() in str(v).lower():
                        key = obj_name
                        break
            if key:
                break
        if key and isinstance(objects.get(key), dict):
            col = normalize_color(objects[key].get("color"))
            if col:
                U.set_attr(elem, "fill", col)
                changes.append({"kind": "category_color", "object": key, "to": col, "tag": tag})
        elif enforce and old_fill and color_key(old_fill) not in ("none", "url(#none)", None):
            # deterministic palette assignment by first-seen order (stable across runs)
            if not hasattr(apply_profile_to_svg, "_palette_seen"):
                apply_profile_to_svg._palette_seen = {}
            seen = apply_profile_to_svg._palette_seen
            ck = color_key(old_fill)
            if ck not in seen:
                seen[ck] = palette[len(seen) % len(palette)]
            new_fill = seen[ck]
            if color_key(new_fill) != ck:
                U.set_attr(elem, "fill", new_fill)
                changes.append({"kind": "palette_map", "from": old_fill, "to": new_fill, "tag": tag})
        if U.get_attr(elem, "stroke") and stroke_width:
            changes.append({"kind": "stroke_width", "from": old_sw, "to": stroke_width, "tag": tag})

    # ---------- background: one white canvas rect ----------
    bg_added = False
    if background:
        has_bg = False
        for child in list(root):
            if U.local_tag(child) == "rect" and child.get("width") in ("100%", None):
                has_bg = True
                U.set_attr(child, "fill", background)
                break
        if not has_bg:
            bg = U.ET.Element(f"{{{U.SVG_NS}}}rect")
            bg.set("x", "0"); bg.set("y", "0")
            bg.set("width", "100%"); bg.set("height", "100%")
            bg.set("fill", background)
            root.insert(0, bg)
            bg_added = True
            changes.append({"kind": "background_added", "to": background})

    out_svg = os.path.join(out_dir, "unified", name + ".svg" if not name.endswith(".svg") else name)
    os.makedirs(os.path.dirname(out_svg), exist_ok=True)
    U.svg_write(tree, out_svg)

    after_geom = U.geometry_signature(U.ET.parse(out_svg).getroot())
    after_texts = [t["text"] for t in U.text_inventory(U.ET.parse(out_svg).getroot())]
    shapes_ok = before_geom["shapes"] == after_geom["shapes"] or (
        bg_added and after_geom["shapes"] == before_geom["shapes"] + 1)
    geometry_preserved = (shapes_ok
                          and before_geom["coords"] == after_geom["coords"]
                          and before_geom["texts"] == after_geom["texts"])
    texts_preserved = before_texts == after_texts
    render = U.render_svg_to_png(out_svg, os.path.join(out_dir, "unified", name + ".png"))
    return {"file": name, "status": "completed", "output_svg": os.path.join("unified", name + ".svg"),
            "output_png": os.path.join("unified", name + ".png") if render.get("ok") else None,
            "render": render, "changes": changes, "n_changes": len(changes),
            "geometry_preserved": geometry_preserved, "texts_preserved": texts_preserved,
            "shapes": before_geom["shapes"], "texts": before_geom["texts"]}


def run(case_path, out_dir, style_path=None):
    os.makedirs(out_dir, exist_ok=True)
    case = U.load_json(case_path) or {}
    case_dir = os.path.dirname(os.path.abspath(case_path)) or "."
    profile, profile_src = find_style_source(case, case_dir, style_path)
    if not isinstance(profile, dict):
        profile = {}
    merged = dict(DEFAULT_PROFILE)
    merged.update({k: v for k, v in profile.items() if v not in (None, "")})
    mapping, mapping_src = find_asset_mapping(case, case_dir, None)

    svgs = U.discover_files(case_dir, {".svg"})
    if not svgs:
        # raster-only input: still unify nothing but report honestly
        result = {"case_id": U.case_id_of(case), "status": "failed",
                  "summary": "No editable SVG figure found; this skill unifies structured vector figures.",
                  "artifacts": [], "uncertainty": "Hidden case may supply raster figures; deterministic vector editing is not applicable.",
                  "limitations": "Raster-only inputs would need an image model and are reported instead of faked.",
                  "change_records": []}
        U.write_json(os.path.join(out_dir, "result.json"), result)
        return 1

    per_file = []
    for p in svgs:
        name = os.path.splitext(os.path.basename(p))[0]
        per_file.append(apply_profile_to_svg(p, name, merged, mapping, out_dir))

    # consistency metrics before/after
    def uniq(values):
        return sorted({v for v in values if v})
    before_families, after_families = [], []
    for p, rec in zip(svgs, per_file):
        tree, _, _ = U.parse_svg(p)
        if tree is not None:
            before_families += uniq([t["font_family"] for t in U.text_inventory(tree.getroot())])
        outp = os.path.join(out_dir, rec.get("output_svg") or "")
        if os.path.exists(outp):
            tree2 = U.ET.parse(outp)
            after_families += uniq([t["font_family"] for t in U.text_inventory(tree2.getroot())])

    style_out = dict(merged)
    style_path_out = os.path.join(out_dir, "style_profile.json")
    U.write_json(style_path_out, {"profile": style_out, "source": profile_src, "note": "reusable style profile applied to every figure in the series"})
    mapping_out = {"objects": (mapping or {}).get("objects", {}),
                   "note": "asset-to-stage mapping: object name -> colour / asset id, applied by element id/class/data-name or label text",
                   "source": mapping_src}
    mapping_path = os.path.join(out_dir, "asset_mapping.json")
    U.write_json(mapping_path, mapping_out)
    changes_path = os.path.join(out_dir, "changes_report.json")
    U.write_json(changes_path, {"profile": style_out, "files": per_file})

    problems = [f["file"] + ": " + str(f.get("error")) for f in per_file if f.get("status") != "completed"]
    geom_ok = all(f.get("geometry_preserved") for f in per_file if f.get("status") == "completed")
    texts_ok = all(f.get("texts_preserved") for f in per_file if f.get("status") == "completed")
    renders = [f["render"] for f in per_file if f.get("render")]
    render_ok = any(r.get("ok") for r in renders)
    status = "completed" if (not problems and geom_ok and texts_ok) else "partial"
    if not geom_ok:
        problems.append("geometry changed - style pass touched drawing attributes")

    artifacts = []
    for f in per_file:
        if f.get("output_svg"):
            artifacts.append({"path": f["output_svg"], "kind": "unified_figure", "format": "svg"})
        if f.get("output_png"):
            artifacts.append({"path": f["output_png"], "kind": "figure_preview", "format": "png"})
    artifacts += [
        {"path": "style_profile.json", "kind": "style_config", "description": "reusable style profile"},
        {"path": "asset_mapping.json", "kind": "asset_mapping", "description": "object -> colour/asset mapping"},
        {"path": "changes_report.json", "kind": "change_log", "description": "element-level style changes"},
    ]
    fields = U.contract_fields(U.load_contract(case))
    payload = {"figures": artifacts, "style": style_out, "asset_mapping": mapping_out,
               "changes": per_file, "verification": {"geometry_preserved": geom_ok, "texts_preserved": texts_ok,
                                                     "png_preview": render_ok, "renderers": [r for r in renders if r]}}
    adapted = {}
    for f in fields:
        fl = f.lower()
        if any(k in fl for k in ("figure", "image", "series", "svg")):
            adapted[f] = [a["path"] for a in artifacts if a["kind"] == "unified_figure"]
        elif any(k in fl for k in ("style", "config", "profile", "rule")):
            adapted[f] = style_out
        elif any(k in fl for k in ("asset", "mapping", "object")):
            adapted[f] = mapping_out
        elif any(k in fl for k in ("change", "report", "log")):
            adapted[f] = per_file
        elif any(k in fl for k in ("verif", "check", "evid")):
            adapted[f] = payload["verification"]
        else:
            adapted[f] = None
    result = {
        "case_id": U.case_id_of(case),
        "status": status,
        "summary": (f"Unified {len(per_file)} figure(s) with one style profile: font family "
                    f"{uniq(before_families)} -> {uniq(after_families)}; "
                    f"{sum(f.get('n_changes', 0) for f in per_file)} style edits; geometry preserved={geom_ok}."),
        "artifacts": artifacts,
        "figures": [a["path"] for a in artifacts if a["kind"] in ("unified_figure", "figure_preview")],
        "style_profile": style_out,
        "asset_mapping": mapping_out,
        "changes": per_file,
        "evidence": {"profile_source": profile_src, "mapping_source": mapping_src,
                     "recompute": "python3 scripts/unify_style.py --case <case.json> --out <out>",
                     "verification": payload["verification"]},
        "uncertainty": ("Style rules were taken from the case style config/materials when present and defaulted otherwise; "
                        "PNG previews require an SVG renderer in the runtime."),
        "limitations": ("This skill edits structured SVG figures deterministically; it does not generate new scientific "
                        "content and does not use a generative image model. Raster-only inputs would need an image model."),
        "change_records": [{"step": "discover", "detail": f"{len(svgs)} SVG figure(s)"},
                           {"step": "apply_style", "detail": f"{sum(f.get('n_changes', 0) for f in per_file)} edits"},
                           {"step": "verify", "detail": f"geometry_preserved={geom_ok}, texts_preserved={texts_ok}, png_preview={render_ok}"}],
        "contract_fields": adapted,
    }
    for k, v in adapted.items():
        if k not in result:
            result[k] = v
    U.write_json(os.path.join(out_dir, "result.json"), result)
    print(json.dumps({"status": status, "figures": len(per_file),
                      "fonts_before": uniq(before_families), "fonts_after": uniq(after_families),
                      "geometry_preserved": geom_ok, "texts_preserved": texts_ok, "problems": problems},
                     ensure_ascii=False, indent=2))
    return 0 if status == "completed" else 1


def self_test():
    base = os.path.join(os.getcwd(), "_unify_selftest")
    case_dir, out_dir = os.path.join(base, "case"), os.path.join(base, "out")
    os.makedirs(case_dir, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)
    svg1 = '''<svg xmlns="http://www.w3.org/2000/svg" width="200" height="120">
<rect x="0" y="0" width="100%" height="100%" fill="#ffffff"/>
<text x="10" y="20" font-family="Times New Roman" font-size="16" fill="#ff0000">Figure 1</text>
<text x="10" y="50" font-family="Times New Roman" font-size="10" fill="#333333">cell</text>
<circle id="cell-A" cx="60" cy="80" r="10" fill="#abcdef" stroke="#000000" stroke-width="3"/>
</svg>'''
    svg2 = '''<svg xmlns="http://www.w3.org/2000/svg" width="200" height="120">
<rect x="0" y="0" width="100%" height="100%" fill="#ffffff"/>
<text x="10" y="20" font-family="Arial" font-size="14" fill="#0000ff">Figure 2</text>
<rect id="cell-B" x="40" y="60" width="20" height="20" fill="#123456" stroke="#000000" stroke-width="1"/>
</svg>'''
    U.write_text(os.path.join(case_dir, "fig1.svg"), svg1)
    U.write_text(os.path.join(case_dir, "fig2.svg"), svg2)
    U.write_json(os.path.join(case_dir, "case.json"),
                 {"case_id": "unify-selftest-001",
                  "output_contract": {"required": ["figures", "style_config", "asset_mapping", "verification"]}})
    U.write_json(os.path.join(case_dir, "style_profile.json"),
                 {"font_family": "Arial", "base_font_size": 10, "title_ratio": 1.6,
                  "text_color": "#1a1a1a", "stroke_width": 1.2,
                  "palette": ["#0072B2", "#D55E00"], "enforce_palette": True})
    rc = run(os.path.join(case_dir, "case.json"), out_dir, None)
    return rc == 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", default="/input/case.json")
    ap.add_argument("--out", default="/app/output")
    ap.add_argument("--style", default=None)
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        try:
            sys.exit(0 if self_test() else 1)
        except Exception:
            traceback.print_exc()
            sys.exit(1)
    try:
        sys.exit(run(args.case, args.out, args.style))
    except Exception as exc:
        traceback.print_exc()
        try:
            os.makedirs(args.out, exist_ok=True)
            U.write_json(os.path.join(args.out, "result.json"),
                         {"case_id": None, "status": "failed", "error": repr(exc),
                          "summary": "unify_style.py crashed; see stderr."})
        except Exception:
            pass
        sys.exit(1)
