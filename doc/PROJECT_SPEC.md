# ĐẶC TẢ ỨNG DỤNG PHÂN TÍCH KẾT QUẢ HỌC TẬP SINH VIÊN (DESKTOP APP)

## PHẦN A. YÊU CẦU CHUNG

### A.1. Vai trò và cách làm việc

- Bạn là một chuyên gia đảm nhiệm đồng thời 3 vai trò: Senior UX Designer,
  Senior UI Designer và Senior Developer.
- Hãy xây dựng ứng dụng theo từng giai đoạn:
  - (1) Khởi tạo dự án và tạo cấu trúc thư mục
  - (2) Xây dựng cơ sở dữ liệu, Kiểm tra, Kết nối ứng dụng Python với PostgreSQL trên Supabase, tài khoản.
  - (3) Năm học / kỳ / môn 
  - (4) Tab 1: nhập tay + tính điểm + nút Lưu
  - (5) Import
  - (6) Tab 2: phân tích
  - (7) Tab 3: biểu đồ
  - (8) Tìm kiếm + xuất Excel/PDF
- Làm xong mỗi giai đoạn thì dừng lại cho tôi kiểm tra rồi mới làm tiếp.

### A.2. Đề tài

- Ứng dụng phân tích kết quả học tập sinh viên (desktop app).

### A.3. Người dùng cuối

- Giảng viên bộ môn. Mỗi giảng viên chỉ truy cập dữ liệu của mình.

### A.4. Định hướng

- Không chỉ là phần mềm quản lý điểm mà phải nhấn mạnh khả năng phân tích
  dữ liệu và trực quan hóa kết quả học tập, vì đây là phần thể hiện rõ nhất
  việc dùng Pandas, NumPy và Matplotlib.

### A.5. Công nghệ bắt buộc

- Máy tôi đang có Python 3.12.10.
- Python, giao diện desktop bằng PyQt6 tích hợp thư viện
  PyQt6-Fluent-Widgets để làm giao diện đồ họa (GUI) cho ứng dụng.
- NumPy và Pandas cho xử lý, thống kê, phân tích dữ liệu.
- Matplotlib cho biểu đồ.
- Kết nối cơ sở dữ liệu PostgreSQL trên Supabase.
- Kết nối thẳng PostgreSQL: app tự lấy tài khoản/mật khẩu đối chiếu với
  bảng `users` tự tạo, rồi code tự lọc xem dữ liệu nào thuộc về giảng viên nào.

### A.6. Nguồn dữ liệu đầu vào

1. Import file CSV/Excel (nguồn chính), có kiểm tra dữ liệu (thiếu cột,
   điểm ngoài thang, trùng MSSV, ...) và báo lỗi chi tiết vì sao lỗi.
   Ví dụ: "Dòng 14, cột Giữa kỳ: Giá trị 11.5 vượt quá thang điểm 10".
2. Nhập tay.

### A.7. Luồng tổng thể

Năm học → Học kỳ → Môn trong từng kỳ → Sinh viên và điểm trong từng môn
  → Phân tích và Biểu đồ trong từng môn (dựa trên dữ liệu sinh viên và
  điểm của môn đó)

## PHẦN B. TÀI KHOẢN VÀ PHÂN QUYỀN

### 1. Đăng ký tài khoản giảng viên

- Tạo tài khoản mới.
- Thông tin gồm: Họ tên, email, tên đăng nhập, mật khẩu.
- Kiểm tra tên đăng nhập không bị trùng.
- Mật khẩu phải được hash trước khi lưu vào cơ sở dữ liệu.

### 2. Đăng nhập

- Đăng nhập bằng tên đăng nhập và mật khẩu.
- Đối chiếu thông tin với bảng users trên PostgreSQL.
- Kiểm tra tài khoản có hợp lệ hay không.

### 3. Đăng xuất

- Kết thúc phiên làm việc hiện tại.
- Xóa thông tin phiên đăng nhập khỏi ứng dụng.

