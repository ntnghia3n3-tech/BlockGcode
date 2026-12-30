"""Cua so xem duong tam dao 3D (chieu song song), chi dung Tkinter."""
import math
import tkinter as tk
from tkinter import ttk

import core
import outline
import scrollframe
import tooltips
from lang import tr

COLORS = ["#d62728", "#1f77b4", "#2ca02c", "#ff7f0e", "#9467bd",
          "#17becf", "#e377c2", "#8c564b", "#bcbd22", "#000000"]
VIEWS = [(("XY (trên)", "XY (top)"), (0, 90)), (("XZ (trước)", "XZ (front)"), (0, 0)),
         (("YZ (bên)", "YZ (side)"), (-90, 0)), (("3D", "3D"), (-35, 30))]


def rotate(p, azimuth, elevation, zscale=1.0):
    """Diem (x,y,z) -> (ngang, doc) tren man hinh, truc doc huong len.

    azimuth quay quanh Z; elevation la goc nhin tu mat XY len (90 do = nhin tu tren).
    """
    x, y, z = p[0], p[1], p[2] * zscale
    a, e = math.radians(azimuth), math.radians(elevation)
    u = x * math.cos(a) - y * math.sin(a)
    depth = x * math.sin(a) + y * math.cos(a)
    return u, depth * math.sin(e) + z * math.cos(e)


def clip_below(run, z_min):
    """Cat bo phan duong nam duoi muc z_min; tra ve danh sach cac doan lien tuc."""
    pieces, current = [], []
    for a, b in zip(run, run[1:]):
        if a[2] < z_min and b[2] < z_min:
            a = b = None
        elif a[2] < z_min or b[2] < z_min:
            k = (z_min - a[2]) / (b[2] - a[2])
            cross = tuple(i + (j - i) * k for i, j in zip(a, b))
            a, b = (cross, b) if a[2] < z_min else (a, cross)
        if a is None or (current and current[-1] != a):
            if current:
                pieces.append(current)
            current = []
        if a is not None:
            current = current + [b] if current else [a, b]
    if current:
        pieces.append(current)
    return pieces


