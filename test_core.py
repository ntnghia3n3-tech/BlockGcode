"""Kiem tra nhanh phan loi: python3 test_core.py"""
import math, re
from core import *

def block(kind, gen=None, **params):
    g = {k: d for k, _, d in GENERAL}; g.update(gen or {})
    p = {k: d for k, _, d in FIELDS[kind]}; p.update(params)
    return {"type": kind, "name": "Khối (thử) đ", "enabled": True, "params": p, "general": g}

def moves(code):
    pos = {"X": 0.0, "Y": 0.0, "Z": 7.0}
    for line in code.splitlines():
        m = re.match(r"G([0-3])( G9)? ", line)
        if not m: continue
        old = dict(pos)
        for a, v in re.findall(r"([XYZ])(-?[\d.]+)", line): pos[a] = float(v)
        r = re.search(r" R(-?[\d.]+)", line)
        yield int(m[1]), old, dict(pos), float(r[1]) if r else None

def check(code):
    assert code.isascii()
    for line in code.splitlines():
        assert "(" not in line, line
        assert len(re.findall(r"\bG[0-3]\b", line)) <= 1, line
    for c, a, b, r in moves(code):
        if c >= 2:
            arc_center(a["X"], a["Y"], b["X"], b["Y"], r, c == 2)

# Box: cac bo so tung lam vong lap treo
for tool, ov, dy, d in [(2, 30, 23, "X"), (2, 40, 14, "X"), (2, 40, 20, "Y"), (3.175, 70, 17, "Y")]:
    check(build_program([block("box", {"tool": tool, "overlap": ov, "zstep": 0.3}, dx=dy, dy=dy, direction=d)]))
check(build_program([block("tube", {"tool": 3.175, "repeat": 3, "offx": 20, "wait": 2}, rmax=8, rmin=2)]))
check(build_program([block("tube", {"tool": 4}, rmax=2)]))
pts = "1: 0,0,0,0\n2: 10,0,1,5\n3: 10,10\n4: 0,10,-1,-6\n5: 0,0"
for inv in (False, True):
    check(build_program([block("points", points=pts, invert=inv, dz=0.3)]))
open("t.cur", "w").write("3\n0\n5\n5\n0\n0\n5\n")
check(build_program([block("file", {"repeat": 2, "offy": 10}, path="t.cur")]))
for female in (False, True):
    for left in (False, True):
        code = build_program([block("thread", {"tool": 4}, major=20, minor=17, pitch=2.5, dz=6,
                                    female=female, left=left)])
        check(code)
        radii = [math.hypot(b["X"], b["Y"]) for c, a, b, r in moves(code) if c >= 2]
        want = 20/2 - 2 if female else 17/2 + 2
        assert abs((max if female else min)(radii) - want) < 1e-3
        assert abs(min(b["Z"] for _, _, b, _ in moves(code)) + 6) < 1e-6
print("OK")

# Duong ve phai khop vung cat va cung tron nam dung ban kinh
path = toolpath(block("thread", {"tool": 4}, major=20, minor=17, pitch=2.5, dz=5))
cut = [p for c, run in path if c for p in run]
assert abs(min(p[2] for p in cut) + 5) < 1e-6
assert abs(max(math.hypot(p[0], p[1]) for p in cut) - 12.5) < 1e-3
assert toolpath(dict(block("box"), enabled=False))
print("OK ve")

# Bien vung cat: hop 20 x 15, dao 4 -> dung kich thuoc, goc luon ban kinh 2
import outline
loops = outline.contours(toolpath(block("box", x0=0, y0=0, dx=20, dy=15)), 2)
pts = [p for loop in loops for p in loop]
assert len(loops) == 1
assert abs(min(p[0] for p in pts) + 20) < 0.05 and abs(max(p[0] for p in pts)) < 0.05
assert abs(min(math.dist(p, (0, 0)) for p in pts) - 2 * (math.sqrt(2) - 1)) < 0.05
ring = outline.contours(toolpath(block("tube", rmin=3, rmax=9)), 2)
radii = sorted(sum(math.hypot(*p) for p in loop) / len(loop) for loop in ring)
assert len(radii) == 2 and abs(radii[0] - 3) < 0.05 and abs(radii[1] - 9) < 0.05
print("OK bien")

