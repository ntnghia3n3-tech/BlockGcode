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

1. Lưu các dao bạn có vào thư viện (nút `+`) cùng bước Z, tốc độ và vòng quay của từng dao; xoá dao mẫu bạn không có.
2. Ở hàng nút thứ hai, chọn cách dùng dao, trục lật, cách cắt rời, vấu giữ, nới rãnh.
3. Bấm `Nhập JSON CAD`. Danh sách khối hiện tại bị **thay thế**.

Gốc: Z = 0 ở mặt cao nhất của chi tiết, X và Y như trong JSON (tâm mô hình).

### Dao

- `Tự chọn, có vét góc`: dùng mọi dao phẳng trong thư viện. Mỗi lỗ, hốc dùng dao lớn nhất nhỏ hơn bề rộng của nó. Dao nhỏ hơn chỉ chạy ở chỗ dao lớn để lại, dao nhỏ nhất làm nhọn thêm các góc.
- `Tự chọn`: như trên nhưng không vét góc.
- `Một dao đang chọn`: chỉ dùng dao đang nhập ở `Thông số chung` (phẳng hoặc cầu).

Thứ tự khối: dao lớn trước; cùng một dao thì `Ống`, `Hộp` trước, `Vùng` sau; cắt rời sau cùng, bằng dao lớn nhất đi lọt mọi chỗ lõm của biên. Mỗi lần đổi dao, máy dừng ở `M0`.

### Các khối được tạo

- `Lỗ`, `Rãnh tròn` (khối Ống); `Hốc`, `Bậc hở` (khối Hộp; bậc hở chạy lố ra ngoài cạnh để không sót góc).
- `Phay hạ`, `Vét góc` (khối Vùng): phần mà Hộp và Ống không làm được.
- `Vét góc biên`, `Cắt rời` (khối Điểm): đường biên thật dời ra ngoài nửa đường kính dao. Độ sâu chỉnh ở `Chiều sâu DZ` rồi bấm `Cập nhật`.
- `Mặt dưới - ...`: tạo sẵn nhưng **tắt**. Cắt xong mặt trên, lật chi tiết theo trục đã chọn (X: đổi trước ra sau; Y: đổi trái sang phải), giữ tâm X, Y, đặt lại Z0 ở mặt đang hướng lên, rồi chỉ bật các khối đó.

Lỗ xuyên cắt sâu thêm 0,1 mm. Nhật ký ghi kích thước phôi, các dao sẽ dùng và chỗ còn sót.

Đổi dao, đổi trục lật hay đổi hình dạng thì nhập lại JSON. Khối `Vùng` dựa vào những khối chạy trước nó: nếu các khối đó bị xoá, sửa nông đi hoặc chuyển xuống sau, `Tạo G-code` sẽ báo lỗi. Nếu chúng chỉ bị tắt, Nhật ký cảnh báo.

### Cắt rời hai lần

Chọn `Hai lần, trước: X- Y+` (hoặc ba cặp cạnh khác; X- trái, X+ phải, Y- trước, Y+ sau). Phần mềm tạo `Cắt rời 1` cho hai cạnh đó và `Cắt rời 2` cho hai cạnh còn lại. Giữa hai khối, máy tắt trục chính và dừng ở `M0`: kẹp chi tiết bằng hai cạnh vừa cắt rồi bấm Cycle Start. Không làm xê dịch chi tiết; nếu có thì đặt lại gốc X, Y. `Z an toàn` phải cao hơn đồ kẹp. Cách này không dùng vấu.

Chưa làm được: hốc kín, phần treo, phần lồi ở mặt dưới, chỗ khoét hẹp hơn mọi dao. Khi đó không tạo khối nào.

## Khối Vùng

Khối `Hộp` và `Ống` chỉ phay được hình chữ nhật và hình tròn. Khi cần hạ phẳng một mặt có hình dạng bất kỳ mà vẫn chừa lại gờ hoặc trụ lồi, dùng khối `Vùng`.

