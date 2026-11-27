import json
import time
import adafruit_dht
import board
from gpiozero import DigitalInputDevice
import paho.mqtt.client as mqtt

# ==================== CẤU HÌNH THINGSBOARD ====================
THINGSBOARD_HOST = "thingsboard.cloud"  # Hoặc IP máy chủ ThingsBoard cục bộ
ACCESS_TOKEN = "G8rbk1QKce7H7iqHIY68"  # Dán Access Token của bạn vào đây
PORT = 1883
TELEMETRY_TOPIC = "v1/devices/me/telemetry"

# ==================== CẤU HÌNH PHẦN CỨNG ====================
# 1. DHT11 nối DATA vào GPIO4 (Physical Pin 7)
dht_sensor = adafruit_dht.DHT11(board.D4)

# 2. MQ-2 nối DO vào GPIO17 (Physical Pin 11 - qua mạch chia áp)
# Chân DO hầu hết kéo LOW (0) khi phát hiện khí/khói
mq2_sensor = DigitalInputDevice(17)

# Biến lưu trữ giá trị hợp lệ gần nhất của DHT11
last_valid_temp = None
last_valid_hum = None


# ==================== MQTT CALLBACKS ====================
def on_connect(client, userdata, flags, rc):
  if rc == 0:
    print("[MQTT] Kết nối thành công tới ThingsBoard!")
  else:
    print(f"[MQTT] Kết nối thất bại, mã lỗi rc = {rc}")


client = mqtt.Client()
client.username_pw_set(ACCESS_TOKEN)
client.on_connect = on_connect

try:
  client.connect(THINGSBOARD_HOST, PORT, keepalive=60)
  client.loop_start()
except Exception as e:
  print(f"[ERROR] Không thể kết nối tới Broker ThingsBoard: {e}")
  exit(1)

print("\n--- BẮT ĐẦU ĐỌC CẢM BIẾN (DHT11 + MQ-2) VÀ GỬI LÊN THINGSBOARD ---")
print("Nhấn Ctrl+C để dừng chương trình.\n")

try:
  while True:
    # ---------------- 1. ĐỌC CẢM BIẾN DHT11 ----------------
    dht_read_success = False
    try:
      raw_temp = dht_sensor.temperature
      raw_hum = dht_sensor.humidity

      # Kiểm tra giá trị hợp lệ theo dải đo vật lý của DHT11 (0-50°C, 20-90% RH)
      if raw_temp is not None and raw_hum is not None:
        if 0 <= raw_temp <= 60 and 10 <= raw_hum <= 100:
          last_valid_temp = round(float(raw_temp), 1)
          last_valid_hum = round(float(raw_hum), 1)
          dht_read_success = True
    except RuntimeError as e:
      # Lỗi timing hoặc checksum xảy ra ngẫu nhiên trên DHT11, in thông báo ngắn
      print(f"[DHT11 Retry] Lỗi đọc xung ({e.args[0]}), dùng giá trị trước đó.")
    except Exception as e:
      print(f"[DHT11 Critical Error] {e}")

    # ---------------- 2. ĐỌC CẢM BIẾN MQ-2 ----------------
    # Chân DO bình thường ở mức 1 (Active), khi có khói/gas kéo về 0
    gas_detected = not mq2_sensor.is_active

    # ---------------- 3. ĐÓNG GÓI TELEMETRY ----------------
    payload = {
        "gas_detected": gas_detected,
        "air_status": "DANGER" if gas_detected else "SAFE",
    }

    # Bổ sung nhiệt độ và độ ẩm vào payload
    if last_valid_temp is not None and last_valid_hum is not None:
      payload["temperature"] = last_valid_temp
      payload["humidity"] = last_valid_hum

    # ---------------- 4. GỬI DỮ LIỆU LÊN THINGSBOARD ----------------
    client.publish(TELEMETRY_TOPIC, json.dumps(payload), qos=1)

    status_str = f"Nhiệt độ: {payload.get('temperature', 'Chưa có')}°C | Độ ẩm: {payload.get('humidity', 'Chưa có')}%"
    gas_str = "CÓ KHÓI/GAS!" if gas_detected else "An toàn"
    print(f"[SENT] {status_str} | Khí gas: {gas_str}")

    # DHT11 cần tối thiểu 2 đến 3 giây giữa hai lần đọc liên tiếp
    time.sleep(3)

except KeyboardInterrupt:
  print("\n[STOP] Đang giải phóng tài nguyên và ngắt kết nối...")
  dht_sensor.exit()
  client.loop_stop()
  client.disconnect()
  print("[STOP] Hoàn tất dừng chương trình.")