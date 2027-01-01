# Nhật ký thay đổi

## 0.16 - 2027-01-01

- `Nới rãnh`: rãnh cắt rời rộng hơn dao. Mỗi lớp chạy đường ngoài trước, đường sát biên sau.
- Mỗi dao trong thư viện nhớ bước Z, tốc độ cắt, tốc độ hạ Z và vòng quay. Nhập JSON CAD lấy thông số theo từng dao.

## 0.15 - 2026-12-31

- `Nhập JSON CAD` dùng nhiều dao trong thư viện: dao lớn trước, dao nhỏ chỉ làm chỗ dao lớn không vào được.
- Ưu tiên khối `Hộp`, `Ống` (kể cả rãnh tròn quanh trụ lồi, bậc hở ra cạnh); khối `Vùng` chỉ làm phần còn lại.
- `Cắt rời` hai lần, mỗi lần hai cạnh liền kề, dừng máy ở giữa để gá lại. Khối `Điểm` có ô `Dừng máy trước khi cắt`.
- Vét góc: góc trong của hốc và góc lõm của biên được dao nhỏ nhất làm lại.
- Danh sách khối có cột `Dao`. Báo lỗi khi xoá, sửa hoặc đổi thứ tự làm dao có thể đâm vào phôi.

## 0.14 - 2026-12-30

- An toàn: báo lỗi khi các khối `Vùng` nối tiếp nhau theo độ sâu dùng dao khác nhau.

## 0.13 - 2026-12-30

- Thẻ `Vùng` có hình minh hoạ và mô tả; README có mục `Khối Vùng`.

## 0.12 - 2026-12-30

- Cửa sổ chính không còn cao hơn màn hình: thông số chung xếp hai cột, có thanh cuộn khi vẫn không đủ chỗ.
- Cửa sổ 3D: danh sách khối cuộn được khi có nhiều khối.

## 0.11 - 2026-12-29

- Khối `Ren` có ô `Tự bù độ sâu` cho dao ren răng nhọn 60 độ. File khối cũ giữ nguyên độ sâu cũ.

## 0.10 - 2026-12-29

- Vấu giữ: khối `Điểm` có thêm số vấu, bề rộng, chiều cao. Chọn sẵn khi nhập JSON CAD (mặc định 4 vấu, 3 x 1 mm).
- Loại dao: phẳng, cầu, V, ren. Có thư viện dao, và báo lỗi khi dao không hợp với khối.
- Khi hai khối liền nhau dùng dao khác nhau, G-code dừng máy (`M5`, `M0`) để thay dao và đặt lại Z0.
- Các lựa chọn của JSON CAD chuyển xuống hàng thứ hai; đèn báo lỗi không còn bị khuất.

## 0.9 - 2026-12-29

Sửa các lỗi của `Nhập JSON CAD`, tìm ra bằng mô phỏng cắt phôi ảo trên nhiều mô hình:

- **Nguy hiểm (có từ 0.7):** khi có `add`, dao có thể chạy nhanh G0 cắm vào dải phôi sót ngoài biên ở bậc thứ hai.
- Bậc hở ra cạnh bị sót góc, bậc hẹp hơn dao bị từ chối oan: giờ thành khối `Vùng` tên `Bậc hở`.
- Hạ cả mặt trên: cắt rời không đủ sâu. Giờ Z0 tính từ mặt cao nhất còn lại.
- Lỗ bằng đúng đường kính dao bị bỏ sót khi có `add`.
- Từ chối oan khi hình tiếp xúc nhau, hoặc khi lỗ cắt qua biên có `add`.
- Ghi chú "còn sót" có thêm vị trí chỗ sót lớn nhất.

## 0.8 - 2026-12-28

- Thêm ô chọn `Lật mặt dưới`: quanh trục X hoặc trục Y. Chọn trước khi nhập JSON CAD.

## 0.7 - 2026-12-28

- `Nhập JSON CAD` làm được `add`: phần nối ra ngoài biên và phần nhô cao hơn mặt base.
- Khối mới `Vùng`: dọn một vùng theo từng lớp Z, chừa phần cao hơn.
- Phần khoét ở mặt dưới thành khối `Mặt dưới`, tạo sẵn nhưng tắt (lật quanh trục X).

## 0.6 - 2026-12-28

- `Nhập JSON CAD` làm được hốc tam giác nằm trong lòng, xuyên hoặc không xuyên, thành khối `Điểm`.

## 0.5 - 2026-12-28

- `Nhập JSON CAD` tính đường biên thật của chi tiết (đoạn thẳng và cung) và cắt rời bằng khối `Điểm`.
- Nhờ đó làm được hình khoét trên biên, kể cả lăng trụ tam giác.
- Hốc ở mặt dưới được cảnh báo, không gia công.
- Bỏ khối `Cắt rời` hình chữ nhật của bản 0.4.

## 0.4 - 2026-12-28

- Nút `Nhập JSON CAD`: đọc mô hình JSON-of-CAD, tạo khối cho khoét trụ và khoét hộp.
- Khối mới `Cắt rời`: chạy quanh biên ngoài của chi tiết, độ sâu chỉnh riêng.

## 0.3 - 2026-12-27

- Hộp và Ống có thêm `Chạy ngang`: Thường hoặc Trochoidal, với bán kính vòng và bước tiến mỗi vòng.

## 0.2 - 2026-12-27

- Hộp và Ống có thêm lựa chọn `Cách xuống sâu`: nhấn thẳng (như cũ) hoặc xoắn ốc.
- Đã thử nạp một file Block Train thật của bản VB: đọc đúng.

## 0.1 - 2026-12-27

Bản đầu tiên được đánh số.

- Chuyển từ bản VB.NET sang Python/Tkinter và sửa các lỗi đã biết.
- Xem đường cắt 3D, mỗi khối một màu; chọn đường dao hoặc biên cho từng khối.
- Chú giải khi để chuột trên tham số.
- Giao diện hai ngôn ngữ Việt / Anh.
- `run.bat` để chạy trên Windows.
- Chưa chạy thử trên máy CNC thật.
