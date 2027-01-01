"""Loi sinh G-code: mo ta khoi -> quy dao dao -> G-code (Mach3/Mach4, don vi mm).

Doc theo thu tu: tham so -> Writer (moi lenh di chuyen di qua day) ->
5 ham sinh khoi -> build_program -> luu/nap du an.
"""
import json
import math
import os
import re
import unicodedata

import area
import geo2d
from lang import tr

VERSION = "0.16"      # doi so nay thi ghi them vao CHANGELOG.md
EPS = 1e-6

# ---------------------------------------------------------------- 1. Tham so
GENERAL = [  # (khoa, (nhan Viet, nhan Anh), mac dinh)
    ("ttype", ("Loại dao", "Tool type"), "flat"),
    ("tool", ("Đường kính dao (mm)", "Tool diameter (mm)"), 4.0),
    ("tangle", ("Góc dao V / răng ren (độ)", "V / thread angle (deg)"), 60.0),
    ("tneck", ("ĐK mũi V / cổ dao ren (mm)", "V tip / thread neck dia. (mm)"), 0.0),
    ("feed", ("Tốc độ cắt (mm/phút)", "Feed rate (mm/min)"), 250.0),
    ("zspeed", ("Tốc độ hạ Z (mm/phút)", "Z speed (mm/min)"), 60.0),
    ("spindle", ("Trục chính (vòng/phút)", "Spindle (rpm)"), 5000.0),
    ("overlap", ("Chồng đường (%)", "Overlap (%)"), 50.0),
    ("zstep", ("Bước Z (mm)", "Z step (mm)"), 0.1),
    ("zsafe", ("Z an toàn (mm)", "Safe Z (mm)"), 7.0),
    ("repeat", ("Số lần lặp", "Repeat"), 1),
    ("offx", ("Dời X (mm)", "Offset X (mm)"), 0.0),
    ("offy", ("Dời Y (mm)", "Offset Y (mm)"), 0.0),
    ("wait", ("Chờ nguội (s)", "Cooling wait (s)"), 0.0),
]

_X0, _Y0, _Z0 = ("x0", ("X0 (mm)",) * 2, 0.0), ("y0", ("Y0 (mm)",) * 2, 0.0), ("z0", ("Z0 (mm)",) * 2, 0.0)
_DZ = ("Chiều sâu DZ (mm)", "Depth DZ (mm)")
_MOTION = [("motion", ("Chạy ngang", "XY motion"), "straight"),
           ("rloop", ("Bán kính vòng (mm)", "Loop radius (mm)"), 0.0),
           ("step", ("Tiến mỗi vòng (mm)", "Advance per loop (mm)"), 0.0)]
FIELDS = {
    "box": [_X0, _Y0, _Z0, ("dx", ("DX (mm)",) * 2, 20.0), ("dy", ("DY (mm)",) * 2, 15.0),
            ("dz", _DZ, 1.0), ("direction", ("Hướng cắt", "Path direction"), "X"),
            ("smooth", ("Chạy mịn thành", "Smooth outline"), True),
            ("entry", ("Cách xuống sâu", "Depth entry"), "plunge"), *_MOTION],
    "tube": [_X0, _Y0, _Z0, ("rmin", ("Rmin (mm)",) * 2, 0.0), ("rmax", ("Rmax (mm)",) * 2, 6.0),
             ("dz", _DZ, 1.0), ("entry", ("Cách xuống sâu", "Depth entry"), "plunge"), *_MOTION],
    "points": [_Z0, ("dz", _DZ, 0.1), ("invert", ("Đảo chiều mỗi lớp", "Reverse each layer"), False),
               ("tabs", ("Số vấu giữ", "Holding tabs"), 0),
               ("tabw", ("Rộng vấu (mm)", "Tab width (mm)"), 3.0),
               ("tabh", ("Cao vấu (mm)", "Tab height (mm)"), 1.0),
               ("widen", ("Nới rãnh (mm)", "Widen slot (mm)"), 0.0),
               ("pause", ("Dừng máy trước khi cắt", "Stop before cutting"), False),
               ("points", ("N: X, Y, T, R",) * 2, "1: 2, 5.5\n2: 4, 3\n")],
    "area": [_Z0, ("dz", _DZ, 0.1), ("shape", ("Dữ liệu vùng", "Area data"), "")],
    "file": [("path", ("File .cur", ".cur file"), ""), _Z0, ("dz", _DZ, 1.0)],
    "thread": [_X0, _Y0, _Z0, ("dz", ("Chiều dài ren DZ (mm)", "Thread length DZ (mm)"), 3.0),
               ("pitch", ("Bước ren (mm)", "Pitch (mm)"), 1.0),
               ("minor", ("Đường kính chân (mm)", "Minor diameter (mm)"), 7.0),
               ("major", ("Đường kính đỉnh (mm)", "Major diameter (mm)"), 8.0),
               ("dr", ("Ăn thêm mỗi lát dr (mm)", "Cut per pass dr (mm)"), 0.1),
               ("autocomp", ("Tự bù độ sâu (răng nhọn 60 độ)", "Auto depth compensation (sharp 60 deg)"), True),
               ("comp", ("Bù thêm bằng tay (mm)", "Extra compensation (mm)"), 0.0),
               ("spring", ("Số lát vét thêm", "Spring passes"), 0),
               ("female", ("Ren trong", "Female (internal)"), False),
               ("left", ("Ren trái", "Left hand"), False)],
}
TITLES = {"box": ("Hộp", "Box"), "tube": ("Ống", "Tube"), "points": ("Điểm", "Points"),
          "file": ("Từ file", "From file"), "thread": ("Ren", "Thread"),
          "area": ("Vùng", "Area")}


def title(kind):
    return tr(*TITLES[kind])


def to_number(text, label, kind=float):
    """Nhan ca dau cham va dau phay thap phan, khong phu thuoc thiet lap vung."""
    try:
        v = float(str(text).strip().replace(",", "."))
    except ValueError:
        raise ValueError(tr(f"{label}: '{text}' không phải là số", f"{label}: '{text}' is not a number"))
    if not math.isfinite(v):
        raise ValueError(tr(f"{label}: giá trị không hợp lệ", f"{label}: invalid value"))
    if kind is int:
        if v != int(v):
            raise ValueError(tr(f"{label}: phải là số nguyên", f"{label}: must be a whole number"))
        return int(v)
    return v


