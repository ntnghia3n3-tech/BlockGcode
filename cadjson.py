"""Đọc mô hình JSON-of-CAD (schema 1.0) và đổi thành các khối gia công.

Gốc máy: Z = 0 ở mặt trên chi tiết (base); X, Y giữ nguyên toạ độ trong JSON.
- Hình khoét xuyên nằm trên biên (mọi loại) đi vào đường biên, cắt bằng một khối Điểm sau cùng.
- Lỗ, hốc nằm trong lòng: trụ thành khối Ống, hộp thành khối Hộp, tam giác thành khối Điểm;
  hốc hở ra cạnh thành khối Vùng.
- Có "add": mọi bậc cao thấp thành khối Vùng (dọn từng bậc, chừa phần cao hơn); Z0 = đỉnh cao nhất.
- Phần khoét ở mặt dưới: khối Vùng cho lần gá thứ hai (lật quanh trục X hoặc Y), tạo sẵn nhưng tắt.
Chưa làm được: hốc kín, phần treo, phần lồi ở mặt dưới. Khi đó KHÔNG sinh khối nào.
"""
import json
import math

import area
import core
import geo2d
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


def _levels(outer, depth, step=0.25):
    """Lấy mẫu trong biên chi tiết: các độ sâu bề mặt có thật (None = lỗ thủng)."""
    poly = area.polygon(outer)
    xs, ys = [q[0] for q in poly[1]], [q[1] for q in poly[1]]
    found = set()
    y = min(ys) + 0.0137                      # lệch nhẹ để mẫu không rơi đúng lên cạnh
    while y < max(ys):
        x = min(xs) + 0.0171
        while x < max(xs):
            if geo2d.inside(poly, (x, y)):
                d = depth((x, y))
                # đa giác lấy mẫu lệch cung thật chút ít: mẫu "thủng" sát biên không phải lỗ
                if d is not None or min(geo2d.distance(p, (x, y)) for p in outer) > 0.05:
                    found.add(d)
            x += step
        y += step
    return found


def _note_leftover(title, result, notes):
    missed, spot = result
    if missed > 0.5:
        where = f"X {spot[0]:.1f}, Y {spot[1]:.1f}"
        notes.append(tr(f"{title}: còn sót khoảng {missed:.1f} mm2, chỗ lớn nhất ở {where} (góc trong bị lượn, "
                        "hoặc khe, lỗ hẹp hơn dao)",
                        f"{title}: about {missed:.1f} mm2 is left, largest spot at {where} (rounded inner corners, "
                        "or gaps and holes narrower than the tool)"))


def through_extra(general):
    """Lỗ xuyên cắt sâu thêm bao nhiêu. Dao cầu phải xuống thêm một bán kính thì thành mới đứt hẳn."""
    return THROUGH + (general["tool"] / 2 if general["ttype"] == "ball" else 0.0)


def _area_blocks(block, name, shapes, outer, depth, levels, through_at, general, notes):
    """Một khối Vùng cho mỗi bậc: dọn từ độ sâu bậc trước đến bậc này, chừa phần cao hơn."""
    tool, previous = general["tool"], 0.0
    for number, level in enumerate(levels, 1):
        def higher(p, level=level):
            d = depth(p)
            return d is not None and d < level - EPS
        keep = geo2d.boundary(shapes, higher)
        extra = through_extra(general) if through_at is not None and abs(level - through_at) < EPS else 0.0
        title = f"{name} {number}"
        block("area", title, z0=round(-previous, 4) + 0.0, dz=round(level - previous + extra, 4),
              shape=area.encode(outer, keep, not extra))
        step = min(tool * (1 - general["overlap"] / 100), tool / 2)
        _note_leftover(title, area.leftover(outer, keep, tool / 2, not extra, step), notes)
        previous = level