# Hai ngon ngu: thong bao doi theo, G-code khong doi
import lang, core
one = [block("box", x0=0, y0=0)]
codes = []
for code, word in (("vi", "không phải là số"), ("en", "is not a number")):
    lang.current = code
    codes.append(core.build_program(one))
    try:
        core.to_number("a", "X")
    except ValueError as e:
        assert word in str(e)
    else:
        raise AssertionError("khong bao loi")
lang.current = "vi"
assert codes[0] == codes[1]
print("OK ngon ngu")

# Xuong xoan oc: khong con nhat G1 chi co Z (tru vong chay min cua hop), khong ra ngoai vung cat
for kind, extra in (("box", dict(x0=0, y0=0, smooth=False)), ("tube", dict(rmin=0, rmax=6))):
    a, b = block(kind, **extra), block(kind, entry="helix", **extra)
    ga, gb = core.build_program([a]), core.build_program([b])
    assert re.search(r"(?m)^G1 G9 Z", ga) and not re.search(r"(?m)^G1 G9 Z", gb)
    assert re.search(r"(?m)^G3 .*Z-", gb)
    assert ga.split(";Estimated")[0] == gb.split(";Estimated")[0]      # cung pham vi cat
print("OK xoan oc")

# Trochoidal: tam dao khong ra ngoai vung, du hai huong va ca hai cach xuong
for d in ("X", "Y"):
    for entry in ("plunge", "helix"):
        blk = block("box", x0=0, y0=0, direction=d, motion="troch", entry=entry)
        pts = [q for cut, run in toolpath(blk) if cut for q in run]
        assert min(q[0] for q in pts) >= -18 - 1e-3 and max(q[0] for q in pts) <= -2 + 1e-3
        assert min(q[1] for q in pts) >= -13 - 1e-3 and max(q[1] for q in pts) <= -2 + 1e-3
        assert core.build_program([blk]).count("G3") > 100
    blk = block("tube", rmin=3, rmax=12, motion="troch", entry=entry)
    radii = [math.hypot(q[0], q[1]) for cut, run in toolpath(blk) if cut for q in run]
    assert min(radii) >= 5 - 0.01 and max(radii) <= 10 + 0.01
print("OK trochoidal")

# Nhap JSON CAD: lo, hoc trong long; hinh tren bien di vao duong cat roi (khoi Diem)
import cadjson, geo2d
G = {k: d for k, _, d in core.GENERAL}
def cyl(r, x, y, h=10, z=0):
    return {"operation": "subtract", "shape": {"type": "cylinder", "radius": r, "height": h, "position": [x, y, z]}}
def rect(a, b, h, z, x=0, y=0):
    return {"operation": "subtract", "shape": {"type": "box", "length": a, "width": b, "height": h, "position": [x, y, z]}}
model = {"schema_version": "1.0", "name": "t", "units": "mm",
         "base": {"type": "box", "length": 100, "width": 60, "height": 10},
         "operations": [cyl(2.5, -35, -15), rect(20, 10, 4, 5), cyl(10, 50, 0)]}
blocks, _, _ = cadjson.import_model(model, G)
assert [b["type"] for b in blocks] == ["tube", "box", "points"]
assert blocks[0]["params"]["dz"] == 10.1 and blocks[1]["params"]["dz"] == 2 and blocks[2]["params"]["dz"] == 10.1
core.build_program(blocks)
def gap(q):          # khoang cach den bien that: chu nhat 100 x 60 khuyet nua tron R10 ben phai
    inside = abs(q[0]) < 50 and abs(q[1]) < 30 and math.dist(q, (50, 0)) > 10
    edges = [((-50, -30), (-50, 30)), ((-50, 30), (50, 30)), ((-50, -30), (50, -30)), ((50, 10), (50, 30)), ((50, -30), (50, -10))]
    d = min(geo2d.distance({"a": a, "b": b, "c": None}, q) for a, b in edges)
    d = min(d, geo2d.distance({"a": (50, 10), "b": (50, -10), "c": (50, 0), "r": 10, "ccw": True}, q))
    return -d if inside else d
for cut_, run in toolpath(blocks[2]):
    for p0, p1 in zip(run, run[1:]) if cut_ else []:
        assert abs(gap(p1[:2]) - 2) < 0.01, p1
