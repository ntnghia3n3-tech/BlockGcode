"""Hình học phẳng chính xác (đoạn thẳng + cung tròn) để tính đường biên và đường dao cắt biên.

Hình: ('poly', [(x, y), ...]) hoặc ('circle', (cx, cy), r).
Đoạn: dict a, b (điểm đầu, cuối), c (tâm, None nếu thẳng), r, ccw, src (các hình tạo ra nó).
Quy ước: đi theo đường biên thì VẬT LIỆU NẰM BÊN PHẢI (biên ngoài đi cùng chiều kim đồng hồ).
"""
import math

from lang import tr

TOL = 1e-7


def add(p, q, k=1.0):
    return (p[0] + q[0] * k, p[1] + q[1] * k)


def sub(p, q):
    return (p[0] - q[0], p[1] - q[1])


def cross(u, v):
    return u[0] * v[1] - u[1] * v[0]


def inside(shape, p):
    if shape[0] == "circle":
        return math.dist(p, shape[1]) < shape[2]
    hit, pts = False, shape[1]
    for a, b in zip(pts, pts[1:] + pts[:1]):
        if (a[1] > p[1]) != (b[1] > p[1]):
            if p[0] < a[0] + (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]):
                hit = not hit
    return hit


def line_line(a, b, c, d):
    """Giao điểm của hai đường thẳng vô hạn; rỗng nếu song song."""
    u, v = sub(b, a), sub(d, c)
    den = cross(u, v)
    if abs(den) < 1e-12:
        return []
    return [add(a, u, cross(sub(c, a), v) / den)]


def line_circle(a, b, c, r):
    u, w = sub(b, a), sub(a, c)
    A = u[0] ** 2 + u[1] ** 2
    B = 2 * (u[0] * w[0] + u[1] * w[1])
    if abs(abs(cross(u, w)) / math.sqrt(A) - r) < 1e-6:       # tiếp xúc
        return [add(a, u, -B / (2 * A))]
    disc = B * B - 4 * A * (w[0] ** 2 + w[1] ** 2 - r * r)
    if disc < -1e-9:
        return []
    root = math.sqrt(max(disc, 0))
    return [add(a, u, (-B + s * root) / (2 * A)) for s in (-1, 1)]


def circle_circle(c1, r1, c2, r2):
    d = math.dist(c1, c2)
    if d < TOL or d > r1 + r2 + TOL or d < abs(r1 - r2) - TOL:
        return []
    x = (d * d + r1 * r1 - r2 * r2) / (2 * d)
    h = math.sqrt(max(r1 * r1 - x * x, 0))
    u = ((c2[0] - c1[0]) / d, (c2[1] - c1[1]) / d)
    if min(abs(d - r1 - r2), abs(d - abs(r1 - r2))) < 1e-6:   # tiếp xúc
        return [add(c1, u, r1 if d > max(r1, r2) or r1 > r2 else -r1)]
    m = add(c1, u, x)
    return [add(m, (-u[1], u[0]), s * h) for s in (-1, 1)]


def angle(c, p):
    return math.atan2(p[1] - c[1], p[0] - c[0])


def sweep(piece):
    a0, a1 = angle(piece["c"], piece["a"]), angle(piece["c"], piece["b"])
    s = ((a1 - a0) if piece["ccw"] else (a0 - a1)) % (2 * math.pi)
    return 2 * math.pi if s < 1e-9 else s


def point_at(piece, t):
    """Điểm ở phần t (0..1) của đoạn."""
    if piece["c"] is None:
        return add(piece["a"], sub(piece["b"], piece["a"]), t)
    c, r = piece["c"], piece["r"]
    g = angle(c, piece["a"]) + (1 if piece["ccw"] else -1) * sweep(piece) * t
    return (c[0] + r * math.cos(g), c[1] + r * math.sin(g))


def tangent(piece, t):
    if piece["c"] is None:
        d = sub(piece["b"], piece["a"])
    else:
        p = sub(point_at(piece, t), piece["c"])
        d = (-p[1], p[0]) if piece["ccw"] else (p[1], -p[0])
    n = math.hypot(*d)
    return (d[0] / n, d[1] / n)


def length(piece):
    return math.dist(piece["a"], piece["b"]) if piece["c"] is None else piece["r"] * sweep(piece)


