"""Bảng màu và kiểu chữ dùng chung cho toàn ứng dụng, kể cả biểu đồ.

Màu nhấn là xanh dương, dùng cho nút bấm, mục đang chọn và ô đang nhập. Nó sáng hơn
màu xanh dương đậm của điểm B để hai màu không bị nhầm với nhau.
"""

from qfluentwidgets import Theme, setFontFamilies, setTheme, setThemeColor

ACCENT = "#1F6FB8"

INK = "#1D2B30"        # chữ chính
INK_MUTED = "#5A6B70"  # chữ phụ
LINE = "#D5DDDF"       # đường kẻ
LINE_STRONG = "#A9B6BA"  # đường kẻ dưới ô nhập ở trang đăng nhập
CHROME = "#EAEFF0"     # thanh điều hướng, tiêu đề của bảng chỉ đọc
SURFACE = "#FFFFFF"    # vùng nội dung
DANGER = "#B3261E"     # chữ báo lỗi, nút xóa
DANGER_DARK = "#8F1D17"
GOOD = "#1A7F42"       # chỉ số tốt lên so với kỳ trước
BAD = "#C8401A"        # chỉ số kém đi

SELECTED = "#E3EEF8"   # dòng đang chọn trong bảng điểm
READ_ONLY = "#F5F7F7"  # ô chỉ để xem trong biểu mẫu, khung của dải chỉ số
INVALID = "#FBE4E2"    # ô nhập sai
FAILED_ROW = "#FEF5F4"  # dòng của sinh viên không đạt

# Ô lỗi và ô cảnh báo khi xem trước file
CELL_ERROR = "#F6BDB8"
CELL_WARNING = "#FBE7A1"

# Màu điểm chữ theo mục 13 của đặc tả
GRADE_COLORS = {
    "A": "#2E8B57",
    "B": "#1B3F8B",
    "C": "#7D868A",
    "D": "#E0A800",
    "F": "#C0312B",
}
# Cùng sắc với GRADE_COLORS nhưng tươi hơn: chữ nhỏ mà màu tối thì nhìn na ná nhau
GRADE_TEXT = {
    "A": "#0C9A45",
    "B": "#1A5CFF",
    "C": "#7A8387",
    "D": "#C07500",
    "F": "#D5152F",
}

FONT_FAMILIES = ["Segoe UI Variable Text", "Segoe UI"]

SIZE_TITLE = 24
SIZE_SECTION = 17
SIZE_BODY = 14
SIZE_NOTE = 12


def apply_theme() -> None:
    """Chỉ dùng giao diện sáng. Gọi sau khi đã tạo QApplication."""
    setTheme(Theme.LIGHT)
    setThemeColor(ACCENT)
    setFontFamilies(FONT_FAMILIES)