# mat duoi: khoi 'Mat duoi' tao san nhung tat, toa do y doi dau
low = cadjson.import_model(dict(model, operations=[rect(12, 10, 1, -5, y=8)]), G)
assert "WARNING" in low[1] and [(b["type"], b["enabled"]) for b in low[0]] == [("points", True), ("box", False)]
assert low[0][1]["params"]["dz"] == 0.5
ys = [p[1] for c, run in toolpath(low[0][1]) if c for p in run if p[2] < -0.4]
assert -11.01 < min(ys) and max(ys) < -4.99, (min(ys), max(ys))   # tam dao trong hoc y = -13..-3
small = {"operation": "subtract", "shape": {"type": "triangular_prism", "height": 12, "vertices": [[0, 0], [5, 0], [0, 5]]}}
for bad in (cyl(1, 0, 0), small,
            rect(9, 9, 2, 0), {"operation": "subtract", "shape": {"type": "cylinder", "radius": 5, "height": 10, "rotation": 90}},
            cyl(1.5, 20, 0)):
    try:
        cadjson.import_model(dict(model, operations=[bad]), G)
    except ValueError:
        pass
    else:
        raise AssertionError(bad)
try:       # ranh bien hep hon dao: phai bao loi chu khong cat lem
    cadjson.import_model(dict(model, operations=[rect(3, 20, 12, 0, y=30)]), G)
except ValueError:
    pass
else:
    raise AssertionError("ranh hep")
print("OK json cad")

# Hoc tam giac (co goc nhon): tam dao khong lem thanh, va khong sot day
V = [[-20.0, -10.0], [25.0, -10.0], [-5.0, 8.0]]
wedge = {"operation": "subtract", "shape": {"type": "triangular_prism", "height": 4, "vertices": V, "position": [0, 0, 5]}}
blocks = cadjson.import_model(dict(model, operations=[wedge]), G)[0]
assert [b["type"] for b in blocks] == ["area", "points"] and blocks[0]["params"]["dz"] == 2
sides = [{"a": a, "b": b, "c": None} for a, b in zip(V, V[1:] + V[:1])]
floor = [(p0[:2], p1[:2]) for cut_, run in toolpath(blocks[0]) if cut_
         for p0, p1 in zip(run, run[1:]) if abs(p0[2] + 2) < 1e-6 and abs(p1[2] + 2) < 1e-6]
assert floor
for p0, p1 in floor:
    for q in (p0, p1):
        assert geo2d.inside(("poly", V), q) and min(geo2d.distance(e, q) for e in sides) > 2 - 0.01, q
tracks = [{"a": p, "b": q, "c": None} for p, q in floor if math.dist(p, q) > 1e-6]
grid = [(x / 4, y / 4) for x in range(-80, 101) for y in range(-40, 33)]
core_area = [q for q in grid if geo2d.inside(("poly", V), q) and min(geo2d.distance(e, q) for e in sides) >= 2]
assert core_area and all(min(geo2d.distance(e, q) for e in tracks) <= 2.01 for q in core_area)
print("OK hoc tam giac")

# add: tru loi tren mat va tai noi ra ngoai bien
def plus(shape):
    return {"operation": "add", "shape": shape}
boss = plus({"type": "cylinder", "radius": 8, "height": 3, "position": [0, 0, 6.5]})
ear = plus({"type": "box", "length": 20, "width": 10, "height": 10, "position": [0, 35, 0]})
hole = cyl(3, 0, 0, h=30)
blocks = cadjson.import_model(dict(model, operations=[boss, ear, cyl(5, -30, 0), hole]), G)[0]
assert [b["type"] for b in blocks] == ["tube", "tube", "area", "points"], [b["name"] for b in blocks]
assert [(b["params"]["z0"], b["params"]["dz"]) for b in blocks[:3]] == [(0.0, 13.1), (0.0, 13.1), (0.0, 3.0)]
assert blocks[3]["params"]["dz"] == 13.1
core.build_program(blocks)
for c, run in toolpath(blocks[2]):           # quanh tru loi: tam dao khong vao gan hon R + 8, ke ca khi cat
    for p in run if c else []:
        r = math.hypot(p[0], p[1])
        assert p[2] > -1e-6 or r > 10 - 0.02 or r <= 1 + 0.02, p      # trong lo giua tru duoc phep