### 4. Quản lý thông tin cá nhân

- Xem và chỉnh sửa họ tên, email, thông tin giảng viên.
- Thay đổi mật khẩu.

### 5. Phân quyền và cách ly dữ liệu giảng viên

- Mỗi giảng viên chỉ được xem, thêm, sửa, xóa dữ liệu do mình quản lý.
- Không được truy cập dữ liệu của giảng viên khác.

## PHẦN C. NĂM HỌC, HỌC KỲ, MÔN HỌC

### 6. Quản lý năm học

- Thêm, sửa, xóa năm học. Ví dụ: 2025–2026, 2026–2027, 2027–2028.
- Định dạng YYYY–YYYY, năm kết thúc = năm bắt đầu + 1.
- Không trùng năm học trong cùng một GV.
- Xem danh sách các năm học đã tạo.
- Xóa năm học phải xác nhận, và xóa dây chuyền toàn bộ kỳ, môn, sinh viên
  và điểm thuộc năm đó.

### 7. Quản lý học kỳ

- Mỗi năm học tự động sinh sẵn 2 học kỳ: Học kỳ 1 và Học kỳ 2.
- Cập nhật danh sách theo học kỳ đang chọn: Khi nhấn vào học kỳ nào môn học tự động tải đúng danh sách môn học của năm học và học kỳ tương ứng.

### 8. Quản lý môn học

- Thêm môn học vào từng học kỳ.
- Thông tin môn học:
    - Tên môn học.
    - Mã môn học (không trùng nhau trong cùng 1 kỳ, tính theo từng GV).
    - Số tín chỉ.
    - Năm học.
    - Học kỳ.
- Chỉnh sửa và xóa môn học.
- Xóa phải xác nhận và xóa dây chuyền: xóa môn thì xóa luôn danh sách SV
  và điểm của môn.

## PHẦN D. CẤU TRÚC TRANG MÔN HỌC VÀ NÚT LƯU

### D.1. Sau khi thêm môn học, trong mỗi môn có 3 tab:

- Tab 1: Danh sách sinh viên, Bảng điểm, Nhập liệu
- Tab 2: Phân tích số liệu chi tiết
- Tab 3: Biểu đồ trực quan (Matplotlib)

### D.2. Nút Lưu (trong tab 1) để ghi dữ liệu vào CSDL

- Nút Lưu bị khóa khi: tổng trọng số khác 100%, hoặc có ô điểm không hợp lệ
  (ngoài 0–10, không phải số).
- Còn SV thiếu điểm vẫn được Lưu bình thường, để GV không mất dữ liệu đã
  nhập (ví dụ đã có điểm giữa kỳ, chưa có điểm cuối kỳ).
- Nếu có thay đổi chưa lưu mà GV rời khỏi môn, đóng app hoặc đăng xuất thì
  hỏi: Lưu / Không lưu / Hủy.

### D.3. Tab 2 và tab 3 chỉ đọc dữ liệu đã lưu trong CSDL

- Chưa lưu lần nào thì hiện "Chưa có dữ liệu, hãy lưu bảng điểm".
- Dữ liệu đã lưu nhưng còn SV thiếu điểm thì hiện
  "Còn 3 sinh viên chưa đủ điểm, chưa thể phân tích", kèm danh sách SV đó
  và cột còn thiếu.
- Chỉ khi tất cả SV đều đủ điểm thì tab 2 và tab 3 mới phân tích và vẽ
  biểu đồ.

## PHẦN E. TAB 1 – DANH SÁCH SINH VIÊN, BẢNG ĐIỂM, NHẬP LIỆU

### 9. Thêm, sửa, xóa sinh viên thủ công trong từng môn

- Thông tin sinh viên: MSSV, Họ tên.
- MSSV gồm 2 chữ số + 2 chữ cái in hoa + 3 chữ số, ví dụ 23NS083
  (regex: ^\d{2}[A-Z]{2}\d{3}$).