def parse_params(spec, raw):
    out = {}
    for key, label, default in spec:
        value = raw.get(key, default)
        if isinstance(default, (bool, str)):
            out[key] = type(default)(value)
        else:
            out[key] = to_number(value, tr(*label), type(default))
    return out


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_general(g):
    for key in ("tool", "feed", "zspeed", "spindle", "zstep"):
        require(g[key] > 0, tr(f"{key} phải > 0", f"{key} must be > 0"))
    require(0 <= g["overlap"] < 100, tr("Chồng đường phải từ 0 đến dưới 100 %", "Overlap must be from 0 to below 100 %"))
    require(g["repeat"] >= 1, tr("Số lần lặp phải >= 1", "Repeat must be >= 1"))
    require(g["wait"] >= 0, tr("Thời gian chờ nguội không được âm", "Cooling wait must not be negative"))


def thread_comp(g, p):
    """Bù độ sâu theo bán kính. Đáy rãnh ren hệ mét phẳng P/8 (ren trong) hoặc P/4 (ren ngoài);
    răng nhọn phải ăn quá đường kính danh nghĩa để rãnh tại đó rộng đúng như vậy."""
    if not p["autocomp"] or g["ttype"] != "thread":
        return p["comp"]
    require(abs(g["tangle"] - 60) < 0.01, tr("Tự bù độ sâu chỉ đúng cho góc 60 độ, hãy tắt đi và bù bằng tay",
                                             "Auto compensation needs a 60 deg tool, turn it off and set it by hand"))
    flat = p["pitch"] / (8 if p["female"] else 4)
    return flat / 2 / math.tan(math.radians(30)) + p["comp"]


def check_tool(g, kind=None, p=None):
    """Kiểm hình học dao, và dao có hợp với loại khối không."""
    shape, d, angle, neck = g["ttype"], g["tool"], g["tangle"], g["tneck"]
    require(shape in TOOLS, tr("Loại dao không hợp lệ", "Invalid tool type"))
    require(d > 0, tr("Đường kính dao phải > 0", "Tool diameter must be > 0"))
    if shape in ("vbit", "thread"):
        require(0 < angle < 180, tr("Góc dao phải từ 0 đến 180 độ", "Tool angle must be between 0 and 180 deg"))
        require(0 <= neck < d, tr("Đường kính mũi hoặc cổ dao phải nhỏ hơn đường kính dao",
                                  "Tip or neck diameter must be smaller than the tool diameter"))
    if kind is None:
        return
    slope = math.tan(math.radians(angle / 2))
    if shape == "vbit":
        require(kind in ("points", "file"), tr("Dao V chỉ dùng cho khối Điểm và Từ file (khắc rãnh)",
                                               "A V-bit works only with Points and From file (engraving)"))
        require(p["dz"] <= (d - neck) / 2 / slope + EPS,
                tr(f"Dao V chỉ cắt sâu được {fmt((d - neck) / 2 / slope)} mm",
                   f"This V-bit can only cut {fmt((d - neck) / 2 / slope)} mm deep"))
    if shape == "ball":
        require(kind != "thread", tr("Dao cầu không cắt ren được", "A ball nose tool cannot cut a thread"))
    if shape == "thread":
        require(kind == "thread", tr("Dao ren chỉ dùng cho khối Ren", "A thread mill works only with Thread blocks"))
        depth = (p["major"] - p["minor"]) / 2 + thread_comp(g, p)
        require(neck == 0 or depth <= (d - neck) / 2 + EPS,
                tr(f"Cổ dao ren sẽ cạ vào phôi: ren sâu {fmt(depth)} mm, răng chỉ nhô {fmt((d - neck) / 2)} mm",
                   f"The neck would rub: thread depth {fmt(depth)} mm, tooth reach {fmt((d - neck) / 2)} mm"))
        require(2 * depth * slope <= p["pitch"] + EPS,
                tr(f"Rãnh ren rộng {fmt(2 * depth * slope)} mm, lớn hơn bước ren: giảm độ sâu hoặc góc dao",
                   f"Thread groove is {fmt(2 * depth * slope)} mm wide, more than the pitch: reduce depth or angle"))


def cut_radius(g, dz):
    """Nửa bề rộng vết cắt ở mặt trên khi dao sâu dz."""
    r = g["tool"] / 2
    if g["ttype"] == "ball" and dz < r:
        return math.sqrt(r * r - (r - dz) ** 2)
    if g["ttype"] == "vbit":
        return min(r, g["tneck"] / 2 + dz * math.tan(math.radians(g["tangle"] / 2)))
    return r


def tool_name(g):
    text = f"{tr(*TOOLS[g['ttype']])} D{fmt(g['tool'])}"
    if g["ttype"] == "vbit":
        text += tr(f", {fmt(g['tangle'])} độ, mũi {fmt(g['tneck'])}", f", {fmt(g['tangle'])} deg, tip {fmt(g['tneck'])}")
    if g["ttype"] == "thread":
        text += tr(f", {fmt(g['tangle'])} độ, cổ {fmt(g['tneck'])}", f", {fmt(g['tangle'])} deg, neck {fmt(g['tneck'])}")
    return text


def tool_short(g):
    """Tên dao thật ngắn cho cột trong danh sách khối."""
    kind = {"ball": tr("Cầu ", "Ball "), "vbit": "V ", "thread": tr("Ren ", "Thr ")}.get(g.get("ttype", "flat"), "D")
    return kind + fmt(float(g["tool"]))


def tool_code(g):
    """Tên dao ghi trong G-code: không đổi theo ngôn ngữ giao diện."""
    extra = {"vbit": f" {fmt(g['tangle'])}deg tip {fmt(g['tneck'])}",
             "thread": f" {fmt(g['tangle'])}deg neck {fmt(g['tneck'])}"}.get(g["ttype"], "")
    return f"{TOOLS[g['ttype']][1]} D{fmt(g['tool'])}{extra}"


def z_levels(z0, dz, step):
    """Cac muc Z tu tren xuong; muc cuoi dung bang z0 - dz."""
    require(dz > 0, tr("DZ phải > 0", "DZ must be > 0"))
    n = math.ceil(dz / step - EPS)
    return [z0 - min(i * step, dz) for i in range(1, n + 1)]


def spread(start, end, step):
    """Cac vi tri tu start den end, cach nhau toi da step, hai dau chinh xac."""
    n = math.ceil(abs(end - start) / step - EPS)
    sign = 1 if end >= start else -1
    return [start] + [end if i == n else start + sign * i * step for i in range(1, n + 1)]


