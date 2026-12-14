#!/usr/bin/env python3
"""Shared SVG / raster utilities for scientific figure editing skills.

Stdlib-first: SVG is edited as XML text (no rasterisation needed for the main
deliverable). PNG previews are rendered only when a renderer (cairosvg or
rsvg-convert) actually exists; otherwise the limitation is reported honestly.

Used by unify_style.py (series style unification) and fix_labels.py (label
correction / bilingual layout).
"""
import html
import json
import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET

SVG_NS = "http://www.w3.org/2000/svg"
TEXT_TAGS = {f"{{{SVG_NS}}}text", f"{{{SVG_NS}}}tspan"}
SHAPE_TAGS = {f"{{{SVG_NS}}}path", f"{{{SVG_NS}}}rect", f"{{{SVG_NS}}}circle",
              f"{{{SVG_NS}}}ellipse", f"{{{SVG_NS}}}line", f"{{{SVG_NS}}}polyline",
              f"{{{SVG_NS}}}polygon", f"{{{SVG_NS}}}image", f"{{{SVG_NS}}}use"}


# ------------------------------------------------------------------- io
def load_json(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:
        return None


def write_json(path, data):
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)


def read_text(path):
    for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            with open(path, encoding=enc) as f:
                return f.read(), enc
        except UnicodeDecodeError:
            continue
        except Exception:
            return None, None
    return None, None


def write_text(path, text):
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def discover_files(root, exts):
    out = []
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in ("__pycache__", ".git", "node_modules")]
        for fn in fns:
            if os.path.splitext(fn)[1].lower() in exts:
                out.append(os.path.join(dp, fn))
    return sorted(out)


# ------------------------------------------------------------------- svg
def parse_svg(path):
    text, enc = read_text(path)
    if text is None:
        return None, None, None
    try:
        root = ET.fromstring(text)
    except Exception:
        # tolerate a UTF-8 BOM or XML declaration oddities
        try:
            root = ET.fromstring(text.lstrip("\ufeff"))
        except Exception:
            return None, None, text
    tree = ET.ElementTree(root)
    return tree, enc, text


