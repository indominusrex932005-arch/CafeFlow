# Kiểm tra bản CafeFlow 2.0

- 63 ca kiểm thử tự động đạt, không bỏ qua ca nào, gồm 44 ca cũ và 19 ca vận hành/giao diện mới.
- Kiểm tra hóa đơn nhiều món: nhận → bắt đầu → hoàn thành từng lượt → sẵn sàng → giao; không cho giao khi thiếu món.
- Kiểm tra sửa/hủy trước khi pha; chặn thao tác không hợp lệ sau khi bắt đầu; giữ nhật ký.
- Kiểm tra gộp theo loại món và cả hai nhóm ghi chú, số ly, số dòng; không gộp món có ghi chú khác nhau.
- Kiểm tra bốn quầy, không giao trùng dòng; không thay đổi lượt đang pha khi có đơn mới; trạng thái được giữ qua lần mở lại.
- Kiểm tra 800 dòng món trên bốn quầy: lịch dự kiến đủ 800 dòng duy nhất và không chồng lượt trên cùng quầy. Lần đo tại máy phát triển tính phần lịch khoảng 0,077 giây; đây không phải cam kết hiệu năng cho mọi máy.
- Chạy lại chín tổ hợp bộ 300/600/800 đơn và ba thuật toán thử nghiệm: chờ trung bình, TAT và mốc kết thúc vẫn khớp dữ liệu đã bàn giao.
- Thử trực tiếp bản exe: nạp hóa đơn demo, bắt đầu mẻ, hoàn thành, giao hóa đơn đủ món; đóng/mở lại vẫn giữ dữ liệu. Kiểm tra trực quan ba màn hình mới và bản dựng cuối sau chỉnh hiển thị.
- Các kiểm thử GUI dùng Python 3.14.7/Tk 9 trên Windows 64-bit. Bản exe đã đóng gói các thành phần cần thiết.
- Mã nguồn và bộ dữ liệu của CafeFlow_Final cũ được giữ nguyên.

Chưa kiểm chứng tại quán hoặc trên hai máy. Chưa kiểm tra tranh chấp thiết bị chung, tồn kho hay thanh toán vì chưa có các nghiệp vụ đó. Thời gian thực trong bản demo sớm được xác nhận bằng nút để đi hết luồng; không coi đó là số đo năng suất pha chế tại quán.
