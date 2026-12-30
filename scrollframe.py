"""Khung có thanh cuộn: đặt nội dung vào self.body. Thanh cuộn chỉ hiện khi không đủ chỗ."""
import tkinter as tk
from tkinter import ttk

NO_SCROLL = {"Text", "Treeview", "TCombobox", "Listbox", "Scale"}     # các ô tự dùng con lăn chuột


def usable_screen(window):
    """(rộng, cao) còn lại sau khi trừ thanh tác vụ và thanh tiêu đề."""
    return window.winfo_screenwidth() - 20, window.winfo_screenheight() - 110


class ScrollFrame(ttk.Frame):
    def __init__(self, parent, sideways=True):
        super().__init__(parent)
        self.sideways = sideways
        self.canvas = tk.Canvas(self, highlightthickness=0, width=10, height=10,
                                background=ttk.Style(self).lookup("TFrame", "background") or self.master.cget("background"))
        self.bar_y = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.bar_x = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=self.bar_y.set, xscrollcommand=self.bar_x.set)
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.body = ttk.Frame(self.canvas)
        self.item = self.canvas.create_window(0, 0, window=self.body, anchor="nw")
        self.body.bind("<Configure>", self._fit)
        self.bind("<Configure>", self._fit)
        window = self.winfo_toplevel()
        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            window.bind(event, self._wheel, add="+")

    def _fit(self, _event=None):
        """Nội dung giãn theo khung; khung nhỏ hơn nội dung thì hiện thanh cuộn."""
        width, height = self.winfo_width(), self.winfo_height()
        need_w, need_h = self.body.winfo_reqwidth(), self.body.winfo_reqheight()
        thick = self.bar_y.winfo_reqwidth()
        show_y = need_h > height
        show_x = self.sideways and need_w > width - (thick if show_y else 0)
        show_y = show_y or need_h > height - (thick if show_x else 0)
        for bar, show, place in ((self.bar_y, show_y, dict(row=0, column=1, sticky="ns")),
                                 (self.bar_x, show_x, dict(row=1, column=0, sticky="ew"))):
            if show and not bar.winfo_manager():
                bar.grid(**place)
            elif not show and bar.winfo_manager():
                bar.grid_remove()
        width = max(need_w, width - (thick if show_y else 0))
        height = max(need_h, height - (thick if show_x else 0))
        self.canvas.itemconfigure(self.item, width=width, height=height)
        self.canvas.configure(scrollregion=(0, 0, width, height))

    def _wheel(self, event):
        if not self.winfo_exists() or not self.bar_y.winfo_manager() or not hasattr(event.widget, "winfo_class"):
            return
        inside = str(event.widget).startswith(str(self))
        if inside and event.widget.winfo_class() not in NO_SCROLL:
            up = event.num == 4 or event.delta > 0
            self.canvas.yview_scroll(-1 if up else 1, "units")