- Khi nhập, tự chuyển chữ thường thành in hoa và bỏ khoảng trắng thừa
  (23ns083 → 23NS083).
- Trong một môn, MSSV không được trùng.
- Danh sách sinh viên thuộc riêng từng giảng viên: cùng một MSSV xuất hiện
  ở các môn khác nhau của cùng một GV thì là cùng một sinh viên.
- Họ tên không được để trống.
- Khi thêm SV có MSSV đã tồn tại ở môn khác của GV thì tự điền họ tên đã
  lưu, không cho nhập tên khác.

### 10. Cấu hình các cột điểm theo từng môn học

- Cho phép giảng viên đặt trọng số cho từng cột: Chuyên cần, Bài tập,
  Giữa kỳ, Cuối kỳ; nhận số nguyên từ 0 đến 100%.
- Kiểm tra tổng = 100% ngay khi nhập (ví dụ hiện "Tổng: 90%, còn thiếu 10%").
  Tổng sai thì khóa nút Lưu.
- Ví dụ: Chuyên cần 10%, Bài tập 20%, Giữa kỳ 20%, Cuối kỳ 50%.
- Khi môn đã có ít nhất 1 điểm được lưu trong CSDL thì khóa ô trọng số không cho đổi nữa.

### 11. Bật/tắt thành phần điểm

- Cho phép đặt trọng số 0% đối với thành phần không sử dụng.
- Cột có trọng số 0% tự động ẩn hoặc vô hiệu hóa trên giao diện nhập điểm.
- Không đưa cột đó vào công thức tính điểm.
- Tổng trọng số các cột đang hoạt động phải bằng đúng 100%.

### 12. Quy tắc nhập điểm thành phần (CC, BT, GK, CK)

- Thang điểm 0–10.
- Chấp nhận cả dấu chấm và dấu phẩy thập phân (8.5 và 8,5 như nhau).
  Giao diện hiển thị bằng dấu phẩy (8,5).
- Nếu nhập quá 1 chữ số thập phân thì tự làm tròn half-up về 1 chữ số
  (7,25 → 7,3)
- Khi import, trường hợp này không tính là lỗi, chỉ là cảnh báo (ô tô vàng).
- Ô điểm trống = NULL, không tự hiểu là 0. SV vắng thi thì GV nhập 0.
- Lưu điểm trong CSDL bằng kiểu NUMERIC(3,1), không dùng float.

### 13. Tính điểm tổng kết

**Công thức:**

```text
Tổng kết = Làm tròn half-up đến 1 chữ số thập phân của
(CC × %CC + BT × %BT + GK × %GK + CK × %CK)
```

- Chỉ tính các cột có trọng số > 0%.
- Sau khi làm tròn mới quy đổi sang điểm chữ, hệ 4 và trạng thái.
- Không lưu điểm tổng kết vào CSDL; luôn tính lại từ điểm thành phần và
  trọng số hiện tại.

**Bảng quy đổi (xét trên điểm tổng kết đã làm tròn):**

| Điểm tổng kết | Điểm chữ | Hệ 4 | Kết quả |
|---|:---:|---:|---|
| 8,5 – 10,0 | A | 4 | Đạt |
| 7,0 – 8,4 | B | 3 | Đạt |
| 5,5 – 6,9 | C | 2 | Đạt |
| 4,0 – 5,4 | D | 1 | Đạt |
| 0,0 – 3,9 | F | 0 | Không đạt |

- Các cột kết quả chỉ đọc, tự tính theo chuỗi:
  Tổng kết (hệ 10) → Điểm chữ → Hệ 4 → Đạt/Không đạt.
- Nếu còn thiếu điểm ở cột đang kích hoạt thì hiện "Chưa đủ điểm" và
  không tính.
- Mỗi điểm chữ A, B, C, D, F có màu sắc để phân biệt. 