def distance(piece, p):
    if piece["c"] is None:
        d = sub(piece["b"], piece["a"])
        w = sub(p, piece["a"])
        k = max(0, min(1, (w[0] * d[0] + w[1] * d[1]) / (d[0] ** 2 + d[1] ** 2)))
        return math.dist(p, add(piece["a"], d, k))
    a0, g = angle(piece["c"], piece["a"]), angle(piece["c"], p)
    off = ((g - a0) if piece["ccw"] else (a0 - g)) % (2 * math.pi)
    if off <= sweep(piece):
        return abs(math.dist(p, piece["c"]) - piece["r"])
    return min(math.dist(p, piece["a"]), math.dist(p, piece["b"]))


def boundary(shapes, material):
    """Các vòng biên của vùng material(p). shapes: những hình mà biên vùng có thể nằm trên đó."""
    edges, circles = [], []
    for i, s in enumerate(shapes):
        if s[0] == "circle":
            circles.append((s[1], s[2], i))
        else:
            edges += [(a, b, i) for a, b in zip(s[1], s[1][1:] + s[1][:1])]
    raw = []
    for a, b, i in edges:                                    # cắt cạnh thẳng tại mọi giao điểm
        cuts = [a, b]
        for c, d, _ in edges:
            cuts += line_line(a, b, c, d) + [c, d]
        for c, r, _ in circles:
            cuts += line_circle(a, b, c, r)
        u = sub(b, a)
        L = u[0] ** 2 + u[1] ** 2
        ts = []
        for p in cuts:
            t = ((p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1]) / L
            if -TOL <= t <= 1 + TOL and abs(cross(u, sub(p, a))) < 1e-6 * math.sqrt(L):
                ts.append(min(1, max(0, t)))
        ts = sorted(ts)
        for t0, t1 in zip(ts, ts[1:]):
            if (t1 - t0) * math.sqrt(L) > 1e-6:
                raw.append({"a": add(a, u, t0), "b": add(a, u, t1), "c": None, "src": {i}})
    for c, r, i in circles:                                  # cắt đường tròn thành cung
        cuts = [(c[0] + r, c[1]), (c[0] - r, c[1])]
        for a, b, _ in edges:
            cuts += [p for p in line_circle(a, b, c, r) if distance({"a": a, "b": b, "c": None}, p) < 1e-6]
        for c2, r2, j in circles:
            if j != i:
                cuts += circle_circle(c, r, c2, r2)
        gs = sorted({round(angle(c, p) % (2 * math.pi), 9) for p in cuts})
        for g0, g1 in zip(gs, gs[1:] + [gs[0] + 2 * math.pi]):
            if (g1 - g0) * r > 1e-6:
                raw.append({"a": (c[0] + r * math.cos(g0), c[1] + r * math.sin(g0)),
                            "b": (c[0] + r * math.cos(g1), c[1] + r * math.sin(g1)),
                            "c": c, "r": r, "ccw": True, "src": {i}})
    kept = {}
    for piece in raw:                      # giữ đoạn có vật liệu ở đúng một phía, quay cho vật liệu ở bên phải
        m, d = point_at(piece, 0.5), tangent(piece, 0.5)
        left = material(add(m, (-d[1], d[0]), 1e-5))
        if left == material(add(m, (d[1], -d[0]), 1e-5)):
            continue
        if left:
            piece["a"], piece["b"] = piece["b"], piece["a"]
            if piece["c"] is not None:
                piece["ccw"] = not piece["ccw"]
        key = tuple(tuple(round(v, 5) for v in p) for p in (piece["a"], m, piece["b"]))
        if key in kept:
            kept[key]["src"] |= piece["src"]
        else:
            kept[key] = piece
    rest, loops = list(kept.values()), []
    while rest:
        loop = [rest.pop(0)]
        while math.dist(loop[-1]["b"], loop[0]["a"]) > 1e-5:
            following = [p for p in rest if math.dist(p["a"], loop[-1]["b"]) <= 1e-5]
            if not following:
                raise ValueError(tr("Biên chi tiết không khép kín, không tính được",
                                    "The outline is not closed, cannot compute it"))
            if len(following) > 1:                  # hai vòng chạm nhau tại một điểm: rẽ trái nhất để tách chúng
                last, here = loop[-1], loop[-1]["b"]
                u = sub(here, point_at(last, 1 - min(0.5, 0.01 / length(last))))

                def turn(p):
                    v = sub(point_at(p, min(0.5, 0.01 / length(p))), here)
                    return math.atan2(cross(u, v), u[0] * v[0] + u[1] * v[1])
                following.sort(key=turn, reverse=True)
            nearest = next(i for i, p in enumerate(rest) if p is following[0])
            loop.append(rest.pop(nearest))
        loops.append(_merge(loop))
    return loops


