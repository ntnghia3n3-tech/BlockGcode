"""Chia việc phay một mặt chi tiết cho nhiều dao: hình cơ bản trước, dao lớn trước, vùng còn lại sau.

Mặt chi tiết được chia ô. depth(p) = độ sâu phải phay tại p (None = thủng). Trình tự lập kế hoạch:
1. Hình trụ khoét được trọn vẹn -> khối Ống. 2. Hình chữ nhật lớn nhất nằm gọn trong chỗ được phay -> khối Hộp.
   Hai loại này luôn cắt từ Z = 0, dùng dao lớn nhất lọt được.
3. Phần còn lại -> khối Vùng theo từng bậc độ sâu, mỗi dao chỉ chạy nơi dao lớn hơn để lại.
Bất biến an toàn: khối Vùng hạ nhanh xuống đáy bậc trên, nên MỌI ô mà dao của nó quét qua phải được các khối
chạy trước dọn tới đó. Vì vậy các bậc được tính từ sâu lên nông, bậc sâu 'đòi' bậc nông dọn thêm (carry).
"""
import math
import uuid

import area
import core
import geo2d
import mask
from lang import tr

EPS = 1e-6
HOLE = -1.0            # ô thủng
OUT = -2.0             # ô ngoài chi tiết


class Side:
    """Một mặt chi tiết đã chia ô."""

    def __init__(self, outer, depth, reach):
        self.outer, self.depth, self.poly = outer, depth, area.polygon(outer)
        xs, ys = [q[0] for q in self.poly[1]], [q[1] for q in self.poly[1]]
        self.box = min(xs), min(ys), max(xs), max(ys)
        w, d = self.box[2] - self.box[0] + 2 * reach, self.box[3] - self.box[1] + 2 * reach
        h = min(0.5, max(0.25, math.sqrt(w * d / 120000)))
        # lệch nhẹ để tâm ô không rơi đúng lên cạnh
        g = self.grid = mask.Grid(self.box[0] - reach + 0.0171, self.box[1] - reach + 0.0137, h,
                                  math.ceil(w / h) + 1, math.ceil(d / h) + 1)
        cells = [[self.look(g.centre(i, j)) for i in range(g.nx)] for j in range(g.ny)]
        self.values = sorted({v for row in cells for v in row if v > EPS})
        self.has_hole = any(v == HOLE for row in cells for v in row)
        self.at = {v: [sum(1 << i for i, c in enumerate(row) if c == v) for row in cells]
                   for v in (*self.values, HOLE, OUT, 0.0)}

    def look(self, p):
        if not geo2d.inside(self.poly, p):
            return OUT
        d = self.depth(p)
        if d is None:             # đa giác lấy mẫu lệch cung thật chút ít: ô 'thủng' sát biên là ngoài chi tiết
            return HOLE if min(geo2d.distance(e, p) for e in self.outer) > 0.05 else OUT
        return d

    def free(self, level, through):
        """Các ô được phép phay tới level."""
        m = self.at[HOLE]
        if not through:
            m = mask.either(m, self.at[OUT])
            for v in self.values:
                if v >= level - EPS:
                    m = mask.either(m, self.at[v])
        return m

    def free_at(self, p, level, through):
        d = self.look(p)
        return d == HOLE or (not through and (d == OUT or d >= level - EPS))


def pick_tool(tools, width):
    """Dao lớn nhất nhỏ hơn bề rộng; không có thì dao vừa khít; không có nữa thì None."""
    for t in tools:
        if t["tool"] < width - 1e-3:
            return t
    return next((t for t in tools if t["tool"] <= width + EPS), None)