for c, run in toolpath(blocks[2]):           # chay nhanh phai o tren dinh phan loi
    for p0, p1 in zip(run, run[1:]) if not c else []:
        if math.dist(p0[:2], p1[:2]) > 1e-6:
            assert min(p0[2], p1[2]) > 0, (p0, p1)
pts = [p for b in blocks[:2] for c, run in toolpath(b) if c for p in run if p[2] < -12]
for p in pts:                                # lop xuyen: chi cat trong hai lo
    assert math.hypot(p[0] + 30, p[1]) < 3.01 or math.hypot(p[0], p[1]) < 1.01, p
assert pts
try:
    cadjson.import_model(dict(model, operations=[plus({"type": "cylinder", "radius": 3, "height": 3, "position": [0, 0, -6.5]})]), G)
except ValueError:
    pass
else:
    raise AssertionError("loi mat duoi")
# co hep 1,3 mm giua thanh va mieng ham ho: dao phai duoc ra ngoai bien de don sach
neck = dict(model, base={"type": "box", "length": 60, "width": 30, "height": 4},
            operations=[cyl(12.7, 30, 0), rect(12, 30, 1, -2, x=22)])
b = [x for x in cadjson.import_model(neck, G)[0] if not x["enabled"]]
floor = [(p, q) for x in b for c, run in toolpath(x) if c for p, q in zip(run, run[1:])
         if abs(p[2] + 0.5) < 1e-6 and abs(q[2] + 0.5) < 1e-6 and p[:2] != q[:2]]
assert min(geo2d.distance({"a": p[:2], "b": q[:2], "c": None}, (16.5, 0)) for p, q in floor) < 2.01
# lat quanh truc Y: x doi dau, y giu nguyen
side = dict(model, operations=[rect(12, 10, 1, -5, x=20, y=8)])
for axis, cx, cy in (("X", 20, -8), ("Y", -20, 8)):
    b = cadjson.import_model(side, G, axis)[0][1]
    pts = [p for c, run in toolpath(b) if c for p in run if p[2] < -0.4]
    mid = [(min(p[i] for p in pts) + max(p[i] for p in pts)) / 2 for i in (0, 1)]
    assert abs(mid[0] - cx) < 0.1 and abs(mid[1] - cy) < 0.1, (axis, mid)
print("OK add va mat duoi")

# Cac loi tim ra bang mo phong cat phoi ao (0.9)
def names(ops, base=None, **g):
    return cadjson.import_model(dict(model, base=base or model["base"], operations=ops), dict(G, **g))[0]
step = names([rect(3, 60, 4, 5, x=48.5)])                 # bac hep hon dao nhung ho ra canh
assert [b["type"] for b in step] == ["box", "points"]
xs = [p[0] for c, run in toolpath(step[0]) if c for p in run if p[2] < -1.9]
assert min(xs) > 49 - 0.01
low = names([rect(120, 80, 4, 5)])                         # ha ca mat tren 2 mm: phoi con day 8
assert low[-1]["params"]["dz"] == 8.1
names([cyl(5, 20, 25, h=4, z=4)])                          # hoc tiep xuc canh y = 30
fit = names([boss, cyl(2, -30, 0, h=30)])                  # lo dung bang dao khi co add
assert any(math.dist(p[:2], (-30, 0)) < 0.01 and p[2] < -13 for b in fit[:-1] for c, run in toolpath(b) if c for p in run)
# bac thu hai: G0 xuong khong duoc cham dai phoi sot ngoai bien (bac truoc phai quet het cho bac sau di toi)
import area
ops = [plus({"type": "cylinder", "radius": 3, "height": 4, "position": [-25, 15, 0]}),
       {"operation": "subtract", "shape": {"type": "triangular_prism", "height": 1, "position": [-18.5, 13, 1.5],
                                           "vertices": [[-5, -4], [5, -4], [0, 6]]}},
       plus({"type": "cylinder", "radius": 3, "height": 2, "position": [1.5, -6, 3]})]
