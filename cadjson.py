"""Đọc mô hình JSON-of-CAD (schema 1.0) và đổi thành các khối gia công.

Gốc máy: Z = 0 ở mặt trên chi tiết (base); X, Y giữ nguyên toạ độ trong JSON.
- Đường biên thật của chi tiết (kể cả hình khoét trên biên) cắt bằng khối Điểm sau cùng, một lần hoặc hai lần.
- planner.py chia phần còn lại: hình cơ bản (Ống, Hộp) trước, khối Vùng sau; dao lớn trước, dao nhỏ sau.
- Phần khoét ở mặt dưới: khối cho lần gá thứ hai (lật quanh trục X hoặc Y), tạo sẵn nhưng tắt.
Chưa làm được: hốc kín, phần treo, phần lồi ở mặt dưới. Khi đó KHÔNG sinh khối nào.
"""
import json
import math
import uuid

import area
import core
import geo2d
import planner
import toollib
from lang import tr

THROUGH = 0.1          # lỗ xuyên cắt sâu thêm (mm)
EPS = 1e-6
KEYS = {"box": {"length", "width", "height"}, "cylinder": {"radius", "height"},
        "triangular_prism": {"vertices", "height"}}


def _number(v, where, positive=False):
    ok = isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) < 1e6
    core.require(ok and (not positive or v > 0),
                 tr(f"{where}: giá trị số không hợp lệ ({v!r})", f"{where}: invalid number ({v!r})"))
    return float(v)


def _shape(spec, where):
    """Kiểm tra đúng như schema; khoá lạ (vd. xoay) bị từ chối chứ không bỏ qua."""
    core.require(isinstance(spec, dict) and spec.get("type") in KEYS,
                 tr(f"{where}: loại hình không hỗ trợ", f"{where}: unsupported shape type"))
    kind = spec["type"]
    extra = set(spec) - KEYS[kind] - {"type", "position"}
    core.require(not extra and KEYS[kind] <= set(spec),
                 tr(f"{where}: thiếu hoặc thừa trường ({kind})", f"{where}: missing or extra field ({kind})"))
    pos = spec.get("position", [0, 0, 0])
    core.require(isinstance(pos, list) and len(pos) == 3,
                 tr(f"{where}: position phải là [x, y, z]", f"{where}: position must be [x, y, z]"))
    out = {"type": kind, "position": [_number(v, where) for v in pos]}
    for key in KEYS[kind] - {"vertices"}:
        out[key] = _number(spec[key], where, positive=True)
    if kind == "triangular_prism":
        v = spec["vertices"]
        core.require(isinstance(v, list) and len(v) == 3 and all(isinstance(p, list) and len(p) == 2 for p in v),
                     tr(f"{where}: cần 3 đỉnh [x, y]", f"{where}: need 3 [x, y] vertices"))
        out["vertices"] = [(_number(a, where), _number(b, where)) for a, b in v]
        a, b, c = out["vertices"]
        core.require(abs(geo2d.cross(geo2d.sub(b, a), geo2d.sub(c, a))) > 1e-6,
                     tr(f"{where}: ba đỉnh thẳng hàng", f"{where}: the three vertices are collinear"))
    return out


def _outline_shape(s):
    """Hình chiếu của một khối lên mặt XY."""
    x, y, _ = s["position"]
    if s["type"] == "cylinder":
        return ("circle", (x, y), s["radius"])
    if s["type"] == "box":
        a, b = s["length"] / 2, s["width"] / 2
        return ("poly", [(x - a, y - b), (x + a, y - b), (x + a, y + b), (x - a, y + b)])
    return ("poly", [(x + u, y + v) for u, v in s["vertices"]])


def _mirror(shape, axis):
    """Lật phôi quanh trục X (y đổi dấu) hoặc quanh trục Y (x đổi dấu)."""
    sx, sy = (1, -1) if axis == "X" else (-1, 1)
    out = dict(shape)
    x, y, z = shape["position"]
    out["position"] = [sx * x, sy * y, z]
    if "vertices" in out:
        out["vertices"] = [(sx * u, sy * v) for u, v in shape["vertices"]]
    return out