class Plan:
    def __init__(self, side, thickness, tools, general, corners, extra):
        self.side, self.thickness, self.general, self.corners = side, thickness, general, corners
        self.tools = sorted(tools, key=lambda t: -t["tool"])
        self.extra = extra                            # cắt lố khi xuyên
        self.levels = [(v, False) for v in side.values]
        if side.has_hole and thickness is not None:
            self.levels.append((thickness, True))
        self.jobs, self.notes, self.problems = [], [], []
        self.solid = {level: side.grid.empty() for level, _ in self.levels}   # ô thuộc hình cơ bản, kể cả góc lượn
        self.beyond = 0.0                             # phay lấn ra ngoài chi tiết bao xa

    # -------------------------------------------------------- 1. hình cơ bản
    def _add_shape(self, kind, label, tool, level, through, cut, whole, **params):
        params["dz"] = round(level + (self.extra(tool) if through else 0.0), 4)
        self.jobs.append({"kind": kind, "label": label, "tool": tool, "level": level, "mask": cut,
                          "params": dict(params, z0=0.0), "after": []})
        self.solid[level] = mask.either(self.solid[level], whole)

    def left(self, level, through):
        m = self.side.at[HOLE if through else level]
        for other, _ in self.levels:
            if other >= level - EPS:
                m = mask.minus(m, self.solid[other])
        return m

    def cylinders(self, found):
        """found: [(tâm, bán kính, độ sâu, xuyên?, các bán kính trụ lồi đồng tâm)]."""
        g = self.side.grid
        for c, r, level, through, bosses in sorted(found, key=lambda f: -f[1]):
            match = [v for v, t in self.levels if t == through and abs(v - level) < 1e-3]
            if not match:
                continue
            level = match[0]
            for inner in [0.0] + sorted(b for b in bosses if b < r - EPS):
                whole = g.disc(c[0], c[1], r - EPS)
                if inner:
                    whole = mask.minus(whole, g.disc(c[0], c[1], inner))
                rim = [(c[0] + s * math.cos(k * math.pi / 60), c[1] + s * math.sin(k * math.pi / 60))
                       for s in ([r - 0.01] + ([inner + 0.01] if inner else [])) for k in range(120)]
                if any(mask.minus(whole, self.side.free(level, through))) or not all(
                        self.side.free_at(q, level, through) for q in rim):
                    continue
                need = mask.both(whole, self.left(level, through))
                if any(whole) and g.size(need) < 0.02 * g.size(whole) + EPS:
                    break                                     # hình khác đã phay hết chỗ này
                tool = pick_tool(self.tools, r - inner if inner else 2 * r)
                if tool is None:
                    if not inner:
                        self.problems.append(tr(
                            f"lỗ đường kính {core.fmt(2 * r)} mm ở X {core.fmt(c[0])}, Y {core.fmt(c[1])} nhỏ hơn mọi "
                            "dao được dùng",
                            f"hole diameter {core.fmt(2 * r)} mm at X {core.fmt(c[0])}, Y {core.fmt(c[1])} is smaller "
                            "than every tool in use"))
                    break
                self._add_shape("tube", "ring" if inner else "hole", tool, level, through, whole, whole,
                                x0=round(c[0], 4), y0=round(c[1], 4), rmin=inner, rmax=r)
                break

    def rectangles(self, xs, ys):
        """Tìm hình chữ nhật có cạnh trùng cạnh các hình trong mô hình, phủ phần lớn chỗ còn lại."""
        x0, y0, x1, y1 = self.side.box
        xs = sorted({round(v, 6) for v in (*xs, x0, x1) if x0 - EPS <= v <= x1 + EPS})
        ys = sorted({round(v, 6) for v in (*ys, y0, y1) if y0 - EPS <= v <= y1 + EPS})
        for level, through in reversed(self.levels):
            todo = self.side.grid.clusters(self.left(level, through))
            free = self.side.free(level, through)
            tries = 0
            while todo and tries < 60:
                tries += 1
                part = todo.pop()
                if self.side.grid.size(part) >= 4 and self._rectangle(xs, ys, part, free, level, through):
                    todo += self.side.grid.clusters(mask.minus(part, self.solid[level]))

    def _rectangle(self, xs, ys, part, free, level, through):
        g = self.side.grid
        blocked = _sums(g, [~row & g.full for row in free])
        wanted = _sums(g, part)
        total = _count(g, wanted, xs[0] - 1, ys[0] - 1, xs[-1] + 1, ys[-1] + 1)
        options = []
        for a, xa in enumerate(xs):
            for xb in xs[a + 1:]:
                for b, ya in enumerate(ys):
                    for yb in ys[b + 1:]:
                        if _count(g, blocked, xa, ya, xb, yb):
                            break                            # nới thêm chỉ vướng thêm
                        n = _count(g, wanted, xa, ya, xb, yb)
                        if 2 * n >= total and n * g.h ** 2 >= 4:
                            options.append((-n, (xb - xa) * (yb - ya), xa, ya, xb, yb))
        for _, _, xa, ya, xb, yb in sorted(options)[:8]:
            done = self._try_rectangle(xa, ya, xb, yb, blocked, level, through)
            if done:
                return True
        return False

    def _try_rectangle(self, xa, ya, xb, yb, blocked, level, through):
        g, ok = self.side.grid, self.side.free_at
        # cạnh nào hở (phía ngoài cạnh đó cũng được phay) thì cho dao chạy lố ra, để không sót góc
        far = self.tools[0]["tool"] + 0.5

        def is_open(x0, y0, x1, y1):
            return not through and not _count(g, blocked, x0, y0, x1, y1) and all(
                ok((x0 + (x1 - x0) * i / 40, y0 + (y1 - y0) * j / 8), level, through)
                for i in range(41) for j in range(9))
        e = 0.01
        sides = (is_open(xa - far, ya + e, xa, yb - e), is_open(xb, ya + e, xb + far, yb - e),
                 is_open(xa + e, ya - far, xb - e, ya), is_open(xa + e, yb, xb - e, yb + far))
        steps = max(8, math.ceil(max(xb - xa, yb - ya) / 0.1))
        for k in range(steps + 1):
            x, y = xa + e + (xb - xa - 2 * e) * k / steps, ya + e + (yb - ya - 2 * e) * k / steps
            if not all(ok(q, level, through) for q in ((x, ya + e), (x, yb - e), (xa + e, y), (xb - e, y))):
                return False

        def extend(d):
            """Kích thước sau khi chạy lố, với dao đường kính d."""
            out = []
            for lo, hi, open_lo, open_hi in ((xa, xb, sides[0], sides[1]), (ya, yb, sides[2], sides[3])):
                count = open_lo + open_hi
                more = d / 2 if hi - lo + count * d / 2 > 1.05 * d else d
                out.append((lo - more * open_lo, hi + more * open_hi))
            (x0, x1), (y0, y1) = out
            # lố hai cạnh kề nhau thì góc ngoài cũng phải trống
            free = through or (not _count(g, blocked, x0, y0, x1, y1) and all(
                ok(q, level, through) for k in range(41) for q in (
                    (x0 + (x1 - x0) * k / 40, y0 + e), (x0 + (x1 - x0) * k / 40, y1 - e),
                    (x0 + e, y0 + (y1 - y0) * k / 40), (x1 - e, y0 + (y1 - y0) * k / 40))))
            return (x0, y0, x1, y1) if free else (xa, ya, xb, yb)

        for strict in (1e-3, -EPS):
            for tool in self.tools:
                x0, y0, x1, y1 = extend(tool["tool"])
                if min(x1 - x0, y1 - y0) < tool["tool"] + strict:
                    continue
                r = tool["tool"] / 2
                whole = g.rect(xa, ya, xb, yb)
                cut = mask.minus(g.rect(x0, y0, x1, y1), either_all(g, [
                    mask.minus(g.rect(min(cx, cx + sx * r), min(cy, cy + sy * r), max(cx, cx + sx * r),
                                      max(cy, cy + sy * r)), g.disc(cx + sx * r, cy + sy * r, r))
                    for cx, sx in ((x0, 1), (x1, -1)) for cy, sy in ((y0, 1), (y1, -1))]))
                self.beyond = max(self.beyond, self.side.box[0] - x0, self.side.box[1] - y0,
                                  x1 - self.side.box[2], y1 - self.side.box[3])
                self._add_shape("box", "step" if any(sides) else "pocket", tool, level, through, cut, whole,
                                x0=round(x1, 4), y0=round(y1, 4), dx=round(x1 - x0, 4), dy=round(y1 - y0, 4),
                                direction="X" if x1 - x0 >= y1 - y0 else "Y")
                return True
        return False

    # -------------------------------------------------------- 2. vùng còn lại
    def _worth(self, gained, tool):
        """Có đáng thay sang dao này không?"""
        g = self.side.grid
        if tool is self.tools[0] or (self.corners and tool is self.tools[-1]):
            return g.size(gained) >= 0.5
        return any(g.size(c) > self._corner() for c in g.clusters(gained))

    def _corner(self):
        """Cụm nhỏ hơn mức này chỉ là góc lượn do dao lớn nhất để lại."""
        return 0.35 * (self.tools[0]["tool"] / 2) ** 2 + 0.5

    def areas(self, shapes):
        g, side = self.side.grid, self.side
        shapes_done = list(self.jobs)
        carry = {id(t): g.empty() for t in self.tools}
        found = []
        for index in range(len(self.levels) - 1, -1, -1):
            level, through = self.levels[index]
            above = self.levels[index - 1][0] if index else 0.0

            def higher(p, level=level):
                d = side.depth(p)
                return d is not None and d < level - EPS
            keep = None
            rest = side.at[HOLE if through else level]
            for job in shapes_done:
                if job["level"] >= level - EPS:
                    rest = mask.minus(rest, job["mask"])
            swept = []                                          # vết các dao lớn hơn ở bậc này
            for tool in self.tools:
                r = tool["tool"] / 2
                before = either_all(g, [j["mask"] for j in shapes_done
                                        if j["tool"]["tool"] >= tool["tool"] and j["level"] >= level - EPS] + swept)
                forced = mask.minus(carry[id(tool)], before)
                carry[id(tool)] = g.empty()
                if not any(rest) and not any(forced):
                    continue
                if not any(forced) and not self._worth(rest, tool):
                    continue
                if keep is None:
                    keep = geo2d.boundary(shapes, higher)
                region = area.Region(side.outer, keep, r, not through)
                step = min(tool["tool"] * (1 - self.general["overlap"] / 100), r)
                runs = area.toolpath_runs(region, step)
                reach = g.sweep([p for run in runs for p in run], r)
                need = mask.both(mask.either(rest, forced), reach)
                gained = mask.both(rest, reach)
                if not any(need) or not (any(mask.both(forced, reach)) or self._worth(gained, tool)):
                    continue
                spare = mask.minus(mask.minus(reach, need), side.at[OUT])
                whole = g.size(spare) < 0.05 * g.size(reach)     # gần như cả vùng: khỏi cần mặt nạ
                plan = area.ordered(region, runs if whole else area.restrict(runs, g, need, r))
                pieces, here = [], None
                for linked, run in plan:
                    if linked:
                        pieces.append({"a": here, "b": run[0]["a"], "c": None})
                    pieces += run
                    here = run[-1]["b"]
                trace = g.sweep(pieces, r)
                small = not any(mask.both(forced, reach)) and all(g.size(c) <= self._corner() for c in g.clusters(gained))
                found.append({"kind": "area", "label": "corner" if small else "level", "tool": tool, "level": level,
                              "mask": trace, "index": index, "params": {
                                  "z0": round(-above, 4) + 0.0,
                                  "dz": round(level - above + (self.extra(tool) if through else 0.0), 4),
                                  "shape": area.encode(side.outer, keep, not through,
                                                       None if whole else g.encode(need))}})
                rest = mask.minus(rest, trace)
                swept.append(trace)
                carry[id(tool)] = trace
                if not through:
                    self.beyond = max(self.beyond, tool["tool"])
            self._leftover(level, through, rest)
        for job in found:              # khối nào phải chạy trước khối này
            job["after"] = [j for j in shapes_done if j["tool"]["tool"] >= job["tool"]["tool"]
                            and j["level"] > -job["params"]["z0"] - EPS and any(mask.both(j["mask"], job["mask"]))]
            job["after"] += [j for j in found if j["index"] == job["index"] - 1
                             and j["tool"]["tool"] >= job["tool"]["tool"] and any(mask.both(j["mask"], job["mask"]))]
        self.jobs += found

    def _leftover(self, level, through, rest):
        g = self.side.grid
        smallest = self.tools[-1]["tool"]
        for part in g.clusters(self.left(level, through)):      # cả một chỗ mà không dao nào vào được
            size = g.size(part)
            if size >= 0.5 and g.size(mask.both(part, rest)) > 0.9 * size:
                x, y = g.middle(part)
                self.problems.append(tr(
                    f"chỗ khoét sâu {core.fmt(level)} mm ở X {x:.1f}, Y {y:.1f} hẹp hơn mọi dao được dùng "
                    f"(nhỏ nhất {core.fmt(smallest)} mm)",
                    f"the {core.fmt(level)} mm deep cut at X {x:.1f}, Y {y:.1f} is narrower than every tool in use "
                    f"(smallest {core.fmt(smallest)} mm)"))
                rest = mask.minus(rest, part)
        if g.size(rest) > 0.5:
            x, y = g.middle(max(g.clusters(rest), key=g.size))
            self.notes.append(tr(
                f"Ở độ sâu {core.fmt(level)} mm còn sót khoảng {g.size(rest):.1f} mm2 (góc trong bị lượn, hoặc khe "
                f"hẹp hơn dao), chỗ lớn nhất ở X {x:.1f}, Y {y:.1f}",
                f"At depth {core.fmt(level)} mm about {g.size(rest):.1f} mm2 is left (rounded inner corners, or gaps "
                f"narrower than the tool), largest spot at X {x:.1f}, Y {y:.1f}"))

    def blocks(self, prefix, enabled, general):
        """Đổi thành khối: dao lớn trước; cùng dao thì hình cơ bản trước, rồi tới các vùng từ nông xuống sâu."""
        names = {"hole": tr("Lỗ", "Hole"), "ring": tr("Rãnh tròn", "Ring"), "pocket": tr("Hốc", "Pocket"),
                 "step": tr("Bậc hở", "Open step"), "level": tr("Phay hạ", "Level"), "corner": tr("Vét góc", "Corners")}
        order = sorted(self.jobs, key=lambda j: (-j["tool"]["tool"], j["kind"] == "area", j.get("index", 0)))
        token, counts, out = uuid.uuid4().hex[:8], {}, []
        for i, job in enumerate(order):
            job["id"] = f"{token}-{i}"
            counts[job["label"]] = counts.get(job["label"], 0) + 1
            params = {key: default for key, _, default in core.FIELDS[job["kind"]]}
            params.update(job["params"])
            out.append({"type": job["kind"], "name": f"{prefix}{names[job['label']]} {counts[job['label']]}",
                        "enabled": enabled, "params": params, "general": {**general, **job["tool"]},
                        "cad": {"id": job["id"], "after": [], "tool": job["tool"]["tool"],
                                "floor": round(params["z0"] - params["dz"], 4),
                                "lock": {k: params[k] for k in ("x0", "y0", "rmin", "rmax", "dx", "dy", "shape")
                                         if k in params}}})
        for job, b in zip(order, out):
            b["cad"]["after"] = [j["id"] for j in job["after"]]
        return out


