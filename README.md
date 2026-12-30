# Block Gcode Generator (bản Python)

Số bản hiện trên tiêu đề cửa sổ. Các thay đổi của từng bản ghi trong [CHANGELOG.md](CHANGELOG.md).

Chuyển từ bản VB.NET (Form1.vb, 250911). Dành cho Mach3/Mach4, đơn vị mm.

## Cách chạy

Cần Python 3.8 trở lên. Trên Windows, khi cài nhớ giữ mục "tcl/tk". Không cần cài thêm thư viện.

    python blockgcode.py

Trên Windows, chỉ cần nhấp đúp vào `run.bat`.

## Ngôn ngữ

Chọn `Tiếng Việt` hoặc `English` ở góc trên bên phải. Giao diện đổi ngay, những gì đang nhập được giữ nguyên, và lần mở sau vẫn dùng ngôn ngữ đó (lưu ở `.blockgcode.json` trong thư mục người dùng).
Dòng nhật ký đã ghi, tên khối đã thêm vào danh sách và G-code không bị dịch. Tên nút dưới đây là tên tiếng Việt.

## Một lượt làm việc

1. Nhập thông số chung bên trái, chọn tab khối, nhập kích thước, bấm `+`.
2. Khối vào Danh sách khối. Bấm ô `[x]` để bật/tắt. Chọn dòng để Cập nhật, `-`, Lên, Xuống.
3. Bấm `Tạo G-code`, xem kết quả, rồi bấm `Lưu G-code` để lưu file `.ncc`.
4. `Lưu khối` lưu thiết kế vào một file `.json`. `Nạp khối` đọc được cả file `.txt` (và `.des`) của bản VB.

Lỗi được ghi vào tab Nhật ký. Đèn đỏ góc phải nhấp nháy đến khi mở tab này.

Để chuột khoảng nửa giây trên tên hoặc ô nhập để đọc chú giải.

## Cách xuống sâu (Hộp, Ống)

- `Nhấn thẳng`: hạ dao thẳng đứng theo Z speed. Dao phải cắt được ở đáy.
- `Xoắn ốc`: mỗi lớp hạ dần trong một vòng tròn G3. Hộp: vòng bán kính tối đa 0,4 lần đường kính dao, nằm trong góc bắt đầu lớp. Ống: đi theo vòng cắt ngoài cùng. Phần đứng của tốc độ không vượt Z speed. Vòng chạy mịn thành hộp vẫn hạ thẳng vì ở đó đã trống.

Điểm, Từ file chỉ nhấn thẳng, vì xoắn ốc sẽ cắt lẹm ra ngoài đường. Ren vốn đã đi xoắn ốc.

## Chạy ngang (Hộp, Ống)

`Trochoidal`: ở mỗi lớp, dao đi vòng tròn nhỏ tiến dần để mở rãnh đầu tiên, rồi chạy như `Thường`. Hộp: rãnh dọc cạnh bắt đầu lớp, theo `Hướng cắt`. Ống: vòng ngoài cùng.

- `Bán kính vòng`: 0 là tự chọn 0,25 x đường kính dao (tự thu nhỏ nếu vùng cắt hẹp).
- `Tiến mỗi vòng`: 0 là tự chọn 0,1 x đường kính dao.
- Nếu chọn thêm `Xoắn ốc` để xuống sâu, dao hạ dốc ngay trên vòng trochoidal đầu tiên.

Trochoidal tốn thời gian và dòng lệnh hơn nhiều. Nó có lợi chủ yếu khi tăng được `Bước Z`; với `Bước Z` nhỏ như mặc định thì gần như không cần.

## Nhập mô hình JSON-of-CAD

Đặt đường kính dao và các thông số chung trước, rồi bấm `Nhập JSON CAD`. Danh sách khối hiện tại bị **thay thế**.

- Gốc: Z = 0 ở mặt trên chi tiết, X và Y như trong JSON (tâm mô hình).
- Hình khoét xuyên nằm trên biên (trụ, hộp, tam giác) đi vào đường biên. Lỗ trong lòng thành khối Ống, hốc hộp thành khối Hộp, hốc tam giác thành khối Điểm chạy các tam giác đồng dạng từ trong ra (góc trong lượn bán kính dao). Lỗ xuyên cắt sâu thêm 0,1 mm.
- Cuối danh sách luôn là khối `Điểm` tên `Cắt rời`: đường biên dời ra ngoài nửa đường kính dao, chạy cùng chiều kim đồng hồ. Độ sâu chỉnh ở `Chiều sâu DZ` rồi bấm `Cập nhật`. **Đổi đường kính dao thì phải nhập lại JSON.**
- **Hốc hở ra cạnh** thành khối `Vùng` tên `Bậc hở`, dao chạy ra ngoài cạnh để không sót góc.
- **Có `add`, hoặc hạ cả mặt trên:** mỗi bậc cao thấp thành một khối `Vùng` (`Phay hạ 1, 2, ...`), lỗ cũng nằm trong các khối này. `Z0` là đỉnh phần cao nhất, phôi dày bằng cả phần lồi.
- **Mặt dưới:** khối `Mặt dưới` được tạo sẵn nhưng **tắt**. Cắt xong mặt trên, lật chi tiết theo trục đã chọn ở ô `Lật mặt dưới` (quanh X: đổi trước ra sau; quanh Y: đổi trái sang phải), giữ tâm X, Y, đặt lại Z0 ở mặt đang hướng lên, rồi chỉ bật các khối đó. Chọn trục **trước** khi nhập; đổi trục thì nhập lại JSON.
- Phôi phải lớn hơn chi tiết ít nhất một đường kính dao mỗi phía, chưa kể chỗ kẹp.
- Chưa làm được: hốc kín, phần treo, phần lồi ở mặt dưới, chỗ lõm trên biên hẹp hơn dao. Khi đó không tạo khối nào.

