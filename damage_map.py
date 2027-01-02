"""Shared schematic coordinates for the interactive and printed inspection views."""
import json
from record_utils import element_code
import math
import re
from pathlib import Path

from building_3d import building_dimensions
from building_rules import GRADES
from model_support import percent, valid

PREFIX = {"Kolon": "S", "Kiriş": "K", "Perde": "P", "Merdiven": "M"}
PALETTE = dict(zip(GRADES, ["#15803D", "#2563EB", "#D97706", "#EA580C", "#991B1B"]))
NOTICE = ("Akslar taban alanından, konumlar kat ve eleman kodundan türetilmiştir. "
          "Şema gerçek statik projedeki konumları göstermez. Gri elemanlar için eşleşen kayıt yoktur.")


def build_scene(floors, area, elements, photos):
    dims = building_dimensions(floors, area)
    nx, ny = [max(2, round(dims[key] / 5) + 1) for key in ("width_m", "depth_m")]
    dx, dy = dims["width_m"] / (nx-1), dims["depth_m"] / (ny-1)
    height = dims["story_height_m"]
    levels = ["Zemin"] + [str(i) for i in range(1, floors)]
    if any(e["floor"] == "Bodrum" for e in elements):
        levels.insert(0, "Bodrum")
    x_count = (nx-1)*ny
    spans = x_count + nx*(ny-1)
    limits = {"S": nx*ny, "K": spans, "P": spans, "M": (nx-1)*(ny-1)}

    def shape(kind, n, level):
        # Origin is the bottom-left corner of the plan. X changes fastest.
        z = level*height
        if kind == "S":
            x, y = (n % nx)*dx, (n // nx)*dy
            return [[x,y,z], [x,y,z+height]]
        if kind == "M":
            x, y = (n % (nx-1))*dx, (n // (nx-1))*dy
            return [[x+dx*u,y+dy*v,z+h*height] for u,v,h in
                    ((.12,.32,0),(.12,.68,0),(.88,.68,1),(.88,.32,1))]
        if n < x_count:
            x, y = n % (nx-1), n // (nx-1)
            u, v = x+1, y
        else:
            x, y = (n-x_count) % nx, (n-x_count) // nx
            u, v = x, y+1
        points = [[x*dx,y*dy,z+height], [u*dx,v*dy,z+height]]
        if kind == "P":
            points += [[u*dx,v*dy,z], [x*dx,y*dy,z]]
        return points

    # A light reference frame, without inventing unobserved walls or stairs.
    frame = []
    stride = max(1, math.ceil(max(nx, ny)/10))
    xs = sorted(set(range(0,nx,stride)) | {nx-1})
    ys = sorted(set(range(0,ny,stride)) | {ny-1})
    for level in range(len(levels)):
        z = (level+1)*height
        for i in xs:
            frame.append([level, [[i*dx,0,z],[i*dx,dims["depth_m"],z]]])
            for j in ys:
                frame.append([level, shape("S", j*nx+i, level)])
        for j in ys:
            frame.append([level, [[0,j*dy,z],[dims["width_m"],j*dy,z]]])

    issues, marks, slots = [], [], {}
    if not elements and any(r.get("include_in_building") and r.get("final_grade") in GRADES
                            and r.get("element_type") in PREFIX for r in photos):
        issues.append("Elemanlar birleştirilemedi. Aynı kattaki kodları ve eleman türlerini kontrol edin.")
    refs = {}
    for i, r in enumerate(photos, 1):
        if r.get("include_in_building") and r.get("final_grade") in GRADES:
            key = (str(r.get("floor")).strip(), element_code(r.get("element_code")).casefold(), r.get("element_type"))
            refs.setdefault(key, []).append(i)
    for e in elements:
        floor, typ, code = e["floor"], e["element_type"], e["element_code"].strip()
        prefix = PREFIX[typ]
        label = f"{floor} / {code} · {typ}"
        match = re.fullmatch(prefix + r"([0-9]{1,6})", code.upper())
        if floor not in levels:
            issues.append(label + " — kat model dışında.")
        elif not match or not 1 <= int(match[1]) <= limits[prefix]:
            issues.append(label + f" — kod aralığı {prefix}01–{prefix}{limits[prefix]:02}.")
        else:
            slot = (levels.index(floor), prefix, int(match[1])-1)
            slots.setdefault(slot, []).append((e, label))
    for (level, prefix, n), group in slots.items():
        if len(group) > 1:
            issues.extend(label + " — aynı konuma birden fazla kod atanmış." for _,label in group)
            continue
        e = group[0][0]
        code, typ, floor = e["element_code"], e["element_type"], e["floor"]
        numbers = refs.get((floor, code.casefold(), typ), [])
        evidence = []
        for number in numbers:
            record = photos[number-1]
            model = record.get("model_grade")
            support = (record.get("support_index") or {}).get("value")
            if model in GRADES and valid(support):
                evidence.append(f"{number:02} · {model} desteği {percent(support)}")
        marks.append(dict(level=level, code=code, kind=typ, grade=e["confirmed_grade"],
                          photos=numbers, evidence=evidence,
                          points=shape(prefix,n,level)))
    marks.sort(key=lambda m: GRADES.index(m["grade"]), reverse=True)
    return dict(nx=nx, ny=ny, limits=limits, levels=levels, marks=marks, issues=issues,
                frame=frame, stride=stride, colors=PALETTE,
                size=[dims["width_m"], dims["depth_m"], len(levels)*height])


def interactive(scene):
    payload = json.dumps(scene, ensure_ascii=True).replace("<", r"\u003c")
    return Path(__file__).with_name("damage_view.html").read_text(encoding="utf-8").replace("__SCENE__", payload)


def draw_view(canvas, scene, x, y, width, height, angle):
    """Orthographic projection, using PDF coordinates from the bottom left."""
    from reportlab.lib.colors import HexColor
    from reportlab.pdfbase.pdfmetrics import stringWidth

    a, b = math.cos(angle), math.sin(angle)
    tilt = .42
    X, Y, Z = scene["size"]
    scale = min((width-45)/(abs(a)*X+abs(b)*Y),
                (height-36)/((abs(b)*X+abs(a)*Y)*math.sin(tilt)+Z*math.cos(tilt)))

    def project(pt):
        u, v, w = (p-s/2 for p, s in zip(pt, scene["size"]))
        return (x+width/2 + scale*(a*u-b*v),
                y+height/2 + scale*((b*u+a*v)*math.sin(tilt)+w*math.cos(tilt)))

    canvas.saveState()
    canvas.setLineWidth(max(.35, min(2.2, scale*.23)))
    canvas.setStrokeColor(HexColor("#B5C4D3"))
    for _, points in scene["frame"]:
        canvas.line(*project(points[0]), *project(points[1]))
    for mark in reversed(scene["marks"]):
        points = list(map(project, mark["points"]))
        color = HexColor(PALETTE[mark["grade"]])
        canvas.setStrokeColor(color)
        canvas.setFillColor(color)
        canvas.setLineWidth(max(2.5, min(5, scale*.6)))
        path = canvas.beginPath()
        path.moveTo(*points[0])
        for pt in points[1:]:
            path.lineTo(*pt)
        if len(points)>2:
            path.close()
        canvas.setFillAlpha(.45)
        canvas.drawPath(path, stroke=1, fill=int(len(points)>2))
        canvas.setFillAlpha(1)
    occupied = []
    canvas.setFont("b", 7)
    for mark in scene["marks"]:
        points = list(map(project, mark["points"]))
        u, v = [sum(axis)/len(points) for axis in zip(*points)]
        label = mark["code"] + " · " + mark["grade"]
        size = stringWidth(label, "b", 7)+8
        color = HexColor(PALETTE[mark["grade"]])
        for k in range(36):
            left = min(x+width-size-2, max(x+2, u+(8 if k%2==0 else -size-8)))
            bottom = v-6 + (1 if k%4<2 else -1)*((k+2)//4)*15
            if bottom < y+1 or bottom+14 > y+height:
                continue
            if any(bottom<t+14 and bottom+14>t and left<r+2 and left+size+2>l for l,t,r in occupied):
                continue
            occupied.append((left,bottom,left+size))
            canvas.setStrokeColor(color)
            canvas.setLineWidth(.65)
            canvas.line(u,v,left+size/2,bottom+6)
            canvas.setFillColor(color)
            canvas.rect(left,bottom,size,12,stroke=0,fill=1)
            canvas.setFillColor(HexColor("#ffffff"))
            canvas.drawString(left+4,bottom+3.4,label)
            break
    canvas.restoreState()