b = names(ops, {"type": "box", "length": 50, "width": 30, "height": 4}, tool=2.0)
def floor_of(block):
    z = -block["params"]["dz"] + block["params"]["z0"]
    return [{"a": p[:2], "b": q[:2], "c": None} for c, run in toolpath(block) if c for p, q in zip(run, run[1:])
            if abs(p[2] - z) < 1e-6 and abs(q[2] - z) < 1e-6 and math.dist(p[:2], q[:2]) > 1e-6]
levels = [x for x in b if x["type"] == "area"]
first = [s for x in b if x["type"] != "points" and x["params"]["z0"] == 0 for s in floor_of(x)]
deeper = [s for x in levels if x["params"]["z0"] < 0 for s in floor_of(x)]
assert deeper
for s in deeper:
    for k in range(24):
        q = (s["a"][0] + 0.95 * math.cos(k * math.pi / 12), s["a"][1] + 0.95 * math.sin(k * math.pi / 12))
        assert min(geo2d.distance(e, q) for e in first) < 1.03, q
# lo cat qua bien khi co add: khong duoc sinh them bac xuyen thung gia
assert [b["type"] for b in names([boss, cyl(9, 20, 28, h=30)])][-2:] == ["area", "points"]
print("OK loi tu mo phong")

# Vau giu: ngoai vau cat dung het chieu sau, tren vau dao khong thap hon dinh vau, du so vau va be rong
from core import FIELDS
def pts_block(points, g=None, **p):
    base = {k: d for k, _, d in FIELDS["points"]}
    return {"type": "points", "name": "p", "enabled": True, "general": dict(G, **(g or {})), "params": dict(base, points=points, **p)}
ring = "1: 20, 0, 1, 20\n2: -20, 0, 1, 20\n3: 20, 0, 0, 0\n"
square = "1: 0, 0, 0, 0\n2: 0, 30, 0, 0\n3: 40, 30, 0, 0\n4: 40, 0, 0, 0\n5: 0, 0, 0, 0\n"
big = "1: 20, 0, 1, -20\n2: 0, 20, 1, 20\n3: 20, 0, 0, 0\n"
for shape in (ring, square, big):
    plain = [p for c, run in toolpath(pts_block(shape, dz=3)) if c for p in run]
    for inv in (False, True):
        b = pts_block(shape, {"zstep": 0.5}, dz=3, tabs=4, tabw=3, tabh=1, invert=inv)
        core.build_program([b])
        raised = 0.0
        for c, run in toolpath(b):
            for p0, p1 in zip(run, run[1:]) if c else []:
                near = min(geo2d.distance({"a": u[:2], "b": v[:2], "c": None}, p1[:2]) for u, v in zip(plain, plain[1:]) if u[:2] != v[:2])
                assert near < 0.05, (p1, near)              # van di dung duong cu
                if p0[2] == p1[2] == -2 and math.dist(p0, p1) > 0:
                    raised += math.dist(p0, p1)
        # lop -2 chay ca vong + 2 lop duoi moi lop 4 vau dai 7
        loop = {ring: 2 * math.pi * 20, square: 140, big: 2 * math.pi * 20}[shape]
        assert abs(raised - loop - 2 * 4 * 7) < 0.6, (raised, loop)
for bad in (dict(tabs=40), dict(tabs=2, tabh=3), dict(tabs=2, tabw=0), dict(tabs=-1)):
    try:
        core.build_program([pts_block(square, **dict(dict(dz=3, tabw=3, tabh=1), **bad))])
    except ValueError:
        pass
    else:
        raise AssertionError(bad)
assert core.build_program([pts_block(square, dz=3)]) == core.build_program([pts_block(square, dz=3, tabw=9)])
print("OK vau giu")

# Dao: chi dung dung khoi, dung may khi doi dao
def bl(kind, g, **p):
    return {"type": kind, "name": kind, "enabled": True, "general": dict(G, **g), "params": dict({k: d for k, _, d in FIELDS[kind]}, **p)}
