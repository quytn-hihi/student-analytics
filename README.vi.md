[English](README.md) | **Tiếng Việt**

# Phân tích kết quả học tập sinh viên

Ứng dụng desktop giúp giảng viên bộ môn quản lý bảng điểm và phân tích kết quả học tập của
từng môn: nhập điểm, tính điểm tổng kết, xem thống kê, vẽ biểu đồ và so sánh với các kỳ
trước. Mỗi giảng viên có tài khoản riêng và chỉ thấy dữ liệu của mình.

Yêu cầu chi tiết của đề tài nằm trong [doc/PROJECT_SPEC.md](doc/PROJECT_SPEC.md).

<p align="center">
  <img src="image_demo/course_gradebook_tab.png" alt="Tab Bảng điểm" width="900">
</p>

## Chức năng

- **Tài khoản**: đăng ký, đăng nhập, sửa thông tin cá nhân, đổi mật khẩu.
- **Năm học, học kỳ, môn học**: mỗi năm học tự có Học kỳ 1 và Học kỳ 2; thêm, sửa, xóa môn
  trong từng kỳ.
- **Bảng điểm**: nhập điểm ngay trong bảng hoặc nhập từ file Excel/CSV. Đặt trọng số cho
  Chuyên cần, Bài tập, Giữa kỳ, Cuối kỳ. Điểm tổng kết, điểm chữ, hệ 4 và kết quả Đạt/Không
  đạt tự tính. Danh sách tự xếp theo tên A → Z kiểu tiếng Việt.
- **Phân tích số liệu**: trung bình, trung vị, độ lệch chuẩn, phân bố điểm, tỷ lệ đạt, top
  10, xếp hạng, sinh viên có điểm bất thường, so sánh với lần dạy trước.
- **Biểu đồ**: 12 biểu đồ, gồm 4 biểu đồ của kỳ đang xem và 8 biểu đồ so sánh tối đa 5 kỳ.
- **Tìm kiếm**: tìm sinh viên theo MSSV hoặc họ tên trên mọi môn, gõ không dấu cũng được.
- **Xuất file**: bảng điểm ra Excel, báo cáo phân tích kèm biểu đồ ra PDF.

## Ảnh giao diện

<table>
  <tr>
    <td width="50%"><img src="image_demo/login_screen.png" alt="Đăng nhập" width="100%"></td>
    <td width="50%"><img src="image_demo/register_screen.png" alt="Đăng ký" width="100%"></td>
  </tr>
  <tr>
    <td align="center"><sub>Đăng nhập</sub></td>
    <td align="center"><sub>Đăng ký tài khoản giảng viên</sub></td>
  </tr>
  <tr>
    <td><img src="image_demo/import_gradebook.png" alt="Nhập từ file" width="100%"></td>
    <td><img src="image_demo/course_analytics_tab.png" alt="Phân tích số liệu" width="100%"></td>
  </tr>
  <tr>
    <td align="center"><sub>Xem trước khi nhập sinh viên từ file Excel</sub></td>
    <td align="center"><sub>Tab Phân tích số liệu</sub></td>
  </tr>
  <tr>
    <td><img src="image_demo/search_feature.png" alt="Tìm kiếm" width="100%"></td>
    <td><img src="image_demo/user_profile_screen.png" alt="Tài khoản" width="100%"></td>
  </tr>
  <tr>
    <td align="center"><sub>Tìm sinh viên trên mọi môn</sub></td>
    <td align="center"><sub>Thông tin cá nhân và đổi mật khẩu</sub></td>
  </tr>
</table>

### Biểu đồ

<p align="center">
  <img src="image_demo/course_charts_tab_1.png" alt="Biểu đồ thống kê của kỳ đang xem" width="900">
  <br><sub>4 biểu đồ thống kê của kỳ đang xem</sub>
</p>

<details>
<summary>Xem thêm 8 biểu đồ so sánh qua các kỳ</summary>
<br>
<p align="center">
  <img src="image_demo/course_charts_tab_2.png" alt="Biểu đồ so sánh qua các kỳ" width="900">
  <br><br>
  <img src="image_demo/course_charts_tab_3.png" alt="Biểu đồ xu hướng qua các kỳ" width="900">
</p>
</details>

### Xuất file

