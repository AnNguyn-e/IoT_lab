import datetime
import glob
import json
import os
import threading
import time
import unicodedata
import adafruit_dht
import board
import cv2
from flask import Flask, Response, jsonify, render_template, request
from gpiozero import AngularServo, DigitalInputDevice, OutputDevice, PWMOutputDevice
import numpy as np
import paho.mqtt.client as mqtt
from smbus2 import SMBus

# ==============================================================================
# 1. CẤU HÌNH HỆ THỐNG & PHẦN CỨNG RASPBERRY PI 4
# ==============================================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(BASE_DIR, "models")
KNOWN_FACES_DIR = os.path.join(BASE_DIR, "known_faces")
LOGS_DIR = os.path.join(BASE_DIR, "logs")

os.makedirs(MODELS_DIR, exist_ok=True)
os.makedirs(KNOWN_FACES_DIR, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)

# Cấu hình ThingsBoard
THINGSBOARD_HOST = "thingsboard.cloud"
ACCESS_TOKEN = "G8rbk1QKce7H7iqHIY68"
PORT = 1883
TELEMETRY_TOPIC = "v1/devices/me/telemetry"
RPC_REQUEST_TOPIC = "v1/devices/me/rpc/request/+"

# Cấu hình chân GPIO (BCM numbering) khớp với phần cứng đã kiểm tra
DHT_PIN = board.D4       # GPIO4  (Pin 7)  - Cảm biến nhiệt độ & độ ẩm DHT11
MQ2_GPIO = 17            # GPIO17 (Pin 11) - Cảm biến khí gas/khói MQ-2 (DO)

# Động cơ DC (Quạt thông gió) nối qua mạch L298N
L298N_ENA_GPIO = 18      # GPIO18 (Pin 12) - L298N ENA
L298N_IN1_GPIO = 27      # GPIO27 (Pin 13) - L298N IN1
L298N_IN2_GPIO = 22      # GPIO22 (Pin 15) - L298N IN2

# Đèn, Còi, Servo Cửa
LIGHT_GPIO = 23          # GPIO23 (Pin 16) - Đèn LED / Relay Đèn
LIGHT_ACTIVE_HIGH = True # Đổi thành False nếu module Relay đèn kích mức LOW
BUZZER_GPIO = 24         # GPIO24 (Pin 18) - Còi báo động (hỗ trợ cả Active & Passive)
SERVO_GPIO = 25          # GPIO25 (Pin 22) - Servo mở cửa (SG90 / MG90S)
SERVO_CLOSE_ANGLE = 55   # Góc ĐÓNG cửa (đã căn chỉnh trong test_servo.py)
SERVO_OPEN_ANGLE = -60   # Góc MỞ cửa (đã căn chỉnh trong test_servo.py)
SERVO_STEP_DEG = 3       # Bước xoay mỗi lần (độ)
SERVO_STEP_DELAY = 0.025 # Độ trễ mỗi bước (giây)

RECOGNITION_THRESHOLD = 0.38
ADMIN_FALLBACK_PIN = "1234"
WEB_PORT = 5000


def strip_vietnamese(text):
  """Chuyển tiếng Việt có dấu thành không dấu ASCII cho màn hình LCD 1602."""
  if not text:
    return ""
  text = str(text).replace("đ", "d").replace("Đ", "D")
  nfkd = unicodedata.normalize("NFKD", text)
  return "".join(c for c in nfkd if not unicodedata.combining(c) and 32 <= ord(c) <= 126)


# ==============================================================================
# 2. MODULE ĐIỀU KHIỂN MÀN HÌNH LCD 1602 I2C (0x27 / 0x3F)
# ==============================================================================
class LabLCD:
  def __init__(self):
    self.lock = threading.Lock()
    self.bus = None
    self.addr = None
    self.priority_until = 0.0
    self.priority_lines = ("", "")
    self._last_written = (None, None)

    for candidate in (0x27, 0x3F):
      try:
        bus = SMBus(1)
        bus.write_byte(candidate, 0x08)
        self.bus = bus
        self.addr = candidate
        break
      except Exception:
        pass

    if self.bus is not None:
      try:
        for b in (0x03, 0x03, 0x03, 0x02):
          self._w4(b << 4)
          time.sleep(0.005)
        self._cmd(0x28)  # 4-bit, 2 dòng
        self._cmd(0x0C)  # bật màn hình, tắt con trỏ
        self._cmd(0x06)
        self.clear()
        self.write_lines("SMART LAB SYSTEM", "Khoi dong OK...")
        print(f"[LCD] Đã khởi tạo LCD 1602 I2C tại địa chỉ 0x{self.addr:02X}.")
      except Exception as e:
        print(f"[LCD Warning] Lỗi khởi tạo LCD: {e}")
        self.bus = None
    else:
      print("[LCD Warning] Không tìm thấy LCD I2C (0x27 / 0x3F).")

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
    if self.bus is None:
      return
    with self.lock:
      try:
        self._cmd(0x01)
        time.sleep(0.003)
        self._last_written = (None, None)
      except Exception:
        pass

  def write_lines(self, line1="", line2=""):
    if self.bus is None:
      return
    l1 = strip_vietnamese(line1).ljust(16)[:16]
    l2 = strip_vietnamese(line2).ljust(16)[:16]
    with self.lock:
      if (l1, l2) == self._last_written:
        return
      try:
        self._cmd(0x80)
        for ch in l1:
          self._send(ord(ch), 1)
        self._cmd(0xC0)
        for ch in l2:
          self._send(ord(ch), 1)
        self._last_written = (l1, l2)
      except Exception:
        pass

  def show_priority(self, line1, line2, duration=4.5, web_text=None):
    """Hiển thị thông báo sự kiện ưu tiên đồng thời lên cả LCD 1602 và trang Web."""
    now = time.time()
    with self.lock:
      self.priority_lines = (line1, line2)
      self.priority_until = now + duration
    self.write_lines(line1, line2)
    try:
      with state_lock:
        lab_state["last_notification"] = {
            "line1": line1,
            "line2": line2,
            "text": web_text or f"{line1} — {line2}",
            "time": datetime.datetime.now().strftime("%H:%M:%S"),
            "until": now + max(duration, 6.0),
        }
    except NameError:
      pass

  def is_showing_priority(self):
    with self.lock:
      return time.time() < self.priority_until