def _plain_front(ops, block, general, outer, base, solid, shapes, notes, problems):
    """Không có 'add': lỗ thành khối Ống, hốc hộp thành khối Hộp, tam giác thành khối Điểm."""
    tool, thick = general["tool"], base["height"]
    top = base["position"][2] + thick / 2
    full_depth = round(thick + through_extra(general), 4)
    through, pockets = [], []                      # (số phép, hình) / (số phép, hình, chiều sâu)
    for index, (_, shape) in enumerate(ops, 1):
        where = tr(f"Phép {index}", f"Operation {index}")
        z = shape["position"][2]
        upper = z + shape["height"] / 2 - top          # so với mặt trên chi tiết
        lower = z - shape["height"] / 2 - top
        if lower > -EPS or upper < -thick + EPS:
            notes.append(tr(f"{where}: hình nằm ngoài bề dày chi tiết, không cắt vào đâu",
                            f"{where}: shape is outside the part thickness and cuts nothing"))
        elif upper > -EPS and lower <= -thick + EPS:
            through.append((index, shape))
        elif upper > -EPS:
            pockets.append((index, shape, round(-lower, 4)))
        elif lower > -thick + EPS:
            problems.append(tr(f"{where}: hốc kín bên trong, phay 3 trục không tới được",
                               f"{where}: closed cavity, cannot be milled"))
    on_outline = set().union(*(p["src"] for p in outer))
    silhouette = area.polygon(outer)

    holes = [shapes[i] for i, _ in through if i not in on_outline]

    def is_open(outline):
        """Hốc chạm hoặc vượt biên ngoài: dao phải chạy ra ngoài biên mới dọn hết góc."""
        if outline[0] == "circle":
            c, r = outline[1:]
            rim = [(c[0] + r * math.cos(k / 36 * math.pi), c[1] + r * math.sin(k / 36 * math.pi)) for k in range(72)]
        else:
            pts = outline[1]
            rim = [geo2d.add(a, geo2d.sub(b, a), k / 40) for a, b in zip(pts, pts[1:] + pts[:1]) for k in range(40)]
        return any(not geo2d.inside(silhouette, q) or min(geo2d.distance(p, q) for p in outer) < 1e-3 for q in rim)

    def open_pocket(index, shape, depth):
        outline = shapes[index]
        keep = geo2d.boundary(shapes, lambda p: not geo2d.inside(outline, p) and (
            bool(solid.intervals(p)) or any(geo2d.inside(h, p) for h in holes)))
        title = tr("Bậc hở", "Open step") + f" {index}"
        block("area", title, z0=0.0, dz=depth, shape=area.encode(outer, keep, True))
        step = min(tool * (1 - general["overlap"] / 100), tool / 2)
        _note_leftover(title, area.leftover(outer, keep, tool / 2, True, step), notes)

    def inner(index, shape, depth):
        """Khối cho một lỗ hoặc hốc nằm trong lòng."""
        where = tr(f"Phép {index}", f"Operation {index}")
        x, y = (round(v, 4) for v in shape["position"][:2])
        if shape["type"] == "cylinder":
            r = shape["radius"]
            if r < tool / 2 - EPS:
                problems.append(tr(f"{where}: lỗ đường kính {core.fmt(2 * r)} nhỏ hơn dao {core.fmt(tool)}",
                                   f"{where}: hole diameter {core.fmt(2 * r)} is smaller than tool {core.fmt(tool)}"))
            else:
                block("tube", tr("Lỗ", "Hole") + f" {index}", x0=x, y0=y, rmin=0.0, rmax=r, dz=depth)
        elif shape["type"] == "box":
            dx, dy = shape["length"], shape["width"]
            if min(dx, dy) < tool - EPS:
                problems.append(tr(f"{where}: hốc {core.fmt(dx)} x {core.fmt(dy)} hẹp hơn dao {core.fmt(tool)}",
                                   f"{where}: pocket {core.fmt(dx)} x {core.fmt(dy)} is narrower than tool {core.fmt(tool)}"))
                return
            block("box", tr("Hốc", "Pocket") + f" {index}", x0=round(x + dx / 2, 4), y0=round(y + dy / 2, 4),
                  dx=dx, dy=dy, dz=depth, direction="X" if dx >= dy else "Y")
            notes.append(tr(f"{where}: góc trong của hốc bị lượn bán kính {core.fmt(tool / 2)} mm",
                            f"{where}: inner corners get radius {core.fmt(tool / 2)} mm"))
        else:
            corners = _outline_shape(shape)[1]
            step = tool * (1 - general["overlap"] / 100)
            path = geo2d.triangle_pocket(corners, tool / 2, step)
            if path is None:
                problems.append(tr(f"{where}: hốc tam giác hẹp hơn dao {core.fmt(tool)}",
                                   f"{where}: triangular pocket is narrower than tool {core.fmt(tool)}"))
                return
            name = tr("Hốc tam giác", "Triangle pocket") + f" {index}"
            if not path:                       # dao vừa khít: chỉ khoan tại tâm
                problems.append(tr(f"{where}: hốc tam giác chỉ vừa đúng một mũi khoan, hãy dùng dao nhỏ hơn",
                                   f"{where}: triangular pocket only fits a single plunge, use a smaller tool"))
                return
            block("points", name, z0=0.0, dz=depth, invert=False, points=geo2d.to_points(path, core.fmt))
            notes.append(tr(f"{where}: góc nhọn của hốc bị lượn bán kính {core.fmt(tool / 2)} mm",
                            f"{where}: sharp corners get radius {core.fmt(tool / 2)} mm"))

    jobs = list(pockets)
    for index, shape in through:
        if index in on_outline:
            continue                                        # đã nằm trong đường biên
        outline = _outline_shape(shape)
        probe = outline[1] if outline[0] == "circle" else tuple(sum(c) / len(outline[1]) for c in zip(*outline[1]))
        if geo2d.inside(silhouette, probe):
            jobs.append((index, shape, full_depth))
    for job in sorted(jobs, key=lambda j: j[0]):            # giữ thứ tự các phép trong JSON
        if job[2] < full_depth - EPS and is_open(shapes[job[0]]):
            open_pocket(*job)
        else:
            inner(*job)