Ở mỗi lớp Z, dao làm ba việc: quét ngang theo X, chạy sát quanh các phần giữ lại, rồi chạy dọc mép vùng. Hai đường quét cách nhau nhiều nhất nửa đường kính dao. Dao luôn cách phần giữ lại ít nhất một bán kính, nên góc trong bị lượn, và khe hẹp hơn dao thì còn sót (Nhật ký ghi diện tích và vị trí). Khi chuyển chỗ, dao đi thẳng nếu đường đi an toàn, nếu không thì nhấc lên `Z an toàn`.

`Nhập JSON CAD` tự tạo khối này với các tên `Phay hạ` và `Vét góc`, chỉ ở chỗ khối `Hộp` và `Ống` không làm được.

- `Z0`: mặt bắt đầu cắt của khối. Mọi thứ phía trên mức này phải được cắt trước.
- `Chiều sâu DZ`: cắt sâu thêm bao nhiêu kể từ `Z0`.
- `Dữ liệu vùng`: biên vùng, phần giữ lại, và (nếu có) `need`: các ô còn phải phay. Muốn đổi dao, hãy nhập lại JSON.

Muốn tự viết dữ liệu vùng: `domain` là biên ngoài, `keep` là danh sách các phần giữ lại, tất cả đi **cùng chiều kim đồng hồ**. Đoạn thẳng là `[x1, y1, x2, y2]`, cung là `[x1, y1, x2, y2, tâm x, tâm y, 0]` (0 = cùng chiều kim đồng hồ, 1 = ngược chiều). `open` = 1 cho tâm dao ra ngoài biên gần một bán kính, 0 thì không. Ví dụ mặt 40 x 30 chừa trụ bán kính 8:

```
{"open":1,"domain":[[-20,-15,-20,15],[-20,15,20,15],[20,15,20,-15],[20,-15,-20,-15]],"keep":[[[8,0,-8,0,0,0,0],[-8,0,8,0,0,0,0]]]}
```

## Vấu giữ

Khối `Điểm` có ba ô: `Số vấu giữ` (0 = không có), `Rộng vấu`, `Cao vấu` (tính từ đáy đường cắt lên). Khi đi qua vấu, dao nhấc lên đỉnh vấu rồi hạ xuống tiếp. Vấu được rải đều và ưu tiên nằm trên đoạn thẳng. Khi nhập JSON CAD, chọn sẵn ở hàng nút thứ hai.

## Nới rãnh

Mặc định rãnh của khối `Điểm` rộng đúng bằng đường kính dao. Đặt `Nới rãnh` khác 0 thì mỗi lớp Z dao chạy trước một đường song song cách ra chừng đó, rồi mới chạy đường chính. Phoi dễ thoát hơn và mặt biên mịn hơn, nhưng thời gian tăng gần gấp đôi. Tối đa 0,8 x đường kính dao.

Đường song song nằm **bên trái** hướng đi; số âm là bên phải. Với khối `Cắt rời`, bên trái luôn là phía ngoài chi tiết. Với đường bạn tự vẽ, hãy xem 3D để chắc rằng nó nới về đúng phía.

## Loại dao

| Loại | Dùng cho khối | Ghi chú |
|---|---|---|
| Phẳng | tất cả | với khối Ren chỉ để tương thích file cũ, không tạo được ren nhọn |
| Cầu | tất cả trừ Ren | đáy có gờ; khi nhập JSON CAD, chỗ xuyên cắt sâu thêm một bán kính |
| V | Điểm, Từ file | khắc rãnh; độ sâu không quá phần côn |
| Ren | Ren | nhập góc răng và đường kính cổ để kiểm tra cổ có cạ phôi không |

Thư viện dao nằm đầu mục `Thông số chung`. Mỗi dao nhớ hình dạng, `Bước Z`, `Tốc độ cắt`, `Tốc độ hạ Z` và `Trục chính`. Chọn dao để điền các ô đó; sửa số rồi bấm `+` để lưu lại cho dao ấy; `-` để xoá. Mỗi dao chỉ có một bộ thông số, nên khi đổi vật liệu cần sửa lại. Lưu ở `~/.blockgcode_tools.json`. Dao mẫu chỉ là ví dụ.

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
| `planner.py` | Chia việc cho nhiều dao, hình cơ bản trước |
| `mask.py` | Lưới ô đánh dấu chỗ đã phay |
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