| Màu sắc | Điểm chữ |
|---|:---:|
| Xanh lá cây | A |
| Xanh dương đậm | B |
| xám | C | 
| Vàng | D | 
| Đỏ | F | 
**Yêu cầu khi viết code:**
- Phải dùng decimal.Decimal với ROUND_HALF_UP để tính và làm tròn.
- Không dùng hàm round() của Python, vì nó làm tròn sai:
  round(8.45, 1) ra 8.4 thay vì 8.5.
- Tạo Decimal từ chuỗi, ví dụ Decimal("8.45"), không tạo từ số thực
  Decimal(8.45).

**ví dụ  (trọng số CC 10%, BT 20%, GK 20%, CK 50%):**

| CC, BT, GK, CK | Kết quả |
|---|---|
| CC=8, BT=7, GK=6,5, CK=7,2 | 7,10 → 7,1 → B → 3 → Đạt |
| CC=9, BT=8, GK=7,5, CK=8,7 | 8,35 → 8,4 → B → 3 → Đạt |
| CC=10, BT=9, GK=8, CK=8,1 | 8,45 → 8,5 → A → 4 → Đạt |
| CC=5, BT=4, GK=3, CK=3,8 | 3,80 → 3,8 → F → 0 → Không đạt |
| CC=8, BT=7, GK=6,5, CK=(trống) | Chưa đủ điểm |

### 14. Nhập điểm thủ công

- Nhập điểm từng sinh viên theo từng thành phần.

### 15. Nhập sinh viên và điểm tự động (import)

#### 15.1. Phạm vi

- Chọn file .csv/.xlsx.
- Import chỉ dùng để thêm sinh viên mới vào môn, kèm điểm các cột
  thành phần.
- Cột bắt buộc: MSSV, Họ tên. Các cột điểm có thể có hoặc không; ô điểm
  trống được hiểu là chưa có điểm (NULL).
- Điểm còn thiếu sau khi import (ví dụ điểm cuối kỳ) thì GV nhập tay.

#### 15.2. Ánh xạ cột

- Tự nhận diện tiêu đề, có thể chỉnh tay.

#### 15.3. Kiểm tra dữ liệu

- Thiếu cột bắt buộc.
- MSSV trống hoặc sai định dạng.
- Trùng MSSV trong file, hoặc trùng với SV đã có trong môn.
- Điểm không phải số, hoặc ngoài khoảng 0–10.
- Có điểm ở cột đang đặt trọng số 0%.
- Dòng trống hoàn toàn thì bỏ qua (không tính là lỗi).
- File không đọc được do lỗi encoding (chỉ hỗ trợ UTF-8).
- MSSV đã có ở môn khác của GV nhưng họ tên trong file khác với họ tên
  đã lưu.

#### 15.4. Báo lỗi

- Báo lỗi chi tiết dạng bảng: Dòng | Cột | Giá trị | Lý do.
  Ví dụ: "Dòng 14, cột Giữa kỳ: Giá trị 11.5 vượt quá thang điểm 10".
- Ô lỗi tô đỏ trong bản xem trước.

#### 15.5. Xem trước

- Sau khi chọn file, hiện cửa sổ xem trước gồm 2 phần: bảng dữ liệu
  (ô lỗi tô đỏ) và bảng danh sách lỗi.
- Nếu file có bất kỳ lỗi nào thì khóa nút Nhập; GV phải sửa file rồi chọn
  lại (bỏ cả file).
- Nếu không có lỗi, bấm Nhập thì dữ liệu được đổ vào bảng ở tab 1
  (chưa ghi vào CSDL). GV kiểm tra lại rồi bấm Lưu mới ghi vào CSDL.

## PHẦN F. TÌM KIẾM VÀ XUẤT DỮ LIỆU

### 16. Tìm kiếm và lọc dữ liệu

- Là trang riêng trên thanh điều hướng bên trái.
- Lọc theo năm học.
- Lọc theo học kỳ.
- Lọc theo môn học.
- Tìm kiếm theo MSSV và tên sinh viên.
- Kết quả hiện dạng bảng: MSSV, Họ tên, Môn, Kỳ, Tổng kết, Trạng thái.
- Bấm vào một dòng thì mở môn đó.

