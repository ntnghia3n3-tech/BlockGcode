# BlockGcode - ghi chú cho AI và người bảo trì

Đọc file này trước khi sửa mã. `README.md` là hướng dẫn cho người dùng; file này nói vì sao mã như vậy.

Danh sách cải thiện đang chờ: [TODO.md](TODO.md).

## 1. Phần mềm này là gì

Sinh G-code cho máy CNC 3 trục (Mach3/Mach4, mm) từ các khối hình học có tham số. Không đọc STL/CAD.
Người dùng nhập khối, xếp thành "Block Train", sinh một file `.ncc`, và xem đường tâm dao 3D.

Gốc là chương trình VB.NET WinForms (`Form1.vb`, bản 250911). Mã VB không nằm trong kho này.
Bản VB đã chạy trên máy thật với cả 5 loại khối (Invert chỉ thử với đoạn thẳng; Thread thường phải chỉnh mới vừa).
**Bản Python chưa được xác nhận trên máy thật.** Cập nhật dòng này khi đã cắt thử.

## 2. Bản đồ mã

Python 3.8+, chỉ thư viện chuẩn (Tkinter). `tools/draw_thread.py` cần Pillow, chỉ dùng khi vẽ lại hình.

| File | Nội dung, đọc từ trên xuống |
|---|---|
| `core.py` | Bảng tham số `GENERAL`, `FIELDS` -> `Writer` -> `gen_*` -> `build_program`, `toolpath` -> lưu/nạp |
| `blockgcode.py` | `App`: giao diện chính, Block Train, Log |
| `run.bat` | Chạy trên Windows (CRLF, chỉ ASCII) |
| `cadjson.py` | `import_model(data, general, flip, tabs, tools, corners, cut)`: JSON-of-CAD 1.0 -> khối. `Solid` = khoảng Z tại mỗi điểm; `_plan_side` gọi planner cho mặt trên và mặt dưới; cắt rời một lần hoặc hai lần (`CUTS`, `geo2d.part_of`); `_outline_corners` vét góc lõm của biên |
| `planner.py` | `Side` (chia ô, độ sâu từng ô), `Plan`: `cylinders` -> tube, `rectangles` -> box, `areas` -> area. Bậc tính từ sâu lên nông, `carry` = mọi ô dao bậc sâu quét qua, bậc nông phải dọn trước. `check_order` kiểm khoá `cad` của khối trước khi sinh G-code |
| `mask.py` | `Grid` và phép toán mặt nạ, mỗi hàng là một số nguyên |
| `area.py` | Khối `area`: dữ liệu JSON {open, domain, keep, need?}; quét ngang + chạy sát thành; `restrict` chỉ giữ chỗ chạm mặt nạ `need`. Bất biến: bậc trước phải quét hết mọi chỗ bậc sau đi tới (vòng ngoài ở `margin`), nếu không G0 đâm phôi. open=1 cho tâm dao ra ngoài biên tối đa R-0.05; lớp xuyên thủng open=0 |
| `toollib.py` | Thư viện dao (`~/.blockgcode_tools.json`): `SHAPE` nhận ra dao, `KEYS` = SHAPE + feed, zspeed, spindle, zstep; đều là khoá của GENERAL |
| `geo2d.py` | `boundary` (biên đúng, đoạn + cung, vật liệu bên phải), `offset` (có kiểm chống lẹm), `to_points` |
| `lang.py` | `tr(vi, en)`, `current`, `load/save` (`~/.blockgcode.json`) |
| `tooltips.py` | Bảng `TEXT` chú giải (khoá `nhóm.tham_số` hoặc `tham_số`). Thêm tham số thì phải thêm chú giải, nếu không GUI báo lỗi khi mở |
| `outline.py` | `contours` (lưới khoảng cách + marching squares, ô lưới bán kính/12), `wireframe` |
| `scrollframe.py` | `ScrollFrame` (nội dung vào `.body`), `usable_screen`. Cửa sổ chính phải thấp hơn ~700 px; thêm ô mới thì kiểm lại |
| `viewer.py` | `Viewer`: xem 3D; `rotate`, `clip_below` là hàm thuần |
| `test_core.py` | Kiểm tra phần lõi: `python test_core.py` (in `OK`, `OK ve`, `OK bien`, `OK ngon ngu`) |
| `assets/` | Hình minh hoạ trong các tab, cao đúng 230 px (cao hơn sẽ bị thu nhỏ theo hệ số nguyên) |

