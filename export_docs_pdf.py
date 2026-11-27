"""Xuất tài liệu PDF mô tả đầy đủ các chức năng của Hệ thống Quản lý Phòng Lab Cho Thuê."""
import os
from fpdf import FPDF

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_PDF = os.path.join(BASE_DIR, "Mo_Ta_Chuc_Nang_Phong_Lab.pdf")
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


class LabDocPDF(FPDF):
  def header(self):
    if self.page_no() > 1:
      self.set_font("DejaVu", "", 8)
      self.set_text_color(120, 120, 120)
      self.cell(
          0, 6,
          "Hệ thống Quản lý & Cho thuê Phòng Lab Thông minh — Raspberry Pi 4",
          align="R", new_x="LMARGIN", new_y="NEXT",
      )
      self.ln(2)

  def footer(self):
    self.set_y(-13)
    self.set_font("DejaVu", "", 8)
    self.set_text_color(120, 120, 120)
    self.cell(0, 8, f"Trang {self.page_no()}/{{nb}}", align="C")

  def section_title(self, text):
    self.ln(3)
    self.set_fill_color(30, 30, 30)
    self.set_text_color(255, 107, 0)
    self.set_font("DejaVu", "B", 11.5)
    self.cell(0, 8.5, f"  {text}", fill=True, new_x="LMARGIN", new_y="NEXT")
    self.set_text_color(30, 30, 30)
    self.ln(2)

  def sub_title(self, text):
    self.set_font("DejaVu", "B", 10)
    self.set_text_color(200, 80, 0)
    self.cell(0, 6.5, text, new_x="LMARGIN", new_y="NEXT")
    self.set_text_color(30, 30, 30)

  def bullet(self, bold_prefix, text):
    self.set_font("DejaVu", "", 9.5)
    self.set_x(self.l_margin + 3)
    w = self.w - self.l_margin - self.r_margin - 3
    if bold_prefix:
      self.multi_cell(w, 5.4, f"• {bold_prefix}: {text}", new_x="LMARGIN", new_y="NEXT")
    else:
      self.multi_cell(w, 5.4, f"• {text}", new_x="LMARGIN", new_y="NEXT")

  def simple_table(self, headers, rows, col_widths):
    self.set_font("DejaVu", "B", 8.8)
    self.set_fill_color(45, 45, 45)
    self.set_text_color(255, 255, 255)
    for h, w in zip(headers, col_widths):
      self.cell(w, 7, h, border=1, fill=True, align="C")
    self.ln()

    self.set_font("DejaVu", "", 8.5)
    self.set_text_color(25, 25, 25)
    for idx, r in enumerate(rows):
      fill = (idx % 2 == 1)
      if fill:
        self.set_fill_color(245, 245, 245)
      else:
        self.set_fill_color(255, 255, 255)
      for val, w in zip(r, col_widths):
        self.cell(w, 6.5, val, border=1, fill=True)
      self.ln()
    self.ln(2)