TH = dict(ttype="thread", tool=6.0, tneck=4.0)
hole = bl("tube", {}, rmax=4.25, dz=10)
thr = bl("thread", TH, minor=8.5, major=10, pitch=1.5, dz=8, female=True)
code = core.build_program([hole, bl("tube", {}, x0=30), thr]).split("\n")
assert code.count("M0") == 1 and code[code.index("M0") + 1].startswith(";Block: thread")
i = code.index("M0")
assert "M5" in code[i - 4:i] and [l for l in code[i:] if l.startswith("G0")][0].startswith("G0 Z")
assert "M0" not in core.build_program([hole, hole]).split("\n")
for bad in (bl("box", TH), bl("points", TH), bl("box", dict(ttype="vbit", tool=6.0)), bl("thread", dict(ttype="ball")),
            bl("points", dict(ttype="vbit", tool=6.0, tangle=90.0), dz=3.5),            # sau qua phan con
            bl("thread", dict(TH, tneck=5.0), minor=8.5, major=10, pitch=1.5),           # co dao ca
            bl("thread", dict(TH, tneck=0.0), minor=8.5, major=11, pitch=1.0)):          # rang rong hon buoc
    try:
        core.build_program([bad])
    except ValueError:
        pass
    else:
        raise AssertionError(bad)
core.build_program([bl("points", dict(ttype="vbit", tool=6.0, tangle=90.0), dz=2.9)])
assert abs(core.cut_radius(dict(G, ttype="vbit", tool=6.0, tangle=90.0, tneck=0.2), 1) - 1.1) < 1e-9
print("OK dao")

# Tu bu do sau ren: rang nhon 60 do, ranh tai duong kinh danh nghia rong P/8 (trong), P/4 (ngoai)
import json, os, tempfile
P = 1.5
for female, flat in ((True, P / 8), (False, P / 4)):
    m = bl("thread", dict(TH, tneck=3.0), major=10, minor=10 - 1.0825 * P, pitch=P, dz=6, female=female, autocomp=True)
    reach = [math.hypot(p[0], p[1]) + (3 if female else -3) for c, run in toolpath(m) if c for p in run]
    past = max(reach) - 5 if female else (10 - 1.0825 * P) / 2 - min(reach)
    assert abs(2 * past * math.tan(math.radians(30)) - flat) < 2e-3, (female, past)
off = bl("thread", TH, major=10, minor=8.5, pitch=P, autocomp=False)
assert abs(core.thread_comp(off["general"], off["params"])) < 1e-12
assert core.thread_comp(dict(G, ttype="flat"), dict(off["params"], autocomp=True)) == 0
try:
    core.build_program([bl("thread", dict(TH, tangle=55.0), major=10, minor=8.5, pitch=P, female=True, autocomp=True)])
except ValueError:
    pass
else:
    raise AssertionError("goc 55")
old = json.loads(json.dumps(off)); del old["params"]["autocomp"]
name = os.path.join(tempfile.mkdtemp(), "old.json")
core.save_project(name, [old], "")
assert core.load_project(name)[0][0]["params"]["autocomp"] is False
print("OK bu do sau ren")

# Vi du khoi Vung trong README phai chay dung: khong lem tru R8, phu het phan con lai
b = bl("area", {}, dz=1, shape='{"open":1,"domain":[[-20,-15,-20,15],[-20,15,20,15],[20,15,20,-15],[20,-15,-20,-15]],"keep":[[[8,0,-8,0,0,0,0],[-8,0,8,0,0,0,0]]]}')
core.build_program([b])
low = [(p, q) for c, run in toolpath(b) if c for p, q in zip(run, run[1:]) if p[2] == q[2] == -1 and p[:2] != q[:2]]
assert min(math.hypot(*p[:2]) for s in low for p in s) > 9.99
for x in range(-19, 20, 2):
    for y in range(-14, 15, 2):
        if math.hypot(x, y) > 8.1:
            assert min(geo2d.distance({"a": p[:2], "b": q[:2], "c": None}, (x, y)) for p, q in low) < 2.01, (x, y)
print("OK vi du khoi Vung")

# Hai bac Vung noi tiep phai cung dao
one = b
two = dict(b, params=dict(b["params"], z0=-1.0))
core.build_program([one, two])
try:
    core.build_program([one, dict(two, general=dict(two["general"], tool=3.0))])
except ValueError:
    pass
else:
    raise AssertionError("hai dao")
print("OK Vung cung dao")