class Solid:
    """Vật liệu tại mỗi điểm (x, y): các khoảng Z sau khi áp lần lượt add / subtract."""

    def __init__(self, base, ops):
        self.parts = [(True, base)] + ops
        self.outlines = [_outline_shape(s) for _, s in self.parts]
        self.cache = {}

    def intervals(self, p):
        if p not in self.cache:
            out = []
            for (adding, shape), outline in zip(self.parts, self.outlines):
                if not geo2d.inside(outline, p):
                    continue
                z = shape["position"][2]
                lo, hi = round(z - shape["height"] / 2, 6), round(z + shape["height"] / 2, 6)
                if adding:
                    for a, b in [i for i in out if i[1] >= lo - EPS and i[0] <= hi + EPS]:
                        out.remove((a, b))
                        lo, hi = min(lo, a), max(hi, b)
                    out.append((lo, hi))
                else:
                    cut = []
                    for a, b in out:
                        cut += [(u, v) for u, v in ((a, min(b, lo)), (max(a, hi), b)) if v - u > EPS]
                    out = cut
            self.cache[p] = out
        return self.cache[p]


def through_extra(general):
    """Lỗ xuyên cắt sâu thêm bao nhiêu. Dao cầu phải xuống thêm một bán kính thì thành mới đứt hẳn."""
    return THROUGH + (general["tool"] / 2 if general["ttype"] == "ball" else 0.0)


CUTS = {"X-Y+": ((-1, -1), (1, 1)), "X+Y+": ((-1, 1), (1, -1)), "X+Y-": ((1, 1), (-1, -1)),
        "X-Y-": ((1, -1), (-1, 1))}        # hai cạnh cắt trước: (góc bắt đầu, góc kết thúc), cùng chiều kim đồng hồ


def _plan_side(solid, ops, shapes, outer, depth, thickness, from_top, tools, general, corners):
    """Lập kế hoạch phay một mặt. from_top(shape) -> (độ sâu đáy hình khoét, xuyên?) hoặc None."""
    side = planner.Side(outer, depth, max(t["tool"] for t in tools) + 1)
    plan = planner.Plan(side, thickness, tools, general, corners,
                        lambda tool: through_extra(tool))
    round_ = [s for _, s in ops if s["type"] == "cylinder"]
    found = []
    for adding, s in ops:
        reach = None if adding or s["type"] != "cylinder" else from_top(s)
        if reach:
            c = tuple(s["position"][:2])
            bosses = {q["radius"] for q in round_ if q is not s and math.dist(q["position"][:2], c) < 1e-6}
            found.append((c, s["radius"], *reach, bosses))
    plan.cylinders(found)
    xs, ys = [], []
    for shape in shapes:
        if shape[0] == "poly":
            xs += [q[0] for q in shape[1]]
            ys += [q[1] for q in shape[1]]
        elif len(shapes) <= 8:                # tiếp tuyến với hình tròn: chỉ thử khi mô hình đơn giản
            xs += [shape[1][0] - shape[2], shape[1][0] + shape[2]]
            ys += [shape[1][1] - shape[2], shape[1][1] + shape[2]]
    plan.rectangles(xs, ys)
    plan.areas(shapes)
    return plan