# ---------------------------------------------------------------- 2. Writer
def fmt(v):
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def ascii_comment(text):
    """Mach3 khong chap nhan Unicode va ngoac tron trong chu thich."""
    text = text.replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return ";" + text.replace("(", "[").replace(")", "]").rstrip()


def arc_center(x0, y0, x1, y1, r, cw):
    """Tam cung cho dang R: R>0 cung <= 180 do, R<0 cung > 180 do."""
    dx, dy = x1 - x0, y1 - y0
    chord = math.hypot(dx, dy)
    require(chord > EPS, tr("Cung tròn có điểm đầu trùng điểm cuối", "Arc start and end points are the same"))
    require(abs(r) >= chord / 2 - 1e-4,
            tr(f"Bán kính {fmt(abs(r))} nhỏ hơn nửa dây cung {fmt(chord / 2)}",
               f"Radius {fmt(abs(r))} is smaller than half the chord {fmt(chord / 2)}"))
    h = math.sqrt(max(r * r - chord * chord / 4, 0.0))
    side = (-1 if cw else 1) * (1 if r > 0 else -1)
    return (x0 + dx / 2 - side * h * dy / chord, y0 + dy / 2 + side * h * dx / chord)


class Writer:
    """Ghi G-code, dong thoi theo doi vi tri, thoi gian va vung cat."""

    def __init__(self, rapid_speed=1500.0):
        self.lines, self.seconds, self.rapid_speed = [], 0.0, rapid_speed
        self.pos = [None, None, None]
        self.low, self.high = [math.inf] * 3, [-math.inf] * 3
        self.modal_f = None
        self.trace = []      # duong tam dao: [(cat?, [(x,y,z), ...]), ...]

    def _record(self, cut, points):
        if self.trace and self.trace[-1][0] == cut and self.trace[-1][1][-1] == points[0]:
            self.trace[-1][1].extend(points[1:])
        else:
            self.trace.append((cut, list(points)))

    def raw(self, line):
        self.lines.append(line)

    def _mark(self, x, y, z):
        for i, v in enumerate((x, y, z)):
            if v is not None:
                self.low[i] = min(self.low[i], v)
                self.high[i] = max(self.high[i], v)

    def _go(self, code, x, y, z, speed, extra="", length=None, via=()):
        new = [p if v is None else v for p, v in zip(self.pos, (x, y, z))]
        if length is None:
            length = math.sqrt(sum((n - p) ** 2 for n, p in zip(new, self.pos)
                                   if n is not None and p is not None))
        self.seconds += 60 * length / speed
        words = [code] + [f"{a}{fmt(v)}" for a, v in zip("XYZ", (x, y, z)) if v is not None]
        if extra:
            words.append(extra)
        if code != "G0" and speed != self.modal_f:
            words.append(f"F{fmt(speed)}")
            self.modal_f = speed
        self.lines.append(" ".join(words))
        if None not in self.pos:
            self._record(code != "G0", [tuple(self.pos), *via, tuple(new)])
        self.pos = new

    def rapid(self, x=None, y=None, z=None):
        self._go("G0", x, y, z, self.rapid_speed)

    def line(self, speed, x=None, y=None, z=None, exact=False):
        self._mark(*self.pos)
        self._go("G1 G9" if exact else "G1", x, y, z, speed)
        self._mark(*self.pos)

    def arc(self, speed, x, y, r, cw, z=None):
        x0, y0, z0 = self.pos
        cx, cy = arc_center(x0, y0, x, y, r, cw)
        a0, a1 = math.atan2(y0 - cy, x0 - cx), math.atan2(y - cy, x - cx)
        sweep = ((a0 - a1) if cw else (a1 - a0)) % (2 * math.pi)
        radius = math.hypot(x0 - cx, y0 - cy)
        length = math.hypot(radius * sweep, 0 if z is None else z - z0)
        self._mark(x0, y0, z0)
        for q in range(4):  # cac diem cuc tri cua cung
            a = q * math.pi / 2
            if ((a0 - a) if cw else (a - a0)) % (2 * math.pi) <= sweep:
                self._mark(cx + radius * math.cos(a), cy + radius * math.sin(a), None)
        steps = max(1, math.ceil(sweep / math.radians(6)))     # chi de ve
        via = []
        for i in range(1, steps):
            a = a0 + (-sweep if cw else sweep) * i / steps
            h = z0 if z is None else z0 + (z - z0) * i / steps
            via.append((cx + radius * math.cos(a), cy + radius * math.sin(a), h))
        self._go("G2" if cw else "G3", x, y, z, speed, f"R{fmt(r)}", length, via)
        self._mark(*self.pos)

    def helix(self, speed, cx, cy, r, cw, turns, z_end=None):
        """Vong tron/xoan oc tu goc 0, chia cung <= 90 do de dang R on dinh."""
        total = turns * 2 * math.pi
        z_start = self.pos[2]
        n = math.ceil(total / (math.pi / 2) - EPS)
        for i in range(1, n + 1):
            t = min(i * math.pi / 2, total)
            if t - (i - 1) * math.pi / 2 < 1e-3:
                break
            a = -t if cw else t
            z = None if z_end is None else z_start + (z_end - z_start) * t / total
            self.arc(speed, cx + r * math.cos(a), cy + r * math.sin(a), r, cw, z)

    def dwell(self, seconds):
        if seconds > 0:
            self.lines.append(f"G4 P{fmt(seconds)}")
            self.seconds += seconds


# ---------------------------------------------------------------- 3. Cac khoi
TOOLS = {"flat": ("Dao phẳng", "Flat end mill"), "ball": ("Dao cầu", "Ball nose"),
         "vbit": ("Dao V", "V-bit"), "thread": ("Dao ren", "Thread mill")}
ENTRIES = {"plunge": ("Nhấn thẳng", "Straight plunge"), "helix": ("Xoắn ốc", "Helix")}


MOTIONS = {"straight": ("Thường", "Normal"), "troch": ("Trochoidal", "Trochoidal")}
CHOICES = {"entry": ENTRIES, "motion": MOTIONS, "ttype": TOOLS}