# Nhieu dao: dao lon truoc, hinh co ban truoc, vung chi lam phan con lai (0.15)
import planner
def flat(*sizes):
    return [dict(ttype="flat", tool=float(d), tangle=60.0, tneck=0.0) for d in sizes]
def multi(ops, sizes, **kw):
    return cadjson.import_model(dict(model, operations=ops), G, tools=flat(*sizes), **kw)
blocks, _, notes = multi([rect(40, 30, 4, 5), cyl(2, -40, 0),
                          plus({"type": "cylinder", "radius": 8, "height": 3, "position": [36, 0, 6.5]})], (2, 8, 4))
kinds = [(b["type"], b["general"]["tool"]) for b in blocks]
sizes = [d for _, d in kinds[:-1]]
assert sizes == sorted(sizes, reverse=True) and kinds[-1] == ("points", 8.0), kinds
assert ("tube", 2.0) in kinds                             # lo D4: dao nho hon lo, khong khoan bang dao D4
for d in set(sizes):
    same = [k for k, e in kinds[:-1] if e == d]
    assert same == sorted(same, key=lambda k: k == "area"), kinds
assert planner.check_order(blocks) == []
assert core.build_program(blocks).split("\n").count("M0") == len(set(sizes)) - 1 + (sizes[-1] != 8)
pocket = [b for b in multi([rect(40, 30, 4, 5)], (8, 2))[0] if b["general"]["tool"] == 2]
assert [b["type"] for b in pocket] == ["area"]
for c, run in toolpath(pocket[0]):                        # dao nho chi vet 4 goc
    for p in run if c else []:
        assert abs(p[0]) > 20 - 6 and abs(p[1]) > 15 - 6 and abs(p[0]) < 19.01 and abs(p[1]) < 14.01, p
assert not any(b["general"]["tool"] == 2 for b in multi([rect(40, 30, 4, 5)], (8, 2), corners=False)[0])
def refused(change):
    bs, _, _ = multi([boss, plus({"type": "box", "length": 30, "width": 60, "height": 1, "position": [-35, 0, 5.5]})], (6,))
    assert any(b["type"] == "area" and b["cad"]["after"] for b in bs)
    change(bs)
    try:
        return planner.check_order(bs)
    except ValueError:
        return None
def last(bs):
    return next(i for i, b in enumerate(bs) if b["cad"]["after"])
assert refused(lambda bs: None) == []
assert refused(lambda bs: bs.insert(0, bs.pop(last(bs)))) is None                # dao thu tu
assert refused(lambda bs: bs[last(bs)]["general"].update(tool=8.0)) is None      # doi dao
assert refused(lambda bs: bs.pop(last(bs) - 1)) is None                          # xoa khoi chay truoc
assert refused(lambda bs: bs[last(bs) - 1].update(enabled=False))                # tat: chi canh bao
print("OK nhieu dao")

# Cat roi hai lan: hai nua noi nhau, phu ca vong, dung may o giua
whole = [p[:2] for c, run in toolpath(multi([cyl(10, 50, 0)], (4,))[0][-1]) if c for p in run]
for cut in cadjson.CUTS:
    one, two = multi([cyl(10, 50, 0)], (4,), cut=cut, tabs=(4, 3.0, 1.0))[0][-2:]
    assert two["params"]["pause"] and not one["params"]["pause"] and one["params"]["tabs"] == 0
    code = core.build_program([one, two]).split("\n")
    assert code.count("M0") == 1
    halves = []
    for b in (one, two):
        halves.append([{"a": p[:2], "b": q[:2], "c": None} for c, run in toolpath(b) if c
                       for p, q in zip(run, run[1:]) if p[2] == q[2] == -10.1 and p[:2] != q[:2]])
    for q in whole:
        assert min(geo2d.distance(e, q) for e in halves[0] + halves[1]) < 0.06, (cut, q)
    side = {"X-": (-52, 0), "X+": (52, 20), "Y-": (0, -32), "Y+": (0, 32)}
    for k, half in ((0, cut), (1, None)):
        for name_, q in side.items():
            near = min(geo2d.distance(e, q) for e in halves[k]) < 0.1
            assert near == ((name_ in (cut[:2], cut[2:])) == (k == 0)), (cut, k, name_)
print("OK cat roi hai lan")