### 17. Xuất dữ liệu

#### 17.1. Xuất bảng điểm từng môn ra Excel

- Phần đầu ghi: năm học, kỳ, mã môn, tên môn, tín chỉ, GV, trọng số.
- Bảng điểm đầy đủ các cột.
- Định dạng: tiêu đề in đậm, kẻ khung, tô màu SV không đạt.
- Bảng điểm vẫn xuất được khi còn SV thiếu điểm.
- SV chưa đủ điểm ghi "Chưa đủ điểm" ở cột Tổng kết và không tô màu như
  SV không đạt.

#### 17.2. Xuất báo cáo PDF

- Xuất báo cáo phân tích số liệu chi tiết và toàn bộ biểu đồ từng môn
  ra PDF. Dữ liệu này lấy ở Tab 2 và Tab 3
- Chỉ thực hiện được khi tất cả SV đã đủ điểm và đã nhấn nút lưu vì khi nhấn thì bên Tab 2 và Tab 3 mới có dữ liệu


## PHẦN G. TAB 2 – PHÂN TÍCH SỐ LIỆU CHI TIẾT

### G.0. Quy ước tính toán

- Phương sai và độ lệch chuẩn tính theo tổng thể (ddof = 0).
- Khoảng điểm: [a, b), riêng khoảng cuối là [9, 10].
- Mức độ tập trung: hiển thị hệ số biến thiên CV = σ / TB, IQR = Q3 − Q1,
  và % SV nằm trong [TB − σ, TB + σ].
  Kết luận: CV < 15% là tập trung cao, 15–30% là trung bình, > 30% là phân tán.
- Xếp hạng: đồng điểm thì cùng hạng, kiểu 1, 2, 2, 4. Nếu đồng điểm ở vị trí
  thứ 10 thì lấy hết các SV đồng điểm đó.
- Điểm bất thường: dùng z-score của điểm tổng kết; z ≤ −2 là thấp bất
  thường, z ≥ 2 là cao bất thường. Chỉ phân tích khi lớp có ≥ 10 SV đủ điểm.
- Chênh lệch lớn: chênh lệch giữa thành phần cao nhất và thấp nhất
  (trong các cột đang kích hoạt) ≥ 4 điểm.

### G.1. Phân tích điểm tổng kết

- Sĩ số sinh viên.
- Điểm trung bình.
- Điểm trung vị.
- Điểm cao nhất.
- Điểm thấp nhất.
- Phương sai.
- Độ lệch chuẩn.

### G.2. Phân tích phân bố điểm

- Phân bố sinh viên theo khoảng điểm (số lượng và %).
- Số lượng sinh viên đạt điểm cao, ≥ 8,5 (số lượng và %).
- Số lượng sinh viên có điểm thấp, dưới 5,5 (số lượng và %).
- Xác định mức độ tập trung của điểm số.

### G.3. Phân tích kết quả theo điểm chữ

- Số lượng sinh viên đạt A, B, C, D, F.
- Tỷ lệ phần trăm từng loại điểm.

### G.4. Phân tích tỷ lệ đạt và không đạt

- Số sinh viên đạt.
- Số sinh viên không đạt.
- Tỷ lệ đạt.
- Tỷ lệ không đạt.

### G.5. Phân tích kết quả theo từng thành phần điểm

- Điểm trung bình chuyên cần.
- Điểm trung bình bài tập.
- Điểm trung bình giữa kỳ.
- Điểm trung bình cuối kỳ.
- Xác định thành phần điểm có kết quả thấp nhất.
- Xác định thành phần điểm có kết quả cao nhất.

### G.6. Phân tích và xếp hạng sinh viên

- Xếp hạng sinh viên theo điểm tổng kết.
- Xác định Top 10 sinh viên có điểm cao nhất.
- Xác định Top 10 sinh viên có điểm thấp nhất.