def trochoid_settings(p, t, room):
    """None nếu chạy thường; ngược lại (bán kính vòng, bước tiến). 'room' là bề rộng còn lại cho tâm dao."""
    require(p["motion"] in MOTIONS, tr("Chạy ngang chỉ nhận straight hoặc troch",
                                       "XY motion must be straight or troch"))
    if p["motion"] == "straight":
        return None
    require(p["rloop"] >= 0 and p["step"] >= 0,
            tr("Bán kính vòng và bước tiến không được âm", "Loop radius and advance must not be negative"))
    r = min(p["rloop"] or 0.25 * t, room / 2)
    s = p["step"] or 0.1 * t
    require(r >= 0.05, tr("Không đủ chỗ cho vòng trochoidal, hãy chọn chạy Thường",
                          "No room for trochoidal loops, choose Normal motion"))
    require(s <= t, tr("Bước tiến mỗi vòng không được lớn hơn đường kính dao",
                       "Advance per loop must not exceed the tool diameter"))
    return r, s


def trochoid(w, g, centers, r):
    """Vòng tròn G3 quanh từng tâm, giữa hai vòng tiến một bước. Dao đang ở điểm góc 0 của vòng đầu."""
    for i, (cx, cy) in enumerate(centers):
        if i:
            w.line(g["feed"], x=cx + r, y=cy)
        w.helix(g["feed"], cx, cy, r, False, 1)


def check_entry(p):
    require(p["entry"] in ENTRIES, tr("Cách xuống sâu chỉ nhận plunge hoặc helix",
                                      "Depth entry must be plunge or helix"))
    return p["entry"] == "helix"


def ramp_down(w, g, cx, cy, r, z):
    """Một vòng xoắn ốc (G3) từ Z hiện tại xuống z. Phần đứng của tốc độ không vượt Z speed."""
    drop = abs(w.pos[2] - z)
    speed = g["feed"]
    if drop > EPS:
        speed = min(speed, round(g["zspeed"] * 2 * math.pi * r / drop, 1))
    w.helix(speed, cx, cy, r, False, 1, z)


def gen_box(w, p, g, ox, oy):
    t, feed, zs, safe = g["tool"], g["feed"], g["zspeed"], g["zsafe"]
    require(p["dx"] >= t - EPS and p["dy"] >= t - EPS, tr("Hộp: DX và DY phải >= đường kính dao",
                                                 "Box: DX and DY must be >= tool diameter"))
    require(p["direction"] in ("X", "Y"), tr("Hộp: hướng cắt chỉ nhận X hoặc Y",
                                           "Box: path direction must be X or Y"))
    x_hi, x_lo = p["x0"] + ox - t / 2, p["x0"] + ox - p["dx"] + t / 2
    y_hi, y_lo = p["y0"] + oy - t / 2, p["y0"] + oy - p["dy"] + t / 2
    step = t * (1 - g["overlap"] / 100)
    along_x = p["direction"] == "X"
    a_lo, a_hi = (x_lo, x_hi) if along_x else (y_lo, y_hi)   # truc cat chinh
    c_lo, c_hi = (y_lo, y_hi) if along_x else (x_lo, x_hi)   # truc buoc ngang
    cross = spread(c_hi, c_lo, step)

    spiral = check_entry(p)
    radius = min(0.4 * t, (x_hi - x_lo) / 2, (y_hi - y_lo) / 2)   # vong xoan nam gon trong long hop
    require(not spiral or p["motion"] == "troch" or radius >= 0.05,
            tr("Hộp quá hẹp để xuống xoắn ốc, hãy chọn nhấn thẳng",
               "Box too narrow for a helix entry, choose straight plunge"))

    troch = trochoid_settings(p, t, min(x_hi - x_lo, y_hi - y_lo))

    w.rapid(z=safe)
    w.rapid(x=x_hi, y=y_hi)
    w.rapid(z=p["z0"])
    a = a_hi
    levels = z_levels(p["z0"], p["dz"], g["zstep"])
    for k, z in enumerate(levels):
        if troch:           # mo ranh dau tien bang trochoidal, sau do zigzag nhu thuong
            r, step = troch
            sx, sy = w.pos[0], w.pos[1]
            ux = -1 if sx > (x_lo + x_hi) / 2 else 1     # huong tu goc vao trong
            uy = -1 if sy > (y_lo + y_hi) / 2 else 1
            if along_x:
                ends = spread(sx + ux * r, (x_lo if ux < 0 else x_hi) - ux * r, step)
                centers = [(x, sy + uy * r) for x in ends]
            else:
                ends = spread(sy + uy * r, (y_lo if uy < 0 else y_hi) - uy * r, step)
                centers = [(sx + ux * r, y) for y in ends]
            cx, cy = centers[0]
            w.line(feed, x=cx + r, y=cy)
            if spiral:
                ramp_down(w, g, cx, cy, r, z)
            else:
                w.line(zs, z=z, exact=True)
            trochoid(w, g, centers, r)
            far = a_lo if (sx if along_x else sy) == a_hi else a_hi
            w.line(feed, **({"x": far, "y": sy} if along_x else {"x": sx, "y": far}))
            w.line(feed, x=sx, y=sy)                    # vet goc va thanh ranh
        elif spiral:        # vong tron cham hai canh o goc bat dau lop, roi ve lai goc
            sx, sy = w.pos[0], w.pos[1]
            cx = sx - radius if sx > (x_lo + x_hi) / 2 else sx + radius
            cy = sy - radius if sy > (y_lo + y_hi) / 2 else sy + radius
            w.line(feed, x=cx + radius, y=cy)
            ramp_down(w, g, cx, cy, radius, z)
            w.line(feed, x=sx, y=sy)
        else:
            w.line(zs, z=z, exact=True)
        for j, c in enumerate(cross if k % 2 == 0 else cross[::-1]):
            if j:
                w.line(feed, **({"y": c} if along_x else {"x": c}))
            a = a_lo if a == a_hi else a_hi
            w.line(feed, **({"x": a} if along_x else {"y": a}))
        w.dwell(g["wait"])
    if p["smooth"]:
        w.rapid(z=safe)
        w.rapid(x=x_hi, y=y_hi)
        w.rapid(z=p["z0"])
        for z in levels:
            w.line(zs, z=z, exact=True)
            w.line(feed, x=x_lo, exact=True)
            w.line(feed, y=y_lo, exact=True)
            w.line(feed, x=x_hi, exact=True)
            w.line(feed, y=y_hi, exact=True)
    w.rapid(z=safe)