def svg_write(tree, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    try:
        ET.register_namespace("", SVG_NS)
        ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    except Exception:
        pass
    tree.write(path, encoding="utf-8", xml_declaration=True)


def local_tag(elem):
    return elem.tag.split("}")[-1] if isinstance(elem.tag, str) else ""


def elem_text(elem):
    """Full visible text of an element including tspans."""
    parts = []
    if elem.text:
        parts.append(elem.text)
    for child in elem:
        if local_tag(child) in ("tspan", "text", "title"):
            parts.append(elem_text(child))
    return "".join(parts)


def set_elem_text(elem, new_text):
    """Replace an element's text content, keeping the first tspan's styling."""
    for child in list(elem):
        if local_tag(child) == "tspan":
            elem.remove(child)
    elem.text = new_text


def iter_text_elements(root):
    for elem in root.iter():
        if elem.tag in TEXT_TAGS or local_tag(elem) == "text":
            yield elem


def get_style_map(elem):
    style = {}
    raw = elem.get("style") or ""
    for part in raw.split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            style[k.strip().lower()] = v.strip()
    return style


def set_style_map(elem, style):
    if not style:
        return
    elem.set("style", ";".join(f"{k}:{v}" for k, v in style.items() if v is not None))


def get_attr(elem, name, style=None):
    if elem.get(name) is not None:
        return elem.get(name)
    style = style if style is not None else get_style_map(elem)
    return style.get(name)


def set_attr(elem, name, value):
    if value is None:
        return
    elem.set(name, str(value))


def geometry_signature(root):
    """Counts + coordinates of drawing primitives, used to prove nothing moved."""
    sig = {"shapes": 0, "texts": 0, "images": 0, "coords": []}
    for elem in root.iter():
        tag = local_tag(elem)
        if elem.tag in SHAPE_TAGS or tag in ("path", "rect", "circle", "ellipse", "line", "polyline", "polygon", "image", "use"):
            sig["shapes"] += 1
            for a in ("d", "x", "y", "cx", "cy", "r", "x1", "y1", "x2", "y2", "points", "width", "height", "href"):
                if elem.get(a) is not None:
                    sig["coords"].append(f"{tag}.{a}={elem.get(a)}")
        elif tag in ("text", "tspan"):
            sig["texts"] += 1
    sig["coords"].sort()
    return sig


def text_inventory(root):
    inv = []
    for elem in iter_text_elements(root):
        t = elem_text(elem).strip()
        if not t:
            continue
        inv.append({"text": t, "tag": local_tag(elem), "x": elem.get("x"), "y": elem.get("y"),
                    "font_size": get_attr(elem, "font-size"), "font_family": get_attr(elem, "font-family"),
                    "fill": get_attr(elem, "fill")})
    return inv


# --------------------------------------------------------------- renderers
def find_renderer():
    for mod in ("cairosvg",):
        try:
            __import__(mod)
            return mod
        except Exception:
            pass
    for exe in ("rsvg-convert", "inkscape", "resvg"):
        if shutil.which(exe):
            return exe
    return None


def render_svg_to_png(svg_path, png_path, width=None):
    """Return {'ok':bool,'renderer':str,'error':str} - never pretends."""
    renderer = find_renderer()
    if renderer == "cairosvg":
        try:
            import cairosvg
            kwargs = {"write_to": png_path}
            if width:
                kwargs["output_width"] = int(width)
            cairosvg.svg2png(url=svg_path, **kwargs)
            return {"ok": os.path.exists(png_path), "renderer": "cairosvg"}
        except Exception as e:
            return {"ok": False, "renderer": "cairosvg", "error": repr(e)}
    if renderer in ("rsvg-convert", "inkscape", "resvg"):
        try:
            if renderer == "rsvg-convert":
                cmd = [renderer, "-o", png_path, svg_path]
            elif renderer == "inkscape":
                cmd = [renderer, svg_path, "--export-type=png", f"--export-filename={png_path}"]
            else:
                cmd = [renderer, svg_path, "-o", png_path]
            subprocess.run(cmd, check=True, capture_output=True, timeout=120)
            return {"ok": os.path.exists(png_path), "renderer": renderer}
        except Exception as e:
            return {"ok": False, "renderer": renderer, "error": repr(e)}
    return {"ok": False, "renderer": None,
            "error": "no SVG renderer available (cairosvg / rsvg-convert / inkscape / resvg)"}


# ------------------------------------------------------------------ fonts
FONT_DIRS_WIN = [os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")]
FONT_DIRS_POSIX = ["/usr/share/fonts", "/usr/local/share/fonts", os.path.expanduser("~/.fonts")]
CJK_HINTS = ("cjk", "noto sans sc", "noto serif sc", "sourcehan", "source han", "simhei", "simsun",
             "microsoft yahei", "msyh", "pingfang", "wqy", "droidsansfallback", "arphic", "uming", "ukai")

FONT_CACHE = None


def discover_fonts():
    global FONT_CACHE
    if FONT_CACHE is not None:
        return FONT_CACHE
    dirs = FONT_DIRS_WIN + FONT_DIRS_POSIX
    found = []
    for d in dirs:
        if not os.path.isdir(d):
            continue
        for dp, dns, fns in os.walk(d):
            for fn in fns:
                if os.path.splitext(fn)[1].lower() in (".ttf", ".otf", ".ttc"):
                    found.append(os.path.join(dp, fn))
    FONT_CACHE = found
    return found


def find_cjk_font():
    for f in discover_fonts():
        low = os.path.basename(f).lower()
        if any(h in low for h in CJK_HINTS):
            return f
    return None


def find_font(preferred=None):
    fonts = discover_fonts()
    if preferred:
        low = str(preferred).lower()
        for f in fonts:
            if low in os.path.basename(f).lower():
                return f
    return find_cjk_font() or (fonts[0] if fonts else None)


# ------------------------------------------------------------ contract glue
def load_contract(case):
    def rec(obj, d=0):
        if d > 6:
            return None
        if isinstance(obj, dict):
            for k, v in obj.items():
                if str(k).lower() in ("output_contract", "outputcontract", "result_contract"):
                    return v
            for v in obj.values():
                if isinstance(v, (dict, list)):
                    r = rec(v, d + 1)
                    if r is not None:
                        return r
        elif isinstance(obj, list):
            for v in obj:
                if isinstance(v, (dict, list)):
                    r = rec(v, d + 1)
                    if r is not None:
                        return r
        return None
    return rec(case)


def contract_fields(contract):
    fields = []
    if isinstance(contract, dict):
        for k in ("required", "fields", "properties", "keys", "outputs"):
            if k in contract and isinstance(contract[k], list):
                fields.extend([x for x in contract[k] if isinstance(x, str)])
        fields.extend([k for k in contract.keys() if k not in ("required", "fields", "properties", "keys", "outputs")])
    elif isinstance(contract, list):
        fields.extend([x for x in contract if isinstance(x, str)])
    return list(dict.fromkeys(fields))


def case_id_of(case):
    if isinstance(case, dict):
        for k in ("case_id", "caseId", "id"):
            if k in case and isinstance(case[k], (str, int)):
                return str(case[k])
    return None


def escape_text(t):
    return html.escape(str(t), quote=False)
