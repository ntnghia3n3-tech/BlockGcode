"""Đọc mô hình JSON-of-CAD (schema 1.0) và đổi thành các khối gia công.

Gốc máy: Z = 0 ở mặt trên chi tiết (base); X, Y giữ nguyên toạ độ trong JSON.
Đợt 1: chỉ 'subtract' với trụ (khối Ống) và hộp (khối Hộp), cộng một khối Cắt rời quanh base.
Gặp bất cứ thứ gì chưa làm được thì báo lỗi và KHÔNG sinh khối nào.
"""
import json
import math

import core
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
    return out


def import_model(data, general):
    """data: JSON đã đọc; general: thông số chung. Trả về (blocks, mô tả, các lưu ý)."""
    core.require(isinstance(data, dict) and data.get("schema_version") == "1.0"
                 and data.get("units") == "mm" and isinstance(data.get("operations"), list),
                 tr("Không phải file JSON-of-CAD 1.0 đơn vị mm", "Not a JSON-of-CAD 1.0 file in mm"))
    base = _shape(data.get("base"), "base")
    core.require(base["type"] == "box", tr("base phải là hộp", "base must be a box"))
    core.check_general(general)
    tool, thick = general["tool"], base["height"]
    bx, by, bz = base["position"]
    top = bz + thick / 2

    blocks, notes, problems = [], [], []

    def block(kind, name, **params):
        full = {key: default for key, _, default in core.FIELDS[kind]}
        full.update(params)
        blocks.append({"type": kind, "name": name, "enabled": True,
                       "params": full, "general": dict(general)})

    for index, item in enumerate(data["operations"], 1):
        where = tr(f"Phép {index}", f"Operation {index}")
        core.require(isinstance(item, dict) and item.get("operation") in ("add", "subtract"),
                     tr(f"{where}: operation phải là add hoặc subtract",
                        f"{where}: operation must be add or subtract"))
        shape = _shape(item.get("shape"), where)
        if item["operation"] == "add":
            problems.append(tr(f"{where}: 'add' chưa làm được (đợt 2)", f"{where}: 'add' is not supported yet"))
            continue
        if shape["type"] == "triangular_prism":
            problems.append(tr(f"{where}: khoét tam giác chưa làm được (đợt 2)",
                               f"{where}: triangular cut is not supported yet"))
            continue
        x, y, z = shape["position"]
        upper = z + shape["height"] / 2 - top          # so với mặt trên chi tiết
        lower = z - shape["height"] / 2 - top
        if upper < -EPS:
            problems.append(tr(f"{where}: hốc không mở ra mặt trên, phay 3 trục không tới được",
                               f"{where}: cavity is not open at the top, cannot be milled"))
            continue
        if lower > -EPS:
            problems.append(tr(f"{where}: hình nằm trên chi tiết, không cắt vào đâu",
                               f"{where}: shape is above the part and cuts nothing"))
            continue
        through = lower <= -thick + EPS
        depth = round(thick + THROUGH if through else -lower, 4)
        x, y = round(x, 4), round(y, 4)
        if shape["type"] == "cylinder":
            r = shape["radius"]
            if r < tool / 2 - EPS:
                problems.append(tr(f"{where}: lỗ đường kính {core.fmt(2 * r)} nhỏ hơn dao {core.fmt(tool)}",
                                   f"{where}: hole diameter {core.fmt(2 * r)} is smaller than tool {core.fmt(tool)}"))
                continue
            half = (r, r)
            block("tube", tr("Lỗ", "Hole") + f" {index}", x0=x, y0=y, rmin=0.0, rmax=r, dz=depth)
        else:
            dx, dy = shape["length"], shape["width"]
            if min(dx, dy) < tool - EPS:
                problems.append(tr(f"{where}: hốc {core.fmt(dx)} x {core.fmt(dy)} hẹp hơn dao {core.fmt(tool)}",
                                   f"{where}: pocket {core.fmt(dx)} x {core.fmt(dy)} is narrower than tool {core.fmt(tool)}"))
                continue
            half = (dx / 2, dy / 2)
            block("box", tr("Hốc", "Pocket") + f" {index}", x0=round(x + dx / 2, 4), y0=round(y + dy / 2, 4),
                  dx=dx, dy=dy, dz=depth, direction="X" if dx >= dy else "Y")
            notes.append(tr(f"{where}: góc trong của hốc bị lượn bán kính {core.fmt(tool / 2)} mm",
                            f"{where}: inner corners get radius {core.fmt(tool / 2)} mm"))
        if abs(x - bx) + half[0] > base["length"] / 2 + EPS or abs(y - by) + half[1] > base["width"] / 2 + EPS:
            notes.append(tr(f"{where}: hình lấn ra ngoài base, kiểm tra kẹp phôi",
                            f"{where}: shape reaches outside the base, check the clamps"))

    core.require(not problems, tr("Không nhập được JSON CAD:\n", "Cannot import the CAD JSON:\n")
                 + "\n".join(problems))
    depth = round(thick + THROUGH, 4)
    block("cutout", tr("Cắt rời", "Cut out"), x0=round(bx, 4), y0=round(by, 4),
          dx=base["length"], dy=base["width"], dz=depth)       # luôn làm sau cùng
    notes.append(tr(f"Phôi phải rộng hơn {core.fmt(base['length'] + 2 * tool)} x "
                    f"{core.fmt(base['width'] + 2 * tool)} mm (chưa kể chỗ kẹp), dày {core.fmt(thick)} mm, "
                    "lót tấm hy sinh. Khối Cắt rời không có vấu giữ.",
                    f"Stock must be larger than {core.fmt(base['length'] + 2 * tool)} x "
                    f"{core.fmt(base['width'] + 2 * tool)} mm (plus clamping), {core.fmt(thick)} mm thick, "
                    "on a spoil board. The cut-out has no holding tabs."))
    description = f"Design name: {data.get('name', '')}\nNote: JSON-of-CAD, Z0 = top of part\n"
    return blocks, description, notes


def load_model(path, general):
    with open(path, encoding="utf-8-sig") as f:
        data = json.load(f)
    return import_model(data, general)
