"""Test đèn LED (GPIO23 - Pin 16) và Còi Buzzer (GPIO24 - Pin 18) trên Raspberry Pi 4.

Dây nối:
  - LED:    Chân dài (+) -> trở 220-330Ω -> GPIO23 (Pin 16) | Chân ngắn (-) -> GND (Pin 20)
  - Buzzer: Chân dương (+ / I/O) -> GPIO24 (Pin 18) | Chân âm (- / GND) -> GND (Pin 20 / 34 / 39)
            (Nếu là module buzzer 3 chân thì thêm VCC -> 3.3V Pin 17)

Chạy (phải TẮT lab_manager.py trước vì nó đang giữ GPIO23, GPIO24):
    /home/generic/labs/CK/.env/bin/python test_led_buzzer.py          # test cả LED và Buzzer
    /home/generic/labs/CK/.env/bin/python test_led_buzzer.py led      # chỉ test LED
    /home/generic/labs/CK/.env/bin/python test_led_buzzer.py buzzer   # chỉ test Buzzer
"""
import sys
import time
from gpiozero import OutputDevice, PWMOutputDevice

LED_GPIO = 23
BUZZER_GPIO = 24


def test_led():
  print(f"=== TEST LED (GPIO{LED_GPIO} - Pin 16) ===")
  led = OutputDevice(LED_GPIO, initial_value=False)
  try:
    for i in range(1, 4):
      print(f"  [{i}/3] LED BẬT (1s)")
      led.on()
      time.sleep(1.0)
      print(f"  [{i}/3] LED TẮT (0.5s)")
      led.off()
      time.sleep(0.5)
  finally:
    led.off()
    led.close()


def test_buzzer():
  print(f"=== TEST BUZZER (GPIO{BUZZER_GPIO} - Pin 18) ===")
  # Bước 1: Test kiểu Active Buzzer (kéo HIGH trực tiếp)
  print("  [1/2] Thử kiểu Active Buzzer (mức HIGH) - 2 tiếng bíp...")
  bz = OutputDevice(BUZZER_GPIO, initial_value=False)
  try:
    for _ in range(2):
      bz.on()
      time.sleep(0.5)
      bz.off()
      time.sleep(0.3)
  finally:
    bz.off()
    bz.close()

  time.sleep(0.5)

  # Bước 2: Test kiểu Passive Buzzer (xuất xung PWM 2000Hz)
  print("  [2/2] Thử kiểu Passive Buzzer (xung PWM 2000Hz) - 2 tiếng bíp...")
  pbz = PWMOutputDevice(BUZZER_GPIO, frequency=2000, initial_value=0)
  try:
    for _ in range(2):
      pbz.value = 0.5
      time.sleep(0.5)
      pbz.value = 0
      time.sleep(0.3)
  finally:
    pbz.value = 0
    pbz.close()


mode = sys.argv[1].lower() if len(sys.argv) > 1 else "all"
try:
  if mode in ("all", "led"):
    test_led()
  if mode in ("all", "buzzer"):
    test_buzzer()
  print("\nXong! Hãy kiểm tra:")
  print("- LED có nháy 3 lần không? (Nếu không: thử đảo chiều chân LED hoặc kiểm tra Pin 16 & GND)")
  print("- Buzzer kêu ở bước [1/2] (Active), bước [2/2] (Passive), hay cả hai?")
except KeyboardInterrupt:
  print("\nĐã dừng.")

