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
    layers = parent
    for lock in list(layers)[:4]:
        lock.set("class", "classic-lock")
    for side, transform in (("left", ""), ("right", "translate(252 0) scale(-1 1)")):
        mount = ET.Element(ns+"g", {"class":"vocal-detail", "transform":transform})
        tail = ET.SubElement(mount, ns+"g", {"class":"vocal-tail "+side})
        for curve, paint in [
            ("M66 40C36 6 9 37 13 93S33 190 2 245Q39 231 46 187C56 146 27 81 61 62Z","url(#hairShadow)"),
            ("M56 39C18 26 16 64 23 109S40 198 13 232C48 205 41 154 36 107Q30 65 59 52Z","url(#hair)"),
            ("M38 45C17 67 27 95 29 119Q23 64 42 45Z","#9ef5e8"),
            ("M49 38L60 31L72 54L60 65Z","#252c36"),
            ("M53 39L59 36L68 53L62 58Z","#70ede2"),
        ]:
            ET.SubElement(tail, ns+"path", {"d":curve, "fill":paint})
        layers.insert(0, mount)
    # 歌姬参考设定稿采用收窄的下颌和细长眼形，眼球仍使用共享控制器。
    face = next(node for node in layers if node.get("d", "").startswith("M70 64"))
    face.set("class", "classic-lock")
    portrait = ET.Element(ns+"path", {
        "class":"vocal-detail", "fill":"url(#skin)", "stroke":"#bc9395", "stroke-width":"1.1",
        "d":"M70 66Q82 34 126 36Q171 35 184 68L181 115C179 138 158 156 132 172Q126 176 120 172C92 156 75 139 71 117Z"
    })
    layers.insert(list(layers).index(face)+1, portrait)
    for outer in list(layers):
        eyes = outer.find(ns+"g[@class='lumi-eye']")
        if eyes is None:
            continue
        shape = ET.Element(ns+"g", {"class":"vocal-eye-shape"})
        for part in list(outer):
            outer.remove(part)
            shape.append(part)
        outer.append(shape)
    fringe = ET.SubElement(layers, ns+"g", {"class":"vocal-detail"})
    for curve, paint in [
        ("M114 23C101 55 112 83 141 106Q113 94 104 75Q103 94 89 109C101 87 90 55 114 23Z","url(#hair)"),
        ("M125 23C112 52 123 82 141 100Q117 80 115 55Q114 36 125 23Z","#80e5db"),
        ("M161 35Q177 59 175 85Q165 69 161 35Z","#60cec5"),
    ]:
        ET.SubElement(fringe, ns+"path", {"d":curve,"fill":paint})
    # 高光跟随瞳孔移动，眼褶随眨眼同步收合。
    for eye in root.findall(".//"+ns+"g[@class='lumi-eye']"):
        pupil = eye.find(ns+"g[@class='lumi-pupil']")
        ET.SubElement(pupil, ns+"path", {"class":"vocal-detail", "d":"M3 7l1 2 2 1-2 1-1 2-1-2-2-1 2-1Z", "fill":"#baffee"})
        ET.SubElement(eye, ns+"path", {"class":"vocal-detail", "d":"M-13 -11Q0 -19 12 -11", "fill":"none", "stroke":"#be9693", "stroke-width":".85"})
    detail = ET.SubElement(layers, ns+"g", {"class":"vocal-detail"})
    for curve, paint in [
        ("M76 133l-2 4m6-4-2 5m6-5-2 4m83-4-2 4m6-4-2 5m6-5-2 4","#df9d99"),
        ("M123 129q2-2 4-1m-6 24q5 2 10-1","#fff3ec"),
        ("M55 65Q61 38 88 29M151 29q12 10 14 19M74 118q-1 28 6 43","#c8fff2"),
        ("M46 249q13-5 21-16m119 0q7 8 20 12m-113-5 13 9m48-10-12 11","#798a97"),
        ("M116 214l8-8 8 8m-9 10 2 9","#9ef5e8"),
    ]:
        ET.SubElement(detail, ns+"path", {"d":curve,"fill":"none","stroke":paint,"stroke-width":"1.2"})
    stage_art = ET.Element(ns+"g", {"class":"vocal-detail","fill":"none","stroke":"#39c5bb","opacity":".58","stroke-linecap":"round"})
    root.insert(2,stage_art)
    ET.SubElement(stage_art, ns+"path", {"d":"M19 26v-9l8-2v9m-8 2q-5 3-6 0t6-2m8 0q-5 3-6 0t6-2M244 40l1-4 1 4 4 1-4 1-1 4-1-4-4-1Z"})
    for x,h in enumerate((3,7,12,9,16,6,3)):
        ET.SubElement(stage_art,ns+"path",{"d":f"M{242+x*3} 177v-{h}"})
    # 插画切片统一使用设定稿坐标，所有表情共用原控制器。
    illustration = ET.SubElement(root, ns+"svg", {
        "class":"vocal-portrait", "viewBox":"0 0 1312 1200",
        "width":"270", "height":"270", "preserveAspectRatio":"xMidYMid slice"
    })
    defs = ET.SubElement(illustration, ns+"defs")
    ET.SubElement(defs, ns+"image", {"id":"vocal-art","href":"./assets/lumi/vocal.jpg",
        "width":"1312","height":"1200","preserveAspectRatio":"none"})
    ET.SubElement(illustration, ns+"use", {"href":"#vocal-art"})
    def patch(name, curve, target):
        clip = ET.SubElement(defs, ns+"clipPath", {"id":name})
        ET.SubElement(clip, ns+"path", {"d":curve})
        group = ET.SubElement(target, ns+"g", {"clip-path":"url(#"+name+")"})
        ET.SubElement(group, ns+"use", {"href":"#vocal-art"})
    for name, curve in [
        ("left","M0 93Q95 57 221 71Q338 -21 332 107L228 450Q180 705 70 973L0 1090Z"),
        ("right","M1312 77Q1197 42 1105 83Q1003 0 982 111L1080 461Q1120 730 1242 980L1312 1085Z")
    ]:
        tail = ET.SubElement(illustration, ns+"g", {"class":"portrait-tail "+name})
        patch("tail-"+name, curve, tail)
    for name, curve, lid in [
        ("left","M380 470Q502 432 570 484L610 533Q527 565 454 540Z","M426 495Q494 549 590 520"),
        ("right","M724 523Q776 437 897 450L949 464L872 534Q787 550 724 523Z","M739 521Q817 540 900 478")
    ]:
        ET.SubElement(illustration, ns+"path", {"d":curve,"fill":"#f5dbd7"})
        ET.SubElement(illustration, ns+"path", {"d":lid,"stroke":"#594552","fill":"none","stroke-width":"5"})
        eye = ET.SubElement(illustration, ns+"g", {"class":"portrait-eye lumi-eye"})
        moving = ET.SubElement(eye, ns+"g", {"class":"portrait-gaze lumi-pupil"})
        patch("eye-"+name,curve,moving)
    mouth = ET.SubElement(illustration, ns+"g", {"class":"portrait-expression"})
    ET.SubElement(mouth, ns+"ellipse", {"cx":"670","cy":"695","rx":"62","ry":"20","fill":"#f9e3df"})
    for mood, curve in [("happy","M621 685Q670 710 717 681Q675 738 621 685Z"),
                        ("surprised","M656 696a13 16 0 1 0 26 0a13 16 0 1 0 -26 0"),
                        ("focused","M635 698Q668 696 704 695"),("sleepy","M646 698Q669 705 690 697")]:
        ET.SubElement(mouth, ns+"path", {"class":"lumi-mouth-"+mood,"d":curve,
            "fill":"#ae6b78" if mood in ("happy","surprised") else "none","stroke":"#975e6a","stroke-width":"2"})
    return ET.tostring(root, encoding="unicode")
