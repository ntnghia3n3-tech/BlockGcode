"""Đường dao dọn một vùng phẳng bất kỳ, chừa lại các phần phải giữ (gờ, trụ lồi, thành hốc).

Dữ liệu vùng (chuỗi JSON của khối 'area'): {"domain": [đoạn...], "keep": [[đoạn...], ...]}
  domain: biên ngoài mà TÂM dao không được ra khỏi; keep: các vòng biên của phần phải giữ.
  Đoạn thẳng [ax, ay, bx, by]; cung [ax, ay, bx, by, cx, cy, ccw].
open = 1: tâm dao được ra ngoài domain tối đa một bán kính (bằng đúng bề rộng rãnh cắt rời);
open = 0 (lớp xuyên thủng): không được ra ngoài, để không cắt rời sớm.
Tâm dao hợp lệ: trong domain, ngoài phần giữ, và cách phần giữ ít nhất bán kính dao.
"""
import json
import math

import geo2d
from lang import tr


def encode(domain, keep, open_edge):
    def one(p):
        row = [round(v, 6) for v in (*p["a"], *p["b"])]
        if p["c"] is not None:
            row += [round(p["c"][0], 6), round(p["c"][1], 6), int(p["ccw"])]
        return row
    return json.dumps({"open": int(open_edge), "domain": [one(p) for p in domain], "keep": [[one(p) for p in lp] for lp in keep]},
                      separators=(",", ":"))


def decode(text):
    def one(v):
        a, b = (float(v[0]), float(v[1])), (float(v[2]), float(v[3]))
        if len(v) == 4:
            return {"a": a, "b": b, "c": None}
        c = (float(v[4]), float(v[5]))
        return {"a": a, "b": b, "c": c, "r": math.dist(a, c), "ccw": bool(v[6])}
    try:
        data = json.loads(text)
        domain = [one(v) for v in data["domain"]]
        keep = [[one(v) for v in lp] for lp in data["keep"]]
        open_edge = bool(data["open"])
        if not domain:
            raise KeyError
    except (ValueError, KeyError, TypeError, IndexError):
        raise ValueError(tr("Dữ liệu vùng trống hoặc sai (khối này do Nhập JSON CAD tạo ra)",
                            "Area data is empty or invalid (this block is created by CAD JSON import)"))
    return domain, keep, open_edge


def polygon(loop):
    return ("poly", [geo2d.point_at(p, k / 48) for p in loop for k in range(1 if p["c"] is None else 48)])


class Region:
    def __init__(self, domain, keep, radius, open_edge):
        self.margin = radius - 0.05 if open_edge else 0.0   # nhỏ hơn bán kính: không chạy quanh cả biên ngoài
        self.domain, self.keep_loops, self.radius = domain, keep, radius
        self.walls = [p for lp in keep for p in lp]
        self.outer = polygon(domain)
        self.kept = [polygon(lp) for lp in keep]

    def in_keep(self, q):
        return sum(geo2d.inside(s, q) for s in self.kept) % 2 == 1

    def in_domain(self, q):
        return geo2d.inside(self.outer, q) or any(geo2d.distance(p, q) <= self.margin + 1e-4 for p in self.domain)

    def allowed(self, q):
        return (all(geo2d.distance(p, q) >= self.radius - 1e-3 for p in self.walls)
                and self.in_domain(q) and not self.in_keep(q))


def clip(piece, allowed):
    """Những phần của một đoạn mà tâm dao được đi."""
    n = max(2, math.ceil(geo2d.length(piece) / 0.2))
    ok = [allowed(geo2d.point_at(piece, k / n)) for k in range(n + 1)]

    def edge(inside, outside):
        for _ in range(14):
            mid = (inside + outside) / 2
            inside, outside = (mid, outside) if allowed(geo2d.point_at(piece, mid)) else (inside, mid)
        return inside

    out, k = [], 0
    while k <= n:
        if not ok[k]:
            k += 1
            continue
        first = k
        while k < n and ok[k + 1]:
            k += 1
        t0 = edge(first / n, (first - 1) / n) if first else 0.0
        t1 = edge(k / n, (k + 1) / n) if k < n else 1.0
        part = dict(piece, a=geo2d.point_at(piece, t0), b=geo2d.point_at(piece, t1))
        if (t1 - t0) * geo2d.length(piece) > 0.01:
            out.append(part)
        k += 1
    return out


def _walls_offset(keep, radius):
    """Đường chạy sát thành: dời mỗi đoạn ra ngoài một bán kính, thêm cung ở góc lồi (chưa cắt tỉa)."""
    for loop in keep:
        for i, p in enumerate(loop):
            ends = []
            for end, t in (("a", 0), ("b", 1)):
                d = geo2d.tangent(p, t)
                ends.append(geo2d.add(p[end], (-d[1], d[0]), radius))
            moved = dict(p, a=ends[0], b=ends[1])
            if p["c"] is not None:
                moved["r"] = p["r"] + (-radius if p["ccw"] else radius)
            if p["c"] is None or moved["r"] > 1e-3:
                yield moved
            q = loop[(i + 1) % len(loop)]
            u, v = geo2d.tangent(p, 1), geo2d.tangent(q, 0)
            turn = geo2d.cross(u, v)
            if turn < -1e-7 or (abs(turn) <= 1e-7 and u[0] * v[0] + u[1] * v[1] < 0):
                yield {"a": ends[1], "b": geo2d.add(p["b"], (-v[1], v[0]), radius), "c": p["b"],
                       "r": radius, "ccw": False}