lcd = LabLCD()

# ==============================================================================
# 3. TRẠNG THÁI TOÀN CỤC CỦA PHÒNG LAB
# ==============================================================================
state_lock = threading.Lock()
lab_state = {
    "temperature": None,
    "humidity": None,
    "gas_detected": False,
    "air_status": "SAFE",
    "door_open": False,
    "light_on": False,
    "fan_on": False,
    "buzzer_on": False,
    "warning_soon_alarm": False,
    "warning_tenant_name": "",
    "time_expired_alarm": False,
    "expired_tenant_name": "",
    "camera_connected": False,
    "camera_device": "Đang dò tìm...",
    "lcd_connected": lcd.addr is not None,
    "mqtt_connected": False,
    "live_faces": [],
    "access_logs": [],
    "last_notification": {"line1": "", "line2": "", "text": "", "time": "", "until": 0.0},
}

latest_raw_frame = None
latest_annotated_jpeg = None
frame_lock = threading.Lock()

# ==============================================================================
# 4. KHỞI TẠO GPIO
# ==============================================================================
dht_sensor = None
mq2_sensor = None
door_servo = None
buzzer_dev = None
light_dev = None
l298n_ena = None
l298n_in1 = None
l298n_in2 = None

try:
  dht_sensor = adafruit_dht.DHT11(DHT_PIN)
  print("[GPIO] Đã khởi tạo DHT11 trên GPIO4 (Pin 7).")
except Exception as e:
  print(f"[GPIO Warning] DHT11: {e}")

try:
  mq2_sensor = DigitalInputDevice(MQ2_GPIO)
  print(f"[GPIO] Đã khởi tạo MQ-2 trên GPIO{MQ2_GPIO} (Pin 11).")
except Exception as e:
  print(f"[GPIO Warning] MQ-2: {e}")

try:
  l298n_in1 = OutputDevice(L298N_IN1_GPIO, active_high=True, initial_value=False)
  l298n_in2 = OutputDevice(L298N_IN2_GPIO, active_high=True, initial_value=False)
  l298n_ena = OutputDevice(L298N_ENA_GPIO, active_high=True, initial_value=False)
  print(
      f"[GPIO] Đã khởi tạo L298N: IN1=GPIO{L298N_IN1_GPIO}, "
      f"IN2=GPIO{L298N_IN2_GPIO}, ENA=GPIO{L298N_ENA_GPIO}."
  )
except Exception as e:
  print(f"[GPIO Warning] L298N GPIO: {e}")

try:
  light_dev = OutputDevice(
      LIGHT_GPIO, active_high=LIGHT_ACTIVE_HIGH, initial_value=False
  )
  print(f"[GPIO] Đã khởi tạo Đèn trên GPIO{LIGHT_GPIO} (Pin 16).")
except Exception as e:
  print(f"[GPIO Warning] Light GPIO: {e}")

try:
  # Dùng PWM 2kHz với duty 50% để cả Active Buzzer và Passive Buzzer đều kêu rõ
  buzzer_dev = PWMOutputDevice(BUZZER_GPIO, frequency=2000, initial_value=0)
  print(f"[GPIO] Đã khởi tạo Còi Buzzer trên GPIO{BUZZER_GPIO} (Pin 18).")
except Exception as e:
  print(f"[GPIO Warning] Buzzer GPIO: {e}")

try:
  door_servo = AngularServo(
      SERVO_GPIO,
      min_angle=-180,
      max_angle=180,
      min_pulse_width=0.0005,
      max_pulse_width=0.0025,
      initial_angle=None,
  )
  door_servo.angle = SERVO_CLOSE_ANGLE
  time.sleep(0.45)
  door_servo.detach()
  print(
      f"[GPIO] Đã khởi tạo Servo mở cửa trên GPIO{SERVO_GPIO} (Pin 22) "
      f"[Đóng={SERVO_CLOSE_ANGLE}°, Mở={SERVO_OPEN_ANGLE}°]."
  )
except Exception as e:
  print(f"[GPIO Warning] Servo GPIO: {e}")

servo_lock = threading.Lock()
current_servo_angle = SERVO_CLOSE_ANGLE


def move_servo_smooth(target_angle):
  """Quay servo từ từ sang góc đích rồi ngắt xung để hết rung/nóng."""
  global current_servo_angle
  if door_servo is None:
    return
  with servo_lock:
    try:
      start = current_servo_angle
      if start == target_angle:
        door_servo.angle = target_angle
        time.sleep(0.25)
        door_servo.detach()
        return
      step = SERVO_STEP_DEG if target_angle > start else -SERVO_STEP_DEG
      angle = start
      while (step > 0 and angle < target_angle) or (
          step < 0 and angle > target_angle
      ):
        angle += step
        if (step > 0 and angle > target_angle) or (
            step < 0 and angle < target_angle
        ):
          angle = target_angle
        door_servo.angle = angle
        time.sleep(SERVO_STEP_DELAY)
      current_servo_angle = target_angle
      time.sleep(0.15)
      door_servo.detach()
    except Exception as e:
      print(f"[Servo Error] {e}")


def beep_buzzer(times=3, on_sec=0.2, off_sec=0.2):
  """Kêu còi bíp ngắn nhắc nhở (không làm kẹt luồng chính)."""
  def _run():
    if buzzer_dev is None:
      return
    try:
      for _ in range(times):
        buzzer_dev.value = 0.5
        time.sleep(on_sec)
        buzzer_dev.value = 0
        time.sleep(off_sec)
      # Khôi phục trạng thái nếu buzzer đang được bật thủ công/báo hết giờ
      with state_lock:
        if lab_state["buzzer_on"]:
          buzzer_dev.value = 0.5
    except Exception:
      pass

  threading.Thread(target=_run, daemon=True).start()