def import_model(data, general, flip="X", tabs=(0, 3.0, 1.0), tools=None, corners=True, cut="once",
                 widen=0.0):
    """data: JSON đã đọc; general: thông số chung; flip: trục lật cho mặt dưới ("X" hoặc "Y").

    tools: các dao phẳng được phép dùng (None = chỉ dao trong general); corners: vét góc bằng dao nhỏ nhất;
    cut: "once" hoặc một khoá của CUTS (cắt rời hai lần); widen: nới rãnh cắt rời ra phía ngoài (mm).
    Mỗi dao trong tools mang theo bước Z, tốc độ, vòng quay của nó. Trả về (blocks, mô tả, các lưu ý).
    """
    core.require(isinstance(data, dict) and data.get("schema_version") == "1.0"
                 and data.get("units") == "mm" and isinstance(data.get("operations"), list),
                 tr("Không phải file JSON-of-CAD 1.0 đơn vị mm", "Not a JSON-of-CAD 1.0 file in mm"))
    base = _shape(data.get("base"), "base")
    core.require(base["type"] == "box", tr("base phải là hộp", "base must be a box"))
    core.require(flip in ("X", "Y"), tr("Trục lật chỉ nhận X hoặc Y", "Flip axis must be X or Y"))
    core.require(cut == "once" or cut in CUTS, tr("Cách cắt rời không hợp lệ", "Invalid cut-out mode"))
    general = {**{k: d for k, _, d in core.GENERAL}, **general}
    core.require(widen >= 0, tr("Nới rãnh phải >= 0", "Widen slot must be >= 0"))
    tools = sorted(({k: t[k] for k in toollib.KEYS if k in t} for t in (tools or [general])), key=lambda t: -t["tool"])
    for t in tools:
        core.check_general({**general, **t})
        core.check_tool(t)
        core.require(t["ttype"] in ("flat", "ball"),
                     tr("Nhập JSON CAD cần dao phẳng hoặc dao cầu", "CAD JSON import needs a flat or ball nose tool"))
    thick = base["height"]
    bottom = base["position"][2] - thick / 2

    ops = []                                       # (add?, hình)
    for index, item in enumerate(data["operations"], 1):
        where = tr(f"Phép {index}", f"Operation {index}")
        core.require(isinstance(item, dict) and item.get("operation") in ("add", "subtract"),
                     tr(f"{where}: operation phải là add hoặc subtract",
                        f"{where}: operation must be add or subtract"))
        ops.append((item["operation"] == "add", _shape(item.get("shape"), where)))
    solid = Solid(base, ops)
    shapes = [_outline_shape(base)] + [_outline_shape(s) for _, s in ops]

    def outline_of(solid_, shapes_):
        loops = [lp for lp in geo2d.boundary(shapes_, lambda p: bool(solid_.intervals(p))) if geo2d.area(lp) < 0]
        core.require(len(loops) == 1, tr(f"Chi tiết bị chia thành {len(loops)} mảnh, chưa làm được",
                                         f"The part splits into {len(loops)} pieces, not supported"))
        return loops[0]

    outer = outline_of(solid, shapes)
    top, recessed = _survey(solid, outer, bottom)
    height = round(top - bottom, 4)                 # bề dày phôi cần có

    def depth(p):
        spans = solid.intervals(p)
        return round(top - spans[0][1], 4) if spans else None

    def from_top(s):
        z, half = s["position"][2], s["height"] / 2
        if z - half <= bottom + EPS:
            return height, True
        return (round(top - (z - half), 4), False) if top - (z - half) > EPS else None

    front = _plan_side(solid, ops, shapes, outer, depth, height, from_top, tools, general, corners)
    problems, notes = list(front.problems), list(front.notes)
    back = None
    if recessed:
        flipped = [(adding, _mirror(s, flip)) for adding, s in ops]
        turned = _mirror(base, flip)
        under = Solid(turned, flipped)
        back_shapes = [_outline_shape(turned)] + [_outline_shape(s) for _, s in flipped]

        def under_depth(p):
            spans = under.intervals(p)
            return round(spans[0][0] - bottom, 4) if spans else None

        def from_bottom(s):
            z, half = s["position"][2], s["height"] / 2
            if z + half >= top - EPS or z + half <= bottom + EPS:
                return None
            return round(z + half - bottom, 4), False
        back = _plan_side(under, flipped, back_shapes, outline_of(under, back_shapes), under_depth, None,
                          from_bottom, tools, general, corners)
        side = tr("Mặt dưới: ", "Bottom: ")
        problems += [side + s for s in back.problems]
        notes += [side + s for s in back.notes]
    core.require(not problems, tr("Không nhập được JSON CAD:\n", "Cannot import the CAD JSON:\n")
                 + "\n".join(problems))
    blocks = front.blocks("", True, general)

    # ---- cắt rời: dao lớn nhất đi lọt mọi chỗ lõm của biên, kể cả khi nới rãnh
    def cutter_for(wider):
        for t in tools:
            try:
                found = geo2d.offset(outer, t["tool"] / 2)
                if wider:
                    core.require(wider <= 0.8 * t["tool"], tr(
                        f"Nới rãnh tối đa 0,8 x đường kính dao = {core.fmt(0.8 * t['tool'])} mm",
                        f"Widen slot by at most 0.8 x tool diameter = {core.fmt(0.8 * t['tool'])} mm"))
                    geo2d.side_offset(found, wider, True)
                return found, t
            except ValueError as e:
                problem = e
        raise problem
    core.require(widen <= 0.8 * tools[0]["tool"], tr(
        f"Nới rãnh tối đa 0,8 x đường kính dao = {core.fmt(0.8 * tools[0]['tool'])} mm",
        f"Widen slot by at most 0.8 x tool diameter = {core.fmt(0.8 * tools[0]['tool'])} mm"))
    try:
        path, cutter = cutter_for(widen)
    except ValueError:
        if not widen:
            raise
        path, cutter = cutter_for(0.0)
        widen = 0.0
        notes.append(tr("KHÔNG nới được rãnh cắt rời: biên có chỗ lõm quá hẹp.",
                        "The cut-out slot could NOT be widened: the outline has a concave spot that is too narrow."))
    extra, tool = through_extra(cutter), cutter["tool"]

    def cut_block(name, piece, **params):
        full = {key: default for key, _, default in core.FIELDS["points"]}
        full.update(z0=0.0, dz=round(height + extra, 4), points=geo2d.to_points(piece, core.fmt), widen=widen,
                    **params)
        blocks.append({"type": "points", "name": name, "enabled": True, "params": full,
                       "general": {**general, **cutter},
                       "cad": {"id": uuid.uuid4().hex, "after": [], "tool": tool,
                               "floor": round(-height - extra, 4), "lock": {}}})
    small = tools[-1]
    if corners and small["tool"] < tool - EPS:     # góc lõm của biên: dao cắt rời để lại góc lượn, dao nhỏ vét trước
        for n, piece in enumerate(_outline_corners(outer, path, tool / 2, small["tool"] / 2), 1):
            more = through_extra(small)
            full = {key: default for key, _, default in core.FIELDS["points"]}
            full.update(z0=0.0, dz=round(height + more, 4), invert=True, points=geo2d.to_points(piece, core.fmt))
            blocks.append({"type": "points", "name": tr("Vét góc biên", "Outline corner") + f" {n}", "enabled": True,
                           "params": full, "general": {**general, **small},
                           "cad": {"id": uuid.uuid4().hex, "after": [], "tool": small["tool"],
                                   "floor": round(-height - more, 4), "lock": {}}})
    name = tr("Cắt rời", "Cut out")
    if cut == "once":
        cut_block(name, path, invert=False, tabs=tabs[0], tabw=tabs[1], tabh=round(tabs[2] + extra, 4))
        notes.append(tr(f"{tabs[0]} vấu giữ, rộng {core.fmt(tabs[1])} mm, cao {core.fmt(tabs[2])} mm: cắt vấu bằng tay "
                        "sau cùng.",
                        f"{tabs[0]} holding tabs, {core.fmt(tabs[1])} mm wide, {core.fmt(tabs[2])} mm high: cut them "
                        "by hand at the end.") if tabs[0] else
                     tr("KHÔNG có vấu giữ: chi tiết rời hẳn ở lớp cuối, phải dán hoặc kẹp chặt.",
                        "NO holding tabs: the part comes loose in the last layer, glue or clamp it."))
    else:
        total = sum(geo2d.length(p) for p in path)
        a, b = (geo2d.corner_of(path, *corner) for corner in CUTS[cut])
        b += total if b < a else 0
        other = {"X-": "X+", "X+": "X-", "Y-": "Y+", "Y+": "Y-"}
        first, second = f"{cut[:2]} {cut[2:]}", f"{other[cut[:2]]} {other[cut[2:]]}"
        cut_block(f"{name} 1 ({first})", geo2d.part_of(path, a, b), invert=True)
        cut_block(f"{name} 2 ({second})", geo2d.part_of(path, b - 1, a + total + 1), invert=True, pause=True)
        notes.append(tr(f"Cắt rời hai lần: cắt hai cạnh {first}, máy dừng (M0), bạn kẹp chi tiết bằng hai cạnh đó, bấm "
                        f"Cycle Start để cắt hai cạnh {second}. Đừng làm xê dịch chi tiết; nếu có xê dịch thì phải đặt "
                        "lại gốc X, Y. Z an toàn phải cao hơn đồ kẹp. Vấu giữ không dùng ở cách này.",
                        f"Cut out in two passes: sides {first} first, the machine stops (M0), clamp the part on these two "
                        f"sides, press Cycle Start to cut sides {second}. Do not move the part; if it moves, set X, Y "
                        "zero again. Safe Z must be above the clamps. Holding tabs are not used in this mode."))

    # ---- mặt dưới: lật quanh trục X hoặc Y, khối tạo sẵn nhưng TẮT
    xs = [q[0] for q in area.polygon(outer)[1]]
    ys = [q[1] for q in area.polygon(outer)[1]]
    size_x, size_y = max(xs) - min(xs), max(ys) - min(ys)
    warnings = []
    if back:
        blocks += back.blocks(tr("Mặt dưới - ", "Bottom - "), False, general)
        swap = tr("đổi trước ra sau", "front goes to back") if flip == "X" else tr("đổi trái sang phải",
                                                                                  "left goes to right")
        size = f"X {core.fmt(round(size_x, 2))} x Y {core.fmt(round(size_y, 2))} mm"
        warnings.append(tr(f"Có phần khoét ở MẶT DƯỚI. Các khối 'Mặt dưới' đang TẮT: cắt xong mặt trên, lật chi "
                           f"tiết quanh trục {flip} ({swap}), giữ tâm X, Y, đặt Z0 lại ở mặt đang hướng lên, rồi "
                           f"chỉ bật các khối đó. Chi tiết {size}. Muốn lật trục kia: chọn lại rồi nhập lại JSON.",
                           f"There are cuts on the BOTTOM face. 'Bottom' blocks are OFF: after the top side, flip "
                           f"the part about the {flip} axis ({swap}), keep the X, Y centre, set Z0 on the face now "
                           f"up, then enable only those blocks. Part size {size}. For the other axis: change it and "
                           "import the JSON again."))
        deepest = max(v for v in back.side.values)
        if cut == "once" and tabs[0] and tabs[2] < deepest + 0.5:
            notes.append(tr(f"Vấu cao {core.fmt(tabs[2])} mm, hốc mặt dưới sâu {core.fmt(deepest)} mm: vấu nằm sát "
                            "hốc có thể bị cắt mỏng, nên tăng chiều cao vấu.",
                            f"Tabs are {core.fmt(tabs[2])} mm high and the bottom cut is {core.fmt(deepest)} mm deep: "
                            "tabs next to it may get thin, use higher tabs."))

    used = sorted({b["general"]["tool"] for b in blocks}, reverse=True)
    notes.append(tr("Dao sẽ dùng: ", "Tools to use: ") + ", ".join(f"D{core.fmt(d)}" for d in used)
                 + tr(f"; cắt rời bằng dao D{core.fmt(tool)}, rãnh rộng {core.fmt(tool + widen)} mm.",
                      f"; cut-out with D{core.fmt(tool)}, slot {core.fmt(tool + widen)} mm wide."))
    if top - (base["position"][2] + thick / 2) > EPS:
        notes.append(tr(f"Z0 nằm ở đỉnh phần lồi, cao hơn mặt base {core.fmt(round(top - bottom - thick, 4))} mm.",
                        f"Z0 is the top of the raised features, {core.fmt(round(top - bottom - thick, 4))} mm above "
                        "the base top."))
    if cutter["ttype"] == "ball":
        s = min(tool * (1 - general["overlap"] / 100), tool / 2)
        ridge = tool / 2 - math.sqrt(tool * tool / 4 - s * s / 4)
        notes.append(tr(f"Dao cầu: đáy hốc có gờ cao tới {ridge:.2f} mm, chân thành lượn bán kính "
                        f"{core.fmt(tool / 2)} mm; chỗ xuyên cắt sâu thêm {core.fmt(extra)} mm.",
                        f"Ball nose: pocket floors keep ridges up to {ridge:.2f} mm, wall feet get radius "
                        f"{core.fmt(tool / 2)} mm; through cuts go {core.fmt(extra)} mm deeper."))
    room = max(tool + widen, front.beyond)
    notes.append(tr(f"Phôi phải rộng hơn {core.fmt(round(size_x + 2 * room, 2))} x {core.fmt(round(size_y + 2 * room, 2))} "
                    f"mm (chưa kể chỗ kẹp), dày {core.fmt(height)} mm, lót tấm hy sinh.",
                    f"Stock must be larger than {core.fmt(round(size_x + 2 * room, 2))} x "
                    f"{core.fmt(round(size_y + 2 * room, 2))} mm (plus clamping), {core.fmt(height)} mm thick, on a "
                    "spoil board."))
    description = f"Design name: {data.get('name', '')}\nNote: JSON-of-CAD, Z0 = top of part\n"
    if warnings:
        description += f"WARNING: bottom face blocks are OFF. Flip the part about the {flip} axis for them.\n"
    return blocks, description, warnings + notes