### G.7. Phân tích sinh viên có điểm bất thường

- Phát hiện sinh viên có điểm thấp bất thường.
- Phát hiện sinh viên có điểm cao bất thường.
- Phát hiện các trường hợp điểm chênh lệch lớn giữa các thành phần.

### G.8. So sánh kết quả cùng một môn học qua các học kỳ

- Cho phép giảng viên lựa chọn một môn học ở học kỳ hiện tại và lập bảng
  so sánh kết quả với lần giảng dạy môn này trước đó.
- Hệ thống tự động tìm học kỳ gần nhất trước học kỳ hiện tại mà môn học đó
  được giảng dạy.
- "Cùng một môn" là môn có cùng mã môn của cùng GV.
- Chỉ lấy các kỳ mà tất cả SV của môn đều đã đủ điểm; kỳ còn SV thiếu điểm
  thì bỏ qua.
- Nếu không có thì thông báo không có dữ liệu để so sánh.
- Các tiêu chí so sánh: Tổng số sinh viên, Điểm trung bình, Điểm trung vị,
  Điểm cao nhất, Điểm thấp nhất, Tỷ lệ đạt, Tỷ lệ không đạt,
  Số sinh viên đạt A, Số sinh viên đạt F.
- Kèm xác định mức tăng hoặc giảm của từng chỉ số:
  Mức tăng/giảm = giá trị kỳ hiện tại − giá trị kỳ trước; với tỷ lệ thì
  tính theo điểm phần trăm (ví dụ 80% → 85% là tăng 5 %).

## PHẦN H. TAB 3 – BIỂU ĐỒ TRỰC QUAN (MATPLOTLIB)

### H.0. Bố cục

- Khu vực Biểu đồ được thiết kế theo dạng lưới 2 cột kết hợp thanh cuộn dọc
  mượt mà.
- Trên mỗi hàng ngang bố trí 2 khung biểu đồ độc lập đặt cạnh nhau, đảm bảo
  kích thước đủ rộng để hiển thị sắc nét từng con số, nhãn trục mà không bị
  rối mắt hay lãng phí không gian màn hình.
- Giảng viên chỉ cần lăn chuột từ trên xuống dưới là có thể theo dõi và đối
  chiếu trọn vẹn toàn bộ biểu đồ của môn học trong một không gian thống nhất.
- Ở góc trên cùng bên phải của mỗi khung biểu đồ có một nút nhỏ hình kính
  lúp. Bấm vào thì biểu đồ đó mở bung ra thành một cửa sổ lớn phủ gần trọn
  màn hình để nhìn thật rõ từng con số, nhãn tên hay các điểm dữ liệu nằm
  sát nhau.

### H.1. Nhóm 1 – Biểu đồ thống kê kết quả học tập

#### 1. Biểu đồ phân bố điểm tổng kết (Histogram)

- Tiêu đề: Biểu đồ phân bố điểm tổng kết
- Trục X: khoảng điểm từ 0 đến 10, chia thành các khoảng 0–1, 1–2, 2–3,
  3–4, 4–5, 5–6, 6–7, 7–8, 8–9, 9–10.
- Trục Y: số lượng sinh viên.

#### 2. Biểu đồ số lượng sinh viên theo điểm chữ (biểu đồ cột)

- Tiêu đề: Biểu đồ số lượng sinh viên theo điểm chữ
- Trục X: A, B, C, D, F.
- Trục Y: số lượng sinh viên.

#### 3. Biểu đồ tỷ lệ đạt và không đạt (Pie Chart – biểu đồ tròn)

- Tiêu đề: Biểu đồ tỷ lệ đạt và không đạt

#### 4. Biểu đồ tương quan giữa điểm giữa kỳ và điểm cuối kỳ (Scatter Plot – biểu đồ phân tán)