def gen_tube(w, p, g, ox, oy):
    t, feed, zs, safe = g["tool"], g["feed"], g["zspeed"], g["zsafe"]
    rmin, rmax = p["rmin"], p["rmax"]
    require(rmin >= 0, tr("Ống: Rmin không được âm", "Tube: Rmin must not be negative"))
    if rmin > 0:
        require(rmax - rmin >= t - EPS, tr("Ống: Rmax - Rmin phải >= đường kính dao",
                                          "Tube: Rmax - Rmin must be >= tool diameter"))
    else:
        require(rmax >= t / 2 - EPS, tr("Ống: Rmax phải >= bán kính dao",
                                       "Tube: Rmax must be >= tool radius"))
    cx, cy = p["x0"] + ox, p["y0"] + oy
    outer = max(rmax - t / 2, 0.0)
    inner = min(rmin + t / 2, outer)
    radii = spread(outer, inner, t * (1 - g["overlap"] / 100))
    mid = cx + (outer + inner) / 2
    spiral = check_entry(p)
    require(not spiral or outer >= 0.05,
            tr("Lỗ bằng đường kính dao thì không xuống xoắn ốc được, hãy chọn nhấn thẳng",
               "A hole of tool size cannot use a helix entry, choose straight plunge"))
    troch = trochoid_settings(p, t, outer - inner)
    start = cx + outer if spiral or troch else mid

    w.rapid(z=safe)
    w.rapid(x=start, y=cy)
    w.rapid(z=p["z0"])
    for z in z_levels(p["z0"], p["dz"], g["zstep"]):
        w.line(feed, x=start, y=cy)
        if troch:           # mo ranh vong ngoai cung bang trochoidal
            r, step = troch
            ring = outer - r
            n = max(4, math.ceil(2 * math.pi * ring / step))
            centers = [(cx + ring * math.cos(2 * math.pi * i / n),
                        cy + ring * math.sin(2 * math.pi * i / n)) for i in range(n + 1)]
            if spiral:
                ramp_down(w, g, cx + ring, cy, r, z)
            else:
                w.line(zs, z=z, exact=True)
            trochoid(w, g, centers, r)
        elif spiral:        # xuong doc theo vong ngoai; vong phang ngay sau xoa doc con lai
            ramp_down(w, g, cx, cy, outer, z)
        else:
            w.line(zs, z=z, exact=True)
        for i, r in enumerate(radii):
            if r < 1e-3:       # lo dung bang dao: chi khoan
                continue
            w.line(feed, x=cx + r, y=cy, exact=i > 0)
            w.helix(feed, cx, cy, r, cw=i > 0, turns=1)  # vong ngoai G3, trong G2
        w.dwell(g["wait"])
    w.rapid(z=safe)


def parse_points(text):
    """Moi dong 'N: X, Y' hoac 'N: X, Y, T, R' (so thap phan dung dau cham)."""
    points = []
    for number, row in enumerate(text.splitlines(), 1):
        if not row.strip():
            continue
        body = row.split(":", 1)[-1]
        parts = [s.strip() for s in body.split(",")]
        require(len(parts) in (2, 4), tr(f"Điểm dòng {number}: cần 'X, Y' hoặc 'X, Y, T, R'",
                                          f"Points line {number}: need 'X, Y' or 'X, Y, T, R'"))
        try:
            v = [float(s) for s in parts] + [0.0, 0.0]
        except ValueError:
            raise ValueError(tr(f"Điểm dòng {number}: có giá trị không phải số",
                                f"Points line {number}: a value is not a number"))
        require(v[2] in (-1, 0, 1), tr(f"Điểm dòng {number}: T chỉ nhận -1, 0, 1",
                                      f"Points line {number}: T must be -1, 0 or 1"))
        require(v[2] == 0 or v[3] != 0, tr(f"Điểm dòng {number}: cung tròn cần R khác 0",
                                            f"Points line {number}: an arc needs R not 0"))
        points.append((v[0], v[1], int(v[2]), v[3]))
    require(len(points) >= 2, tr("Điểm: cần ít nhất 2 điểm", "Points: need at least 2 points"))
    return points


def place_tabs(segments, count, length):
    """Khoảng [đầu, cuối] của các vấu theo chiều dài đường. Rải đều, ưu tiên nằm gọn trên đoạn thẳng."""
    marks, at = [], 0.0
    for s in segments:
        size = segment_size(s)[0]
        marks.append((at, at + size, s[4] == 0))
        at += size
    require(count * (length + 1) < at, tr("Đường quá ngắn cho số vấu giữ này, hãy giảm số vấu hoặc bề rộng",
                                          "Path too short for these holding tabs, use fewer or narrower tabs"))
    pitch, spans = at / count, []
    slack = (pitch - length - 1) / 2                      # xê dịch tối đa để hai vấu không chạm nhau
    for i in range(count):
        ideal, best = (i + 0.5) * pitch, None
        for a, b, straight in marks:
            if straight and b - a >= length:
                c = min(max(ideal, a + length / 2), b - length / 2)
                if abs(c - ideal) <= slack and (best is None or abs(c - ideal) < abs(best - ideal)):
                    best = c
        c = ideal if best is None else best
        spans.append((c - length / 2, c + length / 2))
    return spans


def segment_size(s):
    """(chiều dài, tâm, góc đầu, góc quét có dấu) của một đoạn; đoạn thẳng thì tâm = None."""
    x0, y0, x1, y1, kind, r = s
    if kind == 0:
        return math.dist((x0, y0), (x1, y1)), None, 0.0, 0.0
    c = arc_center(x0, y0, x1, y1, r, kind == 1)
    a0, a1 = math.atan2(y0 - c[1], x0 - c[0]), math.atan2(y1 - c[1], x1 - c[0])
    sweep = -((a0 - a1) % (2 * math.pi)) if kind == 1 else (a1 - a0) % (2 * math.pi)
    return abs(sweep) * abs(r), c, a0, sweep


def split_tabs(segments, spans):
    """Cắt đường tại mép vấu; trả về [(đoạn, có nằm trên vấu?)]."""
    out, at = [], 0.0
    for s in segments:
        size, c, a0, sweep = segment_size(s)
        cuts = [0.0] + sorted(v - at for span in spans for v in span if 0.01 < v - at < size - 0.01) + [size]
        here = s[:2]
        for u, v in zip(cuts, cuts[1:]):
            if v == size:
                there = s[2:4]
            elif c is None:
                there = (s[0] + (s[2] - s[0]) * v / size, s[1] + (s[3] - s[1]) * v / size)
            else:
                a = a0 + sweep * v / size
                there = (c[0] + abs(s[5]) * math.cos(a), c[1] + abs(s[5]) * math.sin(a))
            big = c is not None and abs(sweep) * (v - u) / size > math.pi
            r = s[5] if len(cuts) == 2 else (-abs(s[5]) if big else abs(s[5]))
            middle = at + (u + v) / 2
            out.append(((*here, *there, s[4], r), any(a <= middle <= b for a, b in spans)))
            here = there
        at += size
    return out


