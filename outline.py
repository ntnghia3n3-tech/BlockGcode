"""Biên vùng cắt: hợp của các hình tròn bán kính dao quét dọc đường tâm dao (nhìn trên XY).

Cách làm: tính khoảng cách đến đường dao trên một lưới, rồi nối đường đồng mức
"khoảng cách = bán kính" (marching squares). Sai số cỡ một phần nhỏ của ô lưới.
"""
import math


def contours(runs, radius):
    """runs: trace của Writer [(cắt?, [(x,y,z), ...])]. Trả về list vòng [(x, y), ...]."""
    segments = set()
    for cut, run in runs:
        if not cut:
            continue
        for a, b in zip(run, run[1:]):   # các lớp Z trùng nhau trên XY chỉ tính một lần
            p, q = (round(a[0], 4), round(a[1], 4)), (round(b[0], 4), round(b[1], 4))
            segments.add((min(p, q), max(p, q)))
    if not segments:
        return []
    xs = [p[0] for s in segments for p in s]
    ys = [p[1] for s in segments for p in s]
    extent = max(max(xs) - min(xs), max(ys) - min(ys)) + 2 * radius
    h = max(radius / 12, extent / 900)
    x0, y0 = min(xs) - radius - 3 * h, min(ys) - radius - 3 * h
    reach = radius + 2 * h

    dist = {}                             # chỉ lưu các nút gần đường dao
    for (ax, ay), (bx, by) in segments:
        dx, dy = bx - ax, by - ay
        length2 = dx * dx + dy * dy
        for j in range(int((min(ay, by) - reach - y0) / h), int((max(ay, by) + reach - y0) / h) + 2):
            y = y0 + j * h
            for i in range(int((min(ax, bx) - reach - x0) / h), int((max(ax, bx) + reach - x0) / h) + 2):
                x = x0 + i * h
                k = 0.0 if not length2 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / length2))
                d = math.hypot(x - ax - k * dx, y - ay - k * dy)
                if d < reach and d < dist.get((i, j), reach):
                    dist[(i, j)] = d

    level = radius - 1e-6
    points, links = {}, {}
    cells = {(i - di, j - dj) for i, j in dist for di in (0, 1) for dj in (0, 1)}
    for i, j in cells:
        corner = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
        value = [dist.get(c, reach) for c in corner]
        crossed = []
        for k in range(4):
            a, b, va, vb = corner[k], corner[(k + 1) % 4], value[k], value[(k + 1) % 4]
            if (va < level) == (vb < level):
                continue
            edge = (min(a, b), max(a, b))
            t = (level - va) / (vb - va)
            points[edge] = (x0 + h * (a[0] + (b[0] - a[0]) * t), y0 + h * (a[1] + (b[1] - a[1]) * t))
            crossed.append(edge)
        for a, b in zip(crossed[::2], crossed[1::2]):
            links.setdefault(a, []).append(b)
            links.setdefault(b, []).append(a)

    loops = []
    while links:
        start = next(iter(links))
        loop, current = [start], start
        while links.get(current):
            following = links[current].pop()
            links[following].remove(current)
            if not links[current]:
                del links[current]
            loop.append(following)
            current = following
        links.pop(current, None)
        if len(loop) > 4:
            loops.append([points[e] for e in loop])
    return loops


def wireframe(loops, z_top, z_bottom, spacing):
    """Vòng ở mặt trên, mặt đáy và vài cạnh đứng cách nhau khoảng 'spacing'."""
    runs = []
    for loop in loops:
        for z in (z_top, z_bottom):
            runs.append([(x, y, z) for x, y in loop])
        walked = spacing
        for a, b in zip(loop, loop[1:]):
            walked += math.dist(a, b)
            if walked >= spacing:
                runs.append([(b[0], b[1], z_top), (b[0], b[1], z_bottom)])
                walked = 0.0
    return runs
