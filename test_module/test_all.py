"""Kiểm tra toàn bộ phần cứng Hệ thống Quản lý Phòng Lab trên Raspberry Pi 4.

Kiểm tra lần lượt:
  1. Camera USB (/dev/video0..9)
  2. Màn hình LCD 1602 I2C (tự dò 0x27 hoặc 0x3F)
  3. Cảm biến DHT11 (GPIO4 - Pin 7)
  4. Cảm biến khí gas MQ-2 (GPIO17 - Pin 11)
  5. Đèn LED / Relay Đèn (GPIO23 - Pin 16)
  6. Còi Buzzer (GPIO24 - Pin 18 - thử cả Active & Passive)
  7. Động cơ Servo cửa (GPIO25 - Pin 22)
  8. Động cơ DC + L298N (ENA=GPIO18, IN1=GPIO27, IN2=GPIO22)
"""
import os
import time
import adafruit_dht
import board
import cv2
from gpiozero import AngularServo, DigitalInputDevice, OutputDevice, PWMOutputDevice
from smbus2 import SMBus

# ==================== 1. LCD I2C HELPER ====================
class SimpleLCD:
  def __init__(self):
    self.bus = None
    self.addr = None
    for candidate in (0x27, 0x3F):
      try:
        bus = SMBus(1)
        bus.write_byte(candidate, 0x08)
        self.bus = bus
        self.addr = candidate
        break
      except Exception:
        pass
    if self.bus:
      for b in (0x03, 0x03, 0x03, 0x02):
        self._w4(b << 4)
        time.sleep(0.005)
      self._cmd(0x28)
      self._cmd(0x0C)
      self._cmd(0x06)
      self.clear()

  def _w4(self, d):
    self.bus.write_byte(self.addr, d | 0x08)
    self.bus.write_byte(self.addr, d | 0x0C)
    time.sleep(0.0005)
    self.bus.write_byte(self.addr, (d & ~0x04) | 0x08)
    time.sleep(0.0001)

  def _send(self, val, mode):
    self._w4((val & 0xF0) | mode)
    self._w4(((val << 4) & 0xF0) | mode)

  def _cmd(self, val):
    self._send(val, 0)

  def clear(self):
    if self.bus:
      self._cmd(0x01)
      time.sleep(0.003)

  def show(self, l1="", l2=""):
    if not self.bus:
      return
    for idx, text in enumerate((l1, l2)):
      self._cmd(0x80 | (0x00 if idx == 0 else 0x40))
      for ch in text.ljust(16)[:16]:
        self._send(ord(ch), 1)