## Khối Vùng

Khối `Hộp` và `Ống` chỉ phay được hình chữ nhật và hình tròn. Khi cần hạ phẳng một mặt có hình dạng bất kỳ mà vẫn chừa lại gờ hoặc trụ lồi, dùng khối `Vùng`.

Ở mỗi lớp Z, dao làm ba việc: quét ngang theo X, chạy sát quanh các phần giữ lại, rồi chạy dọc mép vùng. Hai đường quét cách nhau nhiều nhất nửa đường kính dao. Dao luôn cách phần giữ lại ít nhất một bán kính, nên góc trong bị lượn, và khe hẹp hơn dao thì còn sót (Nhật ký ghi diện tích và vị trí). Khi chuyển chỗ, dao đi thẳng nếu đường đi an toàn, nếu không thì nhấc lên `Z an toàn`.

`Nhập JSON CAD` tự tạo khối này với các tên: `Phay hạ` (chi tiết có `add`, hoặc hạ cả mặt trên), `Bậc hở` (hốc hở ra cạnh), `Mặt dưới` (phay sau khi lật).

- `Z0`: mặt bắt đầu cắt của khối. Mọi thứ phía trên mức này phải được cắt trước.
- `Chiều sâu DZ`: cắt sâu thêm bao nhiêu kể từ `Z0`.
- `Dữ liệu vùng`: biên vùng và phần giữ lại. Đường dao được tính lại từ dữ liệu này theo dao của khối, nhưng các khối `Phay hạ` nối tiếp nhau **phải dùng cùng một dao** (phần mềm sẽ báo lỗi nếu khác). Muốn đổi dao, cách chắc chắn nhất là chọn dao mới rồi nhập lại JSON, vì `Cắt rời` cũng cần tính lại.

Muốn tự viết dữ liệu vùng: `domain` là biên ngoài, `keep` là danh sách các phần giữ lại, tất cả đi **cùng chiều kim đồng hồ**. Đoạn thẳng là `[x1, y1, x2, y2]`, cung là `[x1, y1, x2, y2, tâm x, tâm y, 0]` (0 = cùng chiều kim đồng hồ, 1 = ngược chiều). `open` = 1 cho tâm dao ra ngoài biên gần một bán kính, 0 thì không. Ví dụ mặt 40 x 30 chừa trụ bán kính 8:

```
{"open":1,"domain":[[-20,-15,-20,15],[-20,15,20,15],[20,15,20,-15],[20,-15,-20,-15]],"keep":[[[8,0,-8,0,0,0,0],[-8,0,8,0,0,0,0]]]}
```

## Vấu giữ

Khối `Điểm` có ba ô: `Số vấu giữ` (0 = không có), `Rộng vấu`, `Cao vấu` (tính từ đáy đường cắt lên). Khi đi qua vấu, dao nhấc lên đỉnh vấu rồi hạ xuống tiếp. Vấu được rải đều và ưu tiên nằm trên đoạn thẳng. Khi nhập JSON CAD, chọn sẵn ở hàng nút thứ hai.

## Loại dao

| Loại | Dùng cho khối | Ghi chú |
|---|---|---|
| Phẳng | tất cả | với khối Ren chỉ để tương thích file cũ, không tạo được ren nhọn |
| Cầu | tất cả trừ Ren | đáy có gờ; khi nhập JSON CAD, chỗ xuyên cắt sâu thêm một bán kính |
| V | Điểm, Từ file | khắc rãnh; độ sâu không quá phần côn |
| Ren | Ren | nhập góc răng và đường kính cổ để kiểm tra cổ có cạ phôi không |

Thư viện dao nằm đầu mục `Thông số chung`: chọn để điền, `+` để lưu, `-` để xoá. Lưu ở `~/.blockgcode_tools.json`. Dao mẫu chỉ là ví dụ.

Mỗi khối nhớ dao riêng. Khi khối sau dùng dao khác, chương trình tắt trục chính và dừng ở `M0`: thay dao, đặt lại Z0, rồi bấm Cycle Start.

## Tự bù độ sâu ren

Đáy rãnh ren hệ mét có đoạn phẳng rộng P/8 (ren trong) hoặc P/4 (ren ngoài), P là bước ren. Răng dao nhọn phải cắt sâu thêm theo bán kính để rãnh rộng đúng: 0,108 x P cho ren trong, 0,217 x P cho ren ngoài. Bật `Tự bù độ sâu` trong khối Ren (chỉ có tác dụng với `Dao ren`, góc 60 độ). `Bù thêm bằng tay` được cộng vào, dùng để chỉnh sau khi cắt thử. Với ren ngoài, đường kính chân phải là đường kính đỉnh - 1,0825 x P.