class Viewer(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title(tr("Xem 3D", "3D view"))
        room_w, room_h = scrollframe.usable_screen(self)
        self.geometry(f"{min(1000, room_w)}x{min(700, room_h)}")
        self.azimuth, self.elevation = VIEWS[-1][1]
        self.scale, self.offset, self.drag = 10.0, [0.0, 0.0], None
        self.paths, self.shown = [], []
        self.show_rapid = tk.BooleanVar(value=True)
        self.zscale = tk.DoubleVar(value=1.0)
        self.zmin = tk.DoubleVar(value=0.0)

        self.side = scrollframe.ScrollFrame(self, sideways=False)
        self.side.pack(side="left", fill="y")
        side = self.side.body
        side.configure(padding=6)
        ttk.Button(side, text=tr("Vẽ lại", "Redraw"), command=self.reload).pack(fill="x")
        for name, angles in VIEWS:
            ttk.Button(side, text=tr(*name), command=lambda a=angles: self.set_view(*a)).pack(fill="x")
        ttk.Button(side, text=tr("Vừa khung", "Fit to window"), command=self.fit).pack(fill="x")
        rapid = ttk.Checkbutton(side, text=tr("Hiện G0 (nét đứt)", "Show G0 (dashed)"), variable=self.show_rapid,
                                command=self.draw)
        rapid.pack(anchor="w", pady=4)
        tooltips.attach("view", "rapid", rapid)
        ttk.Label(side, text=tr("Phóng đại trục Z", "Z axis stretch")).pack(anchor="w")
        stretch = tk.Scale(side, from_=1, to=20, orient="horizontal", variable=self.zscale,
                           command=lambda _: self.draw())
        stretch.pack(fill="x")
        tooltips.attach("view", "zscale", stretch)
        ttk.Label(side, text=tr("Chỉ vẽ từ Z này trở lên", "Draw from this Z up")).pack(anchor="w")
        self.zslider = tk.Scale(side, orient="horizontal", variable=self.zmin,
                                resolution=0.01, command=lambda _: self.draw())
        self.zslider.pack(fill="x")
        tooltips.attach("view", "zmin", self.zslider)
        ttk.Label(side, text=tr("Khối cần vẽ", "Blocks to draw")).pack(anchor="w", pady=(8, 0))
        self.block_list = ttk.Frame(side)
        self.block_list.pack(fill="x")
        ttk.Label(side, foreground="gray", text=(
            tr("Kéo trái: xoay\nKéo phải: di chuyển\nCuộn chuột: phóng to",
               "Left drag: rotate\nRight drag: move\nWheel: zoom"))).pack(side="bottom")

        self.canvas = tk.Canvas(self, background="white", highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        c = self.canvas
        for button in (1, 3):
            c.bind(f"<ButtonPress-{button}>", self.press)
        c.bind("<B1-Motion>", self.turn)
        c.bind("<B3-Motion>", self.pan)
        c.bind("<MouseWheel>", lambda e: self.zoom(e, 1.2 if e.delta > 0 else 1 / 1.2))
        c.bind("<Button-4>", lambda e: self.zoom(e, 1.2))
        c.bind("<Button-5>", lambda e: self.zoom(e, 1 / 1.2))
        self.reload()
        self.update_idletasks()
        self.side.canvas.configure(width=side.winfo_reqwidth() + self.side.bar_y.winfo_reqwidth())
        self.after(100, self.fit)

    # ------------------------------------------------------------ du lieu
    def reload(self):
        """Doc lai Block Train; giu nguyen lua chon cu theo ten va vi tri."""
        old = {(i, name): var.get() for i, name, var in self.shown}
        old_mode = {(i, name): mode.get() for (i, name, _), (_, _, _, mode, _) in
                    zip(self.shown, self.paths)}
        for child in self.block_list.winfo_children():
            child.destroy()
        self.paths, self.shown = [], []
        for i, block in enumerate(self.app.blocks):
            try:
                path = core.toolpath(block)
            except (ValueError, OSError) as e:
                self.app.error(str(e))
                continue
            var = tk.BooleanVar(value=old.get((i, block["name"]), block["enabled"]))
            color = COLORS[i % len(COLORS)]
            tk.Checkbutton(self.block_list, text=f"{i + 1}. {block['name']}", variable=var,
                           fg=color, command=self.draw).pack(anchor="w")
            mode = tk.StringVar(value=old_mode.get((i, block["name"]), "path"))
            choice = ttk.Frame(self.block_list)
            choice.pack(anchor="w", padx=(20, 0))
            for value, text in (("path", tr("Đường dao", "Tool path")), ("outline", tr("Biên", "Boundary"))):
                button = ttk.Radiobutton(choice, text=text, value=value, variable=mode,
                                         command=self.draw)
                button.pack(side="left")
                tooltips.attach("view", "mode", button)
            general = core.parse_params(core.GENERAL, block["general"])
            shape = {"tool": general["tool"], "radius": core.cut_radius(general, float(block["params"]["dz"])),
                     "top": float(block["params"]["z0"]), "loops": None}
            self.paths.append((color, path, var, mode, shape))
            self.shown.append((i, block["name"], var))
        depths = [p[2] for _, path, *_ in self.paths for cut, run in path if cut for p in run]
        low, high = (min(depths), max(depths)) if depths else (0.0, 0.0)
        self.zslider.configure(from_=low, to=high)
        self.zmin.set(low)
        self.draw()

    def state(self):
        """Các lựa chọn đang đặt, để giữ lại khi dựng lại cửa sổ (đổi ngôn ngữ)."""
        return ([(var.get(), mode.get()) for _, _, var, mode, _ in self.paths],
                (self.azimuth, self.elevation),
                (self.show_rapid.get(), self.zscale.get(), self.zmin.get()))

    def restore(self, state):
        chosen, (self.azimuth, self.elevation), (rapid, zscale, zmin) = state
        for (_, _, var, mode, _), (shown, kind) in zip(self.paths, chosen):
            var.set(shown)
            mode.set(kind)
        self.show_rapid.set(rapid)
        self.zscale.set(zscale)
        self.zmin.set(zmin)
        self.draw()

    def visible_runs(self):
        z_min = self.zmin.get() - 1e-6
        for color, path, var, mode, shape in self.paths:
            if not var.get():
                continue
            if mode.get() == "outline":
                for run in self.outline_runs(path, shape, z_min):
                    yield color, True, run
                continue
            for cut, run in path:
                if cut:
                    for piece in clip_below(run, z_min):
                        yield color, True, piece
                elif self.show_rapid.get():
                    yield color, False, run

    def outline_runs(self, path, shape, z_min):
        """Khung biên của một khối; phần tính nặng chỉ làm một lần rồi nhớ lại."""
        if shape["loops"] is None:
            self.configure(cursor="watch")
            self.update_idletasks()
            shape["loops"] = outline.contours(path, shape["radius"])
            self.configure(cursor="")
        bottom = min(p[2] for cut, run in path if cut for p in run)
        low = max(bottom, z_min)
        if low > shape["top"]:
            return []
        return outline.wireframe(shape["loops"], shape["top"], low, shape["tool"])

    # ------------------------------------------------------------ ve
    def project(self, p):
        return rotate(p, self.azimuth, self.elevation, self.zscale.get())

    def screen(self, p):
        u, v = self.project(p)
        return (self.canvas.winfo_width() / 2 + self.offset[0] + u * self.scale,
                self.canvas.winfo_height() / 2 + self.offset[1] - v * self.scale)

    def draw(self):
        self.canvas.delete("all")
        for color, cut, run in self.visible_runs():
            xy = [c for p in run for c in self.screen(p)]
            self.canvas.create_line(*xy, fill=color, dash=() if cut else (3, 4))
        # truc toa do o goc, do dai co dinh tren man hinh
        length = 50 / self.scale
        z = self.zscale.get()
        for name, end, color in [("X", (length, 0, 0), "red"), ("Y", (0, length, 0), "green"),
                                 ("Z", (0, 0, length / z), "blue")]:
            a, b = self.screen((0, 0, 0)), self.screen(end)
            if math.dist(a, b) > 5:
                self.canvas.create_line(*a, *b, fill=color, width=2, arrow="last")
                self.canvas.create_text(*b, text=name, fill=color, anchor="sw")

    def fit(self):
        points = [self.project(p) for _, _, run in self.visible_runs() for p in run]
        if points:
            us, vs = [p[0] for p in points], [p[1] for p in points]
            width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
            self.scale = 0.9 * min(width / max(max(us) - min(us), 1),
                                   height / max(max(vs) - min(vs), 1))
            self.offset = [-(max(us) + min(us)) / 2 * self.scale,
                           (max(vs) + min(vs)) / 2 * self.scale]
        self.draw()

    # ------------------------------------------------------------ chuot
    def set_view(self, azimuth, elevation):
        self.azimuth, self.elevation = azimuth, elevation
        self.fit()

    def press(self, event):
        self.drag = (event.x, event.y)

    def turn(self, event):
        dx, dy = event.x - self.drag[0], event.y - self.drag[1]
        self.drag = (event.x, event.y)
        self.azimuth += dx * 0.5
        self.elevation = max(-90, min(90, self.elevation + dy * 0.5))
        self.draw()

    def pan(self, event):
        self.offset[0] += event.x - self.drag[0]
        self.offset[1] += event.y - self.drag[1]
        self.drag = (event.x, event.y)
        self.draw()

    def zoom(self, event, factor):
        # giu nguyen diem duoi con tro
        x = event.x - self.canvas.winfo_width() / 2
        y = event.y - self.canvas.winfo_height() / 2
        self.offset = [x + (self.offset[0] - x) * factor, y + (self.offset[1] - y) * factor]
        self.scale *= factor
        self.draw()
