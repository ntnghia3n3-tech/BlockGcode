"""Chú giải cho từng tham số, hiện khi để chuột lâu trên nhãn hoặc ô nhập."""
import tkinter as tk

DELAY_MS = 600

# khoa "nhom.tham_so" duoc uu tien hon khoa "tham_so"
TEXT = {
    # thông số chung
    "tool": "Đường kính dao (mm). Với ren: đường kính đo tại đỉnh lưỡi cắt.",
    "feed": "Tốc độ chạy dao khi cắt ngang (mm/phút). Gợi ý: đồng 100, nhôm 300, nhựa 500.",
    "zspeed": "Tốc độ hạ dao theo trục Z (mm/phút).",
    "spindle": "Tốc độ quay trục chính (vòng/phút).",
    "overlap": "Phần chồng lên nhau giữa hai đường cắt kề nhau (% đường kính dao). Từ 0 đến dưới 100.",
    "zstep": "Chiều sâu ăn thêm mỗi lớp (mm). Gợi ý: kim loại 0,05-0,15; nhựa 0,1-0,3.",
    "zsafe": "Độ cao an toàn để chạy không cắt (mm). Phải cao hơn Z0 và cao hơn đồ gá.",
    "repeat": "Số lần lặp lại khối. 1 là chỉ cắt một lần.",
    "offx": "Khoảng dời theo X giữa hai lần lặp (mm). Có thể âm.",
    "offy": "Khoảng dời theo Y giữa hai lần lặp (mm). Có thể âm.",
    "wait": "Thời gian dừng cho nguội (giây). 0 là không dừng.",
    "name": "Tên khối, hiện trong Block Train và trong chú thích của G-code.",
    # toạ độ và kích thước
    "z0": "Cao độ mặt trên, nơi bắt đầu cắt (mm).",
    "dz": "Chiều sâu cắt tính từ Z0 đi xuống (mm). Nhập số dương.",
    "box.x0": "Toạ độ X của góc hộp có X và Y lớn nhất (mm). Hộp kéo về phía X âm.",
    "box.y0": "Toạ độ Y của góc hộp có X và Y lớn nhất (mm). Hộp kéo về phía Y âm.",
    "box.dx": "Kích thước hộp theo X (mm). Không nhỏ hơn đường kính dao.",
    "box.dy": "Kích thước hộp theo Y (mm). Không nhỏ hơn đường kính dao.",
    "box.direction": "Hướng của các đường cắt chính: dọc theo X hoặc dọc theo Y.",
    "box.smooth": "Sau khi phá hết, chạy thêm một vòng quanh thành hộp ở mỗi lớp cho mịn.",
    "tube.x0": "Toạ độ X của tâm vòng (mm).",
    "tube.y0": "Toạ độ Y của tâm vòng (mm).",
    "tube.rmin": "Bán kính trong của vùng cắt (mm). 0 là cắt cả hình tròn.",
    "tube.rmax": "Bán kính ngoài của vùng cắt (mm).",
    "points.invert": "Lớp kế tiếp chạy ngược chiều lớp trước, đỡ phải nhấc dao về điểm đầu.",
    "points.points": "Mỗi dòng 'N: X, Y, T, R'. T: 0 thẳng, 1 cung cùng chiều kim đồng hồ, -1 ngược chiều. "
                     "R > 0 cung bé, R < 0 cung lớn. T và R mô tả đoạn từ điểm này đến điểm sau. "
                     "Số thập phân dùng dấu chấm.",
    "file.path": "File .cur: số điểm N, rồi N toạ độ X, rồi N toạ độ Y, mỗi số một dòng.",
    "thread.x0": "Toạ độ X của tâm ren (mm).",
    "thread.y0": "Toạ độ Y của tâm ren (mm).",
    "thread.dz": "Chiều dài đoạn ren, tính từ Z0 đi xuống (mm).",
    "thread.pitch": "Bước ren: khoảng cách giữa hai đỉnh ren kề nhau (mm).",
    "thread.minor": "Đường kính chân ren (mm).",
    "thread.major": "Đường kính đỉnh ren (mm).",
    "thread.dr": "Chiều sâu ăn thêm theo bán kính ở mỗi lát (mm).",
    "thread.comp": "Cộng thêm vào chiều sâu ren theo bán kính (mm). Số dương cắt sâu hơn, ren lắp lỏng hơn.",
    "thread.spring": "Số lần chạy lại ở độ sâu cuối để giảm sai số do dao bị đẩy lệch.",
    "thread.female": "Bật: ren trong (đai ốc). Tắt: ren ngoài (bu lông).",
    "thread.left": "Bật: ren trái. Tắt: ren phải.",
    # cửa sổ 3D
    "view.mode": "Đường dao: đường đi của tâm dao. Biên: thành của vùng bị cắt, có tính góc lượn do dao tròn.",
    "view.rapid": "Hiện các đường chạy không cắt (G0) bằng nét đứt.",
    "view.zscale": "Kéo giãn trục Z trên hình để thấy rõ các lớp mỏng. Không đổi G-code.",
    "view.zmin": "Ẩn phần đường cắt nằm dưới mức Z này. Không đổi G-code.",
}


def lookup(group, key):
    return TEXT.get(f"{group}.{key}", TEXT.get(key, ""))


class Tooltip:
    def __init__(self, widget, text):
        self.widget, self.text, self.job, self.window = widget, text, None, None
        widget.bind("<Enter>", self._schedule, add="+")
        for event in ("<Leave>", "<ButtonPress>", "<Destroy>"):
            widget.bind(event, self.hide, add="+")

    def _schedule(self, _event=None):
        self.hide()
        self.job = self.widget.after(DELAY_MS, self.show)

    def show(self):
        self.job = None
        self.window = tip = tk.Toplevel(self.widget)
        tip.wm_overrideredirect(True)
        label = tk.Label(tip, text=self.text, wraplength=320, justify="left",
                         background="#ffffe0", relief="solid", borderwidth=1, padx=6, pady=3)
        label.pack()
        tip.update_idletasks()
        # giu khung nam gon trong man hinh
        x = min(self.widget.winfo_pointerx() + 12,
                tip.winfo_screenwidth() - tip.winfo_reqwidth() - 4)
        y = self.widget.winfo_pointery() + 18
        if y + tip.winfo_reqheight() > tip.winfo_screenheight():
            y -= tip.winfo_reqheight() + 30
        tip.wm_geometry(f"+{x}+{y}")

    def hide(self, _event=None):
        if self.job:
            self.widget.after_cancel(self.job)
            self.job = None
        if self.window:
            self.window.destroy()
            self.window = None


def attach(group, key, *widgets):
    text = lookup(group, key)
    if not text:
        raise ValueError(f"Thieu chu giai cho {group}.{key}")
    for widget in widgets:
        Tooltip(widget, text)