def main():
  results = {}
  print("=" * 60)
  print("  KIỂM TRA TOÀN BỘ PHẦN CỨNG PHÒNG LAB (RASPBERRY PI 4)")
  print("=" * 60)

  # --- 1. LCD 1602 I2C ---
  print("\n[1/8] Kiểm tra LCD 1602 I2C...")
  lcd = SimpleLCD()
  if lcd.addr is not None:
    lcd.show("TEST PHAN CUNG", f"LCD I2C 0x{lcd.addr:02X} OK")
    print(f"  -> OK: Tìm thấy LCD tại địa chỉ 0x{lcd.addr:02X}")
    results["LCD I2C"] = f"OK (0x{lcd.addr:02X})"
  else:
    print("  -> LỖI: Không tìm thấy LCD trên I2C (0x27 / 0x3F)")
    results["LCD I2C"] = "KHÔNG TÌM THẤY"

  # --- 2. CAMERA USB ---
  print("\n[2/8] Kiểm tra Camera USB...")
  lcd.show("2/8: CAMERA USB", "Dang kiem tra...")
  cam_ok = False
  cam_info = "Không tìm thấy /dev/video0..9"
  for idx in range(0, 10):
    if not os.path.exists(f"/dev/video{idx}"):
      continue
    cap = cv2.VideoCapture(idx, cv2.CAP_V4L2)
    if cap.isOpened():
      ret, frame = cap.read()
      cap.release()
      if ret and frame is not None:
        h, w = frame.shape[:2]
        cam_ok = True
        cam_info = f"/dev/video{idx} ({w}x{h})"
        break
  print(f"  -> {'OK' if cam_ok else 'LỖI'}: {cam_info}")
  results["Camera USB"] = f"OK ({cam_info})" if cam_ok else f"LỖI ({cam_info})"

  # --- 3. DHT11 ---
  print("\n[3/8] Kiểm tra cảm biến DHT11 (GPIO4 - Pin 7)...")
  lcd.show("3/8: DHT11", "Dang doc...")
  dht_ok = False
  temp, hum = None, None
  try:
    dht = adafruit_dht.DHT11(board.D4)
    for attempt in range(1, 5):
      try:
        t, h = dht.temperature, dht.humidity
        if t is not None and h is not None:
          temp, hum = t, h
          dht_ok = True
          break
      except RuntimeError:
        time.sleep(2.0)
    dht.exit()
  except Exception as e:
    print(f"  -> LỖI khởi tạo DHT11: {e}")

  if dht_ok:
    print(f"  -> OK: Nhiệt độ = {temp}°C | Độ ẩm = {hum}%")
    lcd.show(f"Nhiet do: {temp}C", f"Do am:    {hum}%")
    results["DHT11 (GPIO4)"] = f"OK ({temp}°C, {hum}%)"
    time.sleep(1.5)
  else:
    print("  -> LỖI: Không đọc được DHT11 (kiểm tra dây Pin 1, Pin 7, Pin 25)")
    results["DHT11 (GPIO4)"] = "LỖI ĐỌC"

  # --- 4. MQ-2 ---
  print("\n[4/8] Kiểm tra cảm biến khí Gas MQ-2 (GPIO17 - Pin 11)...")
  lcd.show("4/8: MQ-2 GAS", "Dang doc DO...")
  try:
    mq = DigitalInputDevice(17)
    gas = not mq.is_active
    mq.close()
    status = "CÓ KHÓI/GAS!" if gas else "An toàn (HIGH)"
    print(f"  -> OK: Trạng thái DO = {status}")
    results["MQ-2 (GPIO17)"] = f"OK ({status})"
  except Exception as e:
    print(f"  -> LỖI MQ-2: {e}")
    results["MQ-2 (GPIO17)"] = f"LỖI ({e})"

  # --- 5. LED / RELAY ĐÈN ---
  print("\n[5/8] Kiểm tra Đèn LED / Relay (GPIO23 - Pin 16) - Bật 2s...")
  lcd.show("5/8: DEN/RELAY", "GPIO23 -> BAT 2s")
  try:
    led = OutputDevice(23, initial_value=False)
    led.on()
    time.sleep(2.0)
    led.off()
    led.close()
    print("  -> Đã xuất tín hiệu BẬT 2s rồi TẮT (quan sát Relay/LED).")
    results["Đèn/Relay (GPIO23)"] = "ĐÃ XUẤT TÍN HIỆU (kiểm tra mắt)"
  except Exception as e:
    print(f"  -> LỖI Đèn/Relay: {e}")
    results["Đèn/Relay (GPIO23)"] = f"LỖI ({e})"

  # --- 6. BUZZER ---
  print("\n[6/8] Kiểm tra Còi Buzzer (GPIO24 - Pin 18)...")
  lcd.show("6/8: BUZZER", "Keu Active+PWM")
  try:
    bz = OutputDevice(24, initial_value=False)
    bz.on(); time.sleep(0.5); bz.off(); bz.close()
    time.sleep(0.3)
    pbz = PWMOutputDevice(24, frequency=2000, initial_value=0)
    pbz.value = 0.5; time.sleep(0.5); pbz.value = 0; pbz.close()
    print("  -> Đã phát tín hiệu Active (0.5s) và PWM 2kHz (0.5s).")
    results["Buzzer (GPIO24)"] = "ĐÃ XUẤT TÍN HIỆU (kiểm tra tai)"
  except Exception as e:
    print(f"  -> LỖI Buzzer: {e}")
    results["Buzzer (GPIO24)"] = f"LỖI ({e})"

  # --- 7. SERVO CỬA ---
  print("\n[7/8] Kiểm tra Servo Cửa (GPIO25 - Pin 22): Mở (-60°) -> Đóng (55°)...")
  lcd.show("7/8: SERVO CUA", "Mo -60 -> Dong 55")
  try:
    servo = AngularServo(
        25, min_angle=-180, max_angle=180,
        min_pulse_width=0.0005, max_pulse_width=0.0025, initial_angle=None
    )
    servo.angle = -60; time.sleep(0.45); servo.detach()
    time.sleep(1.0)
    servo.angle = 55; time.sleep(0.45); servo.detach()
    servo.close()
    print("  -> Đã quay Servo Mở (-60°) rồi Đóng (55°).")
    results["Servo (GPIO25)"] = "ĐÃ XUẤT TÍN HIỆU (kiểm tra mắt)"
  except Exception as e:
    print(f"  -> LỖI Servo: {e}")
    results["Servo (GPIO25)"] = f"LỖI ({e})"

  # --- 8. ĐỘNG CƠ DC + L298N ---
  print("\n[8/8] Kiểm tra Động cơ DC + L298N (ENA=18, IN1=27, IN2=22)...")
  lcd.show("8/8: L298N QUAT", "Quay thuan 2s...")
  try:
    in1 = OutputDevice(27, initial_value=False)
    in2 = OutputDevice(22, initial_value=False)
    ena = PWMOutputDevice(18, initial_value=0, frequency=1000)
    in1.on(); in2.off(); ena.value = 1.0
    time.sleep(2.0)
    in1.off(); ena.value = 0
    time.sleep(0.5)
    lcd.show("8/8: L298N QUAT", "Quay nguoc 2s...")
    in1.off(); in2.on(); ena.value = 1.0
    time.sleep(2.0)
    in2.off(); ena.value = 0
    for d in (in1, in2, ena):
      d.close()
    print("  -> Đã quay thuận 2s và quay ngược 2s.")
    results["L298N DC (18,27,22)"] = "ĐÃ XUẤT TÍN HIỆU (kiểm tra mắt)"
  except Exception as e:
    print(f"  -> LỖI L298N: {e}")
    results["L298N DC (18,27,22)"] = f"LỖI ({e})"

  # --- TỔNG KẾT ---
  print("\n" + "=" * 60)
  print("  BẢNG TỔNG KẾT KIỂM TRA PHẦN CỨNG")
  print("=" * 60)
  for k, v in results.items():
    print(f"  - {k:<22}: {v}")
  if lcd.addr is not None:
    if dht_ok:
      lcd.show("TEST HOAN TAT!", f"T:{temp}C H:{hum}%")
    else:
      lcd.show("TEST HOAN TAT!", "Xem ket qua SSH")


if __name__ == "__main__":
  main()

