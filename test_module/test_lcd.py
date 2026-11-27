"""Test LCD 1602 (hoặc 2004) có module I2C (chip PCF8574) trên Raspberry Pi 4.

Dây nối:  VCC->5V (Pin 2/4) | GND->GND (Pin 6/9/14...) | SDA->GPIO2 (Pin 3) | SCL->GPIO3 (Pin 5)

Chạy:
    /home/generic/labs/CK/.env/bin/python test_lcd.py          # địa chỉ mặc định 0x27
    /home/generic/labs/CK/.env/bin/python test_lcd.py 0x3F     # nếu i2cdetect báo 3f
"""
import sys
import time
import datetime
from smbus2 import SMBus

ADDR = int(sys.argv[1], 16) if len(sys.argv) > 1 else 0x27
COLS = 16
BACKLIGHT = 0x08
ENABLE = 0x04


class LCD:

  def __init__(self, addr=ADDR, bus=1):
    self.bus = SMBus(bus)
    self.addr = addr
    for b in (0x03, 0x03, 0x03, 0x02):  # chuyển sang chế độ 4 bit
      self._write4(b << 4)
      time.sleep(0.005)
    self._cmd(0x28)  # 4 bit, 2 dòng, font 5x8
    self._cmd(0x0C)  # bật hiển thị, tắt con trỏ
    self._cmd(0x06)
    self.clear()

  def _write4(self, data):
    self.bus.write_byte(self.addr, data | BACKLIGHT)
    self.bus.write_byte(self.addr, data | ENABLE | BACKLIGHT)
    time.sleep(0.0005)
    self.bus.write_byte(self.addr, (data & ~ENABLE) | BACKLIGHT)
    time.sleep(0.0001)

  def _send(self, value, mode):
    self._write4((value & 0xF0) | mode)
    self._write4(((value << 4) & 0xF0) | mode)

  def _cmd(self, value):
    self._send(value, 0)

  def clear(self):
    self._cmd(0x01)
    time.sleep(0.003)

  def show(self, text, line=0):
    self._cmd(0x80 | (0x00, 0x40, 0x14, 0x54)[line])
    for ch in text.ljust(COLS)[:COLS]:
      self._send(ord(ch), 1)

  def backlight(self, on):
    self.bus.write_byte(self.addr, BACKLIGHT if on else 0x00)


try:
  lcd = LCD()
  lcd.show("LAB MANAGER", 0)
  lcd.show("LCD I2C OK!", 1)
  print(f"Đã ghi chữ lên LCD (địa chỉ 0x{ADDR:02X}). Quan sát màn hình...")
  time.sleep(3)
  for _ in range(10):
    lcd.show("Gio: " + datetime.datetime.now().strftime("%H:%M:%S"), 0)
    lcd.show("Dem: " + str(_ + 1), 1)
    time.sleep(1)
  lcd.backlight(False); time.sleep(1); lcd.backlight(True)
  lcd.clear()
  print("Xong. Nếu màn sáng mà không có chữ, vặn biến trở xanh phía sau để chỉnh độ tương phản.")
except OSError as e:
  print("LỖI I2C:", e)
  print("Kiểm tra: đã bật I2C chưa, dây SDA/SCL, và địa chỉ (chạy: i2cdetect -y 1).")
except KeyboardInterrupt:
  pass