def either_all(grid, masks):
    m = grid.empty()
    for other in masks:
        m = mask.either(m, other)
    return m


def _sums(g, rows):
    """Bảng tổng tích luỹ để đếm ô trong hình chữ nhật thật nhanh."""
    table = [[0] * (g.nx + 1)]
    for row in rows:
        line, total, up = [0], 0, table[-1]
        bits = format(row, f"0{g.nx}b")[::-1]
        for i, bit in enumerate(bits):
            total += bit == "1"
            line.append(total + up[i + 1])
        table.append(line)
    return table


def _count(g, table, xa, ya, xb, yb):
    def clamp(v, n):
        return max(0, min(n, v))
    i0, i1 = clamp(math.ceil((xa - g.x0) / g.h), g.nx), clamp(math.floor((xb - g.x0) / g.h) + 1, g.nx)
    j0, j1 = clamp(math.ceil((ya - g.y0) / g.h), g.ny), clamp(math.floor((yb - g.y0) / g.h) + 1, g.ny)
    if i1 <= i0 or j1 <= j0:
        return 0
    return table[j1][i1] - table[j0][i1] - table[j1][i0] + table[j0][i0]


def check_order(blocks):
    """Kiểm quan hệ giữa các khối sinh từ JSON CAD. Lỗi nguy hiểm: ValueError. Trả về các cảnh báo."""
    where = {b["cad"]["id"]: i for i, b in enumerate(blocks) if b.get("cad")}
    warnings = []

    def changed(b):
        g, p, cad = b["general"], b["params"], b["cad"]
        return (abs(g["tool"] - cad["tool"]) > 1e-6 or p["z0"] - p["dz"] > cad["floor"] + 1e-3
                or any(p.get(k) != v if isinstance(v, str) else abs(p[k] - v) > 1e-3 for k, v in cad["lock"].items()))
    for i, b in enumerate(blocks):
        if not b.get("enabled", True) or not b.get("cad"):
            continue
        name = b["name"]
        core.require(b["type"] not in ("area", "points") or abs(b["general"]["tool"] - b["cad"]["tool"]) < 1e-6,
                     tr(f"Khối '{name}' được tính cho dao {core.fmt(b['cad']['tool'])} mm. Muốn đổi dao, hãy nhập lại "
                        "JSON CAD.", f"Block '{name}' was computed for a {core.fmt(b['cad']['tool'])} mm tool. "
                        "Import the CAD JSON again to change the tool."))
        for other in b["cad"]["after"]:
            k = where.get(other)
            core.require(k is not None and k < i and not changed(blocks[k]),
                         tr(f"Khối '{name}' cần một khối khác phay trước, nhưng khối đó đã bị xoá, sửa hoặc chuyển xuống "
                            "sau: dao có thể đâm vào phôi. Hãy nhập lại JSON CAD.",
                            f"Block '{name}' needs another block to run first, but that block was deleted, changed or "
                            "moved after it: the tool may hit stock. Import the CAD JSON again."))
            if not blocks[k].get("enabled", True):
                warnings.append(tr(f"'{blocks[k]['name']}' đang tắt, nhưng phải được phay xong trước khi chạy '{name}'.",
                                   f"'{blocks[k]['name']}' is off, but it must already be cut before '{name}' runs."))
    return warnings