## Xem đường cắt 3D

Bấm `Xem 3D`. Mỗi khối một màu. Đánh dấu khối cần vẽ ở cột trái.

- Kéo chuột trái để xoay, chuột phải để di chuyển, cuộn để phóng to.
- `Phóng đại trục Z`: lớp cắt rất mỏng so với bề rộng, nên kéo lên để nhìn rõ. Khi đó hình không còn đúng tỉ lệ.
- `Chỉ vẽ từ Z này trở lên`: kéo để bỏ các lớp sâu.
- Sau khi sửa danh sách khối, bấm `Vẽ lại`.

Mỗi khối chọn một trong hai cách vẽ. `Đường dao`: đường tâm dao. `Biên`: khung vùng bị cắt (mặt trên, mặt đáy, cạnh đứng), tính bằng cách quét hình tròn đường kính dao, nên thấy được góc lượn. Với ren, biên chỉ là vùng dao quét qua, không phải biên dạng ren.

Cửa sổ vẽ riêng từng khối, nên không có đường chạy nối giữa hai khối.

## Trước khi cắt phôi thật

Bản này **chưa chạy trên máy thật**. Hãy chạy không tải (nâng gốc Z lên cao) hoặc cắt thử trên nhựa, từng loại khối một.
Kiểm tra cả đơn vị của lệnh `G4 P` trong Mach3 (giây hay mili giây). Chương trình ghi theo giây.

## Lỗi đã sửa

- Box không còn treo vì so sánh số thực.
- Thread tính đúng chiều sâu theo bán kính: (Major - Minor) / 2.
- Nhập số dùng `.` hay `,` đều được. Riêng danh sách Points dùng `.` vì `,` ngăn cách các cột.
- Points: Invert lấy đúng đoạn và đảo G2/G3; đường khép kín đúng loại cung ở mọi lớp; hạ dao dùng Z speed.
- Repeat đúng ở mọi khối, kể cả Thread và From File.
- Đổi số điểm rồi Update được lưu đúng. Bỏ giới hạn 30 điểm và ô "Number of Points".
- Đường kính dao lẻ (3.175) dùng được.
- Thời gian ước tính tính cả trục Z, cung tròn và Thread (G0 giả định 1500 mm/phút).

## Những chỗ cố ý làm khác bản cũ

| Nội dung | Bản mới |
|---|---|
| Đầu và cuối chương trình | Thêm `G21`, `M5`, `M30` |
| Chú thích | Bỏ dấu tiếng Việt, đổi `()` thành `[]` cho Mach3 |
| Vòng tròn | Chia 4 cung 90 độ (ổn định hơn với dạng R) |
| Box | Dừng làm mát sau mỗi lớp; không chạy lặp lớp cuối |
| Nút `-` | Xoá khối đang chọn (bản cũ xoá các khối được đánh dấu) |
| Rmin/Rmax sai | Báo lỗi, không tự sửa số |
| Thread | Rút dao theo hướng kính ở cuối đường xoắn |
| Ba ô Positive Direction | Bỏ (bản cũ không dùng) |

## Chỉnh ren cho vừa

`Bù thêm bằng tay` là lượng ăn thêm theo bán kính. Số dương làm ren ngoài nhỏ đi, ren trong rộng ra, nên lắp lỏng hơn.
Gợi ý: để 0, cắt thử, nếu chặt thì tăng mỗi lần 0.05 mm. Dao bị đẩy lệch khi cắt thì thêm 1 đến 2 `Số lát vét thêm`.

Lưu ý: hình dạng rãnh ren phụ thuộc hình dạng mũi dao. `Đường kính dao (mm)` phải là đường kính tại đỉnh lưỡi, nên đo bằng thước hoặc kính hiển vi.

## Cấu trúc mã

| File | Việc |
|---|---|
| `core.py` | Tham số, sinh G-code cho 5 loại khối, lưu/nạp |
| `blockgcode.py` | Giao diện chính |
| `run.bat` | Chạy chương trình trên Windows |
| `cadjson.py` | Đọc JSON-of-CAD, tạo khối |
| `area.py` | Đường dao dọn vùng của khối `Vùng` |
| `toollib.py` | Thư viện dao |
| `geo2d.py` | Đường biên và đường dao cắt biên |
| `lang.py` | Hai ngôn ngữ Việt / Anh |
| `tooltips.py` | Chú giải tham số |
| `outline.py` | Tính biên vùng cắt |
| `scrollframe.py` | Khung có thanh cuộn |
| `viewer.py` | Cửa sổ xem đường tâm dao 3D |
| `test_core.py` | Kiểm tra nhanh: `python test_core.py` |
| `assets/` | Hình minh hoạ |
| `tools/draw_thread.py` | Vẽ lại hình ren (cần Pillow) |

AI hoặc người bảo trì: đọc [CLAUDE.md](CLAUDE.md) trước.