def build_pdf():
  pdf = LabDocPDF(orientation="P", unit="mm", format="A4")
  pdf.alias_nb_pages()
  pdf.set_auto_page_break(auto=True, margin=16)
  pdf.add_font("DejaVu", "", FONT_REG)
  pdf.add_font("DejaVu", "B", FONT_BOLD)
  pdf.add_page()

  # BÌA / TIÊU ĐỀ CHÍNH
  pdf.set_fill_color(20, 20, 20)
  pdf.set_text_color(255, 107, 0)
  pdf.set_font("DejaVu", "B", 16)
  pdf.cell(0, 12, "TÀI LIỆU MÔ TẢ CHỨC NĂNG HỆ THỐNG", align="C", fill=True, new_x="LMARGIN", new_y="NEXT")
  pdf.set_text_color(255, 255, 255)
  pdf.set_font("DejaVu", "B", 11)
  pdf.cell(0, 8, "MÔ PHỎNG PHÒNG LAB CHO THUÊ THÔNG MINH (RASPBERRY PI 4)", align="C", fill=True, new_x="LMARGIN", new_y="NEXT")
  pdf.set_font("DejaVu", "", 9)
  pdf.set_text_color(200, 200, 200)
  pdf.cell(0, 6.5, "Camera AI Nhận diện Khuôn mặt  |  LCD 1602 I2C  |  Cảm biến & Chấp hành  |  Web Admin & User  |  ThingsBoard", align="C", fill=True, new_x="LMARGIN", new_y="NEXT")
  pdf.set_text_color(30, 30, 30)
  pdf.ln(4)

  # 1. TỔNG QUAN
  pdf.section_title("1. TỔNG QUAN HỆ THỐNG")
  pdf.set_font("DejaVu", "", 9.5)
  pdf.multi_cell(
      0, 5.5,
      "Hệ thống mô phỏng một phòng Lab cho thuê tự động chạy trên Raspberry Pi 4. "
      "Hệ thống sử dụng Camera USB kết hợp mô hình Deep Learning OpenCV YuNet + SFace để nhận diện khuôn mặt "
      "và phân quyền truy cập giữa Quản trị viên (Admin) và Người thuê phòng Lab (User) theo khung giờ đăng ký. "
      "Toàn bộ thông số môi trường, trạng thái thiết bị và kết quả xác thực được hiển thị đồng thời trên màn hình "
      "LCD 1602 I2C, giao diện Web tối giản (Đen - Trắng - Cam - Xám) và đồng bộ lên nền tảng IoT ThingsBoard qua MQTT."
  )

  # 2. SƠ ĐỒ PHẦN CỨNG & CHÂN GPIO
  pdf.section_title("2. CẤU HÌNH PHẦN CỨNG & SƠ ĐỒ CHÂN RASPBERRY PI 4")
  pdf.simple_table(
      ["Thiết bị / Module", "Giao tiếp / GPIO (BCM)", "Chân vật lý (Pin)", "Chức năng trong hệ thống"],
      [
          ["Camera USB", "/dev/video0 (USB)", "Cổng USB 2.0/3.0", "Quét & nhận diện khuôn mặt (YuNet + SFace)"],
          ["Màn hình LCD 1602", "I2C (0x27): GPIO2, 3", "Pin 3 (SDA), Pin 5 (SCL)", "Hiển thị cảm biến, thiết bị, lịch & xác thực"],
          ["Cảm biến DHT11", "GPIO4 (DATA)", "Pin 7 (3.3V Pin 1, GND 25)", "Đo nhiệt độ & độ ẩm phòng Lab (3s/lần)"],
          ["Cảm biến Gas MQ-2", "GPIO17 (DO)", "Pin 11 (5V Pin 2, GND 14)", "Phát hiện khói/khí gas, tự bật còi cảnh báo"],
          ["Động cơ DC + L298N", "GPIO18, 27, 22", "Pin 12, 13, 15 (GND 6)", "Điều khiển Quạt thông gió phòng Lab"],
          ["Đèn LED / Relay", "GPIO23", "Pin 16 (GND Pin 20)", "Điều khiển Đèn chiếu sáng phòng Lab"],
          ["Còi Buzzer", "GPIO24 (PWM 2kHz)", "Pin 18 (GND Pin 20/34)", "Báo sắp hết giờ, hết giờ thuê & cảnh báo Gas"],
          ["Động cơ Servo", "GPIO25", "Pin 22 (5V Pin 4, GND 30)", "Đóng (55°) / Mở (-60°) cửa phòng Lab quay mượt"],
      ],
      [38, 38, 42, 72],
  )

  # 3. CHỨC NĂNG NHẬN DIỆN KHUÔN MẶT & PHÂN QUYỀN
  pdf.section_title("3. XÁC THỰC KHUÔN MẶT & PHÂN QUYỀN TRUY CẬP")
  pdf.bullet("Nhận diện AI thời gian thực", "Dùng OpenCV YuNet phát hiện khuôn mặt và SFace trích xuất vector đặc trưng (so khớp Cosine >= 0.38), chỉ cần 1 ảnh mẫu cho mỗi thành viên.")
  pdf.bullet("Xác thực theo nút nhấn", "Người dùng đứng trước Camera và nhấn 'XÁC NHẬN QUÉT KHUÔN MẶT' trên Web để hệ thống đối chiếu và định tuyến tự động:")
  pdf.bullet("  - Trường hợp ADMIN", "Tự động mở cửa Servo (-60°), LCD hiện 'XAC THUC: ADMIN', chuyển vào giao diện Quản trị Admin (có mã PIN dự phòng 1234 cho lần thiết lập đầu tiên).")
  pdf.bullet("  - Trường hợp USER trong khung giờ thuê", "Chỉ khi Start <= Hiện tại < End: mở cửa Servo (-60°), LCD hiện 'MO CUA: <Tên> / Con lai: MM:SS', chuyển vào giao diện Người thuê.")
  pdf.bullet("  - Trường hợp USER chưa tới giờ thuê", "Từ chối mở cửa (HTTP 403), Servo giữ nguyên vị trí đóng, đồng thời báo 'CHUA TOI GIO!' lên cả LCD và Web.")
  pdf.bullet("  - Trường hợp USER hết giờ / Người lạ", "Từ chối mở cửa (HTTP 403), báo 'HET GIO THUE!!' hoặc 'TU CHOI MO CUA!' lên cả LCD và Web.")

  # 4. CHỨC NĂNG GIAO DIỆN WEB (ADMIN & USER)
  pdf.section_title("4. CHỨC NĂNG GIAO DIỆN WEB PHÂN QUYỀN (CỔNG 5000)")
  pdf.sub_title("4.1. Giao diện Quản trị viên (Admin — Toàn quyền)")
  pdf.bullet("Điều khiển thiết bị toàn quyền", "Bật/tắt Đèn, Quạt (L298N), Còi Buzzer và Mở/Đóng cửa Servo (quay mượt theo bước 3°/25ms rồi tự ngắt xung chống rung) bất kỳ lúc nào.")
  pdf.bullet("Đăng ký khuôn mặt & Lập lịch thuê theo khung giờ", "Chụp trực tiếp khuôn mặt từ Camera, nhập Họ tên/MSSV và chọn khung giờ Bắt đầu -> Kết thúc (kèm các nút chọn nhanh như 'Sau 2p -> +5p' để test chưa tới giờ, hoặc 'Ngay bây giờ -> +2p/30p/60p').")
  pdf.bullet("Quản lý danh sách lịch thuê", "Theo dõi trạng thái từng người thuê (ĐANG THUÊ, SẮP HẾT GIỜ, CHỜ TỚI GIỜ, HẾT GIỜ), gia hạn nhanh +15 phút hoặc xoá tài khoản.")
  pdf.bullet("Đăng ký thêm Admin", "Cho phép đăng ký khuôn mặt cho chủ phòng Lab/Admin.")

  pdf.ln(1.5)
  pdf.sub_title("4.2. Giao diện Người thuê phòng Lab (User — Có giới hạn thời gian)")
  pdf.bullet("Đồng hồ đếm ngược trực tiếp", "Hiển thị khung giờ thuê (Từ ... -> ...) và bộ đếm ngược HH:MM:SS theo thời gian thực.")
  pdf.bullet("Điều khiển 4 thiết bị trong thời hạn", "Chỉ khi đang nằm trong khung giờ thuê hợp lệ mới có thể điều khiển Cửa, Đèn, Quạt, Còi. Khi hết giờ, cả nút trên Web lẫn API Backend (/api/device) đều tự động khoá (trả về 403).")
  pdf.bullet("Giám sát môi trường & Thông báo đồng bộ", "Xem trực tiếp Nhiệt độ, Độ ẩm, Khí Gas và khung Thông báo Hệ thống đồng bộ tức thì với màn hình LCD 1602.")

  # 5. CẢNH BÁO THỜI GIAN & HIỂN THỊ LCD 1602
  pdf.section_title("5. CẢNH BÁO HẾT GIỜ THUÊ & HIỂN THỊ MÀN HÌNH LCD 1602")
  pdf.bullet("Cảnh báo Sắp hết giờ", "Khi còn 60 giây (hoặc 30% thời lượng đối với lịch test ngắn): Buzzer kêu 3 tiếng bíp ngắn nhắc nhở, LCD ưu tiên hiện 'SAP HET GIO!!' và Web hiện thanh cảnh báo màu cam.")
  pdf.bullet("Xử lý khi Hết thời gian thuê (00:00:00)", "Buzzer tự động kêu báo động, Servo tự động đóng cửa (55°), khoá toàn bộ quyền điều khiển của User, LCD hiện 'HET GIO THUE!! / Tra Lab: <Tên>' và đẩy cảnh báo lên Web & ThingsBoard.")
  pdf.bullet("Chế độ xoay vòng LCD (mỗi 3 giây khi không có sự kiện)", "Trang 1: Nhiệt độ, Độ ẩm, Trạng thái Gas  |  Trang 2: Trạng thái Đèn, Quạt, Cửa, Còi  |  Trang 3: Người đang thuê & thời gian còn lại (hoặc lịch sắp tới / Phòng Lab trống).")
  pdf.bullet("Chế độ ưu tiên sự kiện LCD (4–6 giây)", "Ngắt xoay vòng để hiển thị ngay các sự kiện: Xác thực Admin/User, Từ chối mở cửa, Chưa tới giờ, Sắp hết giờ, Hết giờ, Cảnh báo Gas nguy hiểm.")

  # 6. TÍCH HỢP IOT THINGSBOARD & TỰ ĐỘNG KHỞI CHẠY
  pdf.section_title("6. ĐỒNG BỘ THINGSBOARD CLOUD & TỰ ĐỘNG CHẠY KHI BẬT NGUỒN")
  pdf.bullet("Telemetry MQTT (thingsboard.cloud)", "Gửi định kỳ 3s/lần và tức thì khi có sự kiện: temperature, humidity, gas_detected, air_status, door_open, light_on, fan_on, buzzer_on, warning_soon_alarm, time_expired_alarm.")
  pdf.bullet("Điều khiển từ xa RPC", "Lắng nghe topic v1/devices/me/rpc/request/+ hỗ trợ các lệnh setDoor, setLight, setFan, setBuzzer từ ThingsBoard Dashboard.")
  pdf.bullet("Tự động chạy khi cấp nguồn (systemd)", "Cung cấp file smartlab.service và script install_autostart.sh để Raspberry Pi 4 tự khởi chạy chương trình mỗi khi bật nguồn, tự động khởi động lại khi gặp lỗi và truy cập nhanh qua http://s7rpi.local:5000.")

  # 7. CẤU TRÚC THƯ MỤC DỰ ÁN
  pdf.section_title("7. CẤU TRÚC MÃ NGUỒN DỰ ÁN (/home/generic/labs/CK)")
  pdf.simple_table(
      ["Đường dẫn file", "Mô tả chức năng"],
      [
          ["lab_manager.py", "Chương trình chính: Camera AI, LCD I2C, GPIO, lịch thuê, Flask API & MQTT"],
          ["templates/index.html", "Giao diện Web tối giản (Đen-Trắng-Cam-Xám) cho Cổng quét, Admin & User"],
          ["run.sh", "Script kích hoạt môi trường ảo .env và chạy lab_manager.py"],
          ["smartlab.service / install_autostart.sh", "Cấu hình systemd tự động khởi chạy hệ thống khi cấp nguồn Pi 4"],
          ["models/ & known_faces/", "Chứa mô hình YuNet, SFace và ảnh/dữ liệu lịch thuê (users.json)"],
          ["test_module/test_*.py", "Các script kiểm tra riêng & tổng hợp (L298N, LCD, DHT11, MQ-2, Servo, LED/Buzzer)"],
      ],
      [62, 128],
  )

  pdf.output(OUT_PDF)
  print(f"[OK] Đã xuất PDF thành công: {OUT_PDF} ({os.path.getsize(OUT_PDF)} bytes)")


if __name__ == "__main__":
  build_pdf()