def toolpath_runs(region, stepover):
    """Danh sách lượt chạy; mỗi lượt là chuỗi đoạn liền nhau, toàn bộ hợp lệ."""
    xs = [q[0] for q in region.outer[1]]
    ys = [q[1] for q in region.outer[1]]
    y0, y1 = min(ys) - region.margin + 1e-3, max(ys) + region.margin - 1e-3
    rows = max(1, math.ceil((y1 - y0) / stepover))
    pieces = []
    for i in range(rows + 1):
        y = y0 + (y1 - y0) * i / rows
        line = {"a": (min(xs) - region.margin - 0.01, y), "b": (max(xs) + region.margin + 0.01, y), "c": None}
        pieces += clip(line, region.allowed)
    # Vòng ngoài cùng tâm dao được tới. Thiếu nó, bậc sâu hơn có thể đâm vào dải phôi sót ngoài biên.
    edge = list(_walls_offset([region.domain], region.margin)) if region.margin else region.domain
    for piece in list(_walls_offset(region.keep_loops, region.radius)) + edge:
        pieces += clip(piece, region.allowed)
    runs, spots = [], []
    for loop in region.keep_loops:
        for p in loop:                         # lỗ vừa khít dao: chỉ hạ dao tại tâm
            if p["c"] is not None and p["ccw"] and abs(p["r"] - region.radius) <= 1e-3 and region.allowed(p["c"]):
                if not any(math.dist(p["c"], q["a"]) < 1e-3 for q in spots):
                    spots.append({"a": p["c"], "b": p["c"], "c": None})
    for p in pieces:
        if runs and math.dist(runs[-1][-1]["b"], p["a"]) < 2e-3:
            runs[-1].append(p)
        else:
            runs.append([p])
    return runs + [[p] for p in spots]


def reverse(run):
    return [dict(p, a=p["b"], b=p["a"], **({"ccw": not p["ccw"]} if p["c"] is not None else {}))
            for p in reversed(run)]


def ordered(region, runs):
    """Sắp lượt theo điểm gần nhất; trả về [(đi thẳng tới được mà không nhấc dao?, lượt)]."""
    rest, out, here = list(runs), [], None
    while rest:
        if here is None:
            i, back = 0, False
        else:
            i, back = min(((i, b) for i in range(len(rest)) for b in (False, True)),
                          key=lambda c: math.dist(here, rest[c[0]][-1]["b"] if c[1] else rest[c[0]][0]["a"]))
        run = rest.pop(i)
        run = reverse(run) if back else run
        linked = False
        if here is not None:
            gap = math.dist(here, run[0]["a"])
            n = max(1, math.ceil(gap / 0.2))
            linked = gap < 8 * region.radius and all(
                region.allowed(geo2d.add(here, geo2d.sub(run[0]["a"], here), k / n)) for k in range(n + 1))
        out.append((linked, run))
        here = run[-1]["b"]
    return out


def leftover(domain, keep, radius, open_edge, stepover, cell=0.25):
    """(diện tích mm2 dao không tới được, tâm của chỗ sót lớn nhất): góc trong, khe hẹp, lỗ nhỏ hơn dao."""
    region = Region(domain, keep, radius, open_edge)
    xs = [q[0] for q in region.outer[1]]
    ys = [q[1] for q in region.outer[1]]
    x0, y0 = min(xs), min(ys)
    covered = set()
    for run in toolpath_runs(region, stepover):
        for p in run:
            n = max(1, math.ceil(geo2d.length(p) / cell))
            for k in range(n + 1):
                qx, qy = geo2d.point_at(p, k / n)
                reach = int(radius / cell) + 2
                i0, j0 = round((qx - x0) / cell), round((qy - y0) / cell)
                for i in range(i0 - reach, i0 + reach + 1):
                    for j in range(j0 - reach, j0 + reach + 1):
                        if math.hypot(x0 + i * cell - qx, y0 + j * cell - qy) <= radius + 0.05:
                            covered.add((i, j))
    missed = set()
    for i in range(int((max(xs) - x0) / cell) + 1):
        for j in range(int((max(ys) - y0) / cell) + 1):
            q = (x0 + i * cell, y0 + j * cell)
            if (i, j) not in covered and geo2d.inside(region.outer, q) and not region.in_keep(q):
                missed.add((i, j))
    total, largest = len(missed), []
    while missed:
        group = [missed.pop()]
        for i, j in group:                     # gom các ô kề nhau thành một chỗ
            for near in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
                if near in missed:
                    missed.remove(near)
                    group.append(near)
        largest = max(largest, group, key=len)
    spot = tuple(sum(c[k] for c in largest) / len(largest) * cell + (x0, y0)[k] for k in (0, 1)) if largest else None
    return total * cell * cell, spot