def set_hardware_output(device_name, turn_on):
  """Điều khiển chân GPIO tương ứng và cập nhật trạng thái."""
  turn_on = bool(turn_on)
  with state_lock:
    if device_name == "door":
      lab_state["door_open"] = turn_on
    elif device_name == "light":
      lab_state["light_on"] = turn_on
    elif device_name == "fan":
      lab_state["fan_on"] = turn_on
    elif device_name == "buzzer":
      lab_state["buzzer_on"] = turn_on
      if not turn_on:
        lab_state["time_expired_alarm"] = False
        lab_state["warning_soon_alarm"] = False
    else:
      return False

  if device_name == "door":
    target = SERVO_OPEN_ANGLE if turn_on else SERVO_CLOSE_ANGLE
    threading.Thread(target=move_servo_smooth, args=(target,), daemon=True).start()
    return True

  if device_name == "fan":
    try:
      if turn_on:
        if l298n_in1 is not None:
          l298n_in1.on()
        if l298n_in2 is not None:
          l298n_in2.off()
        if l298n_ena is not None:
          l298n_ena.on()
      else:
        if l298n_in1 is not None:
          l298n_in1.off()
        if l298n_in2 is not None:
          l298n_in2.off()
        if l298n_ena is not None:
          l298n_ena.off()
    except Exception:
      pass
    return True

  if device_name == "light" and light_dev is not None:
    try:
      light_dev.on() if turn_on else light_dev.off()
    except Exception:
      pass
    return True

  if device_name == "buzzer" and buzzer_dev is not None:
    try:
      buzzer_dev.value = 0.5 if turn_on else 0
    except Exception:
      pass
    return True

  return True


def add_log(actor, action, detail=""):
  now_str = datetime.datetime.now().strftime("%H:%M:%S %d/%m/%Y")
  entry = {"time": now_str, "actor": actor, "action": action, "detail": detail}
  with state_lock:
    lab_state["access_logs"].insert(0, entry)
    if len(lab_state["access_logs"]) > 50:
      lab_state["access_logs"].pop()


# ==============================================================================
# 5. KẾT NỐI MQTT THINGSBOARD
# ==============================================================================
mqtt_client = mqtt.Client()
mqtt_client.username_pw_set(ACCESS_TOKEN)


def publish_telemetry(extra=None):
  with state_lock:
    if not lab_state["mqtt_connected"]:
      return
    payload = {
        "gas_detected": lab_state["gas_detected"],
        "air_status": lab_state["air_status"],
        "door_open": lab_state["door_open"],
        "light_on": lab_state["light_on"],
        "fan_on": lab_state["fan_on"],
        "buzzer_on": lab_state["buzzer_on"],
        "warning_soon_alarm": lab_state["warning_soon_alarm"],
        "time_expired_alarm": lab_state["time_expired_alarm"],
    }
    if lab_state["temperature"] is not None:
      payload["temperature"] = lab_state["temperature"]
    if lab_state["humidity"] is not None:
      payload["humidity"] = lab_state["humidity"]
    if extra:
      payload.update(extra)
  try:
    mqtt_client.publish(TELEMETRY_TOPIC, json.dumps(payload), qos=1)
  except Exception as e:
    print(f"[MQTT Publish Error] {e}")


def on_mqtt_connect(client, userdata, flags, rc):
  if rc == 0:
    print("[MQTT] Kết nối thành công tới ThingsBoard!")
    with state_lock:
      lab_state["mqtt_connected"] = True
    client.subscribe(RPC_REQUEST_TOPIC)
  else:
    with state_lock:
      lab_state["mqtt_connected"] = False


def on_mqtt_disconnect(client, userdata, rc):
  with state_lock:
    lab_state["mqtt_connected"] = False


def on_mqtt_message(client, userdata, msg):
  try:
    data = json.loads(msg.payload.decode("utf-8"))
    method = data.get("method", "")
    params = data.get("params", False)
    if method == "setDoor":
      set_hardware_output("door", bool(params))
    elif method == "setLight":
      set_hardware_output("light", bool(params))
    elif method == "setFan":
      set_hardware_output("fan", bool(params))
    elif method == "setBuzzer":
      set_hardware_output("buzzer", bool(params))
    publish_telemetry()
  except Exception as e:
    print(f"[MQTT RPC Error] {e}")


mqtt_client.on_connect = on_mqtt_connect
mqtt_client.on_disconnect = on_mqtt_disconnect
mqtt_client.on_message = on_mqtt_message


# ==============================================================================
# 6. QUẢN LÝ KHUÔN MẶT & LỊCH THUÊ PHÒNG LAB (ADMIN & USER)
# ==============================================================================
def _fmt_ts(ts):
  if not ts or ts <= 0:
    return ""
  return datetime.datetime.fromtimestamp(ts).strftime("%H:%M %d/%m")


