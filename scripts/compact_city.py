"""Reuse identical contribution-city tile geometry without changing the data."""
from decimal import Decimal
import xml.etree.ElementTree as ET

NS = "{http://www.w3.org/2000/svg}"

def compact_city(source):
    root = ET.fromstring(source)
    defs = root.find(NS+"defs")
    if defs is None:
        return source
    ET.register_namespace("", NS[1:-1])
    shapes = {}
    def fmt(n):
        return format(n.normalize(), "f")
    count = 0
    for parent in list(root.iter()):
        for index, group in enumerate(list(parent)):
            children = list(group)
            if (group.tag != NS+"g" or group.attrib or len(children) != 4 or
                children[0].tag != NS+"title" or
                not (children[0].text or "").startswith("Calendar cell · level ") or
                any(p.tag != NS+"polygon" or set(p.attrib) != {"points","fill"} for p in children[1:])):
                continue
            polygons = [([tuple(map(Decimal,pair.split(","))) for pair in p.get("points").split()],p.get("fill")) for p in children[1:]]
            x,y = polygons[0][0][0]
            key = tuple((tuple((px-x,py-y) for px,py in pts),fill) for pts,fill in polygons)
            if key not in shapes:
                ident = "city-tile-"+str(len(shapes))
                shapes[key] = ident
                shape = ET.SubElement(defs,NS+"g",{"id":ident})
                for pts,fill in key:
                    ET.SubElement(shape,NS+"polygon",{"points":" ".join(fmt(px)+","+fmt(py) for px,py in pts),"fill":fill})
            use = ET.Element(NS+"use",{"href":"#"+shapes[key],"x":fmt(x),"y":fmt(y)})
            use.append(children[0])
            use.tail = group.tail
            parent.remove(group);parent.insert(index,use)
            count += 1
    return ET.tostring(root,encoding="unicode") if count else source