def _merge(loop):
    """Ghép các đoạn liền nhau cùng nằm trên một đường thẳng hoặc một đường tròn."""
    def same(p, q):
        if p["c"] is None and q["c"] is None:
            u, v = tangent(p, 1), tangent(q, 0)
            return abs(cross(u, v)) < 1e-7 and u[0] * v[0] + u[1] * v[1] > 0
        return (p["c"] is not None and q["c"] is not None and math.dist(p["c"], q["c"]) < 1e-6
                and abs(p["r"] - q["r"]) < 1e-6 and p["ccw"] == q["ccw"]
                and sweep(p) + sweep(q) < 2 * math.pi - 1e-6)

    for _ in range(len(loop)):            # xoay để điểm đầu không nằm giữa một đoạn dài
        if not same(loop[-1], loop[0]):
            break
        loop = loop[1:] + loop[:1]
    out = [loop[0]]
    for p in loop[1:]:
        if same(out[-1], p):
            out[-1] = dict(out[-1], b=p["b"], src=out[-1]["src"] | p["src"])
        else:
            out.append(p)
    return out


def area(loop):
    """Diện tích có dấu: âm nếu đi cùng chiều kim đồng hồ."""
    pts = [point_at(p, k / 32) for p in loop for k in range(32)]
    return sum(cross(a, b) for a, b in zip(pts, pts[1:] + pts[:1])) / 2


def offset(loop, radius):
    """Đường tâm dao chạy phía NGOÀI vật liệu, cách biên đúng bằng radius."""
    narrow = tr(f"Biên có chỗ lõm hẹp hơn dao đường kính {2 * radius:g} mm, hãy dùng dao nhỏ hơn",
                f"The outline has a concave spot too narrow for a {2 * radius:g} mm tool, use a smaller tool")
    moved = []
    for p in loop:
        q = dict(p)
        for end, t in (("a", 0), ("b", 1)):
            d = tangent(p, t)
            q[end] = add(p[end], (-d[1], d[0]), radius)
        if p["c"] is not None:
            q["r"] = p["r"] + (-radius if p["ccw"] else radius)
            if q["r"] <= 1e-6:
                raise ValueError(narrow)
        moved.append(q)
    corners = []
    for i, p in enumerate(loop):
        j = (i + 1) % len(loop)
        u, v = tangent(p, 1), tangent(loop[j], 0)
        turn, dot = cross(u, v), u[0] * v[0] + u[1] * v[1]
        if turn < -1e-7 or (abs(turn) <= 1e-7 and dot < 0):        # góc lồi: cung quanh đỉnh
            corners.append((i, {"a": moved[i]["b"], "b": moved[j]["a"], "c": p["b"], "r": radius,
                                "ccw": False}))
        elif turn > 1e-7:                                          # góc lõm: cắt tại giao điểm
            m, n = moved[i], moved[j]
            if m["c"] is None and n["c"] is None:
                hits = line_line(m["a"], m["b"], n["a"], n["b"])
            elif m["c"] is None:
                hits = line_circle(m["a"], m["b"], n["c"], n["r"])
            elif n["c"] is None:
                hits = line_circle(n["a"], n["b"], m["c"], m["r"])
            else:
                hits = circle_circle(m["c"], m["r"], n["c"], n["r"])
            if not hits:
                raise ValueError(narrow)
            best = min(hits, key=lambda h: math.dist(h, p["b"]))
            moved[i]["b"], moved[j]["a"] = best, best
    path = []
    extra = dict(corners)
    for i, p in enumerate(moved):
        path.append(p)
        if i in extra:
            path.append(extra[i])
    for piece in path:                     # kiểm chống lẹm: không chỗ nào gần biên hơn bán kính dao
        n = max(2, int(length(piece) / 0.2))
        for k in range(n + 1):
            q = point_at(piece, k / n)
            if min(distance(e, q) for e in loop) < radius - 1e-3:
                raise ValueError(narrow)
    return [p for p in path if length(p) > 1e-6]


def flip(path):
    """Cùng đường đó, đi ngược lại."""
    return [dict(p, a=p["b"], b=p["a"], **({"ccw": not p["ccw"]} if p["c"] is not None else {})) for p in reversed(path)]