def _outline_corners(outer, path, big, small):
    """Các đoạn đường dao nhỏ (bán kính small) ở những chỗ biên mà dao lớn, chạy theo path, không chạm tới."""
    try:
        fine = geo2d.offset(outer, small)
    except ValueError:
        return []
    marks, at = [], 0.0
    for p in fine:
        n = max(1, math.ceil(geo2d.length(p) / 0.1))
        for k in range(n):
            q, d = geo2d.point_at(p, k / n), geo2d.tangent(p, k / n)
            wall = geo2d.add(q, (d[1], -d[0]), small)            # vật liệu ở bên phải
            missed = min(geo2d.distance(e, wall) for e in path) > big + 0.03
            marks.append((at + geo2d.length(p) * k / n, missed))
        at += geo2d.length(p)
    ends = [[s - small - 0.3, s + small + 0.3] for s, missed in marks if missed]
    spans = []
    for a, b in ends:
        if spans and a <= spans[-1][1]:
            spans[-1][1] = b
        else:
            spans.append([a, b])
    if len(spans) > 1 and spans[-1][1] - at >= spans[0][0]:       # nối qua điểm đầu của đường kín
        spans[0][0] = spans.pop()[0] - at
    return [geo2d.part_of(fine, a, min(b, a + at)) for a, b in spans]


