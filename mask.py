"""Mặt nạ trên lưới ô vuông: mỗi hàng là một số nguyên, bit i = ô thứ i. Dùng để theo dõi chỗ nào đã phay."""
import math

import geo2d


class Grid:
    def __init__(self, x0, y0, h, nx, ny):
        self.x0, self.y0, self.h, self.nx, self.ny = x0, y0, h, nx, ny
        self.full = (1 << nx) - 1

    def empty(self):
        return [0] * self.ny

    def centre(self, i, j):
        return self.x0 + i * self.h, self.y0 + j * self.h

    def spans(self, x, y, r):
        """Các hàng và đoạn ô có tâm cách (x, y) không quá r."""
        lo = max(0, math.ceil((y - r - self.y0) / self.h))
        hi = min(self.ny - 1, math.floor((y + r - self.y0) / self.h))
        for j in range(lo, hi + 1):
            dy = self.y0 + j * self.h - y
            half = math.sqrt(max(r * r - dy * dy, 0))
            a = max(0, math.ceil((x - half - self.x0) / self.h))
            b = min(self.nx - 1, math.floor((x + half - self.x0) / self.h))
            if a <= b:
                yield j, ((1 << (b - a + 1)) - 1) << a

    def disc(self, x, y, r):
        m = self.empty()
        for j, bits in self.spans(x, y, r):
            m[j] |= bits
        return m

    def rect(self, x0, y0, x1, y1):
        m = self.empty()
        a, b = max(0, math.ceil((x0 - self.x0) / self.h)), min(self.nx - 1, math.floor((x1 - self.x0) / self.h))
        if a <= b:
            bits = ((1 << (b - a + 1)) - 1) << a
            for j in range(max(0, math.ceil((y0 - self.y0) / self.h)),
                           min(self.ny - 1, math.floor((y1 - self.y0) / self.h)) + 1):
                m[j] = bits
        return m

    def touches(self, mask, x, y, r):
        return any(mask[j] & bits for j, bits in self.spans(x, y, r))

    def sweep(self, pieces, r):
        """Vết dao bán kính r chạy dọc các đoạn."""
        m = self.empty()
        for p in pieces:
            n = max(1, math.ceil(geo2d.length(p) / self.h))
            for k in range(n + 1):
                q = geo2d.point_at(p, k / n) if n > 1 or geo2d.length(p) > 1e-9 else p["a"]
                for j, bits in self.spans(q[0], q[1], r):
                    m[j] |= bits
        return m

    def size(self, mask):
        """Diện tích mm2."""
        return sum(bin(row).count("1") for row in mask) * self.h ** 2

    def clusters(self, mask):
        """Tách thành các cụm ô liền nhau."""
        rest, out = list(mask), []
        for j0 in range(self.ny):
            while rest[j0]:
                seed = rest[j0] & -rest[j0]
                group, todo = self.empty(), [(j0, seed)]
                while todo:
                    j, bits = todo.pop()
                    bits &= rest[j]
                    if not bits:
                        continue
                    while True:                                # loang trong hàng
                        more = (bits | bits << 1 | bits >> 1) & rest[j]
                        if more == bits:
                            break
                        bits = more
                    rest[j] &= ~bits
                    group[j] |= bits
                    todo += [(k, bits) for k in (j - 1, j + 1) if 0 <= k < self.ny]
                out.append(group)
        return out

    def middle(self, mask):
        sx = sy = n = 0
        for j, row in enumerate(mask):
            i = 0
            while row:
                if row & 1:
                    sx, sy, n = sx + i, sy + j, n + 1
                row >>= 1
                i += 1
        return self.centre(sx / n, sy / n)

    def encode(self, mask):
        return {"x": round(self.x0, 6), "y": round(self.y0, 6), "h": self.h, "n": [self.nx, self.ny],
                "rows": {str(j): format(row, "x") for j, row in enumerate(mask) if row}}


def decode(data):
    grid = Grid(float(data["x"]), float(data["y"]), float(data["h"]), int(data["n"][0]), int(data["n"][1]))
    mask = grid.empty()
    for j, row in data["rows"].items():
        mask[int(j)] = int(row, 16)
    return grid, mask


def both(a, b):
    return [x & y for x, y in zip(a, b)]


def either(a, b):
    return [x | y for x, y in zip(a, b)]


def minus(a, b):
    return [x & ~y for x, y in zip(a, b)]