Luồng dữ liệu: ô nhập -> `dict` khối -> `gen_*` gọi `Writer` -> `Writer.lines` (G-code) và `Writer.trace` (để vẽ).

Khối: `{"type", "name", "enabled", "params": {...}, "general": {...}}`, `type` thuộc `box|tube|points|file|thread`.
Mỗi khối mang bộ thông số chung riêng (dao, feed, Z step, repeat...). File dự án `.json`: `{"version":1,"description","blocks":[...]}`.

`FIELDS` và `GENERAL` quyết định cả giao diện lẫn việc đọc số. Thêm một tham số: thêm một dòng vào bảng, rồi dùng nó trong `gen_*`.
Kiểu của giá trị mặc định (float, int, bool, str) quyết định kiểu ô nhập và cách đọc.

## 3. Quy tắc phải giữ

- Mọi chuyển động đi qua `Writer.rapid/line/arc/helix`. Không tự ghép chuỗi G0-G3, nếu không thời gian, vùng cắt và hình 3D sẽ sai.
- Mach3: file chỉ ASCII; chú thích bắt đầu bằng `;`, không có `()`; mỗi dòng tối đa một lệnh G0-G3 (`ascii_comment`).
- Cung tròn dùng dạng `R` (không dùng I/J để khỏi phụ thuộc IJ mode). R > 0 cung <= 180 độ, R < 0 cung lớn.
  Vòng tròn và xoắn ốc chia cung <= 90 độ, vì cung 180 độ dạng R nhạy với làm tròn.
- So sánh số thực bằng dung sai (`EPS`), không dùng `==` để điều khiển vòng lặp. Dùng `z_levels` và `spread`. Bản VB từng treo vì lỗi này.
- Đầu vào sai thì `raise ValueError` với thông báo rõ. Giao diện ghi vào tab Log và nhấp nháy đèn đến khi mở Log. Không popup, không nuốt lỗi.
- Sửa mã thì cập nhật `README.md`, file này, và chạy `test_core.py`.
- Mỗi lần đưa bản mới lên GitHub: tăng `VERSION` trong `core.py` (0.1, 0.2, ...), thêm mục vào `CHANGELOG.md`, nhãn git `v<số>` do `.github/workflows/tag.yml` tự gắn khi đẩy lên `main` (phiên Claude trên web không đẩy được nhãn: 403).
- Mọi chữ người dùng thấy viết thành `tr("tiếng Việt có dấu", "English")`; nhãn tham số và chú giải là cặp `(Việt, Anh)`.
  Gọi `tr` lúc dùng, không gọi ở mức module. G-code không phụ thuộc ngôn ngữ (tên khối và mô tả được bỏ dấu).
  Đổi ngôn ngữ = `App.set_language` dựng lại toàn bộ widget; thêm trạng thái mới trong GUI thì phải giữ lại ở đó.

## 4. Từng loại khối (toạ độ là tâm dao, T = đường kính dao)

Chung: `repeat` lần, lần i dời `(i*offx, i*offy)`. Các mức Z: `z0 - k*zstep`, mức cuối đúng `z0 - dz`.
Bước ngang: `T*(1 - overlap/100)`. `zspeed` cho hạ dao, `feed` cho cắt ngang. `wait` -> `G4 P` (giây).

- **box**: `(x0, y0)` là góc có X, Y lớn nhất; hộp kéo về phía âm `dx`, `dy`. Tâm dao lùi vào `T/2` mỗi cạnh.
  Zigzag theo `direction` (X hoặc Y), mỗi lớp đảo chiều bước ngang. `smooth`: chạy thêm viền ở mọi mức Z.
- `entry` (box, tube): `plunge` hoặc `helix` (`ramp_down`: một vòng G3 mỗi lớp, tốc độ giới hạn theo `zspeed`). Box: vòng R <= 0.4T ở góc bắt đầu lớp; tube: trên vòng ngoài. `plunge` phải cho G-code giống hệt bản 0.1.
- `motion` (box, tube): `straight` hoặc `troch` (`trochoid`: vòng G3 đủ 360 độ + G1 tiến một bước). Chỉ mở rãnh đầu (box) / vòng ngoài (tube), các đường thường giữ nguyên nên biên cuối không đổi. `rloop`, `step` = 0 nghĩa là tự chọn 0.25T, 0.1T. `straight` phải cho G-code giống hệt bản 0.2.
- **tube**: tâm `(x0, y0)`, bán kính ngoài `rmax`, trong `rmin`. Vòng ngoài cùng G3, các vòng trong G2.
  `rmin = 0` cho đĩa đặc; `rmax = T/2` thành khoan.