class FaceAndRentalManager:
  def __init__(self):
    self.lock = threading.Lock()
    self.yunet_path = os.path.join(MODELS_DIR, "face_detection_yunet_2023mar.onnx")
    self.sface_path = os.path.join(MODELS_DIR, "face_recognition_sface_2021dec.onnx")
    self.detector = None
    self.recognizer = None
    self.metadata_file = os.path.join(KNOWN_FACES_DIR, "users.json")
    self.users = {}

    self._init_models()
    self.reload_users()

  def _init_models(self):
    try:
      self.detector = cv2.FaceDetectorYN.create(
          self.yunet_path,
          "",
          (320, 240),
          score_threshold=0.65,
          nms_threshold=0.3,
          top_k=5000,
      )
      self.recognizer = cv2.FaceRecognizerSF.create(self.sface_path, "")
      print("[FACE AI] Đã kích hoạt mô hình OpenCV YuNet + SFace.")
    except Exception as e:
      print(f"[FACE AI Error] Không thể khởi tạo mô hình: {e}")

  def _load_meta(self):
    if os.path.exists(self.metadata_file):
      try:
        with open(self.metadata_file, "r", encoding="utf-8") as f:
          return json.load(f)
      except Exception:
        return {}
    return {}

  def _save_meta(self, meta):
    with open(self.metadata_file, "w", encoding="utf-8") as f:
      json.dump(meta, f, ensure_ascii=False, indent=2)

  def _extract_largest_face(self, bgr_img):
    if bgr_img is None or bgr_img.size == 0 or self.detector is None:
      return None, None
    h, w = bgr_img.shape[:2]
    self.detector.setInputSize((w, h))
    _, faces = self.detector.detect(bgr_img)
    if faces is None or len(faces) == 0:
      return None, None
    best = max(faces, key=lambda f: f[2] * f[3])
    aligned = self.recognizer.alignCrop(bgr_img, best)
    feat = self.recognizer.feature(aligned)
    x, y, bw, bh = [int(v) for v in best[:4]]
    return (x, y, bw, bh), feat

  def _compute_rental_status(self, u, now):
    """Trả về (status, remaining_seconds, total_seconds).

    status: 'ADMIN' | 'UPCOMING' | 'ACTIVE' | 'WARNING' | 'EXPIRED'
    """
    if u["role"] == "ADMIN":
      return "ADMIN", 0, 0
    start_at = float(u.get("start_at", 0.0))
    expires_at = float(u.get("expires_at", 0.0))
    total = max(1.0, expires_at - start_at) if start_at > 0 else max(60.0, float(u.get("duration_minutes", 15)) * 60.0)
    if start_at > 0 and now < start_at:
      return "UPCOMING", int(expires_at - start_at), int(total)
    if now >= expires_at:
      return "EXPIRED", 0, int(total)
    rem = int(expires_at - now)
    # Ngưỡng cảnh báo sắp hết giờ: 60s nếu thuê >= 3 phút, hoặc 30% (tối thiểu 15s) nếu thuê ngắn demo
    warn_sec = 60 if total >= 180 else max(15, int(total * 0.3))
    if rem <= warn_sec:
      return "WARNING", rem, int(total)
    return "ACTIVE", rem, int(total)

  def reload_users(self):
    with self.lock:
      meta = self._load_meta()
      loaded = {}
      for user_dir in sorted(glob.glob(os.path.join(KNOWN_FACES_DIR, "*"))):
        if not os.path.isdir(user_dir):
          continue
        uid = os.path.basename(user_dir)
        info = meta.get(uid)
        if not info:
          continue
        img_paths = sorted(
            glob.glob(os.path.join(user_dir, "*.jpg"))
            + glob.glob(os.path.join(user_dir, "*.png"))
        )
        embeddings = []
        for p in img_paths:
          img = cv2.imread(p)
          if img is None:
            continue
          _, feat = self._extract_largest_face(img)
          if feat is not None:
            embeddings.append(feat)
        if embeddings:
          expires_at = float(info.get("expires_at", 0.0))
          dur_min = float(info.get("duration_minutes", 30))
          start_at = float(info.get("start_at", 0.0))
          if info.get("role") == "TENANT" and start_at <= 0 and expires_at > 0:
            start_at = expires_at - dur_min * 60.0
          loaded[uid] = {
              "id": uid,
              "name": info.get("name", uid),
              "code": info.get("code", ""),
              "role": info.get("role", "TENANT"),
              "duration_minutes": dur_min,
              "start_at": start_at,
              "expires_at": expires_at,
              "warned_soon": bool(info.get("warned_soon", False)),
              "expired_alerted": bool(info.get("expired_alerted", False)),
              "created_at": info.get("created_at", ""),
              "embeddings": embeddings,
          }
      self.users = loaded
      print(f"[FACE AI] Đã nạp {len(self.users)} tài khoản khuôn mặt.")

  def register_person(
      self, name, code, role, schedule_mode, duration_minutes, start_iso, end_iso, bgr_img
  ):
    if bgr_img is None:
      return False, "Không thu được hình ảnh từ Camera USB!", None

    with self.lock:
      bbox, feat = self._extract_largest_face(bgr_img)
      if bbox is None or feat is None:
        return (
            False,
            "Không tìm thấy khuôn mặt rõ ràng trước Camera! Vui lòng nhìn thẳng vào Camera.",
            None,
        )

    role = "ADMIN" if role == "ADMIN" else "TENANT"
    now = time.time()
    start_at = 0.0
    expires_at = 0.0
    dur_min = 0.0

    if role == "TENANT":
      if schedule_mode == "schedule" and start_iso and end_iso:
        try:
          dt_start = datetime.datetime.fromisoformat(start_iso)
          dt_end = datetime.datetime.fromisoformat(end_iso)
          start_at = dt_start.timestamp()
          expires_at = dt_end.timestamp()
          if expires_at <= start_at:
            return False, "Thời gian kết thúc phải lớn hơn thời gian bắt đầu!", None
          dur_min = round((expires_at - start_at) / 60.0, 1)
        except Exception:
          return False, "Định dạng ngày giờ đặt lịch không hợp lệ!", None
      else:
        dur_min = max(0.5, float(duration_minutes or 30))
        start_at = now
        expires_at = now + dur_min * 60.0

    safe_prefix = "admin" if role == "ADMIN" else "tenant"
    clean_name = "".join(c if c.isalnum() else "_" for c in strip_vietnamese(name.strip()))
    uid = f"{safe_prefix}_{clean_name}_{int(now)}"
    user_dir = os.path.join(KNOWN_FACES_DIR, uid)
    os.makedirs(user_dir, exist_ok=True)
    cv2.imwrite(os.path.join(user_dir, "face_1.jpg"), bgr_img)

    meta = self._load_meta()
    meta[uid] = {
        "name": name.strip(),
        "code": code.strip(),
        "role": role,
        "duration_minutes": dur_min,
        "start_at": start_at,
        "expires_at": expires_at,
        "warned_soon": False,
        "expired_alerted": False,
        "created_at": datetime.datetime.now().strftime("%H:%M:%S %d/%m/%Y"),
    }
    self._save_meta(meta)
    self.reload_users()

    if role == "ADMIN":
      lcd.show_priority("DA DANG KY ADMIN", f"Ten: {name.strip()}", 4.0)
      return True, f"Đã đăng ký khuôn mặt ADMIN cho '{name}' thành công!", uid
    else:
      lcd.show_priority("DA CAP LICH THUE", f"{name.strip()} ({dur_min:g}p)", 4.0)
      return (
          True,
          f"Đã cấp lịch thuê cho '{name}' ({_fmt_ts(start_at)} -> {_fmt_ts(expires_at)})!",
          uid,
      )

  def extend_rental(self, uid, extra_minutes):
    with self.lock:
      meta = self._load_meta()
      if uid not in meta:
        return False, "Không tìm thấy người thuê!"
      extra_sec = float(extra_minutes) * 60.0
      now = time.time()
      if meta[uid].get("expires_at", 0) < now:
        meta[uid]["start_at"] = now
        meta[uid]["expires_at"] = now + extra_sec
      else:
        meta[uid]["expires_at"] = float(meta[uid]["expires_at"]) + extra_sec
      meta[uid]["warned_soon"] = False
      meta[uid]["expired_alerted"] = False
      self._save_meta(meta)
      if uid in self.users:
        self.users[uid]["start_at"] = meta[uid]["start_at"]
        self.users[uid]["expires_at"] = meta[uid]["expires_at"]
        self.users[uid]["warned_soon"] = False
        self.users[uid]["expired_alerted"] = False
      return True, f"Đã gia hạn thêm {extra_minutes:g} phút cho {meta[uid]['name']}."

  def delete_user(self, uid):
    user_dir = os.path.join(KNOWN_FACES_DIR, os.path.basename(uid))
    if os.path.exists(user_dir):
      for f in glob.glob(os.path.join(user_dir, "*")):
        try:
          os.remove(f)
        except Exception:
          pass
      try:
        os.rmdir(user_dir)
      except Exception:
        pass
    with self.lock:
      meta = self._load_meta()
      removed = meta.pop(uid, None)
      self._save_meta(meta)
    self.reload_users()
    if removed:
      return True, f"Đã xoá '{removed.get('name', uid)}'."
    return False, "Không tìm thấy người dùng."

  def is_tenant_active(self, uid):
    """Kiểm tra chặt chẽ quyền điều khiển của User: CHỈ trả về True khi đang trong khung giờ thuê."""
    now = time.time()
    with self.lock:
      u = self.users.get(uid)
      if not u:
        return False, "Tài khoản không tồn tại hoặc đã bị Admin thu hồi!"
      if u["role"] == "ADMIN":
        return True, "OK"
      status, rem, _ = self._compute_rental_status(u, now)
      if status in ("ACTIVE", "WARNING") and rem > 0:
        return True, "OK"
      if status == "UPCOMING":
        return False, f"Chưa đến giờ thuê phòng (Bắt đầu lúc {_fmt_ts(u['start_at'])})!"
      return False, "Đã hết thời gian thuê phòng Lab! Quyền điều khiển đã bị khoá."

  def get_current_active_tenant(self):
    """Trả về người thuê đang trong khung giờ hoạt động, hoặc lịch sắp tới gần nhất (để hiển thị lên LCD)."""
    now = time.time()
    upcoming = None
    with self.lock:
      for u in self.users.values():
        if u["role"] == "TENANT":
          status, rem, _ = self._compute_rental_status(u, now)
          if status in ("ACTIVE", "WARNING"):
            return u["name"], rem, status
          if status == "UPCOMING":
            if upcoming is None or u["start_at"] < upcoming["start_at"]:
              upcoming = u
    if upcoming is not None:
      return upcoming["name"], int(upcoming["start_at"]), "UPCOMING"
    return None, 0, "IDLE"

  def detect_and_match_frame(self, bgr_frame):
    results = []
    if bgr_frame is None or self.detector is None:
      return results

    with self.lock:
      h, w = bgr_frame.shape[:2]
      scale = 320.0 / float(w) if w > 320 else 1.0
      sw, sh = int(w * scale), int(h * scale)
      small = cv2.resize(bgr_frame, (sw, sh)) if scale != 1.0 else bgr_frame

      self.detector.setInputSize((sw, sh))
      _, faces = self.detector.detect(small)
      if faces is None:
        return results

      now = time.time()
      for face in faces:
        f_orig = face.copy()
        if scale != 1.0:
          f_orig[:14] = face[:14] / scale
        aligned = self.recognizer.alignCrop(bgr_frame, f_orig)
        feat = self.recognizer.feature(aligned)

        best_user = None
        best_score = 0.0
        for uid, u in self.users.items():
          for ref_emb in u["embeddings"]:
            score = float(
                self.recognizer.match(
                    feat, ref_emb, cv2.FaceRecognizerSF_FR_COSINE
                )
            )
            if score > best_score:
              best_score = score
              if score >= RECOGNITION_THRESHOLD:
                best_user = u

        x, y, bw, bh = [int(v) for v in f_orig[:4]]
        if best_user is not None:
          status, rem_sec, _ = self._compute_rental_status(best_user, now)
          results.append({
              "bbox": (max(0, x), max(0, y), bw, bh),
              "recognized": True,
              "id": best_user["id"],
              "name": best_user["name"],
              "code": best_user["code"],
              "role": best_user["role"],
              "rental_status": status,
              "start_str": _fmt_ts(best_user.get("start_at", 0)),
              "end_str": _fmt_ts(best_user.get("expires_at", 0)),
              "remaining_seconds": rem_sec,
              "is_expired": status == "EXPIRED",
              "score": round(best_score * 100, 1),
          })
        else:
          results.append({
              "bbox": (max(0, x), max(0, y), bw, bh),
              "recognized": False,
              "id": "",
              "name": "Chua dang ky",
              "code": "",
              "role": "UNKNOWN",
              "rental_status": "UNKNOWN",
              "start_str": "",
              "end_str": "",
              "remaining_seconds": 0,
              "is_expired": False,
              "score": round(max(0.0, best_score) * 100, 1),
          })
    return results

  def check_rental_timers(self):
    """Kiểm tra định kỳ 2 mốc cảnh báo: SẮP HẾT GIỜ và ĐÃ HẾT GIỜ."""
    now = time.time()
    warn_list = []
    expired_list = []

    with self.lock:
      meta = self._load_meta()
      changed = False
      for uid, u in self.users.items():
        if u["role"] != "TENANT" or u["expires_at"] <= 0:
          continue
        status, rem, _ = self._compute_rental_status(u, now)

        if status == "WARNING" and not u["warned_soon"]:
          u["warned_soon"] = True
          if uid in meta:
            meta[uid]["warned_soon"] = True
            changed = True
          warn_list.append((u["name"], rem))

        elif status == "EXPIRED" and not u["expired_alerted"]:
          u["expired_alerted"] = True
          if uid in meta:
            meta[uid]["expired_alerted"] = True
            changed = True
          expired_list.append(u["name"])

      if changed:
        self._save_meta(meta)

    for tname, rem in warn_list:
      print(f"[WARNING] Người thuê '{tname}' SẮP HẾT GIỜ THUÊ (còn {rem}s)!")
      with state_lock:
        lab_state["warning_soon_alarm"] = True
        lab_state["warning_tenant_name"] = tname
      beep_buzzer(times=3, on_sec=0.2, off_sec=0.2)
      lcd.show_priority("SAP HET GIO!!", f"{tname[:9]} {rem//60:02d}:{rem%60:02d}", 5.0)
      add_log(tname, "SẮP HẾT GIỜ THUÊ", f"Còn {rem} giây - Đã phát còi nhắc nhở")
      publish_telemetry({"warning_soon_alarm": True, "warning_tenant": tname})

    for tname in expired_list:
      print(f"[ALARM] Người thuê '{tname}' ĐÃ HẾT THỜI GIAN THUÊ! Bật còi & Khoá cửa.")
      with state_lock:
        lab_state["warning_soon_alarm"] = False
        lab_state["time_expired_alarm"] = True
        lab_state["expired_tenant_name"] = tname
      set_hardware_output("buzzer", True)
      set_hardware_output("door", False)
      lcd.show_priority("HET GIO THUE!!", f"Tra Lab: {tname[:7]}", 6.0)
      add_log(tname, "HẾT GIỜ THUÊ PHÒNG", "Tự động bật còi, đóng cửa & khoá quyền User")
      publish_telemetry({"time_expired_alarm": True, "expired_tenant": tname})

  def get_public_user_list(self):
    now = time.time()
    out = []
    with self.lock:
      for uid, u in self.users.items():
        status, rem_sec, _ = self._compute_rental_status(u, now)
        out.append({
            "id": u["id"],
            "name": u["name"],
            "code": u["code"],
            "role": u["role"],
            "rental_status": status,
            "duration_minutes": u["duration_minutes"],
            "start_str": _fmt_ts(u.get("start_at", 0)),
            "end_str": _fmt_ts(u.get("expires_at", 0)),
            "remaining_seconds": rem_sec,
            "is_expired": status == "EXPIRED",
            "created_at": u["created_at"],
        })
    return out


