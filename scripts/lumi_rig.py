"""Build-time SVG rig using the original Lumi character geometry."""
import xml.etree.ElementTree as ET
try:
    from .generate_lumi import character, character_defs
except ImportError:
    from generate_lumi import character, character_defs

def render():
    # Only trusted local source is embedded; no external assets, scripts or SMIL.
    root = ET.fromstring(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 270 270" '
        'class="lumi-rig" aria-hidden="true" focusable="false">'
        '<defs>' + character_defs() + '</defs>'
        '<circle cx="135" cy="135" r="130" fill="#29243f" stroke="#8d78b4"/>'
        '<g transform="translate(9 0)">' + character(False) + '</g></svg>'
    )
    ns = "{http://www.w3.org/2000/svg}"
    ET.register_namespace("", ns[1:-1])
    for position in ("translate(98 112)", "translate(156 112)"):
        outer = next(e for e in root.iter(ns+"g") if e.get("transform") == position)
        eye = outer[0]
        eye.set("class", "lumi-eye")
        children = list(eye)
        if len(children) != 8:
            raise ValueError("Lumi eye geometry changed; review rig")
        iris = ET.Element(ns+"g", {"class":"lumi-pupil"})
        for node in children[1:6]:
            eye.remove(node)
            iris.append(node)
        eye.insert(1, iris)
        ET.SubElement(outer, ns+"path", {"class":"lumi-closed-eye", "d":"M-15 0Q0 10 15 0", "fill":"none", "stroke":"#493653", "stroke-width":"2.6", "stroke-linecap":"round"})
    mouth = next(e for e in root.iter(ns+"path") if e.get("d") == "M118 145Q126 150 135 144Q127 155 118 145Z")
    mouth.set("class", "lumi-mouth-normal")
    parent = next(e for e in root.iter() if mouth in list(e))
    idx = list(parent).index(mouth)
    highlight = parent[idx+1]
    highlight.set("class", "lumi-mouth-normal")
    for offset, (cls, d, fill, stroke) in enumerate([
        ("happy", "M117 143Q126 147 136 142Q128 160 117 143Z", "#a95879", "#8c496b"),
        ("surprised", "M122 145Q127 139 132 145Q135 154 127 156Q120 154 122 145Z", "#a95879", "#8c496b"),
        ("sleepy", "M122 147Q127 145 132 147", "none", "#a66e87"),
        ("focused", "M120 148L133 148", "none", "#a66e87")
    ]):
        parent.insert(idx+2+offset, ET.Element(ns+"path", {"class":"lumi-mouth-"+cls, "d":d, "fill":fill, "stroke":stroke, "stroke-width":"1.5", "stroke-linecap":"round"}))
    return ET.tostring(root, encoding="unicode")