- **points**: mỗi dòng `N: x, y, T, R`; T, R của điểm i mô tả đoạn i -> i+1 (0 thẳng, 1 = G2, -1 = G3).
  `invert`: lớp sau đi ngược, đảo G2/G3. Đường hở không invert thì nhấc dao về đầu.
- **file**: file `.cur` gồm N, rồi N giá trị x, rồi N giá trị y, mỗi dòng một số. Chỉ đoạn thẳng. Dùng chung `follow` với points.
- **thread**: phay ren bằng xoắn ốc đi xuống. Chiều sâu theo bán kính `(major-minor)/2 + thread_comp`, mỗi lát `dr`, thêm `spring` lát vét.
  Ren ngoài: r từ `major/2 + T/2` vào đến `minor/2 + T/2`. Ren trong: từ `minor/2 - T/2` ra đến `major/2 - T/2`.
  Phải = G2, trái = G3. Cuối lát rút dao theo hướng kính.

`build_program`: mỗi khối có header `G21 G90 G17 G54 G40 G49 G80 G94 G64`, `S.. M3`, kết thúc `G0 X0 Y0`; cuối file `M5`, `M30`.
Yêu cầu `zsafe > z0`.

## 5. Đọc file Block Train của bản VB (`import_vb`)

Text: dòng 1 là số khối; mỗi khối gồm tên + 150 dòng `GeneralPara` (chỉ số 0..149) + 500 dòng `BlockPara` (0..499).
Mô tả nằm trong file `.des` cùng tên. Chỉ số `BlockPara[0]`: 0 box, 1 tube, 2 points, 3 file, 4 thread.
Số điểm N ở `[1]`, toạ độ từ `[10]`, T từ `[10+2N]`, R từ `[10+3N]`. Mới thử với file giả lập, chưa thử file thật.

## 6. Viewer 3D

Chiếu song song. `azimuth` quay quanh Z, `elevation` 90 độ là nhìn từ trên. Cung được chia đoạn 6 độ chỉ để vẽ.
`toolpath(block)` dựng riêng từng khối, kể cả khối đang tắt, nên không có đường nối giữa các khối.
Mỗi khối vẽ đường tâm dao hoặc biên vùng cắt (loại trừ nhau). Biên là hợp hình tròn đường kính dao trên XY, kéo thẳng từ Z0 xuống đáy; không mô phỏng phôi, không mô hình mũi dao (ren chỉ là vùng quét). Vẽ lại toàn bộ khi xoay, nên nhiều lớp có thể giật.

## 7. Chưa làm và điểm cần kiểm

- Cắt thử trên máy từng loại khối, nhất là thread và invert với cung tròn.
- Đơn vị `G4 P` tuỳ thiết lập Mach3 (giây hoặc ms).
- Thời gian ước tính giả định G0 = 1500 mm/phút, bỏ qua gia tốc.
- Thay dao bằng `M5` + `M0` (không dùng M6), không bù bán kính dao (G41/G42).
- Ren: biên dạng rãnh phụ thuộc hình mũi dao; phần mềm không mô hình hoá điều này.
- Đã bỏ so với bản VB: ba ô Positive Direction (không dùng), giới hạn 30 điểm, "X then Y" (chưa từng cài đặt).

## Dao và vấu giữ (0.10)

- `core.check_tool` quyết định dao nào dùng được cho khối nào; `cut_radius` cho bề rộng vết cắt (dùng khi vẽ biên).
- `build_program` chèn `M5`, `M0` khi `tool_code` đổi giữa hai khối. G-code không được phụ thuộc ngôn ngữ (có phép thử).
- Vấu giữ nằm trong `follow`: `place_tabs` chọn chỗ, `split_tabs` cắt đường tại mép vấu.
- `through_extra` cộng thêm bán kính cho dao cầu. `pause` của khối points: dừng M0 để gá lại.
- Ren: `thread_comp` = tự bù (răng nhọn 60 độ, dao T một rãnh) + `comp`. `load_project` đặt `autocomp=False` cho file trước 0.11.
- Nới rãnh: `core.widened` ghép đường ngoài (`geo2d.side_offset`, bên trái hướng đi) + đường chính thành một vòng kín cho mỗi lớp; vấu được chiếu sang đường ngoài.
