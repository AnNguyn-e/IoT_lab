"""Test cảm biến khí gas/khói MQ-2 (module 4 chân: VCC, GND, DO, AO) trên Raspberry Pi 4.

Dây nối: VCC->5V (Pin 2 hoặc 4) | GND->GND | DO->GPIO17 (Pin 11, QUA CẦU PHÂN ÁP) | AO: bỏ trống
(Pi không có ADC nên không đọc được chân AO. Chỉ dùng chân DO: mức LOW = có gas/khói.)

Chạy (phải TẮT lab_manager.py trước vì nó đang giữ GPIO17):
    /home/generic/labs/CK/.env/bin/python test_mq2.py        # đo 30 giây
    /home/generic/labs/CK/.env/bin/python test_mq2.py 60     # đo 60 giây
Trong lúc chạy, đưa bật lửa gas (chưa châm) hoặc khói gần cảm biến để thử.
Muốn đổi độ nhạy: vặn biến trở xanh trên module.
"""
import sys
import time
from gpiozero import DigitalInputDevice

GPIO = 17
DURATION = int(sys.argv[1]) if len(sys.argv) > 1 else 30

mq = DigitalInputDevice(GPIO, pull_up=None, active_state=True)
start = time.time()
last = None
alerts = 0
try:
  print(f"Đo {DURATION}s trên GPIO{GPIO}. Cảm biến cần làm nóng ~20-30s mới ổn định.\n")
  while time.time() - start < DURATION:
    gas = not mq.value  # DO kéo xuống LOW khi có gas
    if gas != last:
      t = time.time() - start
      if gas:
        alerts += 1
        print(f"[{t:5.1f}s] DO = LOW  -> PHÁT HIỆN GAS/KHÓI!")
      else:
        print(f"[{t:5.1f}s] DO = HIGH -> An toàn")
      last = gas
    time.sleep(0.1)
except KeyboardInterrupt:
  pass
finally:
  mq.close()

print(f"\nXong. Số lần cảnh báo gas: {alerts}.")
if alerts == 0:
  print("Không có cảnh báo: bình thường nếu không có gas. Thử đưa khói/gas lại gần hoặc vặn biến trở tăng độ nhạy.")