def side_offset(path, w, closed):
    """Đường song song cách path một khoảng w về bên trái hướng đi (w < 0: bên phải).

    Chịu được toạ độ đã làm tròn 4 chữ số: chỗ nối gần trơn thì nối thẳng, không tìm giao điểm.
    """
    if w < 0:
        return flip(side_offset(flip(path), -w, closed))
    narrow = tr(f"Đường cắt có chỗ lõm quá hẹp để nới rãnh {w:g} mm", f"The path is too narrow to widen the slot by {w:g} mm")
    path = [p for p in path if length(p) > 0.02]
    moved = []
    for p in path:
        q = dict(p)
        for end, t in (("a", 0), ("b", 1)):
            d = tangent(p, t)
            q[end] = add(p[end], (-d[1], d[0]), w)
        if p["c"] is not None:
            q["r"] = p["r"] + (-w if p["ccw"] else w)
            if q["r"] <= 1e-3:
                raise ValueError(narrow)
        moved.append(q)
    joints = {}
    for i in range(len(path) if closed else len(path) - 1):
        j = (i + 1) % len(path)
        u, v = tangent(path[i], 1), tangent(path[j], 0)
        turn = math.atan2(cross(u, v), u[0] * v[0] + u[1] * v[1])
        m, n = moved[i], moved[j]
        if abs(turn) < 0.03:
            joints[i] = {"a": m["b"], "b": n["a"], "c": None}
        elif turn < 0:
            joints[i] = {"a": m["b"], "b": n["a"], "c": path[i]["b"], "r": w, "ccw": False}
        else:
            if m["c"] is None and n["c"] is None:
                hits = line_line(m["a"], m["b"], n["a"], n["b"])
            elif m["c"] is None:
                hits = line_circle(m["a"], m["b"], n["c"], n["r"])
            elif n["c"] is None:
                hits = line_circle(n["a"], n["b"], m["c"], m["r"])
            else:
                hits = circle_circle(m["c"], m["r"], n["c"], n["r"])
            if not hits:
                raise ValueError(narrow)
            m["b"] = n["a"] = min(hits, key=lambda h: math.dist(h, path[i]["b"]))
    out = []
    for i, p in enumerate(moved):
        out += [p] + ([joints[i]] if i in joints else [])
    out = [p for p in out if math.dist(p["a"], p["b"]) > 1e-6]
    for piece in out:
        n = max(2, int(length(piece) / 0.2))
        for k in range(n + 1):
            if min(distance(e, point_at(piece, k / n)) for e in path) < w - 0.03:
                raise ValueError(narrow)
    return out


def to_points(path, fmt):
    """Đổi đường thành bảng 'N: X, Y, T, R' của khối Điểm; cung chia không quá 90 độ."""
    rows = []
    for p in path:
        if length(p) < 1e-6:
            continue
        n = 1 if p["c"] is None else max(1, math.ceil(sweep(p) / (math.pi / 2) - 1e-6))
        kind, r = (0, 0) if p["c"] is None else (-1 if p["ccw"] else 1, p["r"])
        rows += [(point_at(p, k / n), kind, r) for k in range(n)]
    rows.append((point_at(path[-1], 1), 0, 0))
    return "".join(f"{i}: {fmt(q[0])}, {fmt(q[1])}, {kind}, {fmt(r)}\n"
                   for i, (q, kind, r) in enumerate(rows, 1))



def part_of(path, start, end):
    """Đoạn của một đường kín, từ vị trí start đến end (mm dọc theo đường, được quá một vòng)."""
    total = sum(length(p) for p in path)
    out, at = [], 0.0
    for p in path * 3:
        size = length(p)
        a, b = max(start + total, at), min(end + total, at + size)
        if b - a > 1e-6:
            out.append(dict(p, a=point_at(p, (a - at) / size), b=point_at(p, (b - at) / size)))
        at += size
    return out


def corner_of(path, sx, sy):
    """Vị trí trên đường kín gần góc (sx, sy) nhất của hình bao."""
    marks, at = [], 0.0
    for p in path:
        n = max(1, math.ceil(length(p) / 0.05))
        marks += [(at + length(p) * k / n, point_at(p, k / n)) for k in range(n)]
        at += length(p)
    w = max(q[0] for _, q in marks) - min(q[0] for _, q in marks)
    h = max(q[1] for _, q in marks) - min(q[1] for _, q in marks)
    return max(marks, key=lambda m: sx * m[1][0] / w + sy * m[1][1] / h)[0]