<table>
  <tr>
    <td width="58%"><img src="image_demo/export_gradebook_excel.png" alt="Bảng điểm xuất ra Excel" width="100%"></td>
    <td width="42%"><img src="image_demo/export_analytics_charts_pdf.png" alt="Báo cáo PDF" width="100%"></td>
  </tr>
  <tr>
    <td align="center"><sub>Bảng điểm xuất ra Excel, tô màu sinh viên không đạt</sub></td>
    <td align="center"><sub>Báo cáo phân tích kèm biểu đồ xuất ra PDF</sub></td>
  </tr>
</table>

## Công nghệ

| Phần | Thư viện |
|---|---|
| Giao diện | PyQt6, PyQt6-Fluent-Widgets |
| Xử lý, thống kê | NumPy, Pandas |
| Biểu đồ | Matplotlib |
| Cơ sở dữ liệu | PostgreSQL trên Supabase, kết nối bằng psycopg |
| Đọc và xuất Excel | openpyxl |
| Mã hóa mật khẩu | argon2-cffi |
| Kiểm thử | pytest |

Phiên bản cụ thể của từng thư viện ghi trong [requirements.txt](requirements.txt).

## Cài đặt

Cần **Python 3.12** trên Windows. Mở PowerShell tại thư mục dự án và chạy:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Lệnh đầu tạo môi trường Python riêng trong thư mục `.venv`, lệnh sau cài các thư viện vào đó.

## Kết nối cơ sở dữ liệu

1. Trong Supabase, mở dự án, bấm **Connect**, chọn **Session pooler** và chép chuỗi kết nối.
2. Tạo file `.env` ở thư mục dự án, có một dòng như sau, với mật khẩu thật thay cho
   `MAT_KHAU`:

   ```text
   DATABASE_URL=postgresql://postgres.MA_DU_AN:MAT_KHAU@MAY_CHU:5432/postgres
   ```

   Nếu mật khẩu có ký tự đặc biệt thì phải viết dạng mã hóa: `@` thành `%40`, `:` thành
   `%3A`, `/` thành `%2F`, `#` thành `%23`, `?` thành `%3F`.
3. Tạo các bảng trong cơ sở dữ liệu. Lệnh này chỉ tạo bảng còn thiếu, không xóa dữ liệu
   đang có, và in ra số dòng của từng bảng:

   ```powershell
   .\.venv\Scripts\python.exe -m app.common.database_setup
   ```

File `.env` chứa mật khẩu nên đừng gửi cho người khác. `.gitignore` đã chặn để file này
không bị đưa lên GitHub.

## Chạy ứng dụng

```powershell
.\.venv\Scripts\python.exe main.py
```

Khi có lỗi, chi tiết được ghi vào `%LOCALAPPDATA%\Phân tích kết quả học tập\app.log`.

## Cách dùng

1. Đăng ký tài khoản rồi đăng nhập.
2. Ở thanh bên trái, thêm năm học, chọn học kỳ, rồi thêm môn học. Bấm tên môn để mở.
3. Tab **Bảng điểm**: đặt trọng số, thêm sinh viên bằng tay hoặc bấm **Nhập từ file**, nhập
   điểm, rồi bấm **Lưu**. Chưa bấm Lưu thì chưa có gì được ghi vào cơ sở dữ liệu.
4. Tab **Phân tích số liệu** và **Biểu đồ** dùng dữ liệu đã lưu. Hai tab này chỉ hiện khi mọi
   sinh viên đã đủ điểm. Muốn có phần so sánh thì tạo cùng một mã môn ở các kỳ khác.
5. **Xuất Excel** cần bảng điểm đã lưu. **Xuất PDF** cần thêm mọi sinh viên đã đủ điểm.
6. Trang **Tìm kiếm** liệt kê sinh viên trên mọi môn; bấm một dòng để mở môn đó.

### Quy tắc tính điểm

Điểm tổng kết = tổng (điểm từng cột × trọng số), làm tròn tới 1 chữ số thập phân. Tổng trọng
số các cột đang dùng phải bằng 100%; cột đặt 0% thì ẩn đi. Trọng số bị khóa khi môn đã có
điểm được lưu.

