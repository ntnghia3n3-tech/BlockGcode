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
        self.flip = "X"                     # trục lật phôi cho mặt dưới
        self.blinking = False
        problem = None
        try:
            lang.load()
        except (OSError, ValueError) as e:
            problem = str(e)
        self._build()
        if problem:
            self.error(tr("Không đọc được cài đặt ngôn ngữ: ", "Cannot read language setting: ") + problem)
        self.after(500, self._blink)

    # ------------------------------------------------------------ bo cuc
    def _build(self):
        bar = ttk.Frame(self, padding=4)
        bar.pack(fill="x")
        for text, command in [(tr("Tạo G-code", "Generate G-code"), self.make_gcode),
                              (tr("Lưu G-code", "Save G-code"), self.save_gcode),
                              (tr("Lưu khối", "Save blocks"), self.save_blocks),
                              (tr("Nạp khối", "Load blocks"), lambda: self.load_blocks(False)),
                              (tr("Nối thêm khối", "Append blocks"), lambda: self.load_blocks(True)),
                              (tr("Nhập JSON CAD", "Import CAD JSON"), self.import_cad),
                              (tr("Xem 3D", "3D view"), self.show_3d)]:
            ttk.Button(bar, text=text, command=command).pack(side="left", padx=2)
        label = ttk.Label(bar, text=tr("Lật mặt dưới:", "Flip for bottom:"))
        label.pack(side="left", padx=(8, 2))
        axes = [tr("Quanh trục X", "About X"), tr("Quanh trục Y", "About Y")]
        flip = ttk.Combobox(bar, values=axes, state="readonly", width=12)
        flip.current("XY".index(self.flip))
        flip.pack(side="left")
        flip.bind("<<ComboboxSelected>>", lambda _: setattr(self, "flip", "XY"[flip.current()]))
        tooltips.attach("app", "flip", label, flip)
        self.lamp = tk.Canvas(bar, width=18, height=18, highlightthickness=0)
        self.lamp.pack(side="right")
        choice = ttk.Combobox(bar, values=list(lang.LANGUAGES.values()), state="readonly", width=11)
        choice.set(lang.LANGUAGES[lang.current])
        choice.pack(side="right", padx=8)
        choice.bind("<<ComboboxSelected>>", lambda _: self.set_language(
            list(lang.LANGUAGES)[choice.current()]))
        self.dot = self.lamp.create_oval(2, 2, 16, 16, fill="gray")

        top = ttk.Frame(self, padding=4)
        top.pack(fill="both", expand=True)
        general = ttk.LabelFrame(top, text=tr("Thông số chung", "General"), padding=4)
        general.pack(side="left", fill="y")
        self.general = self._form(general, core.GENERAL, "general")
        ttk.Label(general, foreground="gray", justify="left", text=tr(
            "Tốc độ cắt: đồng 100, nhôm 300,\nnhựa 500\nBước Z: kim loại 0,05-0,15,\n"
            "nhựa 0,1-0,3",
            "Feed: copper 100, aluminium 300,\nplastic 500\nZ step: metal 0.05-0.15,\n"
            "plastic 0.1-0.3")).grid(columnspan=2, sticky="w", pady=6)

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

        lower = ttk.Frame(self, padding=4)
        lower.pack(fill="both")
        train = ttk.LabelFrame(lower, text=tr("Danh sách khối", "Block Train"), padding=4)
        train.pack(side="left", fill="y")
        self.tree = ttk.Treeview(train, columns=("on", "name", "type"), show="headings", height=11)
        for col, text, width in [("on", tr("Chạy", "Run"), 40), ("name", tr("Tên", "Name"), 140),
                                 ("type", tr("Loại", "Type"), 70)]:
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

    def _text_tab(self, title):
        frame = ttk.Frame(self.output)
        text = tk.Text(frame, width=70, height=18, wrap="none")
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
                box = tk.Text(parent, width=28, height=9)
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
        if "dz" in params:
            rest = params["dz"] % general["zstep"]
            rest = general["zstep"] if rest < 1e-6 else rest
            self.log(f"{block['name']}: " + tr("lát Z cuối", "last Z layer") + f" = {rest * 1000:.0f} um")
        return block

    def _refresh(self, select=None):
        self.tree.delete(*self.tree.get_children())
        for i, b in enumerate(self.blocks):
            self.tree.insert("", "end", iid=str(i), values=(
                "[x]" if b["enabled"] else "[ ]", b["name"], core.title(b["type"])))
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
        for forms, values in ((self.general, b["general"]),
                              (self.forms[b["type"]], {**defaults, **b["params"]})):
            for key, (_, setter) in forms.items():
                if key in values:
                    value = values[key]
                    setter(core.fmt(value) if type(value) is float else value)

    def add(self):
        self.blocks.append(self._form_block())
        self._refresh(len(self.blocks) - 1)

    def update_block(self):
        i = self._selected()
        block = self._form_block()
        block["enabled"] = self.blocks[i]["enabled"]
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
        path = filedialog.askopenfilename(title=tr("Chọn mô hình JSON-of-CAD", "Select a JSON-of-CAD model"),
                                          filetypes=[("JSON", "*.json")])
        if not path:
            return
        blocks, description, notes = cadjson.load_model(path, general, self.flip)
        core.build_program(copy.deepcopy(blocks))      # thử sinh: lỗi thì giữ nguyên danh sách cũ
        self.blocks = blocks
        self.gcode = ""
        self.code_view.delete("1.0", "end")
        self.description.delete("1.0", "end")
        self.description.insert("1.0", description)
        self._refresh(len(blocks) - 1)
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
