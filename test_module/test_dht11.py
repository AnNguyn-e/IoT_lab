"""Test cảm biến nhiệt độ độ ẩm DHT11 trên Raspberry Pi 4.

Dây nối: VCC->3.3V (Pin 1) | DATA->GPIO4 (Pin 7) | GND->GND (Pin 9)
(Module 3 chân đã có sẵn trở kéo lên. Cảm biến rời 4 chân cần thêm trở 10kΩ giữa VCC và DATA.)

Chạy (phải TẮT lab_manager.py trước vì nó đang giữ GPIO4):
    /home/generic/labs/CK/.env/bin/python test_dht11.py        # đọc 10 lần
    /home/generic/labs/CK/.env/bin/python test_dht11.py 30     # đọc 30 lần
"""
import signal
import sys
import time
import adafruit_dht
import board

SAMPLES = int(sys.argv[1]) if len(sys.argv) > 1 else 10
MAX_SECONDS = SAMPLES * 6 + 15


def on_timeout(signum, frame):
  print("\nHết thời gian chờ: cảm biến không phản hồi. Kiểm tra dây DATA/nguồn.")
  raise SystemExit(1)


signal.signal(signal.SIGALRM, on_timeout)
signal.alarm(MAX_SECONDS)

dht = adafruit_dht.DHT11(board.D4)
ok = fail = 0
try:
  for i in range(1, SAMPLES + 1):
    try:
      t, h = dht.temperature, dht.humidity
      if t is None or h is None:
        raise RuntimeError("giá trị rỗng")
      ok += 1
      print(f"[{i:02d}] Nhiệt độ: {t} °C | Độ ẩm: {h} %")
    except RuntimeError as e:
      fail += 1
      print(f"[{i:02d}] Lỗi đọc tạm thời (bình thường với DHT11): {e.args[0]}")
    time.sleep(2.5)
except KeyboardInterrupt:
  pass
finally:
  dht.exit()
  signal.alarm(0)

print(f"\nKết quả: {ok} lần đọc thành công, {fail} lần lỗi.")
if ok == 0:
  print("Không đọc được lần nào: kiểm tra dây DATA (Pin 7), nguồn 3.3V (Pin 1), GND (Pin 9).")