def _survey(solid, outer, bottom, step=0.25):
    """Kiểm cả khối: mỗi điểm chỉ một khoảng vật liệu, không lồi xuống dưới đáy. Trả về (đỉnh, có khoét mặt dưới?)."""
    poly = area.polygon(outer)
    xs, ys = [q[0] for q in poly[1]], [q[1] for q in poly[1]]
    step = min(0.5, max(step, math.sqrt((max(xs) - min(xs)) * (max(ys) - min(ys)) / 120000)))
    top, recessed = -math.inf, False
    y = min(ys) + 0.0137                      # lệch nhẹ để mẫu không rơi đúng lên cạnh
    while y < max(ys):
        x = min(xs) + 0.0171
        while x < max(xs):
            spans = solid.intervals((x, y)) if geo2d.inside(poly, (x, y)) else []
            core.require(len(spans) <= 1, tr("Có hốc kín hoặc phần treo, phay 3 trục không tới được",
                                             "Closed cavity or overhang, cannot be milled with 3 axes"))
            if spans:
                lo, hi = spans[0]
                core.require(lo > bottom - EPS, tr("Có phần lồi ở MẶT DƯỚI (thấp hơn đáy base), chưa làm được",
                                                   "Raised feature on the BOTTOM face, not supported"))
                top, recessed = max(top, hi), recessed or lo > bottom + EPS
            x += step
        y += step
    return top, recessed


def load_model(path, general, **options):
    with open(path, encoding="utf-8-sig") as f:
        data = json.load(f)
    return import_model(data, general, **options)
