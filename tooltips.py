"""Chú giải cho từng tham số, hiện khi để chuột lâu trên nhãn hoặc ô nhập."""
import tkinter as tk

from lang import tr

DELAY_MS = 600

# khoa "nhom.tham_so" duoc uu tien hon khoa "tham_so"
TEXT = {  # khoá: (tiếng Việt, English)
    "motion": (
        "Trochoidal: dao đi vòng tròn nhỏ tiến dần để mở rãnh đầu tiên (Hộp) hoặc vòng ngoài cùng (Ống), sau đó chạy như thường.",
        "Trochoidal: the tool moves in small advancing circles to open the first slot (Box) or the outer ring (Tube), then runs as normal."),
    "rloop": (
        "Bán kính vòng trochoidal của tâm dao (mm). 0 là tự chọn 0,25 lần đường kính dao. Chỉ dùng khi chạy Trochoidal.",
        "Radius of the trochoidal circle of the tool centre (mm). 0 means 0.25 x tool diameter. Used only for Trochoidal."),
    "step": (
        "Quãng tiến sau mỗi vòng (mm). 0 là tự chọn 0,1 lần đường kính dao. Nhỏ hơn thì nhẹ dao nhưng lâu hơn.",
        "Forward step after each circle (mm). 0 means 0.1 x tool diameter. Smaller is lighter on the tool but slower."),
    "entry": (
        "Nhấn thẳng: hạ dao thẳng đứng, cần dao cắt được ở đáy. Xoắn ốc: vừa chạy vòng vừa hạ dần, mỗi lớp một vòng, nhẹ dao hơn.",
        "Straight plunge: the tool goes straight down and must cut with its bottom. Helix: the tool goes down along a circle, one turn per layer, with less load."),
    "ttype": (
        "Dao phẳng: phay hốc, lỗ, cắt rời. Dao cầu: đáy lượn tròn. Dao V: chỉ khắc rãnh bằng khối Điểm, Từ file. Dao ren: chỉ cho khối Ren.",
        "Flat: pockets, holes, cut-out. Ball nose: round floor. V-bit: engraving only, with Points or From file. Thread mill: Thread blocks only."),
    "tangle": (
        "Góc toàn phần (độ), chỉ dùng cho dao V và dao ren. Ren hệ mét: 60. Dao phẳng, dao cầu bỏ qua ô này.",
        "Full angle (deg), used by V-bit and thread mill only. Metric thread: 60. Ignored for flat and ball nose."),
    "tneck": (
        "Dao V: đường kính mũi (0 = nhọn). Dao ren: đường kính cổ phía trên răng, để kiểm tra cổ có cạ phôi không (0 = không kiểm). Dao phẳng, dao cầu bỏ qua ô này.",
        "V-bit: tip diameter (0 = sharp). Thread mill: neck diameter above the tooth, used to check rubbing (0 = no check). Ignored for flat and ball nose."),
    "app.library": (
        "Thư viện dao. Chọn một dao để điền vào các ô bên dưới. + lưu dao đang nhập, - xoá dao đang chọn. Dao mẫu chỉ là ví dụ, hãy nhập số đo dao thật.",
        "Tool library. Pick a tool to fill the boxes below. + saves the current tool, - deletes the selected one. Samples are only examples, enter your real tool sizes."),
    "app.tabs": (
        "Vấu giữ cho khối Cắt rời khi nhập JSON CAD: số vấu (0 = không có), bề rộng và chiều cao phần để lại (mm). Sau khi nhập vẫn sửa được trong khối Cắt rời.",
        "Holding tabs for the Cut out block on CAD JSON import: count (0 = none), width and height left (mm). You can still edit them in the Cut out block."),
    "points.tabs": (
        "Số vấu giữ để lại dọc đường cắt, giữ chi tiết không rời ra. 0 = không có.",
        "Number of holding tabs left along the path, so the part stays in place. 0 = none."),
    "points.tabw": (
        "Bề rộng vật liệu còn lại của mỗi vấu (mm), đã tính đường kính dao.",
        "Width of material left at each tab (mm), tool diameter already included."),
    "points.tabh": (
        "Chiều cao vấu (mm), tính từ đáy đường cắt (Z0 - DZ) lên.",
        "Tab height (mm), measured up from the bottom of the cut (Z0 - DZ)."),
    "tool": (
        "Đường kính dao (mm). Với ren: đường kính đo tại đỉnh lưỡi cắt.",
        "Tool diameter (mm). For threads: diameter at the tip of the cutting edge."),
    "feed": (
        "Tốc độ chạy dao khi cắt ngang (mm/phút). Gợi ý: đồng 100, nhôm 300, nhựa 500.",
        "Horizontal cutting speed (mm/min). Hint: copper 100, aluminium 300, plastic 500."),
    "zspeed": (
        "Tốc độ hạ dao theo trục Z (mm/phút).",
        "Speed of the tool going down along Z (mm/min)."),
    "spindle": (
        "Tốc độ quay trục chính (vòng/phút).",
        "Spindle speed (rev/min)."),
    "overlap": (
        "Phần chồng lên nhau giữa hai đường cắt kề nhau (% đường kính dao). Từ 0 đến dưới 100.",
        "Overlap of two neighbouring paths (% of tool diameter). From 0 to below 100."),
    "zstep": (
        "Chiều sâu ăn thêm mỗi lớp (mm). Gợi ý: kim loại 0,05-0,15; nhựa 0,1-0,3.",
        "Depth added for each layer (mm). Hint: metal 0.05-0.15; plastic 0.1-0.3."),
    "zsafe": (
        "Độ cao an toàn để chạy không cắt (mm). Phải cao hơn Z0 và cao hơn đồ gá.",
        "Safe height for moves without cutting (mm). Must be above Z0 and above the clamps."),
    "repeat": (
        "Số lần lặp lại khối. 1 là chỉ cắt một lần.",
        "Number of times the block is run. 1 means cut once."),
    "offx": (
        "Khoảng dời theo X giữa hai lần lặp (mm). Có thể âm.",
        "Shift along X between two repeats (mm). Can be negative."),
    "offy": (
        "Khoảng dời theo Y giữa hai lần lặp (mm). Có thể âm.",
        "Shift along Y between two repeats (mm). Can be negative."),
    "wait": (
        "Thời gian dừng cho nguội (giây). 0 là không dừng.",
        "Pause for cooling (seconds). 0 means no pause."),
    "name": (
        "Tên khối, hiện trong Block Train và trong chú thích của G-code.",
        "Block name, shown in the Block Train and in G-code comments."),
    "z0": (
        "Cao độ mặt trên, nơi bắt đầu cắt (mm).",
        "Height of the top surface, where cutting starts (mm)."),
    "dz": (
        "Chiều sâu cắt tính từ Z0 đi xuống (mm). Nhập số dương.",
        "Cutting depth from Z0 downwards (mm). Enter a positive number."),
    "box.x0": (
        "Toạ độ X của góc hộp có X và Y lớn nhất (mm). Hộp kéo về phía X âm.",
        "X of the box corner with the largest X and Y (mm). The box extends to negative X."),
    "box.y0": (
        "Toạ độ Y của góc hộp có X và Y lớn nhất (mm). Hộp kéo về phía Y âm.",
        "Y of the box corner with the largest X and Y (mm). The box extends to negative Y."),
    "box.dx": (
        "Kích thước hộp theo X (mm). Không nhỏ hơn đường kính dao.",
        "Box size along X (mm). Not smaller than the tool diameter."),
    "box.dy": (
        "Kích thước hộp theo Y (mm). Không nhỏ hơn đường kính dao.",
        "Box size along Y (mm). Not smaller than the tool diameter."),
    "box.direction": (
        "Hướng của các đường cắt chính: dọc theo X hoặc dọc theo Y.",
        "Direction of the main cutting lines: along X or along Y."),
    "box.smooth": (
        "Sau khi phá hết, chạy thêm một vòng quanh thành hộp ở mỗi lớp cho mịn.",
        "After clearing, run one more loop along the walls on each layer for a smooth finish."),
    "tube.x0": (
        "Toạ độ X của tâm vòng (mm).",
        "X of the ring centre (mm)."),
    "tube.y0": (
        "Toạ độ Y của tâm vòng (mm).",
        "Y of the ring centre (mm)."),
    "tube.rmin": (
        "Bán kính trong của vùng cắt (mm). 0 là cắt cả hình tròn.",
        "Inner radius of the cut area (mm). 0 cuts the full circle."),
    "tube.rmax": (
        "Bán kính ngoài của vùng cắt (mm).",
        "Outer radius of the cut area (mm)."),
    "points.invert": (
        "Lớp kế tiếp chạy ngược chiều lớp trước, đỡ phải nhấc dao về điểm đầu.",
        "The next layer runs in the opposite direction, so the tool need not go back to the start."),
    "points.points": (
        "Mỗi dòng 'N: X, Y, T, R'. T: 0 thẳng, 1 cung cùng chiều kim đồng hồ, -1 ngược chiều. R > 0 cung bé, R < 0 cung lớn. T và R mô tả đoạn từ điểm này đến điểm sau. Số thập phân dùng dấu chấm.",
        "One 'N: X, Y, T, R' per line. T: 0 line, 1 clockwise arc, -1 counter-clockwise. R > 0 short arc, R < 0 long arc. T and R describe the segment to the next point. Use a dot for decimals."),
    "area.z0": ("Mặt Z bắt đầu dọn (mm). Đã cắt hết phía trên mức này.",
                "Z level where clearing starts (mm). Everything above is already removed."),
    "area.dz": ("Chiều sâu dọn thêm (mm), tính từ Z0 xuống.", "Depth to clear below Z0 (mm)."),
    "area.shape": ("Biên vùng và phần giữ lại, do Nhập JSON CAD tạo. Không nên sửa tay.",
                   "Area and kept parts, made by CAD JSON import. Do not edit by hand."),
    "file.path": (
        "File .cur: số điểm N, rồi N toạ độ X, rồi N toạ độ Y, mỗi số một dòng.",
        ".cur file: point count N, then N X values, then N Y values, one number per line."),
    "thread.x0": (
        "Toạ độ X của tâm ren (mm).",
        "X of the thread centre (mm)."),
    "thread.y0": (
        "Toạ độ Y của tâm ren (mm).",
        "Y of the thread centre (mm)."),
    "thread.dz": (
        "Chiều dài đoạn ren, tính từ Z0 đi xuống (mm).",
        "Thread length from Z0 downwards (mm)."),
    "thread.pitch": (
        "Bước ren: khoảng cách giữa hai đỉnh ren kề nhau (mm).",
        "Distance between two neighbouring thread crests (mm)."),
    "thread.minor": (
        "Đường kính chân ren (mm).",
        "Root diameter of the thread (mm)."),
    "thread.major": (
        "Đường kính đỉnh ren (mm).",
        "Crest diameter of the thread (mm)."),
    "thread.dr": (
        "Chiều sâu ăn thêm theo bán kính ở mỗi lát (mm).",
        "Depth added in each pass, measured along the radius (mm)."),
    "thread.autocomp": (
        "Chỉ áp dụng khi chọn Dao ren. Răng nhọn phải cắt sâu thêm theo bán kính: 0,108 x bước ren (ren trong), 0,217 x bước ren (ren ngoài). Ren ngoài: đường kính chân phải bằng đường kính đỉnh - 1,0825 x bước ren.",
        "Used only with a Thread mill. A sharp tooth must cut deeper (radius): 0.108 x pitch (internal), 0.217 x pitch (external). External: minor diameter must be major - 1.0825 x pitch."),
    "thread.comp": (
        "Cộng thêm vào chiều sâu ren theo bán kính (mm). Số dương cắt sâu hơn, ren lắp lỏng hơn.",
        "Added to the thread depth along the radius (mm). Positive cuts deeper, looser fit."),
    "thread.spring": (
        "Số lần chạy lại ở độ sâu cuối để giảm sai số do dao bị đẩy lệch.",
        "Extra passes at final depth to reduce the error from tool bending."),
    "thread.female": (
        "Bật: ren trong (đai ốc). Tắt: ren ngoài (bu lông).",
        "On: internal thread (nut). Off: external thread (bolt)."),
    "thread.left": (
        "Bật: ren trái. Tắt: ren phải.",
        "On: left-hand thread. Off: right-hand thread."),
    "app.flip": (
        "Cách lật chi tiết để phay mặt dưới. Quanh trục X: đổi trước ra sau. Quanh trục Y: đổi trái sang phải. Chọn TRƯỚC khi nhập JSON CAD; đổi lựa chọn thì phải nhập lại.",
        "How the part is turned over to mill the bottom. About X: front goes to back. About Y: left goes to right. Choose BEFORE importing CAD JSON; import again after changing it."),
    "view.mode": (
        "Đường dao: đường đi của tâm dao. Biên: thành của vùng bị cắt, có tính góc lượn do dao tròn.",
        "Tool path: path of the tool centre. Boundary: walls of the cut area, with round corners from the round tool."),
    "view.rapid": (
        "Hiện các đường chạy không cắt (G0) bằng nét đứt.",
        "Show non-cutting moves (G0) as dashed lines."),
    "view.zscale": (
        "Kéo giãn trục Z trên hình để thấy rõ các lớp mỏng. Không đổi G-code.",
        "Stretch the Z axis on screen to see thin layers. G-code is not changed."),
    "view.zmin": (
        "Ẩn phần đường cắt nằm dưới mức Z này. Không đổi G-code.",
        "Hide the path below this Z level. G-code is not changed."),
}


def lookup(group, key):
    pair = TEXT.get(f"{group}.{key}", TEXT.get(key))
    return tr(*pair) if pair else ""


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
        raise ValueError(tr(f"Thiếu chú giải cho {group}.{key}", f"No tooltip text for {group}.{key}"))
    for widget in widgets:
        Tooltip(widget, text)