# Goc lom cua bien: dao cat roi lon de lai goc luon, dao nho vet
ell = multi([rect(40, 30, 20, 0, x=40, y=25)], (10, 2))[0]
assert [b["general"]["tool"] for b in ell] == [2, 10] and ell[0]["type"] == "points"
near = min(math.dist(p[:2], (21, 11)) for c, run in toolpath(ell[0]) if c for p in run)
assert near < 0.02, near
print("OK goc bien")

# Noi ranh: moi lop chay duong ngoai truoc, duong chinh sau, khong nhac dao; vau con nguyen
def cut_path(b, z):
    return [(p, q) for c, run in toolpath(b) if c for p, q in zip(run, run[1:]) if p[2] == q[2] == z and p[:2] != q[:2]]
for cut, tabs in (("once", (0, 3.0, 1.0)), ("once", (4, 3.0, 1.0)), ("X-Y+", (0, 3.0, 1.0))):
    for wide in (0.5, 1.0, 3.2):
        b = multi([cyl(10, 50, 0)], (4,), cut=cut, tabs=tabs, widen=wide)[0][-1 if cut == "once" else -2]
        low = cut_path(b, -10.1)
        away = [gap(p[:2]) for s in low for p in s]
        assert min(away) > 2 - 0.02 and max(away) < 2 + wide + 0.02, (cut, wide, min(away), max(away))
        assert abs(gap(low[0][0][:2]) - 2 - wide) < 0.02                  # duong ngoai truoc
        bridges = cut_path(b, -9.1)
        if tabs[0]:                                                        # tren ca hai duong, moi vau dai 3 + 4
            inner = sum(math.dist(p, q) for p, q in bridges if max(gap(p[:2]), gap(q[:2])) < 2.02)
            outer_ = sum(math.dist(p, q) for p, q in bridges if min(gap(p[:2]), gap(q[:2])) > 2 + wide - 0.02)
            whole_in = sum(math.dist(p, q) for p, q in cut_path(b, -9.0) if max(gap(p[:2]), gap(q[:2])) < 2.02)
            assert 4 * 7 - 0.5 < inner % whole_in and abs(inner - outer_) < 1.5 + 8 * wide, (inner, outer_)
        runs = toolpath(b)
        assert sum(1 for c, run in runs if not c) <= 3, "khong duoc nhac dao giua cac lop"
right = [gap_ for gap_ in (math.hypot(*p[:2]) for s in cut_path(pts_block(ring, dz=1, widen=-1.0), -1) for p in s)]
assert abs(min(right) - 19) < 0.01 and abs(max(right) - 20) < 0.01       # vong cung chieu kim dong ho: phai = trong
for bad in (pts_block(ring, dict(tool=4.0), widen=3.5), pts_block(ring, dict(ttype="vbit", tangle=90.0), widen=0.5, dz=1)):
    try:
        core.build_program([bad])
    except ValueError:
        pass
    else:
        raise AssertionError("noi ranh")
print("OK noi ranh")

# Thu vien: moi dao nho thong so cat; file cu chi co hinh hoc van doc duoc
import toollib
toollib.PATH = os.path.join(tempfile.mkdtemp(), "tools.json")
fast = toollib.parse(dict(ttype="flat", tool=8.0, zstep=0.5, feed=600, spindle=9000, zspeed=100))
slow = toollib.parse(dict(ttype="flat", tool=2.0, zstep=0.05))
toollib.save([fast, slow])
assert toollib.load() == [fast, slow] and toollib.find([fast, slow], dict(G, tool=2.0)) == 1
made = cadjson.import_model(dict(model, operations=[rect(40, 30, 4, 5), cyl(1.5, -40, 0)]), G, tools=toollib.load())[0]
for b in made:
    want = fast if b["general"]["tool"] == 8 else slow
    assert all(b["general"][k] == want[k] for k in toollib.KEYS), b["name"]
assert {b["general"]["tool"] for b in made} == {8.0, 2.0}
code = core.build_program(made)
assert "S9000 M3" in code and "S5000 M3" in code and "F600" in code
with open(toollib.PATH, "w") as f:
    json.dump([dict(ttype="flat", tool=3.0, tangle=60.0, tneck=0.0)], f)
assert toollib.load()[0]["zstep"] == 0.1
print("OK thu vien dao")