| Điểm tổng kết | Điểm chữ | Hệ 4 | Kết quả |
|---|:---:|:---:|---|
| 8,5 – 10,0 | A | 4 | Đạt |
| 7,0 – 8,4 | B | 3 | Đạt |
| 5,5 – 6,9 | C | 2 | Đạt |
| 4,0 – 5,4 | D | 1 | Đạt |
| 0,0 – 3,9 | F | 0 | Không đạt |

### File nhập điểm

- Nhận file `.xlsx` hoặc `.csv` (mã hóa UTF-8).
- Bắt buộc có cột **MSSV** và **Họ tên**. Các cột **Chuyên cần**, **Bài tập**, **Giữa kỳ**,
  **Cuối kỳ** có thể có hoặc không. Tên cột viết kiểu khác như "Mã SV", "Họ và tên",
  "Điểm giữa kỳ" vẫn được nhận ra. Nếu nhận nhầm, chọn lại cột trong cửa sổ xem trước.
- MSSV gồm 2 số, 2 chữ cái, 3 số, ví dụ `23NS083`.
- Điểm từ 0 đến 10, dùng dấu chấm hay dấu phẩy đều được. Ô trống là chưa có điểm, không
  phải 0.
- File có lỗi thì không nhập được; các ô sai được tô đỏ kèm lý do.

Thư mục [samples](samples) có 5 file mẫu của cùng một môn qua 5 kỳ, dùng để thử chức năng
nhập file và các biểu đồ so sánh.

## Cấu trúc thư mục

Mã nguồn trong `app/` chia theo chức năng: muốn sửa phần nào trên màn hình thì mở thư mục
cùng tên. Trong mỗi thư mục, các file đặt tên theo một quy ước:

- `rules.py`: quy tắc và tính toán, không có giao diện, không đụng tới cơ sở dữ liệu.
- `queries.py`: đọc và ghi cơ sở dữ liệu.
- Các file còn lại là giao diện: `*_page.py`, `*_tab.py`, `*_dialog.py`, `*_form.py`…

```text
main.py              điểm khởi chạy
requirements.txt     danh sách thư viện cần cài
app/
  controller.py      mở cửa sổ đăng nhập, rồi chuyển sang cửa sổ chính
  main_window.py     cửa sổ chính
  sidebar.py         thanh bên trái
  common/            dùng chung: đọc .env, ghi log, kết nối cơ sở dữ liệu, tạo bảng
  shared_ui/         giao diện dùng chung: màu sắc, ô nhập, bảng, hộp thoại xác nhận
  accounts/          đăng nhập, đăng ký, trang Tài khoản
  courses/           năm học, học kỳ, môn học, trang của một môn
  gradebook/         tab Bảng điểm: tính điểm, quy đổi điểm chữ, xếp tên A → Z
  importing/         nhập sinh viên từ file Excel/CSV
  analysis/          tab Phân tích số liệu (NumPy, Pandas)
  charts/            tab Biểu đồ (Matplotlib)
  export/            xuất Excel và PDF
  search/            trang Tìm kiếm
doc/                 đặc tả đề tài (tiếng Việt và tiếng Anh)
image_demo/          ảnh giao diện dùng trong README
samples/             file mẫu để thử nhập điểm
tests/               kiểm thử tự động
```

## Kiểm thử

```powershell
.\.venv\Scripts\python.exe -B -m pytest
```

`-B` để Python không tạo thư mục `__pycache__` trong dự án.

Các kiểm thử cơ sở dữ liệu trong `tests/test_database.py` chỉ chạy khi có biến môi trường
`TEST_DATABASE_URL`. Biến này phải trỏ tới một cơ sở dữ liệu dùng riêng cho kiểm thử, không
dùng chung với dữ liệu thật.

## Lỗi thường gặp

| Thông báo | Cách xử lý |
|---|---|
| Chưa có chuỗi kết nối cơ sở dữ liệu | Tạo file `.env` như mục Kết nối cơ sở dữ liệu |
| File .env chưa có mật khẩu | Mở `.env`, thay `CHUA_DIEN` bằng mật khẩu thật |
| Cơ sở dữ liệu chưa có bảng | Chạy lệnh tạo bảng ở bước 3 mục Kết nối cơ sở dữ liệu |
| Không mở được file hoặc không ghi được file, có thể đang mở ở chương trình khác | Đóng file đó trong Excel rồi thử lại |