def to_pieces(segments):
    return [{"a": s[:2], "b": s[2:4], "c": None} if s[4] == 0 else
            {"a": s[:2], "b": s[2:4], "c": arc_center(*s[:4], s[5], s[4] == 1), "r": abs(s[5]), "ccw": s[4] != 1}
            for s in segments]


def to_segments(pieces):
    out = []
    for p in pieces:
        n = 1 if p["c"] is None else max(1, math.ceil(geo2d.sweep(p) / (math.pi / 2) - 1e-6))
        marks = [p["a"]] + [geo2d.point_at(p, k / n) for k in range(1, n)] + [p["b"]]
        kind, r = (0, 0) if p["c"] is None else (-1 if p["ccw"] else 1, p["r"])
        out += [(*a, *b, kind, r) for a, b in zip(marks, marks[1:])]
    return out


def widened(g, segments, plan, spans, widen):
    """Mỗi lớp: chạy đường song song cách ra widen trước, rồi mới chạy đường chính. Kết quả luôn là vòng kín."""
    require(g["ttype"] in ("flat", "ball"), tr("Nới rãnh chỉ dùng với dao phẳng hoặc dao cầu",
                                               "Widen slot works only with flat or ball nose tools"))
    require(abs(widen) <= 0.8 * g["tool"] + EPS, tr(f"Nới rãnh tối đa 0,8 x đường kính dao = {fmt(0.8 * g['tool'])} mm",
                                                    f"Widen slot by at most 0.8 x tool diameter = {fmt(0.8 * g['tool'])} mm"))
    closed = math.dist(segments[0][:2], segments[-1][2:4]) < 1e-3
    pieces = to_pieces(segments)
    far = geo2d.side_offset(pieces, widen, closed)
    marks, at = [], 0.0
    for p in far:
        n = max(1, math.ceil(geo2d.length(p) / 0.05))
        marks += [(at + geo2d.length(p) * k / n, geo2d.point_at(p, k / n)) for k in range(n + 1)]
        at += geo2d.length(p)

    def across(s):                              # vị trí trên đường ngoài, đối diện vị trí s của đường chính
        for p in pieces:
            size = geo2d.length(p)
            if s <= size:
                break
            s -= size
        d = geo2d.tangent(p, min(1, s / size))
        q = geo2d.add(geo2d.point_at(p, min(1, s / size)), (-d[1], d[0]), widen)
        return min(marks, key=lambda m: math.dist(m[1], q))[0]
    outside = split_tabs(to_segments(far), [tuple(sorted((across(a), across(b)))) for a, b in spans])
    main = plan if closed else [((s[2], s[3], s[0], s[1], -s[4], s[5]), tab) for s, tab in reversed(plan)]

    def link(a, b):
        return [((*a, *b, 0, 0), False)] if math.dist(a, b) > EPS else []
    return (outside + link(outside[-1][0][2:4], main[0][0][:2]) + main
            + link(main[-1][0][2:4], outside[0][0][:2]))


def follow(w, g, segments, z0, dz, invert, tabs=(0, 0.0, 0.0), widen=0.0):
    """Di theo chuoi doan (x0,y0,x1,y1,T,R) o tung muc Z (dung chung Points va File).

    tabs = (số vấu, bề rộng, chiều cao): dưới mức đỉnh vấu, dao nhấc lên đỉnh vấu khi đi qua vấu.
    """
    count, width, height = tabs
    plan, spans = [(s, False) for s in segments], []
    if count:
        require(count > 0 and width > 0 and 0 < height < dz,
                tr("Vấu giữ: số vấu, bề rộng phải > 0, chiều cao phải nhỏ hơn DZ",
                   "Holding tabs: count and width must be > 0, height must be less than DZ"))
        spans = place_tabs(segments, count, width + g["tool"])
        plan = split_tabs(segments, spans)
    if widen:
        plan, invert = widened(g, segments, plan, spans, widen), False
    top = z0 - dz + height
    feed, zs, safe = g["feed"], g["zspeed"], g["zsafe"]
    start = plan[0][0][:2]
    back = [((s[2], s[3], s[0], s[1], -s[4], s[5]), tab) for s, tab in reversed(plan)]

    w.rapid(z=safe)
    w.rapid(x=start[0], y=start[1])
    previous, forward = z0, True
    for z in z_levels(z0, dz, g["zstep"]):
        path = plan if forward else back
        if math.dist((w.pos[0], w.pos[1]), path[0][0][:2]) > EPS:  # duong ho: nhac dao, ve dau
            w.rapid(z=safe)
            w.rapid(x=path[0][0][0], y=path[0][0][1])
        if w.pos[2] > previous + EPS:
            w.rapid(z=min(previous + 0.5, safe))
        w.line(zs, z=z, exact=True)
        for (_, _, x, y, kind, r), tab in path:
            level = max(z, top) if tab else z
            if abs(w.pos[2] - level) > EPS:                # lên hoặc xuống thẳng ở mép vấu
                w.line(zs if level < w.pos[2] else feed, z=level, exact=True)
            if kind == 0:
                w.line(feed, x=x, y=y)
            else:
                w.arc(feed, x, y, r, cw=kind == 1)
        w.dwell(g["wait"])
        previous = z
        if invert:
            forward = not forward
    w.rapid(z=safe)


def gen_points(w, p, g, ox, oy):
    pts = parse_points(p["points"])
    segments = [(a[0] + ox, a[1] + oy, b[0] + ox, b[1] + oy, a[2], a[3])
                for a, b in zip(pts, pts[1:])]
    follow(w, g, segments, p["z0"], p["dz"], p["invert"], (p["tabs"], p["tabw"], p["tabh"]), p["widen"])


