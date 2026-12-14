# CafeFlow 2.0

Bản dùng một laptop cho thu ngân và pha chế, bổ sung vào phần mềm thực nghiệm CafeFlow. Có ba màn hình vận hành mới: **Thu ngân**, **Quầy pha chế**, **Theo dõi ca**. Tám màn hình mô phỏng cũ vẫn hoạt động với bộ đơn riêng.

## Mở ứng dụng

- Tải ZIP từ [GitHub Releases](https://github.com/indominusrex932005-arch/CafeFlow/releases/tag/v2.0.0), giải nén rồi mở `CafeFlow_2_0.exe`. Bản đóng gói không cần cài Python.
- Chạy `DEMO_MOT_LAPTOP.cmd` để sử dụng thư mục dữ liệu demo riêng bên cạnh ứng dụng. Lần đầu vào **Theo dõi ca → Nạp 6 hóa đơn demo**.
- Mã nguồn: mở cả thư mục này bằng VS Code; chạy `python main.py` bằng Python 3.10+ có Tkinter. Bản đóng gói được kiểm tra với Python 3.14/Tk 9 trên Windows 64-bit.

Mặc định dữ liệu mới lưu ở `%LOCALAPPDATA%/CafeFlowOperations2/cafeflow.db`. Bản này không ghi vào dữ liệu cũ `%LOCALAPPDATA%/CafeFlowWeek6`. Có thể chỉ định `--data-dir` để chọn bộ dữ liệu khác.

## Luồng nhận và giao đơn

1. **Thu ngân**: nhập khách/bàn, tại bàn hoặc mang đi, ưu tiên 1–10 (1 cao nhất), thời gian mục tiêu và ghi chú chung.
2. Chọn từng món, số ly, ghi chú như ít đá/ít đường; bấm **+ Thêm món**. Một hóa đơn có thể gồm nhiều món khác nhau. Bấm **Nhận đơn** sau khi thêm đủ món.
3. **Quầy pha chế**: xem đề xuất và hàng đợi. Chọn 1–4 quầy độc lập, chính sách FCFS/SJF/Priority + Aging, bật/tắt gộp và bấm **Áp dụng cấu hình**.
4. Nhân viên bấm **Bắt đầu** ở quầy đang rảnh. Lượt đã bắt đầu được giữ nguyên khi có đơn mới; các món còn chờ được dự kiến lại.
5. Bấm **Xem món / ghi chú** để đọc đầy đủ thành phần và ghi chú của lượt. Nhấp đúp dòng đang chờ cũng xem được thông tin đầy đủ.
6. Khi thật sự pha xong, bấm **Xong lượt**. Nếu sớm hơn dự kiến, chương trình yêu cầu xác nhận. Đồng hồ không tự làm xong món.
7. Hóa đơn chỉ chuyển **Sẵn sàng giao** khi mọi món đã xong. Thu ngân chọn hóa đơn và bấm **Đã giao khách**.
8. **Theo dõi ca**: xem thống kê hôm nay, nhật ký thao tác; xuất CSV/JSON hoặc sao lưu SQLite.

Trạng thái: **Chờ pha → Đang pha → Sẵn sàng giao → Đã giao**. Hóa đơn có món xong và món còn chờ vẫn hiển thị Đang pha để tránh giao thiếu. Tất cả trạng thái và thời điểm thực được lưu, kể cả khi đóng rồi mở ứng dụng.

## Các thao tác tại quán đã bổ sung

- Sửa món, số lượng, ưu tiên, ghi chú của hóa đơn **chưa bắt đầu pha**. Bấm Sửa đơn chờ, bỏ/thêm món trong giỏ, rồi Lưu sửa.
- Hủy hóa đơn chưa pha, bắt buộc nhập lý do. Giữ lịch sử thay vì xóa bản ghi.
- Đánh dấu **Tạm hết món / Mở bán lại**. Món hết không nhận vào hóa đơn mới; những món đã nhận trước đó vẫn được giữ để xử lý.
- Cảnh báo trễ mục tiêu và quầy quá giờ dự kiến. Mục tiêu phục vụ và giờ dự kiến không phải cam kết tự động.
- Xuất phiếu nhận đơn HTML; mở bằng trình duyệt và Ctrl+P để in. Phiếu không xác nhận thanh toán.
- Lưu thời điểm nhận, bắt đầu pha, hoàn thành, giao; nhật ký chỉnh sửa/hủy/cấu hình.
- Sao lưu cơ sở dữ liệu ngay trong ứng dụng bằng SQLite backup, không cần chép file đang mở bằng tay.

## Thuật toán và Batching

- FCFS chọn dòng món của hóa đơn đến trước.
- SJF chọn dòng món có tổng thời gian pha riêng ngắn nhất trong hàng đợi.
- Priority xét `max(1, priority - floor(thời gian đã chờ / chu kỳ Aging))`; hòa thì theo thời điểm nhận và thứ tự dòng.
- Chỉ nhận việc ở quầy rảnh; không ngắt lượt đang pha. Nhiều quầy dùng chung hàng đợi; khi một quầy nhận, các dòng đó được lấy ra để tránh pha trùng.
- Các thẻ quầy rảnh hiển thị **đề xuất chung** trước khi nhận việc. Bấm Bắt đầu sẽ lấy đề xuất mới nhất. Không có việc được giao chỉ vì đang hiển thị trên thẻ.
- Trong luồng vận hành, gộp có thể dùng với cả ba chính sách. Chỉ gộp nếu cùng mã đồ uống, thời gian mỗi ly, ghi chú món và ghi chú hóa đơn. Điều này tránh gộp món ít đường với không đường hoặc ghi chú khác.
- Giới hạn đồng thời số dòng và tổng số ly trong lượt. Mỗi dòng nhận tối đa số ly/mẻ đã cấu hình; số lượng lớn hơn cần tách dòng khi nhập.
- Thời gian mẻ ước tính: `ceil(D × (1 + (N−1) × k))`. Mặc định `k=0.75`, tối đa 4 dòng và 8 ly. Đây là giả định cần hiệu chỉnh bằng số liệu đo thực tế; đặt `k=1` nếu chưa muốn giả định tiết kiệm thời gian.
- Lịch dự kiến giữ cố định lượt đang pha, sắp các dòng còn chờ lên quầy rảnh sớm nhất. Khi lượt thực tế quá dự kiến, các ETA sau đó có thể sai; chương trình cảnh báo và chờ nhân viên xác nhận.

Các cấu hình của **luồng vận hành** và **luồng thực nghiệm** tách riêng. Trong thực nghiệm cũ, Aging/Batching vẫn chỉ áp dụng Priority để giữ khả năng đối chiếu các bộ kết quả trước đây. SJF tối ưu cách chọn dòng ngắn theo mô hình, chưa phải bộ tối ưu toàn cục cho hóa đơn nhiều món và nhiều nguồn lực.

## Trình diễn trong 5–8 phút

Xem `KICH_BAN_DEMO.md`. Có thể dùng Nạp 6 hóa đơn demo nhiều lần để thêm tải; thao tác này không xóa dữ liệu. Chọn dữ liệu demo riêng khi thử để tránh lẫn với dữ liệu sử dụng bình thường.

## Giới hạn hiện tại

Phiên bản một laptop, lưu cục bộ; không đồng bộ thu ngân và pha chế trên hai máy. Quầy là các nguồn lực độc lập: chưa phân rã công đoạn hay kiểm soát tranh chấp máy pha/nguyên liệu dùng chung. Chưa quản lý thanh toán, hoàn tiền, tồn kho định lượng hoặc phân quyền tài khoản. Giá trị đã giao là tổng giá menu của các hóa đơn đã giao, không phải doanh thu đã thu tiền.

Sửa/hủy cả hóa đơn chỉ thực hiện trước khi bắt đầu; sai sót hoặc yêu cầu đổi món sau khi pha cần nhân viên xử lý ngoài hệ thống ở bản này. Chưa có giao từng phần. Không khẳng định thuật toán luôn cho thời gian chờ thấp nhất hay thay thế việc đo hiệu quả tại quán.

## Kiểm thử và đóng gói

```powershell
python -m unittest discover -s tests -v
python -m PyInstaller --noconfirm --onefile --windowed --name CafeFlow_2_0 --distpath . main.py
```

`operations.py`: dữ liệu vận hành, chuyển trạng thái, điều phối và lịch dự kiến.
`operations_gui.py`: thu ngân, quầy pha chế và theo dõi ca.
Các module `models.py`, `storage.py`, `scheduling.py`, `experiments.py`, `visuals.py` giữ luồng thử nghiệm; `gui.py` tích hợp hai nhóm màn hình.