- Tiêu đề: Biểu đồ tương quan giữa điểm giữa kì và điểm cuối kì
- Trục X: điểm giữa kỳ.
- Trục Y: điểm cuối kỳ.

### H.2. Nhóm 2 – Biểu đồ phân tích và so sánh

**Quy tắc chung cho cả 8 biểu đồ nhóm này:**
- So sánh trong cùng 1 môn giữa kỳ hiện tại với các kỳ gần nhất có môn đó,
  tối đa là 5.
- "Tối đa 5" nghĩa là 5 kỳ tính cả kỳ hiện tại.
- "Cùng một môn" là môn có cùng mã môn của cùng GV, chỉ lấy các kỳ mà tất cả SV đã đủ điểm.
- Nếu ngoài kỳ hiện tại không có kỳ nào có môn đó thì chỉ hiển thị kỳ
  hiện tại.
- Nếu chỉ có 1 kỳ, biểu đồ hiện chú thích
  "Cần ít nhất 2 kỳ để thấy xu hướng".

#### 1. Biểu đồ so sánh điểm tổng kết trung bình và điểm trung vị (Grouped Bar Chart – biểu đồ cột nhóm)

- Tiêu đề: Biểu đồ so sánh điểm tổng kết trung bình và điểm trung vị
  qua các kỳ
- Trục X: các kỳ.
- Trục Y: điểm 0–10.

#### 2. Biểu đồ so sánh tỷ lệ đạt và không đạt (100% Stacked Column Chart – biểu đồ cột chồng 100%)

- Tiêu đề: Biểu đồ so sánh tỷ lệ đạt và không đạt qua các kỳ
- Trục X: các kỳ.
- Trục Y: tỷ lệ 0–100%.

#### 3. Biểu đồ so sánh cơ cấu điểm chữ (100% Stacked Column Chart – biểu đồ cột chồng 100%)

- Tiêu đề: Biểu đồ So sánh cơ cấu điểm chữ qua các kỳ
- Trục X: các kỳ.
- Trục Y: tỷ lệ 0–100%.

#### 4. Biểu đồ so sánh điểm trung bình các cột điểm thành phần (Grouped Bar Chart – biểu đồ cột nhóm)

- Tiêu đề: Biểu đồ so sánh điểm trung bình các cột điểm thành phần
  qua các kỳ
- Trục X: các kỳ.
- Trục Y: điểm 0–10.

#### 5. Biểu đồ xu hướng tỷ lệ đạt (%) (biểu đồ đường)

- Tiêu đề: Biểu đồ Xu hướng tỷ lệ đạt (%) qua các kỳ
- Trục X: các kỳ.
- Trục Y: 0–100%.
- Thêm đường ngang nét đứt là tỷ lệ đạt trung bình của các kỳ để làm
  mốc so sánh.

#### 6. Biểu đồ xu hướng điểm trung bình từng cột thành phần (biểu đồ đường)

- Tiêu đề: Biểu đồ Xu hướng điểm Trung Bình từng cột thành phần
  qua các kỳ
- Trục X: các kỳ.
- Trục Y: điểm.
- Mỗi cột thành phần (CC, BT, GK, CK) là một đường.

#### 7. Biểu đồ xu hướng điểm trung bình tổng kết (biểu đồ đường)

- Tiêu đề: Biểu đồ Xu hướng điểm Trung Bình tổng kết qua các kỳ
- Trục X: các kỳ.
- Trục Y: điểm 0–10.
- Vẽ 2 đường: điểm trung bình và điểm trung vị.

#### 8. Biểu đồ xu hướng sĩ số và tỷ lệ đạt (biểu đồ cột kết hợp đường)

- Tiêu đề: Biểu đồ Xu hướng sĩ số và tỷ lệ đạt qua các kỳ
- Sĩ số: cột. Tỷ lệ đạt: đường.
- Trục X: các kỳ.
- Trục Y trái: số SV (cột).
- Trục Y phải: tỷ lệ đạt 0–100% (đường).
