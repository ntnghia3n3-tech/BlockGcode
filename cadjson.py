"""Đọc mô hình JSON-of-CAD (schema 1.0) và đổi thành các khối gia công.

Gốc máy: Z = 0 ở mặt trên chi tiết (base); X, Y giữ nguyên toạ độ trong JSON.
- Hình khoét xuyên nằm trên biên (mọi loại) đi vào đường biên, cắt bằng một khối Điểm sau cùng.
- Lỗ, hốc nằm trong lòng: trụ thành khối Ống, hộp thành khối Hộp, tam giác thành khối Điểm.
- Hốc ở mặt dưới: không gia công được từ phía trên, ghi cảnh báo.
Chưa làm được: add, hốc kín. Khi đó KHÔNG sinh khối nào.
"""
import json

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


def import_model(data, general):
    """data: JSON đã đọc; general: thông số chung. Trả về (blocks, mô tả, các lưu ý)."""
    core.require(isinstance(data, dict) and data.get("schema_version") == "1.0"
                 and data.get("units") == "mm" and isinstance(data.get("operations"), list),
                 tr("Không phải file JSON-of-CAD 1.0 đơn vị mm", "Not a JSON-of-CAD 1.0 file in mm"))
    base = _shape(data.get("base"), "base")
    core.require(base["type"] == "box", tr("base phải là hộp", "base must be a box"))
    core.check_general(general)
    tool, thick = general["tool"], base["height"]
    top = base["position"][2] + thick / 2
    full_depth = round(thick + THROUGH, 4)

    blocks, notes, problems, skipped = [], [], [], []
    through, pockets = [], []                      # (số phép, hình) / (số phép, hình, chiều sâu)
    for index, item in enumerate(data["operations"], 1):
        where = tr(f"Phép {index}", f"Operation {index}")
        core.require(isinstance(item, dict) and item.get("operation") in ("add", "subtract"),
                     tr(f"{where}: operation phải là add hoặc subtract",
                        f"{where}: operation must be add or subtract"))
        shape = _shape(item.get("shape"), where)
        if item["operation"] == "add":
            problems.append(tr(f"{where}: 'add' chưa làm được", f"{where}: 'add' is not supported yet"))
            continue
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
        elif lower <= -thick + EPS:
            skipped.append(tr(f"{where}: hốc sâu {core.fmt(upper + thick)} mm ở MẶT DƯỚI chưa được gia công "
                              "(phải lật phôi)",
                              f"{where}: {core.fmt(upper + thick)} mm recess on the BOTTOM face is NOT machined "
                              "(flip the part)"))
        else:
            problems.append(tr(f"{where}: hốc kín bên trong, phay 3 trục không tới được",
                               f"{where}: closed cavity, cannot be milled"))

    # ---- đường biên: base trừ các hình khoét xuyên
    shapes = [_outline_shape(base)] + [_outline_shape(s) for _, s in through]

    def material(p):
        return geo2d.inside(shapes[0], p) and not any(geo2d.inside(s, p) for s in shapes[1:])

    outer = [lp for lp in geo2d.boundary(shapes, material) if geo2d.area(lp) < 0]
    core.require(len(outer) == 1, tr(f"Chi tiết bị chia thành {len(outer)} mảnh, chưa làm được",
                                     f"The part splits into {len(outer)} pieces, not supported"))
    outer = outer[0]
    on_outline = set().union(*(p["src"] for p in outer))
    silhouette = ("poly", [geo2d.point_at(p, k / 32) for p in outer for k in range(32)])

    def block(kind, name, **params):
        full = {key: default for key, _, default in core.FIELDS[kind]}
        full.update(params)
        blocks.append({"type": kind, "name": name, "enabled": True,
                       "params": full, "general": dict(general)})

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
    for k, (index, shape) in enumerate(through, 1):
        if k in on_outline:
            continue                                        # đã nằm trong đường biên
        outline = _outline_shape(shape)
        probe = outline[1] if outline[0] == "circle" else tuple(sum(c) / len(outline[1]) for c in zip(*outline[1]))
        if geo2d.inside(silhouette, probe):
            jobs.append((index, shape, full_depth))
    for job in sorted(jobs, key=lambda j: j[0]):            # giữ thứ tự các phép trong JSON
        inner(*job)

    core.require(not problems, tr("Không nhập được JSON CAD:\n", "Cannot import the CAD JSON:\n")
                 + "\n".join(problems))
    path = geo2d.offset(outer, tool / 2)                    # biên ngoài luôn cắt sau cùng
    block("points", tr("Cắt rời", "Cut out"), z0=0.0, dz=full_depth, invert=False,
          points=geo2d.to_points(path, core.fmt))

    notes.append(tr(f"Đường cắt rời tính cho dao {core.fmt(tool)} mm; đổi dao thì phải nhập lại JSON.",
                    f"The cut-out path is for a {core.fmt(tool)} mm tool; re-import if the tool changes."))
    w, h = base["length"] + 2 * tool, base["width"] + 2 * tool
    notes.append(tr(f"Phôi phải rộng hơn {core.fmt(w)} x {core.fmt(h)} mm (chưa kể chỗ kẹp), "
                    f"dày {core.fmt(thick)} mm, lót tấm hy sinh. Không có vấu giữ.",
                    f"Stock must be larger than {core.fmt(w)} x {core.fmt(h)} mm (plus clamping), "
                    f"{core.fmt(thick)} mm thick, on a spoil board. No holding tabs."))
    description = f"Design name: {data.get('name', '')}\nNote: JSON-of-CAD, Z0 = top of part\n"
    description += "".join(f"WARNING: {s}\n" for s in skipped)
    return blocks, description, skipped + notes


def load_model(path, general):
    with open(path, encoding="utf-8-sig") as f:
        data = json.load(f)
    return import_model(data, general)
