"""Test servo (SG90 / MG90S) giả lập cửa trên Raspberry Pi 4.

Dây nối: Cam/Vàng (tín hiệu) -> GPIO25 (Pin 22) | Đỏ (+) -> 5V (Pin 4) | Nâu/Đen (-) -> GND
Lưu ý: "GPIO25" (tín hiệu) KHÁC "Pin 25" (là chân GND). Tín hiệu servo cắm Pin 22.

Chạy (phải TẮT lab_manager.py trước vì nó đang giữ GPIO25):
    /home/generic/labs/CK/.env/bin/python test_servo.py          # mở/đóng cửa 3 lần
    /home/generic/labs/CK/.env/bin/python test_servo.py 0        # đưa servo tới góc 0° (căn giữa để gắn lại cánh)
    /home/generic/labs/CK/.env/bin/python test_servo.py cal      # nhập góc trực tiếp (-90..90) để dò góc ĐÓNG/MỞ
Góc: 0 = ĐÓNG cửa, -90 = MỞ cửa (xoay 90°; sửa CLOSE_ANGLE/OPEN_ANGLE sau khi dò).
"""
import sys
import time
from gpiozero import AngularServo

SERVO_GPIO = 25
CLOSE_ANGLE = 55
OPEN_ANGLE = -60

servo = AngularServo(
    SERVO_GPIO,
    min_angle=-180,
    max_angle=180,
    min_pulse_width=0.0005,
    max_pulse_width=0.0025,
    initial_angle=None,
)


def move(angle, move_time=0.45, hold_time=0.0):
  """Quay servo tới góc rồi ngắt xung ngay để hết rung/giật."""
  servo.angle = angle
  time.sleep(move_time)
  servo.detach()
  if hold_time > 0:
    time.sleep(hold_time)


try:
  if len(sys.argv) > 1 and sys.argv[1] == "cal":
    print("Chế độ dò góc (-180 đến 180). Nhập số góc rồi Enter (gõ q để thoát):")
    while True:
      s = input("Góc (-180..180): ").strip()
      if s.lower() in ("q", "quit", "exit"):
        break
      try:
        a = max(-180, min(180, float(s)))
        print(f"-> Quay tới {a}°")
        move(a, move_time=0.45)
      except ValueError:
        print("Vui lòng nhập số từ -180 đến 180.")
  elif len(sys.argv) > 1:
    a = max(-180, min(180, float(sys.argv[1])))
    print(f"[GÓC] Đưa servo tới {a}°")
    move(a, move_time=0.45)
  else:
    print("[ĐÓNG CỬA] góc", CLOSE_ANGLE)
    move(CLOSE_ANGLE, move_time=0.45, hold_time=1.0)
    for i in range(1, 4):
      print(f"[{i}/3] MỞ CỬA  góc {OPEN_ANGLE}")
      move(OPEN_ANGLE, move_time=0.45, hold_time=1.5)
      print(f"[{i}/3] ĐÓNG CỬA góc {CLOSE_ANGLE}")
      move(CLOSE_ANGLE, move_time=0.45, hold_time=1.5)
  print("Xong. Nếu servo không quay: kiểm tra dây tín hiệu (Pin 22), nguồn 5V và GND chung.")
except KeyboardInterrupt:
  pass
finally:
  servo.close()