def gen_area(w, p, g, ox, oy):
    """Dọn một vùng theo từng lớp Z, chừa phần giữ. Z an toàn phải cao hơn Z0 của chi tiết (mặt cao nhất)."""
    t, feed, zs, safe = g["tool"], g["feed"], g["zspeed"], g["zsafe"]
    require(safe > 0, tr("Vùng: Z an toàn phải > 0 vì có thể còn phần lồi tới Z = 0",
                         "Area: safe Z must be > 0 because raised features may reach Z = 0"))
    domain, keep, open_edge, need = area.decode(p["shape"])
    region = area.Region(domain, keep, t / 2, open_edge)
    runs = area.toolpath_runs(region, min(t * (1 - g["overlap"] / 100), t / 2))
    plan = area.ordered(region, area.restrict(runs, need[0], need[1], t / 2) if need else runs)
    require(bool(plan), tr("Vùng quá hẹp so với dao", "The area is too narrow for the tool"))

    previous = p["z0"]
    w.rapid(z=safe)
    for z in z_levels(p["z0"], p["dz"], g["zstep"]):
        down = False
        for linked, run in plan:
            x, y = run[0]["a"][0] + ox, run[0]["a"][1] + oy
            if down and linked:
                w.line(feed, x=x, y=y)
            else:
                if down:
                    w.rapid(z=safe)
                w.rapid(x=x, y=y)
                w.rapid(z=min(previous + 0.5, safe))
                w.line(zs, z=z, exact=True)
                down = True
            for piece in run:
                bx, by = piece["b"][0] + ox, piece["b"][1] + oy
                if piece["c"] is None or geo2d.length(piece) < 0.05:
                    w.line(feed, x=bx, y=by)
                    continue
                n = max(1, math.ceil(geo2d.sweep(piece) / (math.pi / 2) - 1e-6))
                for k in range(1, n + 1):
                    qx, qy = geo2d.point_at(piece, k / n)
                    w.arc(feed, qx + ox, qy + oy, piece["r"], cw=not piece["ccw"])
        w.rapid(z=safe)
        w.dwell(g["wait"])
        previous = z


def read_cur(path):
    require(os.path.isfile(path), tr(f"Không tìm thấy file: {path}", f"File not found: {path}"))
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        rows = [r.strip() for r in f if r.strip()]
    require(bool(rows), tr("File .cur rỗng", "The .cur file is empty"))
    n = to_number(rows[0], tr("Số điểm trong file", "Point count in file"), int)
    require(n >= 2 and len(rows) >= 2 * n + 1, tr("File .cur thiếu dữ liệu", "The .cur file is missing data"))
    v = [to_number(r, tr("Toạ độ trong file", "Coordinate in file")) for r in rows[1:2 * n + 1]]
    return list(zip(v[:n], v[n:]))


def gen_file(w, p, g, ox, oy):
    pts = read_cur(p["path"])
    segments = [(a[0] + ox, a[1] + oy, b[0] + ox, b[1] + oy, 0, 0.0)
                for a, b in zip(pts, pts[1:])]
    follow(w, g, segments, p["z0"], p["dz"], False)


def gen_thread(w, p, g, ox, oy):
    t, feed, zs, safe = g["tool"], g["feed"], g["zspeed"], g["zsafe"]
    major, minor, pitch = p["major"], p["minor"], p["pitch"]
    require(pitch > 0 and p["dr"] > 0 and p["dz"] > 0, tr("Ren: bước ren, dr, DZ phải > 0",
                                                        "Thread: pitch, dr, DZ must be > 0"))
    require(major > minor > 0, tr("Ren: cần đường kính đỉnh > chân > 0",
                               "Thread: need major > minor > 0"))
    require(p["spring"] >= 0, tr("Ren: số lát vét thêm không được âm",
                              "Thread: spring passes must not be negative"))
    depth = (major - minor) / 2 + thread_comp(g, p)          # chieu sau theo BAN KINH
    require(depth > 0, tr("Ren: bù độ sâu làm chiều sâu <= 0",
                       "Thread: compensation makes depth <= 0"))
    n = math.ceil(depth / p["dr"] - EPS)
    cuts = [min(k * p["dr"], depth) for k in range(1, n + 1)] + [depth] * p["spring"]
    cx, cy = p["x0"] + ox, p["y0"] + oy
    if p["female"]:
        require(minor > t, tr("Ren trong: dao phải nhỏ hơn đường kính chân",
                                  "Internal thread: tool must be smaller than minor diameter"))
        base, sign = minor / 2 - t / 2, 1
        clear = max(base - 0.5, 0.0)
    else:
        base, sign = major / 2 + t / 2, -1
        clear = base + 0.5
    cw = not p["left"]                               # phai: G2 di xuong
    z_end = p["z0"] - p["dz"]

    w.rapid(z=safe)
    w.rapid(x=cx, y=cy)
    for cut in cuts:
        r = base + sign * cut
        require(r > 0.01, tr("Ren: bán kính quỹ đạo <= 0, kiểm tra đường kính chân và bù độ sâu",
                             "Thread: path radius <= 0, check minor diameter and compensation"))
        w.rapid(x=cx + clear, y=cy)
        w.rapid(z=p["z0"])
        w.line(feed, x=cx + r, y=cy)
        w.helix(feed, cx, cy, r, cw, p["dz"] / pitch, z_end)
        k = clear / math.hypot(w.pos[0] - cx, w.pos[1] - cy)   # rut theo huong kinh
        w.line(feed, x=cx + (w.pos[0] - cx) * k, y=cy + (w.pos[1] - cy) * k)
        w.rapid(z=safe)


GENERATORS = {"box": gen_box, "tube": gen_tube, "points": gen_points,
              "file": gen_file, "thread": gen_thread, "area": gen_area}


# ---------------------------------------------------------------- 4. Chuong trinh
def toolpath(block):
    """Duong tam dao cua rieng mot khoi (de ve), cung tron da chia thanh doan thang."""
    w = Writer()
    build_program([dict(block, enabled=True)], writer=w)
    return w.trace


