"""Test động cơ DC qua module L298N trên Raspberry Pi 4.

Sơ đồ chân (BCM):  ENA=GPIO18 (Pin 12), IN1=GPIO27 (Pin 13), IN2=GPIO22 (Pin 15)

Chạy (phải TẮT lab_manager.py trước vì nó đang giữ các chân GPIO):
    /home/generic/labs/CK/.env/bin/python test_l298n.py          # test đầy đủ
    /home/generic/labs/CK/.env/bin/python test_l298n.py fwd      # chỉ quay thuận 3s
    /home/generic/labs/CK/.env/bin/python test_l298n.py back     # chỉ quay ngược 3s
Nhấn Ctrl+C để dừng bất cứ lúc nào (động cơ sẽ tự dừng).
"""
import sys
import time
from gpiozero import OutputDevice, PWMOutputDevice

ENA_GPIO = 18
IN1_GPIO = 27
IN2_GPIO = 22

in1 = OutputDevice(IN1_GPIO, initial_value=False)
in2 = OutputDevice(IN2_GPIO, initial_value=False)
ena = PWMOutputDevice(ENA_GPIO, initial_value=0, frequency=1000)


def stop():
  in1.off()
  in2.off()
  ena.value = 0


def forward(speed=1.0, secs=3):
  print(f"[QUAY THUẬN] IN1=1 IN2=0 tốc độ={int(speed*100)}% trong {secs}s")
  in1.on()
  in2.off()
  ena.value = speed
  time.sleep(secs)
  stop()


def backward(speed=1.0, secs=3):
  print(f"[QUAY NGƯỢC] IN1=0 IN2=1 tốc độ={int(speed*100)}% trong {secs}s")
  in1.off()
  in2.on()
  ena.value = speed
  time.sleep(secs)
  stop()


def main():
  mode = sys.argv[1] if len(sys.argv) > 1 else "all"
  if mode == "fwd":
    forward()
  elif mode == "back":
    backward()
  else:
    forward(1.0, 3)
    print("[DỪNG] 1s"); time.sleep(1)
    backward(1.0, 3)
    print("[DỪNG] 1s"); time.sleep(1)
    for sp in (0.4, 0.7, 1.0):
      forward(sp, 2)
      time.sleep(0.5)
  print("Xong! Nếu động cơ không quay, kiểm tra lại nguồn ngoài, GND chung và jumper ENA.")


try:
  main()
except KeyboardInterrupt:
  print("\nĐã dừng.")
finally:
  stop()
  for d in (in1, in2, ena):
    d.close()

