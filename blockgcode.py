"""Giao dien Block Gcode Generator. Chay: python blockgcode.py"""
import copy
import os
import time
import traceback
import tkinter as tk
from tkinter import filedialog, ttk

import cadjson
import core
import lang
import planner
import scrollframe
import toollib
import tooltips
import viewer
from lang import tr

HERE = os.path.dirname(os.path.abspath(__file__))
KINDS = list(core.TITLES)
PICTURES = {"box": "box.png", "tube": "tube.png", "points": "points.png",
            "file": None, "thread": "thread.png", "area": None}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"Block Gcode Generator {core.VERSION} (Python) - NBP Team (IOP)")
        self.blocks, self.gcode, self.images = [], "", []
        self.view = None
        self.flip = 0                       # 0 = X, 1 = Y: trục lật phôi cho mặt dưới
        self.cad_tools, self.cad_cut = 0, 0  # cách chọn dao và cách cắt rời khi nhập JSON CAD
        self.blinking = False
        problem = None
        try:
            lang.load()
        except (OSError, ValueError) as e:
            problem = str(e)
        self.cad_tabs = {"tabs": tk.StringVar(value="4"), "tabw": tk.StringVar(value="3"),
                         "tabh": tk.StringVar(value="1"), "widen": tk.StringVar(value="0")}
        broken = None
        try:
            self.tools = toollib.load()
        except (OSError, ValueError) as e:
            self.tools, broken = [], str(e)
        self._build()
        self.update_idletasks()             # cửa sổ không bao giờ cao hoặc rộng hơn màn hình
        room_w, room_h = scrollframe.usable_screen(self)
        width, height = self.page.winfo_reqwidth() + 12, min(self.page.winfo_reqheight(), room_h)
        if height < self.page.winfo_reqheight():
            width += self.page.master.master.bar_y.winfo_reqwidth()      # chỗ cho thanh cuộn đứng
        width = min(width, room_w)
        self.geometry(f"{width}x{height}+{(room_w - width) // 2}+5")
        if broken:
            self.error(tr("Không đọc được thư viện dao: ", "Cannot read the tool library: ") + broken)
        if problem:
            self.error(tr("Không đọc được cài đặt ngôn ngữ: ", "Cannot read language setting: ") + problem)
        self.after(500, self._blink)

    # ------------------------------------------------------------ bo cuc
    def _build(self):
        frame = scrollframe.ScrollFrame(self)
        frame.pack(fill="both", expand=True)
        self.page = frame.body
        bar = ttk.Frame(self.page, padding=4)
        bar.pack(fill="x")
        for text, command in [(tr("Tạo G-code", "Generate G-code"), self.make_gcode),
                              (tr("Lưu G-code", "Save G-code"), self.save_gcode),
                              (tr("Lưu khối", "Save blocks"), self.save_blocks),
                              (tr("Nạp khối", "Load blocks"), lambda: self.load_blocks(False)),
                              (tr("Nối thêm khối", "Append blocks"), lambda: self.load_blocks(True)),
                              (tr("Xem 3D", "3D view"), self.show_3d)]:
            ttk.Button(bar, text=text, command=command).pack(side="left", padx=2)
        self.lamp = tk.Canvas(bar, width=18, height=18, highlightthickness=0)
        self.lamp.pack(side="right")
        choice = ttk.Combobox(bar, values=list(lang.LANGUAGES.values()), state="readonly", width=11)
        choice.set(lang.LANGUAGES[lang.current])
        choice.pack(side="right", padx=8)
        choice.bind("<<ComboboxSelected>>", lambda _: self.set_language(
            list(lang.LANGUAGES)[choice.current()]))
        self.dot = self.lamp.create_oval(2, 2, 16, 16, fill="gray")

        self._cad_bar()

        top = ttk.Frame(self.page, padding=4)
        top.pack(fill="both", expand=True)
        general = ttk.LabelFrame(top, text=tr("Thông số chung", "General"), padding=4)
        general.pack(side="left", fill="y")
        self._library(general)
        self.general, half = {}, (len(core.GENERAL) + 1) // 2      # hai cột cho cửa sổ thấp lại
        for column, spec in enumerate((core.GENERAL[:half], core.GENERAL[half:])):
            part = ttk.Frame(general)
            part.grid(row=1, column=column, sticky="n", padx=(0, 8))
            self.general.update(self._form(part, spec, "general"))
        ttk.Label(general, foreground="gray", justify="left", text=tr(
            "Tốc độ cắt: đồng 100, nhôm 300, nhựa 500\nBước Z: kim loại 0,05-0,15, nhựa 0,1-0,3",
            "Feed: copper 100, aluminium 300, plastic 500\nZ step: metal 0.05-0.15, plastic 0.1-0.3")).grid(
                row=0, column=1, sticky="w")

        right = ttk.Frame(top)
        right.pack(side="left", fill="both", expand=True, padx=4)
        self.output = ttk.Notebook(right)
        self.output.pack(fill="both", expand=True)
        desc_tab, self.description = self._text_tab(tr("Mô tả", "Description"))
        self.description.insert("1.0", self._template())
        code_tab, self.code_view = self._text_tab("G-code")
        self.log_tab, self.log_view = self._text_tab(tr("Nhật ký", "Log"))
        self.code_tab = code_tab
        self.log_view.configure(wrap="word")      # dong luu y dai phai doc duoc het
        self.output.bind("<<NotebookTabChanged>>", self._tab_changed)

        lower = ttk.Frame(self.page, padding=4)
        lower.pack(fill="both")
        train = ttk.LabelFrame(lower, text=tr("Danh sách khối", "Block Train"), padding=4)
        train.pack(side="left", fill="y")
        self.tree = ttk.Treeview(train, columns=("on", "name", "type", "tool"), show="headings", height=11)
        for col, text, width in [("on", tr("Chạy", "Run"), 40), ("name", tr("Tên", "Name"), 150),
                                 ("type", tr("Loại", "Type"), 50), ("tool", tr("Dao", "Tool"), 50)]:
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, stretch=False)
        self.tree.pack(side="left", fill="y")
        self.tree.bind("<Button-1>", self._toggle)
        self.tree.bind("<<TreeviewSelect>>", self._show_selected)
        buttons = ttk.Frame(train)
        buttons.pack(side="left", fill="y", padx=4)
        for text, command in [("+", self.add), ("-", self.remove),
                              (tr("Lên", "Up"), lambda: self.move(-1)),
                              (tr("Xuống", "Down"), lambda: self.move(1)),
                              (tr("Cập nhật", "Update"), self.update_block)]:
            ttk.Button(buttons, text=text, command=command, width=8).pack(pady=2)

        self.tabs = ttk.Notebook(lower)
        self.tabs.pack(side="left", fill="both", expand=True, padx=4)
        self.names, self.forms = {}, {}
        for kind in KINDS:
            self._block_tab(kind)

    def _cad_bar(self):
        """Hàng thứ hai: nhập mô hình JSON CAD và các lựa chọn của nó."""
        bar = ttk.Frame(self.page, padding=(4, 0))
        bar.pack(fill="x")
        ttk.Button(bar, text=tr("Nhập JSON CAD", "Import CAD JSON"), command=self.import_cad).pack(side="left", padx=2)
        def choice(key, text, values, width, attribute, index):
            label = ttk.Label(bar, text=text)
            label.pack(side="left", padx=(8, 2))
            box = ttk.Combobox(bar, values=values, state="readonly", width=width)
            box.current(index)
            box.pack(side="left")
            box.bind("<<ComboboxSelected>>", lambda _: setattr(self, attribute, box.current()))
            tooltips.attach("app", key, label, box)
        choice("cadtools", tr("Dao:", "Tools:"), [tr("Tự chọn, có vét góc", "Auto, clean corners"),
                                                  tr("Tự chọn", "Auto"), tr("Một dao đang chọn", "Current tool only")],
               18, "cad_tools", self.cad_tools)
        choice("flip", tr("Lật quanh:", "Flip about:"), ["X", "Y"], 2, "flip", self.flip)
        choice("cut", tr("Cắt rời:", "Cut out:"),
               [tr("Một lần", "Once")] + [tr("Hai lần, trước: ", "Twice, first: ") + f"{k[:2]} {k[2:]}" for k in cadjson.CUTS],
               19, "cad_cut", self.cad_cut)
        for key, text in (("tabs", tr("Số vấu:", "Tabs:")), ("tabw", tr("Rộng:", "Width:")),
                          ("tabh", tr("Cao:", "Height:")), ("widen", tr("Nới rãnh:", "Widen slot:"))):
            label = ttk.Label(bar, text=text)
            label.pack(side="left", padx=(8, 2))
            entry = ttk.Entry(bar, textvariable=self.cad_tabs[key], width=4)
            entry.pack(side="left")
            tooltips.attach("app", "widen" if key == "widen" else "tabs", label, entry)

    # ------------------------------------------------------------ thu vien dao
    def _library(self, parent):
        row = ttk.Frame(parent)
        row.grid(row=0, column=0, sticky="w", pady=(0, 4))
        self.library = ttk.Combobox(row, state="readonly", width=27)
        self.library.pack(side="left")
        self.library.bind("<<ComboboxSelected>>", self._pick_tool)
        tooltips.attach("app", "library", self.library)
        for text, command in (("+", self._save_tool), ("-", self._delete_tool)):
            ttk.Button(row, text=text, command=command, width=2).pack(side="left", padx=1)
        self._show_library()

    def _show_library(self, select=None):
        self.library["values"] = [core.tool_name(t) for t in self.tools]
        if select is None:
            self.library.set(tr("Chọn dao...", "Pick a tool..."))
        else:
            self.library.current(select)

    def _pick_tool(self, _event):
        for key, value in self.tools[self.library.current()].items():
            self.general[key][1](core.fmt(value) if type(value) is float else value)

    def _save_tool(self):
        tool = toollib.parse({k: self.general[k][0]() for k in toollib.KEYS})
        i = toollib.find(self.tools, tool)
        tools = self.tools + [tool] if i is None else self.tools[:i] + [tool] + self.tools[i + 1:]
        toollib.save(tools)
        self.tools = tools
        self.log((tr("Đã lưu dao: ", "Saved tool: ") if i is None else tr("Đã cập nhật dao: ", "Updated tool: "))
                 + core.tool_name(tool) + tr(
                     f" - bước Z {core.fmt(tool['zstep'])}, tốc độ cắt {core.fmt(tool['feed'])}, "
                     f"hạ Z {core.fmt(tool['zspeed'])}, trục chính {core.fmt(tool['spindle'])}",
                     f" - Z step {core.fmt(tool['zstep'])}, feed {core.fmt(tool['feed'])}, "
                     f"Z speed {core.fmt(tool['zspeed'])}, spindle {core.fmt(tool['spindle'])}"))
        self._show_library(toollib.find(self.tools, tool))

    def _delete_tool(self):
        i = self.library.current()
        if i < 0:
            raise ValueError(tr("Hãy chọn một dao trong thư viện", "Pick a tool in the library first"))
        rest = self.tools[:i] + self.tools[i + 1:]
        toollib.save(rest)
        self.log(tr("Đã xoá dao: ", "Deleted tool: ") + core.tool_name(self.tools[i]))
        self.tools = rest
        self._show_library()

    def _text_tab(self, title):
        frame = ttk.Frame(self.output)
        text = tk.Text(frame, width=44, height=10, wrap="none")
        scroll = ttk.Scrollbar(frame, command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        text.pack(fill="both", expand=True)
        self.output.add(frame, text=title)
        return frame, text

    def _form(self, parent, spec, group):
        """Sinh cac o nhap tu bang mo ta trong core; tra ve {khoa: ham doc/ghi}."""
        widgets = {}
        for key, label, default in spec:
            row = parent.grid_size()[1]
            if isinstance(default, bool):
                var = tk.BooleanVar(value=default)
                check = ttk.Checkbutton(parent, text=tr(*label), variable=var)
                check.grid(row=row, columnspan=2, sticky="w")
                tooltips.attach(group, key, check)
                widgets[key] = (var.get, var.set)
                continue
            caption = ttk.Label(parent, text=tr(*label))
            caption.grid(row=row, column=0, sticky="nw", padx=2)
            if key in ("points", "shape"):
                box = tk.Text(parent, width=28, height=6)
                box.grid(row=row, column=1, sticky="w")
                box.insert("1.0", default)
                tooltips.attach(group, key, caption, box)
                widgets[key] = (lambda b=box: b.get("1.0", "end-1c"),
                                lambda v, b=box: (b.delete("1.0", "end"), b.insert("1.0", v)))
                continue
            var = tk.StringVar(value=str(default))
            if key in core.CHOICES:  # hiện chữ theo ngôn ngữ, đọc/ghi bằng khoá
                shown = {k: tr(*v) for k, v in core.CHOICES[key].items()}
                var.set(shown[default])
                entry = ttk.Combobox(parent, textvariable=var, values=list(shown.values()),
                                     state="readonly", width=14)
                entry.grid(row=row, column=1, sticky="w")
                tooltips.attach(group, key, caption, entry)
                widgets[key] = (lambda v=var, s=shown: next(k for k in s if s[k] == v.get()),
                                lambda k, v=var, s=shown: v.set(s[k]))
                continue
            if key == "direction":
                entry = ttk.Combobox(parent, textvariable=var, values=("X", "Y"),
                                     state="readonly", width=8)
            else:
                entry = ttk.Entry(parent, textvariable=var, width=40 if key == "path" else 10)
            entry.grid(row=row, column=1, sticky="w")
            tooltips.attach(group, key, caption, entry)
            widgets[key] = (var.get, var.set)
        return widgets

    def _block_tab(self, kind):
        frame = ttk.Frame(self.tabs, padding=4)
        self.tabs.add(frame, text=core.title(kind))
        form = ttk.Frame(frame)
        form.pack(side="left", anchor="n")
        caption = ttk.Label(form, text=tr("Tên", "Name"))
        caption.grid(row=0, column=0, sticky="w")
        name = tk.StringVar(value=core.title(kind))
        entry = ttk.Entry(form, textvariable=name, width=28)
        entry.grid(row=0, column=1, sticky="w")
        tooltips.attach(kind, "name", caption, entry)
        self.names[kind] = name
        self.forms[kind] = self._form(form, core.FIELDS[kind], kind)
        if kind == "file":
            ttk.Button(form, text=tr("Chọn file", "Load file"), command=self.pick_cur).grid(column=1, sticky="w")
        if kind == "area":
            self._area_help(frame)
        if PICTURES[kind]:
            path = os.path.join(HERE, "assets", PICTURES[kind])
            try:
                image = tk.PhotoImage(file=path)
                factor = max(1, -(-image.height() // 230))
                image = image.subsample(factor)
                self.images.append(image)
                ttk.Label(frame, image=image).pack(side="right", anchor="n")
            except tk.TclError as e:
                self.after(100, self.error, tr("Không nạp được ảnh", "Cannot load image") + f" {path}: {e}")

    @staticmethod
    def _area_help(parent):
        """Hình và mô tả khối Vùng: vẽ thẳng bằng Canvas để chữ theo ngôn ngữ đang chọn."""
        box = ttk.Frame(parent)
        box.pack(side="right", anchor="n")
        c = tk.Canvas(box, width=360, height=172, background="white", highlightthickness=0)
        c.pack()
        left, top, right, bottom, r = 20, 14, 220, 158, 9            # r: bán kính dao trên hình
        c.create_rectangle(left - r, top - r, right + r, bottom + r, fill="#cfe0f5", outline="#1f77b4", width=2)
        c.create_rectangle(left, top, right, bottom, outline="black", width=2)
        islands = [(100, 86, 30), (180, 50, 16)]
        for k in range(17):                                         # các đường quét ngang, tránh phần giữ
            y = top - r + (bottom - top + 2 * r) * k / 16
            x = left - r
            for cx, cy, size in islands:
                reach = (size + r) ** 2 - (y - cy) ** 2
                if reach > 0:
                    c.create_line(x, y, cx - reach ** 0.5, y, fill="#1f77b4")
                    x = cx + reach ** 0.5
            c.create_line(x, y, right + r, y, fill="#1f77b4")
        for cx, cy, size in islands:
            c.create_oval(cx - size - r, cy - size - r, cx + size + r, cy + size + r, outline="#1f77b4", width=2)
            c.create_oval(cx - size, cy - size, cx + size, cy + size, fill="#e0a030", outline="black", width=2)
        c.create_oval(right, 113, right + 2 * r, 113 + 2 * r, outline="#d62728", width=2)
        for y, color, text in ((30, "#1f77b4", tr("Đường dao", "Tool path")),
                               (62, "#e0a030", tr("Phần giữ lại", "Kept part")),
                               (94, "black", tr("Biên vùng", "Area edge")),
                               (126, "#d62728", tr("Dao", "Tool"))):
            c.create_line(246, y, 262, y, fill=color, width=4)
            c.create_text(268, y, text=text, anchor="w")
        ttk.Label(box, wraplength=360, justify="left", text=tr(
            "Phay phẳng cả một vùng xuống sâu DZ, chừa lại các phần cao hơn (gờ, trụ, thành). "
            "Mỗi lớp Z: quét ngang, rồi chạy sát phần giữ và mép vùng.\n"
            "Khối này do Nhập JSON CAD tạo ra (Phay hạ, Vét góc), chỉ dùng cho chỗ khối Hộp và Ống không làm được. Không sửa tay.",
            "Mills a whole area flat, DZ deep, and leaves the higher parts (rims, bosses, walls). "
            "Each Z layer: sweep across, then follow the kept parts and the area edge.\n"
            "Made by Import CAD JSON (Level, Corners), only where Box and Tube blocks cannot do the job. Do not edit by hand.",
        )).pack(anchor="w", pady=(6, 0))

    # ------------------------------------------------------------ ngon ngu
    @staticmethod
    def _template():
        return tr("Tên thiết kế: \nNgười thiết kế: \nNgày: \nVật liệu: \nGhi chú: \n",
                  "Design name: \nDesigner: \nDate: \nMaterial: \nNote: \n")

    def set_language(self, code):
        """Dựng lại giao diện bằng ngôn ngữ mới, giữ nguyên những gì đang nhập."""
        if code == lang.current:
            return
        general = {k: f[0]() for k, f in self.general.items()}
        forms = {kind: {k: f[0]() for k, f in form.items()} for kind, form in self.forms.items()}
        names = {kind: var.get() for kind, var in self.names.items()}
        default_names = {kind: core.title(kind) for kind in KINDS}
        description = self.description.get("1.0", "end-1c")
        plain = description.strip() == self._template().strip()
        code_text = self.code_view.get("1.0", "end-1c")
        log_text = self.log_view.get("1.0", "end-1c")
        tabs = self.tabs.index("current"), self.output.index("current")
        selected = self.tree.selection()
        viewing = bool(self.view and self.view.winfo_exists())
        if viewing:
            view_state = self.view.state()
            self.view.destroy()

        lang.current = code
        for child in self.winfo_children():
            child.destroy()
        self.images = []
        self._build()

        for key, value in general.items():
            self.general[key][1](value)
        for kind in KINDS:
            for key, value in forms[kind].items():
                self.forms[kind][key][1](value)
            if names[kind] != default_names[kind]:
                self.names[kind].set(names[kind])
        if not plain:
            self.description.delete("1.0", "end")
            self.description.insert("1.0", description)
        self.code_view.insert("1.0", code_text)
        self.log_view.insert("1.0", log_text + "\n" if log_text else "")
        self.tabs.select(tabs[0])
        self.output.select(tabs[1])
        self._refresh(int(selected[0]) if selected else None)
        if viewing and self.blocks:
            self.show_3d()
            self.view.restore(view_state)
        try:
            lang.save()
        except OSError as e:
            self.error(tr("Không lưu được cài đặt ngôn ngữ: ", "Cannot save language setting: ") + str(e))

    # ------------------------------------------------------------ log va den bao
    def log(self, message):
        self.log_view.insert("end", f"{time.strftime('%H:%M:%S')}  {message}\n")
        self.log_view.see("end")

    def error(self, message):
        self.log(tr("LỖI: ", "ERROR: ") + message)
        if self.output.select() != str(self.log_tab):
            self.blinking = True

    def report_callback_exception(self, exc, value, tb):
        """Moi loi trong giao dien deu ve day, khong co popup, khong nuot loi."""
        if issubclass(exc, (ValueError, OSError)):
            self.error(str(value))
        else:
            self.error("".join(traceback.format_exception(exc, value, tb)))

    def _blink(self):
        color = "gray"
        if self.blinking:
            color = "red" if self.lamp.itemcget(self.dot, "fill") != "red" else "gray"
        self.lamp.itemconfig(self.dot, fill=color)
        self.after(500, self._blink)

    def _tab_changed(self, _event):
        if self.output.select() == str(self.log_tab):
            self.blinking = False

    # ------------------------------------------------------------ Block Train
    def _form_block(self):
        """Doc o nhap thanh mot khoi; bao loi ngay neu nhap sai."""
        kind = KINDS[self.tabs.index("current")]
        general = core.parse_params(core.GENERAL, {k: f[0]() for k, f in self.general.items()})
        core.check_general(general)
        params = core.parse_params(core.FIELDS[kind],
                                   {k: f[0]() for k, f in self.forms[kind].items()})
        block = {"type": kind, "name": self.names[kind].get(), "enabled": True,
                 "params": params, "general": general}
        core.build_program([block])      # thu sinh de bat loi hinh hoc
        if kind == "thread" and general["ttype"] == "flat":
            self.log(f"{block['name']}: " + tr("LƯU Ý: đang chọn dao phẳng, không tạo được ren nhọn. Hãy chọn Dao ren.",
                                               "NOTE: a flat end mill cannot make a V thread. Choose Thread mill."))
        if kind == "thread" and general["ttype"] == "thread" and params["autocomp"]:
            self.log(f"{block['name']}: " + tr("bù độ sâu tổng cộng", "total depth compensation")
                     + f" = {core.fmt(core.thread_comp(general, params))} mm")
            standard = params["major"] - 1.0825 * params["pitch"]
            if not params["female"] and abs(params["minor"] - standard) > 0.02 * params["pitch"]:
                self.log(f"{block['name']}: " + tr(
                    f"LƯU Ý: ren ngoài tự bù cần đường kính chân {core.fmt(standard)} mm, đang nhập "
                    f"{core.fmt(params['minor'])} mm nên độ sâu sẽ lệch.",
                    f"NOTE: auto compensation for an external thread needs minor diameter {core.fmt(standard)} mm, "
                    f"you entered {core.fmt(params['minor'])} mm, so the depth will be off."))
        if "dz" in params:
            rest = params["dz"] % general["zstep"]
            rest = general["zstep"] if rest < 1e-6 else rest
            self.log(f"{block['name']}: " + tr("lát Z cuối", "last Z layer") + f" = {rest * 1000:.0f} um")
        return block

    def _refresh(self, select=None):
        self.tree.delete(*self.tree.get_children())
        for i, b in enumerate(self.blocks):
            self.tree.insert("", "end", iid=str(i), values=(
                "[x]" if b["enabled"] else "[ ]", b["name"], core.title(b["type"]), core.tool_short(b["general"])))
        if select is not None and 0 <= select < len(self.blocks):
            self.tree.selection_set(str(select))

    def _selected(self):
        chosen = self.tree.selection()
        if not chosen:
            raise ValueError(tr("Hãy chọn một khối trong danh sách khối", "Select a block in the Block Train"))
        return int(chosen[0])

    def _toggle(self, event):
        row = self.tree.identify_row(event.y)
        if row and self.tree.identify_column(event.x) == "#1":
            i = int(row)
            self.blocks[i]["enabled"] = not self.blocks[i]["enabled"]
            self._refresh(i)
            return "break"

    def _show_selected(self, _event):
        if not self.tree.selection():
            return
        b = self.blocks[int(self.tree.selection()[0])]
        self.tabs.select(KINDS.index(b["type"]))
        self.names[b["type"]].set(b["name"])
        defaults = {key: default for key, _, default in core.FIELDS[b["type"]]}
        common = {key: default for key, _, default in core.GENERAL}
        for forms, values in ((self.general, {**common, **b["general"]}),
                              (self.forms[b["type"]], {**defaults, **b["params"]})):
            for key, (_, setter) in forms.items():
                if key in values:
                    value = values[key]
                    setter(core.fmt(value) if type(value) is float else value)

        self._show_library(toollib.find(self.tools, core.parse_params(core.GENERAL, b["general"])))     # dao của khối

    def add(self):
        self.blocks.append(self._form_block())
        self._refresh(len(self.blocks) - 1)

    def update_block(self):
        i = self._selected()
        block = self._form_block()
        block["enabled"] = self.blocks[i]["enabled"]
        if self.blocks[i].get("cad") and self.blocks[i]["type"] == block["type"]:
            block["cad"] = self.blocks[i]["cad"]         # giữ quan hệ trước sau của khối từ JSON CAD
        self.blocks[i] = block
        self._refresh(i)

    def remove(self):
        i = self._selected()
        self.log(tr("Đã xoá khối", "Removed block") + f" '{self.blocks.pop(i)['name']}'")
        self._refresh(min(i, len(self.blocks) - 1))

    def move(self, step):
        i = self._selected()
        j = i + step
        if 0 <= j < len(self.blocks):
            self.blocks[i], self.blocks[j] = self.blocks[j], self.blocks[i]
            self._refresh(j)

    # ------------------------------------------------------------ file
    def make_gcode(self):
        self.gcode = ""          # khong de luu nham G-code cu khi sinh loi
        self.code_view.delete("1.0", "end")
        for warning in planner.check_order(self.blocks):
            self.log(tr("LƯU Ý: ", "NOTE: ") + warning)
        self.gcode = core.build_program(copy.deepcopy(self.blocks),
                                        self.description.get("1.0", "end"))
        self.code_view.insert("1.0", self.gcode)
        self.output.select(self.code_tab)
        self.log(tr("Đã sinh", "Generated") + f" {self.gcode.count(chr(10))} " + tr("dòng G-code", "lines of G-code"))

    def save_gcode(self):
        if not self.gcode:
            raise ValueError(tr("Chưa có G-code. Bấm 'Tạo G-code' trước", "No G-code yet. Press 'Generate G-code' first"))
        path = filedialog.asksaveasfilename(title=tr("Lưu G-code vào ...", "Save G-code to ..."), defaultextension=".ncc",
                                            filetypes=[(tr("File G-code", "G-code files"), "*.ncc")])
        if path:
            with open(path, "w", encoding="ascii", newline="\r\n") as f:
                f.write(self.gcode)
            self.log(tr("Đã lưu G-code: ", "G-code saved: ") + path)

    def save_blocks(self):
        path = filedialog.asksaveasfilename(title=tr("Lưu danh sách khối vào ...", "Save Block Train to ..."),
                                            defaultextension=".json",
                                            filetypes=[("Block Train", "*.json")])
        if path:
            core.save_project(path, self.blocks, self.description.get("1.0", "end-1c"))
            self.log(tr("Đã lưu danh sách khối: ", "Block Train saved: ") + path)

    def load_blocks(self, append):
        path = filedialog.askopenfilename(
            title=tr("Nạp danh sách khối", "Load Block Train"),
            filetypes=[(tr("Danh sách khối (mới hoặc VB)", "Block Train (new or VB)"), "*.json *.txt"),
                       (tr("Tất cả", "All"), "*.*")])
        if not path:
            return
        blocks, description = core.load_project(path)
        self.blocks = self.blocks + blocks if append else blocks
        self.gcode = ""
        self.code_view.delete("1.0", "end")
        if description:
            self.description.delete("1.0", "end")
            self.description.insert("1.0", description)
        self._refresh(len(self.blocks) - 1)
        self.log(tr("Đã nạp", "Loaded") + f" {len(blocks)} " + tr("khối từ", "blocks from") + f" {path}")

    def import_cad(self):
        """Thay danh sách khối bằng các khối sinh từ mô hình JSON-of-CAD."""
        general = core.parse_params(core.GENERAL, {k: f[0]() for k, f in self.general.items()})
        tabs = (core.to_number(self.cad_tabs["tabs"].get(), tr("Số vấu giữ", "Holding tabs"), int),
                core.to_number(self.cad_tabs["tabw"].get(), tr("Rộng vấu", "Tab width")),
                core.to_number(self.cad_tabs["tabh"].get(), tr("Cao vấu", "Tab height")))
        tools = [t for t in self.tools if t["ttype"] == "flat"] if self.cad_tools < 2 else None
        if tools == []:
            raise ValueError(tr("Thư viện chưa có dao phẳng nào. Hãy lưu dao bằng nút +, hoặc chọn 'Một dao đang chọn'",
                                "The library has no flat end mill. Save one with +, or choose 'Current tool only'"))
        path = filedialog.askopenfilename(title=tr("Chọn mô hình JSON-of-CAD", "Select a JSON-of-CAD model"),
                                          filetypes=[("JSON", "*.json")])
        if not path:
            return
        blocks, description, notes = cadjson.load_model(
            path, general, flip="XY"[self.flip], tabs=tabs, tools=tools, corners=self.cad_tools == 0,
            widen=core.to_number(self.cad_tabs["widen"].get(), tr("Nới rãnh", "Widen slot")),
            cut=["once", *cadjson.CUTS][self.cad_cut])
        core.build_program(copy.deepcopy(blocks))      # thử sinh: lỗi thì giữ nguyên danh sách cũ
        self.blocks = blocks
        self.gcode = ""
        self.code_view.delete("1.0", "end")
        self.description.delete("1.0", "end")
        self.description.insert("1.0", description)
        self._refresh(0)
        self.log(tr("Đã tạo", "Created") + f" {len(blocks)} " + tr("khối từ", "blocks from") + f" {path}")
        for note in notes:
            self.log(tr("LƯU Ý: ", "NOTE: ") + note)
        self.output.select(self.log_tab)

    def show_3d(self):
        if not self.blocks:
            raise ValueError(tr("Danh sách khối đang trống", "The Block Train is empty"))
        if self.view and self.view.winfo_exists():
            self.view.reload()
            self.view.lift()
        else:
            self.view = viewer.Viewer(self)

    def pick_cur(self):
        path = filedialog.askopenfilename(title=tr("Chọn một file đường cong", "Select a curve file"),
                                          filetypes=[(tr("File đường cong", "Curve files"), "*.cur")])
        if path:
            self.forms["file"]["path"][1](path)


if __name__ == "__main__":
    App().mainloop()