def import_model(data, general, flip="X", tabs=(0, 3.0, 1.0)):
    """data: JSON đã đọc; general: thông số chung; flip: trục lật cho mặt dưới ("X" hoặc "Y"). Trả về (blocks, mô tả, các lưu ý)."""
    core.require(isinstance(data, dict) and data.get("schema_version") == "1.0"
                 and data.get("units") == "mm" and isinstance(data.get("operations"), list),
                 tr("Không phải file JSON-of-CAD 1.0 đơn vị mm", "Not a JSON-of-CAD 1.0 file in mm"))
    base = _shape(data.get("base"), "base")
    core.require(base["type"] == "box", tr("base phải là hộp", "base must be a box"))
    core.check_general(general)
    general = {**{k: d for k, _, d in core.GENERAL}, **general}
    core.check_tool(general)
    core.require(general["ttype"] in ("flat", "ball"),
                 tr("Nhập JSON CAD cần dao phẳng hoặc dao cầu", "CAD JSON import needs a flat or ball nose tool"))
    tool, thick = general["tool"], base["height"]
    top = base["position"][2] + thick / 2
    full_depth = round(thick + through_extra(general), 4)

    blocks, notes, problems = [], [], []
    ops = []                                       # (add?, hình)
    for index, item in enumerate(data["operations"], 1):
        where = tr(f"Phép {index}", f"Operation {index}")
        core.require(isinstance(item, dict) and item.get("operation") in ("add", "subtract"),
                     tr(f"{where}: operation phải là add hoặc subtract",
                        f"{where}: operation must be add or subtract"))
        ops.append((item["operation"] == "add", _shape(item.get("shape"), where)))
    has_add = any(adding for adding, _ in ops)

    bottom = base["position"][2] - thick / 2
    solid = Solid(base, ops)
    shapes = [_outline_shape(base)] + [_outline_shape(s) for _, s in ops]

    def material(p):
        return bool(solid.intervals(p))

    def outline_of(solid_, shapes_):
        loops = [lp for lp in geo2d.boundary(shapes_, lambda p: bool(solid_.intervals(p))) if geo2d.area(lp) < 0]
        core.require(len(loops) == 1, tr(f"Chi tiết bị chia thành {len(loops)} mảnh, chưa làm được",
                                         f"The part splits into {len(loops)} pieces, not supported"))
        return loops[0]

    def block(kind, name, enabled=True, **params):
        full = {key: default for key, _, default in core.FIELDS[kind]}
        full.update(params)
        blocks.append({"type": kind, "name": name, "enabled": enabled,
                       "params": full, "general": dict(general)})

    outer = outline_of(solid, shapes)

    # ---- kiểm cả khối: mỗi điểm chỉ được có một khoảng vật liệu, không lồi xuống dưới mặt đáy
    top, under = -math.inf, set()

    def probe(p):
        nonlocal top
        spans = solid.intervals(p)
        core.require(len(spans) <= 1, tr("Có hốc kín hoặc phần treo, phay 3 trục không tới được",
                                         "Closed cavity or overhang, cannot be milled with 3 axes"))
        if spans:
            lo, hi = spans[0]
            core.require(lo > bottom - EPS, tr("Có phần lồi ở MẶT DƯỚI (thấp hơn đáy base), chưa làm được",
                                               "Raised feature on the BOTTOM face, not supported"))
            top = max(top, hi)
            under.add(round(lo - bottom, 4))
        return None

    _levels(outer, probe)
    height = round(top - bottom, 4)                 # bề dày phôi cần có
    recesses = sorted(d for d in under if d > EPS)  # độ sâu các bậc ở mặt dưới

    # hạ cả mặt trên: đỉnh thật thấp hơn mặt base, cũng tính theo bậc từ đỉnh thật
    if has_add or top < base["position"][2] + thick / 2 - EPS:
        def depth(p):
            spans = solid.intervals(p)
            return round(top - spans[0][1], 4) if spans else None
        found = _levels(outer, depth)
        levels = sorted({d for d in found if d is not None and d > EPS} | ({height} if None in found else set()))
        _area_blocks(block, tr("Phay hạ", "Level"), shapes, outer, depth, levels,
                     height if None in found else None, general, notes)
        if top - (base["position"][2] + thick / 2) > EPS:
            notes.append(tr(f"Z0 nằm ở đỉnh phần lồi, cao hơn mặt base {core.fmt(top - bottom - thick)} mm.",
                            f"Z0 is the top of the raised features, {core.fmt(top - bottom - thick)} mm above "
                            "the base top."))
    else:
        _plain_front(ops, block, general, outer, base, solid, shapes, notes, problems)

    core.require(not problems, tr("Không nhập được JSON CAD:\n", "Cannot import the CAD JSON:\n")
                 + "\n".join(problems))
    path = geo2d.offset(outer, tool / 2)                    # biên ngoài luôn cắt sau cùng
    block("points", tr("Cắt rời", "Cut out"), z0=0.0, dz=round(height + through_extra(general), 4), invert=False,
          tabs=tabs[0], tabw=tabs[1], tabh=round(tabs[2] + through_extra(general), 4),
          points=geo2d.to_points(path, core.fmt))

    # ---- mặt dưới: lật quanh trục X hoặc Y, khối tạo sẵn nhưng TẮT
    warnings = []
    if recesses:
        core.require(flip in ("X", "Y"), tr("Trục lật chỉ nhận X hoặc Y", "Flip axis must be X or Y"))
        flipped = [(adding, _mirror(s, flip)) for adding, s in ops]
        turned = _mirror(base, flip)
        back = Solid(turned, flipped)
        back_shapes = [_outline_shape(turned)] + [_outline_shape(s) for _, s in flipped]
        back_outer = outline_of(back, back_shapes)

        def under_depth(p):
            spans = back.intervals(p)
            return round(spans[0][0] - bottom, 4) if spans else None
        _area_blocks(lambda kind, name, **kw: block(kind, name, enabled=False, **kw),
                     tr("Mặt dưới", "Bottom"), back_shapes, back_outer, under_depth, recesses, None, general, notes)
        swap = tr("đổi trước ra sau", "front goes to back") if flip == "X" else tr("đổi trái sang phải",
                                                                                  "left goes to right")
        xs = [q[0] for q in area.polygon(outer)[1]]
        ys = [q[1] for q in area.polygon(outer)[1]]
        size = f"X {core.fmt(round(max(xs) - min(xs), 2))} x Y {core.fmt(round(max(ys) - min(ys), 2))} mm"
        warnings.append(tr(f"Có phần khoét ở MẶT DƯỚI. Các khối 'Mặt dưới' đang TẮT: cắt xong mặt trên, lật chi "
                           f"tiết quanh trục {flip} ({swap}), giữ tâm X, Y, đặt Z0 lại ở mặt đang hướng lên, rồi "
                           f"chỉ bật các khối đó. Chi tiết {size}. Muốn lật trục kia: chọn lại rồi nhập lại JSON.",
                           f"There are cuts on the BOTTOM face. 'Bottom' blocks are OFF: after the top side, flip "
                           f"the part about the {flip} axis ({swap}), keep the X, Y centre, set Z0 on the face now "
                           f"up, then enable only those blocks. Part size {size}. For the other axis: change it and "
                           "import the JSON again."))

    if general["ttype"] == "ball":
        s = min(tool * (1 - general["overlap"] / 100), tool / 2)
        ridge = tool / 2 - math.sqrt(tool * tool / 4 - s * s / 4)
        notes.append(tr(f"Dao cầu: đáy hốc có gờ cao tới {ridge:.2f} mm, chân thành lượn bán kính "
                        f"{core.fmt(tool / 2)} mm; chỗ xuyên cắt sâu thêm {core.fmt(through_extra(general))} mm.",
                        f"Ball nose: pocket floors keep ridges up to {ridge:.2f} mm, wall feet get radius "
                        f"{core.fmt(tool / 2)} mm; through cuts go {core.fmt(through_extra(general))} mm deeper."))
    if tabs[0] and recesses and tabs[2] < recesses[-1] + 0.5:
        notes.append(tr(f"Vấu cao {core.fmt(tabs[2])} mm, hốc mặt dưới sâu {core.fmt(recesses[-1])} mm: vấu nằm sát "
                        "hốc có thể bị cắt mỏng, nên tăng chiều cao vấu.",
                        f"Tabs are {core.fmt(tabs[2])} mm high and the bottom cut is {core.fmt(recesses[-1])} mm deep: "
                        "tabs next to it may get thin, use higher tabs."))
    notes.append(tr(f"{tabs[0]} vấu giữ, rộng {core.fmt(tabs[1])} mm, cao {core.fmt(tabs[2])} mm: cắt vấu bằng tay sau cùng.",
                    f"{tabs[0]} holding tabs, {core.fmt(tabs[1])} mm wide, {core.fmt(tabs[2])} mm high: cut them by hand "
                    "at the end.") if tabs[0] else
                 tr("KHÔNG có vấu giữ: chi tiết rời hẳn ở lớp cuối, phải dán hoặc kẹp chặt.",
                    "NO holding tabs: the part comes loose in the last layer, glue or clamp it."))
    notes.append(tr(f"Đường cắt rời tính cho dao {core.fmt(tool)} mm; đổi dao thì phải nhập lại JSON.",
                    f"The cut-out path is for a {core.fmt(tool)} mm tool; re-import if the tool changes."))
    w, h = base["length"] + 2 * tool, base["width"] + 2 * tool
    xs = [q[0] for q in area.polygon(outer)[1]]
    ys = [q[1] for q in area.polygon(outer)[1]]
    w, h = round(max(xs) - min(xs) + 4 * tool / 2, 4), round(max(ys) - min(ys) + 4 * tool / 2, 4)
    notes.append(tr(f"Phôi phải rộng hơn {core.fmt(w)} x {core.fmt(h)} mm (chưa kể chỗ kẹp), "
                    f"dày {core.fmt(height)} mm, lót tấm hy sinh.",
                    f"Stock must be larger than {core.fmt(w)} x {core.fmt(h)} mm (plus clamping), "
                    f"{core.fmt(height)} mm thick, on a spoil board."))
    description = f"Design name: {data.get('name', '')}\nNote: JSON-of-CAD, Z0 = top of part\n"
    if warnings:
        description += f"WARNING: bottom face blocks are OFF. Flip the part about the {flip} axis for them.\n"
    return blocks, description, warnings + notes


def load_model(path, general, flip="X", tabs=(0, 3.0, 1.0)):
    with open(path, encoding="utf-8-sig") as f:
        data = json.load(f)
    return import_model(data, general, flip, tabs)
