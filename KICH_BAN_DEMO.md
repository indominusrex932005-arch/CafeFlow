# Kịch bản một laptop

1. Chạy DEMO_MOT_LAPTOP.cmd. Dữ liệu demo lưu riêng, tự giữ qua lần mở sau.
2. Vào Theo dõi ca, bấm Nạp 6 hóa đơn demo. Có hóa đơn nhiều món, hai hình thức giao và một món có ghi chú khác.
3. Vào Thu ngân, chọn một hóa đơn và giải thích danh sách món, giá trị và mục tiêu giao. Nhập thêm khách mới, thêm hai món rồi Nhận đơn.
4. Vào Quầy pha chế. Giải thích đề xuất, giới hạn mẻ và ghi chú. Chọn SJF nếu muốn minh họa chọn dòng món ngắn; chọn Priority + Aging để giải thích ưu tiên và chờ lâu. Bấm Áp dụng cấu hình.
5. Bấm Xem món / ghi chú, đọc các mã hóa đơn trong lượt. Bấm Bắt đầu ở quầy 1.
6. Chuyển sang Thu ngân nhận thêm một hóa đơn. Quay lại Quầy pha chế: lượt đang pha giữ nguyên; lịch của phần còn chờ được cập nhật.
7. Nếu muốn minh họa hai nhân viên, chọn Quầy = 2 rồi Áp dụng cấu hình. Bắt đầu quầy 2; kiểm tra hai quầy nhận các dòng khác nhau.
8. Khi trình diễn nhanh, bấm Xong lượt và xác nhận sớm. Nói rõ đây là thao tác giả lập nhân viên hoàn thành sớm để đi hết luồng; số liệu thời gian của lượt demo không phải số đo tại quán.
9. Với hóa đơn nhiều món, hoàn thành thêm lượt còn thiếu. Tại Thu ngân, chọn đúng hóa đơn Sẵn sàng giao và bấm Đã giao khách. Không thể giao khi còn thiếu món.
10. Vào Theo dõi ca, cho xem thời điểm thao tác và giá trị đã giao. Xuất nhật ký CSV/JSON. Tạm hết một món, quay về Thu ngân để thấy món đó không được nhận mới, sau đó mở bán lại.

Một quầy là một khả năng xử lý độc lập. Thêm quầy không tự thêm người ngoài đời; không sử dụng kết quả để hứa mức giảm chờ ở quán chưa được đo. Mục tiêu demo là chứng minh luồng tương tác và giữ đúng trạng thái.

## Phần thực nghiệm giữ nguyên

Vào Đơn hàng (nhóm thực nghiệm) để tạo 300, 600 hoặc 800 đơn bằng seed. Chạy Thực nghiệm và xem Biểu đồ so sánh. Đây là tập dữ liệu riêng, không phải danh sách hóa đơn đang phục vụ. Nút Ví dụ 5 đơn chỉ thay đầu vào mô phỏng.

## Các thao tác nên phát triển tiếp

- Đổi/hủy món sau khi đã pha, kèm lý do và người phê duyệt; cần quy tắc xử lý hao hụt và hoàn tiền.
- Theo dõi máy pha, máy xay và từng công đoạn thay vì giả định quầy độc lập.
- Định lượng tồn kho, trừ nguyên liệu khi sản xuất, cảnh báo thiếu hàng.
- Thanh toán, giao từng phần, thông báo lấy đồ; cần quy trình vận hành cụ thể.
- Đo thời gian thực theo món và cấu hình để hiệu chỉnh ước tính; luôn giữ ghi chú nguyên liệu và dị ứng.
- Hai máy qua mạng nội bộ và phân quyền thu ngân/quản lý; cần máy chủ, cơ chế đồng bộ và sao lưu.
