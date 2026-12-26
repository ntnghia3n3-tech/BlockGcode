# Việc chờ cải thiện

Chủ dự án muốn gom đủ nhiều rồi sửa một thể. Chưa làm khi chưa được yêu cầu.
Mục mới ghi tiếp vào cuối. Mục đã xong thì xoá và cập nhật README.md, CLAUDE.md.

## Ghi ngày 2026-12-26

1. **Hình minh hoạ Box, Tube, Points quá nhỏ.** Hình Thread cỡ hiện tại là ổn.
2. **Thêm lựa chọn cách đi dao.**
   - Ăn sâu: chạy xoắn ốc xuống (helix), hoặc nhấn thẳng xuống.
   - Chạy ngang trong mặt XY: thẳng (Box, Points, From File), cong (Tube, Thread), helix (Box, Tube).
     "Helix" ở đây là **trochoidal** (vòng tròn nhỏ tiến dần), đã xác nhận với chủ dự án.
3. **Hiển thị 3D vẽ thêm đường biên của khối bị cắt**, tính cả góc lượn do dao tròn.
4. **Hai ngôn ngữ giao diện, Việt hoặc Anh**, thống nhất trên toàn bộ GUI (kể cả cửa sổ 3D và Log).
5. **Mỗi tham số có chú giải** hiện ra khi để chuột lâu trên đó.
6. **File batch (`.bat`) để chạy chương trình** trên Windows.

## Lưu ý kỹ thuật

- Mục 2: nhấn thẳng cần dao cắt được ở đáy (center cutting).
- Mục 3: biên = vùng quét của hình tròn bán kính T/2 dọc đường tâm dao. Góc trong của hốc có bán kính T/2.
- Mục 4: tiếng Việt nên có dấu trong GUI. Chú thích trong G-code vẫn phải là ASCII.
- Mục 2, trochoidal: cần thêm hai tham số là bán kính vòng và bước tiến mỗi vòng.