face_manager = FaceAndRentalManager()


# ==============================================================================
# 7. LUỒNG CAMERA USB, CẢM BIẾN & MÀN HÌNH LCD XOAY VÒNG
# ==============================================================================
def find_usb_camera_candidates():
  return [i for i in range(0, 10) if os.path.exists(f"/dev/video{i}")]


def make_placeholder_frame(lines):
  img = np.zeros((480, 640, 3), dtype=np.uint8)
  img[:] = (18, 18, 18)
  cv2.rectangle(img, (16, 16), (624, 464), (0, 107, 255), 2)
  cv2.putText(
      img, "SMART LAB CAMERA - RASPBERRY PI 4", (40, 65),
      cv2.FONT_HERSHEY_SIMPLEX, 0.72, (0, 130, 255), 2,
  )
  y = 150
  for ln in lines:
    cv2.putText(img, ln, (40, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (230, 230, 230), 1)
    y += 40
  return img


def camera_worker():
  global latest_raw_frame, latest_annotated_jpeg
  cap = None
  frame_idx = 0
  detections = []

  while True:
    face_manager.check_rental_timers()

    if cap is None or not cap.isOpened():
      opened = False
      for idx in find_usb_camera_candidates():
        tcap = cv2.VideoCapture(idx, cv2.CAP_V4L2)
        if tcap.isOpened():
          tcap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
          tcap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
          tcap.set(cv2.CAP_PROP_FPS, 15)
          ok, test_f = tcap.read()
          if ok and test_f is not None:
            cap = tcap
            opened = True
            with state_lock:
              lab_state["camera_connected"] = True
              lab_state["camera_device"] = f"/dev/video{idx}"
            print(f"[CAMERA] Đã kết nối USB Camera tại /dev/video{idx}!")
            break
          tcap.release()

      if not opened:
        with state_lock:
          lab_state["camera_connected"] = False
          lab_state["camera_device"] = "Chưa kết nối USB Camera"
        ph = make_placeholder_frame([
            "KHONG TIM THAY TIN HIEU CAMERA USB",
            "Vui long kiem tra day cap USB Camera tren Pi 4.",
        ])
        _, buf = cv2.imencode(".jpg", ph, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
        with frame_lock:
          latest_annotated_jpeg = buf.tobytes()
        time.sleep(2.0)
        continue

    ok, frame = cap.read()
    if not ok or frame is None:
      cap.release()
      cap = None
      time.sleep(1.0)
      continue

    with frame_lock:
      latest_raw_frame = frame.copy()

    frame_idx += 1
    if frame_idx % 3 == 0:
      detections = face_manager.detect_and_match_frame(frame)
      with state_lock:
        lab_state["live_faces"] = detections

    disp = frame.copy()
    for d in detections:
      x, y, bw, bh = d["bbox"]
      st_label = d["rental_status"]
      if d["role"] == "ADMIN":
        color = (0, 120, 255)
        tag = f"[ADMIN] {strip_vietnamese(d['name'])} ({d['score']:.0f}%)"
      elif d["role"] == "TENANT":
        if st_label in ("ACTIVE", "WARNING"):
          color = (240, 240, 240)
          tag = f"[USER] {strip_vietnamese(d['name'])} ({d['score']:.0f}%)"
        elif st_label == "UPCOMING":
          color = (0, 180, 255)
          tag = f"[CHUA TOI GIO] {strip_vietnamese(d['name'])}"
        else:
          color = (40, 40, 230)
          tag = f"[HET GIO] {strip_vietnamese(d['name'])}"
      else:
        color = (130, 130, 130)
        tag = "Khach chua dang ky"

      cv2.rectangle(disp, (x, y), (x + bw, y + bh), color, 2)
      cv2.rectangle(disp, (x, max(0, y - 28)), (x + bw, y), color, -1)
      txt_color = (15, 15, 15) if color == (240, 240, 240) else (255, 255, 255)
      cv2.putText(
          disp, tag, (x + 5, max(18, y - 8)),
          cv2.FONT_HERSHEY_SIMPLEX, 0.52, txt_color, 2,
      )

    _, buf = cv2.imencode(".jpg", disp, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
    with frame_lock:
      latest_annotated_jpeg = buf.tobytes()
    time.sleep(0.02)


def sensor_worker():
  last_temp = None
  last_hum = None

  while True:
    if dht_sensor is not None:
      try:
        t = dht_sensor.temperature
        h = dht_sensor.humidity
        if t is not None and h is not None and 0 <= t <= 60 and 10 <= h <= 100:
          last_temp = round(float(t), 1)
          last_hum = round(float(h), 1)
      except Exception:
        pass

    gas = False
    if mq2_sensor is not None:
      try:
        gas = not mq2_sensor.is_active
      except Exception:
        pass

    with state_lock:
      if last_temp is not None:
        lab_state["temperature"] = last_temp
      if last_hum is not None:
        lab_state["humidity"] = last_hum
      lab_state["gas_detected"] = gas
      lab_state["air_status"] = "DANGER" if gas else "SAFE"

    if gas:
      set_hardware_output("buzzer", True)
      lcd.show_priority("CANH BAO GAS!!", "Kiem tra phong!", 3.5)

    publish_telemetry()
    time.sleep(3.0)


def lcd_worker():
  """Xoay vòng hiển thị thông số phòng Lab lên LCD 1602 mỗi 3 giây khi không có sự kiện ưu tiên."""
  page = 0
  last_switch = 0.0

  while True:
    if lcd.bus is None:
      time.sleep(5.0)
      continue

    if not lcd.is_showing_priority():
      now = time.time()
      if now - last_switch >= 3.0:
        last_switch = now
        with state_lock:
          t = lab_state["temperature"]
          h = lab_state["humidity"]
          gas = lab_state["gas_detected"]
          light_on = lab_state["light_on"]
          fan_on = lab_state["fan_on"]
          door_open = lab_state["door_open"]
          buzzer_on = lab_state["buzzer_on"]

        if page == 0:
          t_str = f"{t:.1f}C" if t is not None else "--.-C"
          h_str = f"{h:.0f}%" if h is not None else "--%"
          g_str = "GAS: NGUY HIEM!" if gas else "Gas: AN TOAN"
          lcd.write_lines(f"T:{t_str}  H:{h_str}", g_str)
        elif page == 1:
          l_s = "ON " if light_on else "OFF"
          f_s = "ON " if fan_on else "OFF"
          d_s = "MO  " if door_open else "DONG"
          b_s = "ON " if buzzer_on else "OFF"
          lcd.write_lines(f"Den:{l_s} Quat:{f_s}", f"Cua:{d_s} Coi:{b_s}")
        else:
          tname, rem, st_rent = face_manager.get_current_active_tenant()
          if tname and st_rent in ("ACTIVE", "WARNING"):
            mm, ss = rem // 60, rem % 60
            prefix = "SAP HET:" if st_rent == "WARNING" else "Con lai:"
            lcd.write_lines(f"Thue: {tname[:10]}", f"{prefix} {mm:02d}:{ss:02d}")
          elif tname and st_rent == "UPCOMING":
            start_hm = datetime.datetime.fromtimestamp(rem).strftime("%H:%M")
            lcd.write_lines(f"Sap toi:{tname[:8]}", f"Tu luc: {start_hm}")
          else:
            lcd.write_lines("Phong Lab: TRONG", "Quet mat de vao")

        page = (page + 1) % 3

    time.sleep(0.5)


# ==============================================================================
# 8. FLASK WEB SERVER & API PHÂN QUYỀN CHẶT CHẼ
# ==============================================================================
app = Flask(__name__, template_folder=os.path.join(BASE_DIR, "templates"))


@app.route("/")
def index():
  return render_template("index.html")


def gen_mjpeg():
  while True:
    with frame_lock:
      b = latest_annotated_jpeg
    if b:
      yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + b + b"\r\n"
    time.sleep(0.06)


@app.route("/video_feed")
def video_feed():
  return Response(gen_mjpeg(), mimetype="multipart/x-mixed-replace; boundary=frame")


@app.route("/api/status")
def api_status():
  face_manager.check_rental_timers()
  with state_lock:
    st = dict(lab_state)
  users = face_manager.get_public_user_list()
  st["users"] = users
  st["has_admin"] = any(u["role"] == "ADMIN" for u in users)
  return jsonify(st)


@app.route("/api/scan_face", methods=["POST"])
def api_scan_face():
  with frame_lock:
    frame = latest_raw_frame.copy() if latest_raw_frame is not None else None

  if frame is None:
    return jsonify({"success": False, "message": "Không nhận được hình ảnh từ Camera USB!"}), 400

  matches = face_manager.detect_and_match_frame(frame)
  if not matches:
    lcd.show_priority("KHONG THAY MAT!", "Nhin thang Cam", 3.0)
    return jsonify({"success": False, "message": "Không thấy khuôn mặt nào trước Camera!"}), 400

  recognized = [m for m in matches if m["recognized"]]
  if not recognized:
    lcd.show_priority("TU CHOI MO CUA!", "Chua dang ky", 4.0)
    add_log("Khách lạ", "QUÉT MẶT THẤT BẠI", "Khuôn mặt chưa được cấp quyền")
    return jsonify({"success": False, "message": "Khuôn mặt CHƯA ĐƯỢC CẤP QUYỀN!"}), 403

  best = max(recognized, key=lambda m: m["score"])

  if best["role"] == "ADMIN":
    set_hardware_output("door", True)
    lcd.show_priority("XAC THUC: ADMIN", f"Chao {best['name'][:11]}", 4.5)
    add_log(best["name"], "ĐĂNG NHẬP ADMIN", f"Quét mặt ({best['score']}%) & Mở cửa")
    publish_telemetry({"last_user": best["name"], "role": "ADMIN", "door_open": True})
    return jsonify({
        "success": True,
        "role": "ADMIN",
        "user": best,
        "message": f"Xác thực ADMIN thành công: {best['name']}! Đang mở cửa...",
    })

  # Xử lý Người thuê (TENANT) theo khung giờ lịch thuê
  if best["rental_status"] == "UPCOMING":
    lcd.show_priority("CHUA TOI GIO!", f"{best['name'][:9]} {best['start_str'][:5]}", 4.5)
    add_log(best["name"], "TỪ CHỐI MỞ CỬA", f"Chưa tới giờ thuê ({best['start_str']})")
    return (
        jsonify({
            "success": False,
            "message": f"Xin chào {best['name']}, lịch thuê của bạn bắt đầu lúc {best['start_str']}. Chưa tới giờ vào phòng!",
        }),
        403,
    )

  if best["rental_status"] == "EXPIRED" or best["remaining_seconds"] <= 0:
    lcd.show_priority("HET GIO THUE!!", f"User: {best['name'][:10]}", 4.5)
    add_log(best["name"], "TỪ CHỐI MỞ CỬA", "Đã hết thời gian thuê phòng Lab")
    return (
        jsonify({
            "success": False,
            "message": f"Xin chào {best['name']}, thời gian thuê phòng Lab của bạn ĐÃ HẾT! Liên hệ Admin để gia hạn.",
        }),
        403,
    )

  # Đúng Người thuê & đang nằm trong thời hạn thuê hợp lệ
  set_hardware_output("door", True)
  mm, ss = best["remaining_seconds"] // 60, best["remaining_seconds"] % 60
  lcd.show_priority(f"MO CUA: {best['name'][:8]}", f"Con lai: {mm:02d}:{ss:02d}", 4.5)
  add_log(best["name"], "USER MỞ PHÒNG LAB", f"Quét mặt ({best['score']}%) - Còn {mm:02d}:{ss:02d}")
  publish_telemetry({"last_user": best["name"], "role": "TENANT", "door_open": True})
  return jsonify({
      "success": True,
      "role": "TENANT",
      "user": best,
      "message": f"Xác thực thành công! Xin chào {best['name']}, cửa phòng Lab đang mở.",
  })


@app.route("/api/admin_pin_login", methods=["POST"])
def api_admin_pin_login():
  data = request.get_json(silent=True) or {}
  if str(data.get("pin", "")).strip() == ADMIN_FALLBACK_PIN:
    lcd.show_priority("ADMIN DANG NHAP", "Bang ma PIN", 3.0)
    add_log("Admin (PIN)", "ĐĂNG NHẬP BẰNG PIN", "Truy cập trang Quản trị")
    return jsonify({
        "success": True,
        "role": "ADMIN",
        "user": {"id": "admin_pin", "name": "Admin", "role": "ADMIN"},
        "message": "Đã vào giao diện Admin!",
    })
  return jsonify({"success": False, "message": "Mã PIN Admin không đúng!"}), 403


@app.route("/api/register_user", methods=["POST"])
def api_register_user():
  name = request.form.get("name", "").strip()
  code = request.form.get("code", "").strip()
  role = request.form.get("role", "TENANT").strip().upper()
  schedule_mode = request.form.get("schedule_mode", "now").strip().lower()
  duration = float(request.form.get("duration_minutes", 30) or 30)
  start_iso = request.form.get("start_time", "").strip()
  end_iso = request.form.get("end_time", "").strip()

  if not name:
    return jsonify({"success": False, "message": "Vui lòng nhập Họ và Tên!"}), 400

  with frame_lock:
    frame = latest_raw_frame.copy() if latest_raw_frame is not None else None

  ok, msg, uid = face_manager.register_person(
      name, code, role, schedule_mode, duration, start_iso, end_iso, frame
  )
  if ok:
    action = "ĐĂNG KÝ ADMIN" if role == "ADMIN" else "CẤP LỊCH THUÊ LAB"
    add_log("Admin", action, msg)
  return jsonify({"success": ok, "message": msg, "user_id": uid}), (200 if ok else 400)


@app.route("/api/extend_rental", methods=["POST"])
def api_extend_rental():
  data = request.get_json(silent=True) or {}
  uid = data.get("user_id", "")
  minutes = float(data.get("minutes", 15))
  ok, msg = face_manager.extend_rental(uid, minutes)
  if ok:
    add_log("Admin", "GIA HẠN LỊCH THUÊ", msg)
    lcd.show_priority("DA GIA HAN THEM", f"+{minutes:g} phut", 3.5)
  return jsonify({"success": ok, "message": msg}), (200 if ok else 400)


@app.route("/api/users/<uid>", methods=["DELETE"])
def api_delete_user(uid):
  ok, msg = face_manager.delete_user(uid)
  if ok:
    add_log("Admin", "XOÁ TÀI KHOẢN", msg)
  return jsonify({"success": ok, "message": msg}), (200 if ok else 404)


@app.route("/api/device", methods=["POST"])
def api_device():
  """Điều khiển thiết bị có kiểm tra phân quyền & thời hạn thuê."""
  data = request.get_json(silent=True) or {}
  device = data.get("device", "")
  state = bool(data.get("state", False))
  role = str(data.get("role", "ADMIN")).upper()
  user_id = str(data.get("user_id", ""))
  actor = data.get("actor", "Người dùng")

  # Kiểm tra chặt chẽ quyền điều khiển của Người thuê
  if role == "TENANT":
    allowed, reason = face_manager.is_tenant_active(user_id)
    if not allowed:
      return jsonify({"success": False, "message": reason}), 403

  ok = set_hardware_output(device, state)
  if not ok:
    return jsonify({"success": False, "message": "Thiết bị không hợp lệ!"}), 400

  dev_names = {"door": "Cửa", "light": "Đèn", "fan": "Quạt", "buzzer": "Còi"}
  state_str = "MỞ/BẬT" if state else "ĐÓNG/TẮT"
  add_log(actor, f"{state_str} {dev_names.get(device, device)}", "")
  publish_telemetry()
  return jsonify({"success": True, "device": device, "state": state})


if __name__ == "__main__":
  print("=" * 70)
  print(" HỆ THỐNG MÔ PHỎNG PHÒNG LAB CHO THUÊ (CAMERA AI + LCD + IOT)")
  print("=" * 70)

  try:
    mqtt_client.connect_async(THINGSBOARD_HOST, PORT, keepalive=60)
    mqtt_client.loop_start()
  except Exception as e:
    print(f"[MQTT Warning] {e}")

  threading.Thread(target=camera_worker, daemon=True).start()
  threading.Thread(target=sensor_worker, daemon=True).start()
  threading.Thread(target=lcd_worker, daemon=True).start()

  print(f"\n[WEB] Truy cập hệ thống tại: http://192.168.137.254:{WEB_PORT}\n")
  try:
    app.run(host="0.0.0.0", port=WEB_PORT, debug=False, threaded=True)
  finally:
    for dev in (light_dev, l298n_in1, l298n_in2, l298n_ena):
      if dev is not None:
        try:
          dev.off()
        except Exception:
          pass
    if buzzer_dev is not None:
      try:
        buzzer_dev.value = 0
        buzzer_dev.close()
      except Exception:
        pass
    if door_servo is not None:
      try:
        door_servo.close()
      except Exception:
        pass
    if dht_sensor is not None:
      try:
        dht_sensor.exit()
      except Exception:
        pass
    lcd.clear()
    mqtt_client.loop_stop()
    mqtt_client.disconnect()