def build_program(blocks, description="", writer=None):
    """blocks: list dict {type,name,enabled,params,general}. Tra ve chuoi G-code."""
    active = [b for b in blocks if b.get("enabled", True)]
    require(bool(active), tr("Chưa có khối nào được chọn", "No block is selected"))
    w = writer or Writer()
    last_safe, last_tool, tools, floors = None, None, [], []
    for b in active:
        try:
            g = parse_params(GENERAL, b["general"])
            p = parse_params(FIELDS[b["type"]], b["params"])
            check_general(g)
            check_tool(g, b["type"], p)
            if b["type"] == "area" and not b.get("cad"):   # khối từ JSON CAD: planner.check_order lo
                # bậc sau hạ nhanh xuống đáy bậc trước: phải cùng cỡ dao
                shape = (g["ttype"], g["tool"])
                require(not any(abs(z - p["z0"]) < 1e-3 and other != shape for z, other in floors),
                        tr("các khối Vùng nối tiếp nhau theo độ sâu phải dùng cùng một dao, nếu không dao có thể "
                           "đâm vào chỗ bậc trước chưa phay",
                           "Area blocks that follow each other in depth must use the same tool, or it may hit "
                           "stock the level above did not remove"))
                floors.append((p["z0"] - p["dz"], shape))
            require(g["zsafe"] > p["z0"], tr("Z an toàn phải cao hơn Z0", "Safe Z must be above Z0"))
            tool = tool_code(g)
            change = last_tool is not None and tool != last_tool
            pause = last_tool is not None and p.get("pause", False)
            if change or pause:                  # dừng máy để thay dao, hoặc để gá lại phôi
                w.raw("M5")
                if change:
                    w.raw(f";THAY DAO / CHANGE TOOL: {tool}")
                    w.raw(";Dat lai Z0 / Set Z0 again")
                if pause:
                    w.raw(";GA LAI PHOI, khong lam xe dich / RE-CLAMP the part, do not move it")
                w.raw(";Bam Cycle Start de chay tiep / Press Cycle Start to go on")
                w.raw("M0")
            last_tool = tool
            if tool not in tools:
                tools.append(tool)
            w.raw(ascii_comment(f"Block: {b['name']} - {tool}"))
            w.raw("G21 G90 G17 G54 G40 G49 G80 G94 G64")
            if last_safe is not None and g["zsafe"] > last_safe:
                w.rapid(z=g["zsafe"])
            w.raw(f"S{fmt(g['spindle'])} M3")
            w.modal_f = None
            for i in range(g["repeat"]):
                GENERATORS[b["type"]](w, p, g, i * g["offx"], i * g["offy"])
            w.rapid(x=0, y=0)
            last_safe = g["zsafe"]
        except ValueError as e:
            raise ValueError(tr("Khối", "Block") + f" '{b['name']}': {e}")
    w.raw("M5")
    w.raw("M30")
    head = [ascii_comment(row) for row in description.strip().splitlines()]
    head.append(";Tools: " + " | ".join(tools))
    head.append(";Center tool range:")
    for i, axis in enumerate("XYZ"):
        head.append(f";{axis} [mm]: {fmt(w.low[i])} / {fmt(w.high[i])}")
    head.append(f";Estimated running time: {w.seconds:.0f} s")
    return "\n".join(head + w.lines) + "\n"


# ---------------------------------------------------------------- 5. Luu / nap
def save_project(path, blocks, description):
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"version": 1, "description": description, "blocks": blocks},
                  f, ensure_ascii=False, indent=1)


def load_project(path):
    """Nap .json moi, hoac file Block Train .txt cua ban VB (kem .des)."""
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        text = f.read()
    if text.lstrip().startswith("{"):
        data = json.loads(text)
        for b in data["blocks"]:                       # file trước bản 0.11: giữ nguyên độ sâu ren cũ
            if b.get("type") == "thread":
                b["params"].setdefault("autocomp", False)
        return data["blocks"], data.get("description", "")
    blocks = import_vb(text)
    des, description = os.path.splitext(path)[0] + ".des", ""
    if os.path.isfile(des):
        with open(des, encoding="utf-8-sig", errors="replace") as f:
            description = f.read()
    return blocks, description


def import_vb(text):
    rows = text.splitlines()
    count = to_number(rows[0], tr("Số khối", "Block count"), int)
    size = 1 + 150 + 500
    require(len(rows) >= 1 + count * size, tr("File Block Train bị thiếu dữ liệu",
                                              "The Block Train file is missing data"))
    blocks = []
    for i in range(count):
        chunk = rows[1 + i * size: 1 + (i + 1) * size]
        name = chunk[0]
        gp = [to_number(s or 0, "GeneralPara") for s in chunk[1:151]]
        bp = [to_number(s or 0, "BlockPara") for s in chunk[151:]]
        general = {"tool": gp[1], "feed": gp[2], "spindle": gp[3], "overlap": gp[4] * 100,
                   "zstep": gp[5], "repeat": int(gp[9]) or 1, "offx": gp[10],
                   "offy": gp[11], "zsafe": gp[12], "wait": gp[13], "zspeed": gp[14]}
        kind = ["box", "tube", "points", "file", "thread"][int(bp[0])]
        if kind == "box":
            require(bp[7] in (0, 1), tr(f"Khối '{name}': hướng chạy chưa được hỗ trợ",
                                        f"Block '{name}': path direction not supported"))
            params = {"x0": bp[1], "y0": bp[2], "z0": bp[3], "dx": bp[4], "dy": bp[5],
                      "dz": bp[6], "direction": "XY"[int(bp[7])], "smooth": bp[8] == 1}
        elif kind == "tube":
            params = dict(zip(("x0", "y0", "z0", "rmin", "rmax", "dz"), bp[1:7]))
        elif kind == "points":
            n = int(bp[1])
            require(0 < n <= 100, tr(f"Khối '{name}': số điểm không hợp lệ",
                                    f"Block '{name}': invalid point count"))
            table = "".join(
                f"{j + 1}: {fmt(bp[10 + 2 * j])}, {fmt(bp[11 + 2 * j])}, "
                f"{int(bp[10 + 2 * n + j])}, {fmt(bp[10 + 3 * n + j])}\n" for j in range(n))
            params = {"z0": bp[4], "dz": bp[2], "invert": bp[3] == 1, "points": table}
        elif kind == "file":
            length = int(bp[11])
            params = {"z0": bp[3], "dz": bp[4],
                      "path": "".join(chr(int(c)) for c in bp[12:12 + length])}
        else:
            params = {"pitch": bp[1], "minor": bp[3], "major": bp[4], "female": bp[5] == -1,
                      "z0": bp[6], "dz": bp[7], "left": bp[8] == -1, "dr": bp[9],
                      "x0": bp[10], "y0": bp[11], "comp": 0.0, "autocomp": False, "spring": 0}
        blocks.append({"type": kind, "name": name, "enabled": True,
                       "params": params, "general": general})
    return blocks


def safe_filename(name):
    return re.sub(r"[^\w .-]", "_", name).strip() or "block"
