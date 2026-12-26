"""Giao dien Block Gcode Generator. Chay: python blockgcode.py"""
import copy
import os
import time
import traceback
import tkinter as tk
from tkinter import filedialog, ttk

import core
import tooltips
import viewer

HERE = os.path.dirname(os.path.abspath(__file__))
KINDS = list(core.TITLES)
PICTURES = {"box": "box.png", "tube": "tube.png", "points": "points.png",
            "file": None, "thread": "thread.png"}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Block Gcode Generator (Python) - NBP Team (IOP)")
        self.blocks, self.gcode, self.images = [], "", []
        self.view = None
        self.blinking = False
        self._build()
        self.after(500, self._blink)

    # ------------------------------------------------------------ bo cuc
    def _build(self):
        bar = ttk.Frame(self, padding=4)
        bar.pack(fill="x")
        for text, command in [("G code", self.make_gcode), ("Save", self.save_gcode),
                              ("Save Blocks", self.save_blocks),
                              ("Load Blocks", lambda: self.load_blocks(False)),
                              ("Append Blocks", lambda: self.load_blocks(True)),
                              ("Xem 3D", self.show_3d)]:
            ttk.Button(bar, text=text, command=command).pack(side="left", padx=2)
        self.lamp = tk.Canvas(bar, width=18, height=18, highlightthickness=0)
        self.lamp.pack(side="right")
        self.dot = self.lamp.create_oval(2, 2, 16, 16, fill="gray")

        top = ttk.Frame(self, padding=4)
        top.pack(fill="both", expand=True)
        general = ttk.LabelFrame(top, text="General", padding=4)
        general.pack(side="left", fill="y")
        self.general = self._form(general, core.GENERAL, "general")
        ttk.Label(general, foreground="gray", justify="left", text=(
            "Feed: dong 100, nhom 300, nhua 500\nZ step: kim loai 0.05-0.15,\n"
            "nhua 0.1-0.3")).grid(columnspan=2, sticky="w", pady=6)

        right = ttk.Frame(top)
        right.pack(side="left", fill="both", expand=True, padx=4)
        self.output = ttk.Notebook(right)
        self.output.pack(fill="both", expand=True)
        desc_tab, self.description = self._text_tab("Description")
        self.description.insert("1.0", "Design name: \nDesigner: \nDate: \nMaterial: \nNote: \n")
        code_tab, self.code_view = self._text_tab("G-code")
        self.log_tab, self.log_view = self._text_tab("Log")
        self.code_tab = code_tab
        self.output.bind("<<NotebookTabChanged>>", self._tab_changed)

        lower = ttk.Frame(self, padding=4)
        lower.pack(fill="both")
        train = ttk.LabelFrame(lower, text="Block Train", padding=4)
        train.pack(side="left", fill="y")
        self.tree = ttk.Treeview(train, columns=("on", "name", "type"), show="headings", height=11)
        for col, text, width in [("on", "Chay", 40), ("name", "Name", 140), ("type", "Type", 70)]:
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, stretch=False)
        self.tree.pack(side="left", fill="y")
        self.tree.bind("<Button-1>", self._toggle)
        self.tree.bind("<<TreeviewSelect>>", self._show_selected)
        buttons = ttk.Frame(train)
        buttons.pack(side="left", fill="y", padx=4)
        for text, command in [("+", self.add), ("-", self.remove), ("Up", lambda: self.move(-1)),
                              ("Down", lambda: self.move(1)), ("Update", self.update_block)]:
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
                check = ttk.Checkbutton(parent, text=label, variable=var)
                check.grid(row=row, columnspan=2, sticky="w")
                tooltips.attach(group, key, check)
                widgets[key] = (var.get, var.set)
                continue
            caption = ttk.Label(parent, text=label)
            caption.grid(row=row, column=0, sticky="nw", padx=2)
            if key == "points":
                box = tk.Text(parent, width=28, height=9)
                box.grid(row=row, column=1, sticky="w")
                box.insert("1.0", default)
                tooltips.attach(group, key, caption, box)
                widgets[key] = (lambda b=box: b.get("1.0", "end-1c"),
                                lambda v, b=box: (b.delete("1.0", "end"), b.insert("1.0", v)))
                continue
            var = tk.StringVar(value=str(default))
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
        self.tabs.add(frame, text=core.TITLES[kind])
        form = ttk.Frame(frame)
        form.pack(side="left", anchor="n")
        caption = ttk.Label(form, text="Name")
        caption.grid(row=0, column=0, sticky="w")
        name = tk.StringVar(value=core.TITLES[kind])
        entry = ttk.Entry(form, textvariable=name, width=28)
        entry.grid(row=0, column=1, sticky="w")
        tooltips.attach(kind, "name", caption, entry)
        self.names[kind] = name
        self.forms[kind] = self._form(form, core.FIELDS[kind], kind)
        if kind == "file":
            ttk.Button(form, text="Load File", command=self.pick_cur).grid(column=1, sticky="w")
        if PICTURES[kind]:
            path = os.path.join(HERE, "assets", PICTURES[kind])
            try:
                image = tk.PhotoImage(file=path)
                factor = max(1, -(-image.height() // 230))
                image = image.subsample(factor)
                self.images.append(image)
                ttk.Label(frame, image=image).pack(side="right", anchor="n")
            except tk.TclError as e:
                self.after(100, self.error, f"Khong nap duoc anh {path}: {e}")

    # ------------------------------------------------------------ log va den bao
    def log(self, message):
        self.log_view.insert("end", f"{time.strftime('%H:%M:%S')}  {message}\n")
        self.log_view.see("end")

    def error(self, message):
        self.log("LOI: " + message)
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
            self.log(f"{block['name']}: lat Z cuoi = {rest * 1000:.0f} um")
        return block

    def _refresh(self, select=None):
        self.tree.delete(*self.tree.get_children())
        for i, b in enumerate(self.blocks):
            self.tree.insert("", "end", iid=str(i), values=(
                "[x]" if b["enabled"] else "[ ]", b["name"], core.TITLES[b["type"]]))
        if select is not None and 0 <= select < len(self.blocks):
            self.tree.selection_set(str(select))

    def _selected(self):
        chosen = self.tree.selection()
        if not chosen:
            raise ValueError("Hay chon mot khoi trong Block Train")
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
        for forms, values in ((self.general, b["general"]), (self.forms[b["type"]], b["params"])):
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
        self.log(f"Da xoa khoi '{self.blocks.pop(i)['name']}'")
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
        self.log(f"Da sinh {self.gcode.count(chr(10))} dong G-code")

    def save_gcode(self):
        if not self.gcode:
            raise ValueError("Chua co G-code. Bam 'G code' truoc")
        path = filedialog.asksaveasfilename(title="Save G code to ...", defaultextension=".ncc",
                                            filetypes=[("gcode files", "*.ncc")])
        if path:
            with open(path, "w", encoding="ascii", newline="\r\n") as f:
                f.write(self.gcode)
            self.log(f"Da luu G-code: {path}")

    def save_blocks(self):
        path = filedialog.asksaveasfilename(title="Save block train to ...",
                                            defaultextension=".json",
                                            filetypes=[("Block Train", "*.json")])
        if path:
            core.save_project(path, self.blocks, self.description.get("1.0", "end-1c"))
            self.log(f"Da luu Block Train: {path}")

    def load_blocks(self, append):
        path = filedialog.askopenfilename(
            title="Load block train",
            filetypes=[("Block Train (moi hoac VB)", "*.json *.txt"), ("All", "*.*")])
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
        self.log(f"Da nap {len(blocks)} khoi tu {path}")

    def show_3d(self):
        if not self.blocks:
            raise ValueError("Block Train dang trong")
        if self.view and self.view.winfo_exists():
            self.view.reload()
            self.view.lift()
        else:
            self.view = viewer.Viewer(self)

    def pick_cur(self):
        path = filedialog.askopenfilename(title="Select one curve file",
                                          filetypes=[("curve files", "*.cur")])
        if path:
            self.forms["file"]["path"][1](path)


if __name__ == "__main__":
    App().mainloop()
